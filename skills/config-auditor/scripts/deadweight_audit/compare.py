"""What a comparison is worth: its state, what prevents one, and two trees compared.

A gate that is green because it compared nothing is worse than no gate: it is read as a pass.
Every comparison here ends in one of three states, and `not_compared` always says why.
"""
from __future__ import annotations

import os
import re
import shlex
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .context import AuditContext
from .coverage import (RESTORE, boundary, local_plugins, plugins_read, reads_something, same_content, uncompared,
                       unfollowed, unparsed, unreadable)
from .report import Finding, Report, printable

HELD, REGRESSED, NOT_COMPARED = "held", "regressed", "not_compared"
EXIT_CODES = {HELD: 0, REGRESSED: 1, NOT_COMPARED: 3}      # 2 is a wrong command line (argparse)


@dataclass
class Comparison:
    """`comparison` in the JSON report. `reason` is a stable code, `message` is for people."""
    against: str                       # "floor" or "tree"
    state: str
    message: str
    reason: str | None = None          # set when, and only when, the state is not_compared
    tree: str | None = None            # which tree the reason is about: "base" or "head"

    def as_json(self) -> dict:
        return asdict(self)


@dataclass
class TreeComparison(Comparison):
    base: dict | None = None           # root, layout and counts of the base, once audited
    new: list[dict] = field(default_factory=list)
    gone: list[dict] = field(default_factory=list)
    moved: list[dict] = field(default_factory=list)
    changed: list[dict] = field(default_factory=list)
    plugins: list[str] = field(default_factory=list)       # of a marketplace, audited with its root


SAYS_BROKEN = ("24-settings-parse", "35-hooks-parse", "35-hooks-shape", "43-mcp-shape")
Place = tuple[str, str]                                  # (check id, path relative to the root)


def _places(report: Report, root: Path) -> dict[Place, list[Finding]]:
    """ERROR and WARN findings - what a floor counts - by check and file, paths made relative. A
    finding that covers several files is one for each of them."""
    out: dict[Place, list[Finding]] = {}
    for f in report.findings:
        if f.severity in ("ERROR", "WARN"):
            for where, message in (f.parts or {f.location or ".": f.message}).items():
                path = str(where)
                if Path(path) == root or root in Path(path).parents:     # outside, a link's target: as is
                    path = os.path.relpath(path, root).replace(os.sep, "/")
                message = message.replace(str(root), ".")
                out.setdefault((f.check, path), []).append(Finding(f.check, f.severity, message, path))
    return out


def _excess(more: list[Finding], less: list[Finding]) -> dict[str, int]:
    """How many findings `more` has beyond `less`: a WARN that became an ERROR is one ERROR."""
    n = [Counter(f.severity for f in side) for side in (more, less)]
    errors = max(0, n[0]["ERROR"] - n[1]["ERROR"])
    warns = max(0, sum(n[0].values()) - sum(n[1].values()) - errors)
    return {s: k for s, k in (("ERROR", errors), ("WARN", warns)) if k}


def _unseen(now: list[Finding], before: list[Finding]) -> list[str]:
    """Messages of `now` that `before` does not have; a line number that moved is not a change."""
    def text(f: Finding) -> str:
        return re.sub(r"\b(lines?) \d+", r"\1 N", f.message)
    known, out = Counter(text(f) for f in before), []
    for f in now:
        if known[text(f)]:
            known[text(f)] -= 1
        else:
            out.append(f.message)
    return out


