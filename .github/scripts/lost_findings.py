"""Which findings does the auditor of a base ref give that this one no longer gives?

    python3 lost_findings.py <base-ref> [--any]     # --any: fail on a lost finding, explained or not

Both auditors run on the same inputs: every labelled case of tests/cases and tests/cases.d, the
base's and this tree's - a check removed together with its cases is still seen - and a grid of the
ways an `@path` import can be written, the file present and the file missing. A finding that
disappears fails the run until .github/lost-findings.json says why. The cases alone are not enough:
a warning lost for a spelling no case holds (a table cell, in 0.41.0) goes unseen without the grid.
A finding that only moved - same input, check and count, another file or line - is printed, and
does not fail the run.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AUDIT = Path("skills") / "config-auditor" / "scripts" / "audit.py"
JUSTIFIED = ROOT / ".github" / "lost-findings.json"
BEFORE = ["", "|", "[", "(", '"', "'", ":", "*", "**", "_", "<b>", "> ", "![", "- ", "]"]
AFTER = ["", "|", "]", ")", '"', "'", ".", ",", ":", "*", "**", "_", "](u)", "|x|", ">"]
# Ways a prefix and a suffix do not reach. The last one leaves a fence open: it ends the file.
WHOLE = ["See @docs/__tests__/{} first.", "- See @docs/__tests__/{} first.", "- Rules:\n\n      @docs/{}",
         "## Rules\n\t- @docs/{}", "See @packages/shop.api/__tests__/{} first.",
         "The rules are in @./.claude/_shared_/{}.", "- See @docs/v1.2/_index_/{} first.", "See @.github/{} first.",
         "See @docs/v1.2/{} first.", "- a\n<rules>\n> @docs/{}\n</rules>",
         "```md\n```sh\nmake test\n```\ntext\n```\n\n@docs/{}"]
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
LEVELS = ["NOTICE", "WARN", "ERROR"]
INPUT = ("files", "links", "gitignore", "git", "runtime")     # what a case gives the auditor to read
REASON_MIN = 40                         # characters: "see changelog" explains nothing


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.strip()


def grid() -> dict:
    """One repository per state of the imported file, one line per spelling."""
    inputs = {}
    for state in ("present", "missing"):
        files, lines, names = {}, ["# shop-api", ""], {}
        ways = [f"{before}@docs/{{}}{after}" for before in BEFORE for after in AFTER] + WHOLE
        for i, way in enumerate(ways):
            name = f"m{i:03}.md"
            names[name] = f"grid {state} {way.format('x')}"
            if state == "present":
                folder = re.search(r"@(?:\./)?(\S*)\{\}", way).group(1)
                files[folder + name] = "rule\n"
            lines += [way.format(name), ""]
        files["CLAUDE.md"] = "\n".join(lines)
        inputs[f"grid {state}"] = {"files": files, "names": names}
    return inputs


def cases(tree: Path) -> dict:
    return {c["id"]: c for folder in ("cases", "cases.d") for f in sorted((tree / "tests" / folder).glob("*.json"))
            for c in json.loads(f.read_text(encoding="utf-8"))["cases"]}


def union(base: dict, new: dict) -> dict:
    """The base's cases, then this tree's: one whose files were edited is read in both versions."""
    inputs = dict(base)
    for name, case in new.items():
        if name not in base:
            inputs[name] = case
        elif any(case.get(k) != base[name].get(k) for k in INPUT):
            inputs[f"{name} (edited)"] = {**case, "id": f"{name} (edited)"}
    return inputs


def build(root: Path, case: dict) -> None:
    root.mkdir()
    for name, content in case["files"].items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(content.encode("utf-8"))
    for name, target in case.get("links", {}).items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        try:
            os.symlink(target, root / name)
        except OSError:
            pass                        # no symlinks here: both auditors see the same tree
    if case.get("gitignore"):
        (root / ".gitignore").write_text(case["gitignore"], encoding="utf-8")
    if case.get("git") or "names" in case:
        subprocess.run(["git", "init", "-q", str(root)], check=True)


def findings(audit: Path, root: Path, case: dict, opts: list) -> tuple[Counter, Counter]:
    """What the auditor reports, as (input, check, severity) counts, then the same with the place."""
    r = subprocess.run([sys.executable, str(audit), "--root", str(root), "--json", "--all", *opts],
                       capture_output=True, text=True, encoding="utf-8", env=ENV)
    out, places = Counter(), Counter()
    for f in json.loads(r.stdout)["findings"]:
        if f["severity"] == "OK":
            continue
        if "names" in case:             # the grid: which spelling the finding is about
            m = re.search(r"\bm\d{3}\.md", f["message"])
            if m and f["check"].startswith("01-"):
                out[(case["names"][m.group(0)], f["check"], f["severity"])] = 1
        else:
            key = (case["id"], f["check"], f["severity"])
            out[key] += 1
            line = re.search(r"\bline (\d+)", f["message"])
            place = os.path.relpath(f["location"], root).replace(os.sep, "/") if f.get("location") else "-"
            places[(*key, place + (f", line {line.group(1)}" if line else ""))] += 1
    return out, places


def gone(before: Counter, after: Counter) -> Counter:
    """What `before` reports and `after` no longer does. INFO is not a finding to act on, and the same
    check on the same input at a higher severity is not a loss."""
    lost = Counter()
    for (name, check, severity), n in before.items():
        if severity not in LEVELS:
            continue
        now = sum(after[(name, check, s)] for s in LEVELS[LEVELS.index(severity):])
        then = sum(before[(name, check, s)] for s in LEVELS[LEVELS.index(severity):])
        if then > now:
            lost[(name, check, severity)] = min(n, then - now)
    return lost


def moved(before: Counter, after: Counter, lost: Counter) -> list:
    """The places `before` names and `after` does not, where no finding was counted as lost."""
    return sorted(k for k in before - after if k[2] in LEVELS and k[:3] not in lost)


def lost_in(old: Path, new: Path, case: dict) -> tuple[Counter, list]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "shop-api"
        build(root, case)
        opts = []
        if case.get("runtime"):
            log = Path(tmp) / "loads.jsonl"
            log.write_text("".join(json.dumps({"hook_event_name": "InstructionsLoaded",
                                               **{k: v for k, v in e.items() if k != "file"},
                                               "file_path": str(root / e["file"])}) + "\n"
                                   for e in case["runtime"]), encoding="utf-8")
            opts = ["--runtime", str(log)]
        (before, was), (after, now) = findings(old, root, case, opts), findings(new, root, case, opts)
        lost = gone(before, after)
        return lost, moved(was, now, lost)


def compare(old: Path, new: Path, inputs: dict) -> tuple[Counter, list]:
    with ThreadPoolExecutor(os.cpu_count() or 4) as pool:
        total, places = Counter(), []
        for lost, elsewhere in pool.map(lambda c: lost_in(old, new, c), inputs.values()):
            total += lost
            places += elsewhere
    return total, places


def unexplained(lost: Counter, justified: list) -> tuple[list, list]:
    """(what is lost with no reason, what is wrong with the entries). An entry names each input it
    explains, and only inputs that lose the finding: a wider list would cover the next loss too."""
    left, wrong = set(lost), []
    for entry in justified:
        check, severity, inputs = entry.get("check"), entry.get("severity"), entry.get("inputs")
        name = f"{check} {severity}"
        if not isinstance(inputs, list) or not inputs:
            wrong.append(f"{name}: `inputs` is not a list of inputs")
            continue
        if len(str(entry.get("reason", "")).strip()) < REASON_MIN:
            wrong.append(f"{name}: the reason is shorter than {REASON_MIN} characters")
            continue
        for i in inputs:
            if (i, check, severity) not in lost:
                wrong.append(f"{name}: nothing is lost on {i}")
            left.discard((i, check, severity))
    return sorted(left), wrong


def main(base: str, fail_on_any: bool = False) -> int:
    scripts = AUDIT.parent.as_posix()
    if not git("diff", "--name-only", base, "HEAD", "--", scripts):
        print("lost findings: the auditor did not change")
        return 0
    version = json.loads(git("show", f"{base}:.claude-plugin/plugin.json"))["version"]
    justified = json.loads(JUSTIFIED.read_text(encoding="utf-8")) if JUSTIFIED.is_file() else {}
    with tempfile.TemporaryDirectory() as tmp:
        old = Path(tmp) / "base"
        git("worktree", "add", "-q", "--detach", str(old), base)
        try:
            inputs = {**union(cases(old), cases(ROOT)), **grid()}
            lost, places = compare(old / AUDIT, ROOT / AUDIT, inputs)
        finally:
            git("worktree", "remove", "--force", str(old))
    entries = justified.get("lost", []) if justified.get("since") == version else []
    left, wrong = unexplained(lost, entries)
    print(f"lost findings against {version}: {len(lost)} lost, {len(left)} without a reason")
    for name, check, severity in left:
        print(f"  {severity} {check}: {name}")
    for w in wrong:
        print(f"  an entry of {JUSTIFIED.name} does not hold: {w}")
    for name, check, severity, place in places:
        print(f"  moved: {severity} {check}: {name}, no longer at {place}")
    if fail_on_any:
        for entry in entries:
            print(f"  explained: {entry['severity']} {entry['check']}, {len(entry['inputs'])} input(s): "
                  f"{entry['reason']}")
    return 1 if left or wrong or (fail_on_any and lost) else 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--any"]
    sys.exit(main(args[0] if args else "origin/main", "--any" in sys.argv))