def _diff(result: TreeComparison, base: AuditContext, base_report: Report,
          head: AuditContext, head_report: Report, broken: dict[str, set[str]]) -> None:
    """`broken`: files that no check could look into, or not whole, by tree. When only the base has one
    broken, the finding that says so pays for nothing: it hid what the repair reveals. The others do."""
    repaired = {(check, path) for path in broken["base"] - broken["head"] for check in SAYS_BROKEN}
    was, now = _places(base_report, base.root), _places(head_report, head.root)
    for key in sorted(set(was) | set(now)):
        check, path = key
        before, after = was.get(key, []), now.get(key, [])
        paid = [] if key in repaired else before
        added, unseen = _excess(after, paid), _unseen(after, paid)
        for severity, count in added.items():
            result.new.append(dict(check=check, severity=severity, path=path, count=count,
                                   messages=unseen or [f.message for f in after]))
        for severity, count in _excess(before, [] if key in repaired else after).items():
            result.gone.append(dict(check=check, severity=severity, path=path, count=count))
        if unseen and not added:
            result.changed.append(dict(check=check, path=path, messages=unseen,
                                       was=_unseen(before, after)))
    # A finding that followed its file is not new: the old path left the tree, the new one
    # entered it. Two files that both exist on both sides never cancel out.
    for new in result.new:
        if os.path.lexists(base.root / new["path"]) or not os.path.lexists(head.root / new["path"]):
            continue
        for old in result.gone:
            if (new["count"] and old["count"] and old["check"] == new["check"]
                    and (old["severity"], new["severity"]) != ("WARN", "ERROR")
                    and os.path.lexists(base.root / old["path"])
                    and not os.path.lexists(head.root / old["path"])
                    and ((old["check"], old["path"]) not in repaired or new["path"] in broken["head"])):
                n = min(new["count"], old["count"])
                new["count"], old["count"] = new["count"] - n, old["count"] - n
                result.moved.append({"check": new["check"], "severity": new["severity"],
                                     "from": old["path"], "path": new["path"], "count": n,
                                     "messages": new["messages"]})
    result.new = [e for e in result.new if e["count"]]
    result.gone = [e for e in result.gone if e["count"]]


def _alone(head: AuditContext) -> str:
    """The commands that audit a change without a base: its root, and each plugin of a marketplace,
    which an audit of the root does not read. Empty when there is nothing to read there either."""
    commands = [f"`audit.py --root {shlex.quote(str(head.root))}`"] if reads_something(head) else []
    commands += [f"`audit.py --root {shlex.quote(str(head.root / p))} --layout plugin`"
                 for p in plugins_read(head.root) if p != "." or head.layout != "plugin"]
    return f"Audit the change on its own: {', '.join(commands)}" if commands else ""


def compare_trees(given: str, head: AuditContext, head_report: Report, audit) -> TreeComparison:
    """Compare `head`, already audited, with the tree at `given`. `audit(tree, plugin)` -> (ctx, report),
    `plugin` being None for the tree itself.

    One process audits both, so there is one auditor. Neither side reads its overlay: the
    exemptions, thresholds and profile a change grants itself weigh nothing here. The plugins a
    marketplace keeps in the repository are audited with it, each as a plugin.
    """
    result = TreeComparison("tree", NOT_COMPARED, "")

    def stop(reason: str, message: str, tree: str | None = None) -> TreeComparison:
        result.reason, result.message, result.tree = reason, message, tree
        return result

    take = ("Give a folder the base is checked out in: `git worktree add --detach ../base <commit>` makes one. "
            "<commit> is HEAD^1 on the merge commit of a pull request job, and on a branch what "
            "`git merge-base <target branch> HEAD` prints")
    if not given.strip():
        return stop("base-not-found", f"--against was given an empty path. {take}", "base")
    root = Path(given).resolve()
    if not os.path.isdir(root):
        return stop("base-not-found", f"{given} is not a directory. {take}", "base")
    if os.path.samefile(root, head.root):
        return stop("same-tree", f"--root and --against are the same directory. {take}")
    if root in head.root.parents or head.root in root.parents:
        return stop("nested-trees", "one tree is inside the other, so the audit of the outer one also "
                    f"sees the files of the inner one. Put them side by side. {take}")
    base, base_report = audit(root, None)
    result.base = {"root": str(root), "layout": base.layout, "counts": base_report.counts()}
    sides = (("base", base, base_report), ("head", head, head_report))

    # A folder either catalogue lists is read in both trees: taking a plugin off the list does
    # not take its defects out of the repository.
    broken: dict[str, set[str]] = {}
    listed = sorted({p for _, ctx, _ in sides for p in local_plugins(ctx.root)})
    for name, ctx, report in sides:
        top = boundary(ctx.root, root if name == "head" else head.root)
        gap, read = unreadable(ctx, report), reads_something(ctx, top)
        unsaid = unfollowed(ctx.root) or uncompared(ctx)             # the head's, which comes last, is kept
        broken[name] = {p.relative_to(ctx.root).as_posix() for p, _ in unparsed(ctx)}
        for rel in listed:
            if gap or not os.path.isdir(ctx.root / rel) or (rel == "." and ctx.layout == "plugin"):
                continue
            sub, sub_report = audit(ctx.root, rel)
            gap = unreadable(sub, sub_report)
            unsaid = unsaid or uncompared(sub, whole=False)
            broken[name] |= {p.relative_to(ctx.root).as_posix() for p, _ in unparsed(sub)}
            if reads_something(sub, top):
                read = True
                result.plugins = sorted({*result.plugins, rel})
            known = {(f.check, f.severity, f.message, f.location) for f in report.findings}
            report.findings += [f for f in sub_report.findings
                                if (f.check, f.severity, f.message, f.location) not in known]
        if gap:
            return stop(gap[0], f"in the {name} tree, {gap[1]}", name)
        if not read:
            return stop("no-configuration", f"there is nothing in the {name} tree that this audit reads. "
                        + ((_alone(head) if name == "base" else "") or RESTORE), name)
    result.base["counts"] = base_report.counts()
    if same_content(root, head.root):
        return stop("identical-trees", f"the two trees are the same checkout, made twice. {take}")
    _diff(result, base, base_report, head, head_report, broken)
    count = {k: sum(e["count"] for e in getattr(result, k)) for k in ("new", "gone", "moved")}
    result.state = REGRESSED if result.new else HELD
    result.message = (f"{count['new']} new error(s) or warning(s), {count['gone']} gone, "
                      f"{count['moved']} moved with their file, exemptions ignored on both sides"
                      + (f", plugins read: {', '.join(result.plugins)}" if result.plugins else ""))
    # What the head declares and nothing read. In the base alone it hides nothing: what the head
    # has there is read, and all of it is new. A regression stands: it is red already, and it is said.
    if unsaid and result.state == HELD:
        result.state = NOT_COMPARED
        return stop(unsaid[0], f"in the head tree, {unsaid[1]}. The rest was compared: {result.message}", "head")
    if unsaid:
        result.message += f". Besides, in the head tree, {unsaid[1]}"
    return result


def print_verdict(c: Comparison) -> None:
    """The last lines of a text report: what was compared, and what that says."""
    def say(line: str) -> None:
        print(printable(line))          # a path is compared as it is on disk, UTF-8 or not
    for title in ("new", "gone", "moved", "changed") if isinstance(c, TreeComparison) else ():
        entries = getattr(c, title)
        if entries:
            say(f"\n=== {title.upper()} ({sum(e.get('count', 1) for e in entries)}) ==="
                + (" same count, other text: read them, they do not fail" if title == "changed" else ""))
        for e in entries:
            where = f"{e['from']} -> {e['path']}" if "from" in e else e["path"]
            say("  " + " ".join(x for x in (e.get("severity"), f"[{e['check']}]", where) if x)
                + (f" x{e['count']}" if e.get("count", 1) > 1 else ""))
            if title in ("new", "changed"):
                for message in e["messages"]:
                    say(f"      {message}")
                for message in e.get("was", ()):
                    say(f"      was: {message}")
    say(f"\nComparison with the {'floor' if c.against == 'floor' else 'base tree'}: "
        f"{c.state.upper()}{f' ({c.reason})' if c.reason else ''} - {c.message}.")
