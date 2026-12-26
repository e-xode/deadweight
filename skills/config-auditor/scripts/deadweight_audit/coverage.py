"""Whether an audit read anything: what makes a comparison worth nothing, whatever its counts.

A gate that compared nothing must not be green. That is all this module answers: it does not list
what an audit leaves unread beside what it read - the README does, under "What is not compared".
"""
from __future__ import annotations

import filecmp
import itertools
import os
import shlex
import subprocess
from pathlib import Path

from .context import AuditContext, STATE_DIR
from .layout import declared_skill_dirs, root_level_skills
from .parsing.shapes import as_dict, as_list, load_json
from .repo import CONFIG_PRUNE_DIRS, GIT_SAFE, config_walk, dir_entries, tracked_paths, walked
from .report import Report

MEMORY = ("claude.md", "claude.local.md", "agents.md")
CATALOGUE = Path(".claude-plugin") / "marketplace.json"
# Names at the root that hold configuration: of a project, then those a plugin adds.
PROJECT_NAMES = frozenset({*MEMORY, ".mcp.json", ".claude", ".claude-plugin"})
PLUGIN_NAMES = frozenset({"skills", "agents", "commands", "hooks"})


RESTORE = ("Restore the configuration, check out the submodule it is in, or, if it was meant to go, "
           "take this check out of the job")


def some(names: list[str]) -> str:
    return ", ".join(names[:5]) + (f" and {len(names) - 5} more" if len(names) > 5 else "")


def _index(root: Path) -> dict[str, tuple[str, str]] | None:
    """{path: (tag, mode)} of git's index below `root`: `S` is left out by a sparse checkout, mode
    160000 is a submodule. Empty outside git; None when there is a repository and git does not answer."""
    try:
        r = subprocess.run(["git", "-C", str(root), *GIT_SAFE, "ls-files", "-t", "-s", "-z"],
                           capture_output=True, timeout=30)
        listing = r.stdout if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        listing = None
    if listing is None:
        return None if _checkout(root) else {}
    out = {}
    for line in listing.decode("utf-8", "surrogateescape").split("\0"):
        head, _, path = line.partition("\t")
        if path:
            out[path] = (head[:1], head[2:8])
    return out


def _checkout(root: Path) -> Path | None:
    return next((p for p in (root, *root.parents) if os.path.lexists(p / ".git")), None)


def _config_names(ctx: AuditContext) -> frozenset[str]:
    return PROJECT_NAMES | PLUGIN_NAMES if ctx.layout == "plugin" else PROJECT_NAMES


def _missing(ctx: AuditContext, index: dict[str, tuple[str, str]]) -> list[str]:
    """Configuration of the root that the commit holds and this checkout does not. A submodule that
    is checked out has a `.git`: a folder with only a stray file in it is not one."""
    return sorted(p for p, (tag, mode) in index.items() if p.split("/")[0].lower() in _config_names(ctx)
                  and ((mode == "160000" and not os.path.lexists(ctx.root / p / ".git"))
                       or (tag == "S" and not os.path.lexists(ctx.root / p))))


def _undeclared(ctx: AuditContext, absent: list[str], index: dict[str, tuple[str, str]]) -> list[str]:
    """Those of `absent` that are a repository committed inside this one, not a submodule: git holds
    a commit id for them and `.gitmodules` no address, so no checkout can bring their files. Paths
    from the top of the checkout. A sparse checkout may hold `.gitmodules` in the index only."""
    top = _checkout(ctx.root) or ctx.root
    try:
        text = (top / ".gitmodules").read_bytes()
    except OSError:
        try:
            text = subprocess.run(["git", "-C", str(top), *GIT_SAFE, "cat-file", "blob", ":.gitmodules"],
                                  capture_output=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            text = b""
    lines = (line.partition("=") for line in text.decode("utf-8", "replace").splitlines())
    known = {value.strip().strip('"') for key, _, value in lines if key.strip() == "path"}
    paths = [(ctx.root / p).relative_to(top).as_posix() for p in absent if index[p][1] == "160000"]
    return [p for p in paths if p not in known]


def _locked(ctx: AuditContext) -> list[str]:
    """Files and folders of the root's configuration that may not be read. None is opened."""
    failed = []

    def look(path: str) -> None:
        if os.path.exists(path) and not os.access(path, os.R_OK | (os.X_OK if os.path.isdir(path) else 0)):
            failed.append(path)

    look(str(ctx.root))
    for entry in dir_entries(ctx.root):
        if entry.name.lower() not in _config_names(ctx):
            continue
        look(str(entry))
        for here, dirs, files in os.walk(entry):
            dirs[:] = [d for d in dirs if d not in CONFIG_PRUNE_DIRS
                       and not (d == "worktrees" and os.path.basename(here) == ".claude")]
            for name in dirs + files:
                look(os.path.join(here, name))
    return sorted({os.path.relpath(p, ctx.root).replace(os.sep, "/") for p in failed})


def _of_kind(folder: Path, *kinds: str) -> list[Path]:
    return [f for f in config_walk(folder) if f.suffix.lower() in kinds and f.name.lower() != "readme.md"]


def _skills_in(folder: Path) -> list[Path]:
    return [folder / "SKILL.md", *(d / "SKILL.md" for d in dir_entries(folder))]           # a linked one too


def _project_files(root: Path) -> list[Path]:
    """Where a project may hold something Claude Code loads, not just a `.claude/` folder: a floor, a
    README or the script of a hook that no settings file calls keeps the layout, with no finding."""
    claude = root / STATE_DIR
    return [*(p for p in dir_entries(root) if p.name.lower() in (*MEMORY, ".mcp.json")),
            *(p for p in dir_entries(claude)
              if p.name.lower() in ("claude.md", "settings.json", "settings.local.json", "loop.md")),
            *(f for f in config_walk(claude / "skills") if f.name == "SKILL.md"), *_skills_in(claude / "skills"),
            *(f for d in ("agents", "commands", "rules", "output-styles") for f in _of_kind(claude / d, ".md")),
            *_of_kind(claude / "workflows", ".md", ".js", ".mjs", ".ts")]


def _plugin_files(root: Path) -> list[Path]:
    """Where a plugin may hold a component the audit reads, not just a manifest. No check of a skill
    reads a SKILL.md at the root itself, which `"skills": "./"` loads."""
    return [*(f for d in (root / "skills", *declared_skill_dirs(root)) for f in _skills_in(d)
              if f != root / "SKILL.md"),
            *(f for d in ("agents", "commands") for f in _of_kind(root / d, ".md")),
            root / "hooks" / "hooks.json", root / ".mcp.json"]


def boundary(root: Path, other: Path | None = None) -> Path:
    """The tree `root` belongs to: its checkout, unless the tree it is compared with is in the same one.
    What a link reaches outside is not this tree's: both sides may read one and the same file there."""
    top = _checkout(root)
    return root if top is None or (other is not None and top == _checkout(other)) else top


def _any_inside(files: list[Path], top: Path) -> bool:
    top = Path(os.path.realpath(top))
    return any(os.path.isfile(f) and top in Path(os.path.realpath(f)).parents for f in files)


def reads_something(ctx: AuditContext, top: Path | None = None) -> bool:
    """Whether this audit read a file of the tree `top`, by default the checkout."""
    files = _project_files(ctx.root) if ctx.reads_project else []
    if ctx.layout == "library" or ctx.dual_library:
        files += [d / "SKILL.md" for d in root_level_skills(ctx.root)]
    elif ctx.layout == "plugin":
        files += _plugin_files(ctx.root)
    return _any_inside(files, top or boundary(ctx.root))


def _broken_manifest(root: Path) -> str | None:
    """A catalogue or a manifest that cannot be followed: the plugins and the folders it names are
    not audited, and no check says so."""
    for path, key in ((root / CATALOGUE, "plugins"), (root / CATALOGUE.parent / "plugin.json", None)):
        if os.path.lexists(path):
            try:
                data = load_json(path)
            except (OSError, ValueError) as exc:
                return f"{shlex.quote(str(path))} cannot be read as JSON ({exc})"
            if not isinstance(data, dict) or (key and not isinstance(data.get(key), list)):
                return f"{shlex.quote(str(path))} is not an object" + (f" with a list of `{key}`" if key else "")
            for n, entry in enumerate(data[key] if key else []):
                if not isinstance(as_dict(entry).get("source"), (str, dict)):
                    return f"{shlex.quote(str(path))}: `plugins[{n}]` has no `source` that is a string or an object"
    return None


def unreadable(ctx: AuditContext, report: Report) -> tuple[str, str] | None:
    """(reason, sentence) when the counts of this audit are not those of the root's configuration.
    The sentence ends with what to do."""
    at = shlex.quote(str(ctx.root))
    index = _index(ctx.root)
    if index is None:
        top = shlex.quote(str(_checkout(ctx.root)))
        return "unreadable", (f"{top} is a git checkout and git does not answer there, so what is missing from it "
                              "cannot be told. Install git, or, when another user owns the checkout, run "
                              f"`git config --global --add safe.directory {top}`")
    absent = _missing(ctx, index)
    nested = _undeclared(ctx, absent, index)
    if nested:
        first = shlex.quote(nested[0])
        return "unreadable", (f"{some(nested)}: committed as a repository inside this one, without its files. In the "
                              f"checkout that has them, remove the `.git` in it, run from the top of that checkout `git rm -q --cached {first}` "
                              f"then `git add {first}`, and commit; changes are compared once their base has the "
                              "files. Or declare it in .gitmodules")
    if absent:
        return "unreadable", (f"{some(absent)}: in the commit, not on disk. Check it out, with "
                              f"`git -C {at} submodule update --init` for a submodule or "
                              f"`git -C {at} sparse-checkout disable` for a sparse checkout")
    locked = _locked(ctx)
    if locked:
        return "unreadable", (f"{len(locked)} path(s) may not be read, so their findings are missing: "
                              f"{some(locked)}. Give this user the right to read them, for instance with "
                              f"`chmod -R u+rX {shlex.quote(str(ctx.root / locked[0]))}`")
    broken = _broken_manifest(ctx.root)
    if broken:
        return "unreadable", (f"{broken}, so what it names was not audited. Fix it: changes are "
                              "compared once their base has the fix")
    crashed = [f.message.split(" ")[0] for f in report.findings if f.check == "00-check-crashed"]
    if crashed:
        return "check-crashed", (f"{', '.join(sorted(set(crashed)))} stopped, so its findings are missing. Please "
                                 "report it with the 00-check-crashed finding that `audit.py --root "
                                 f"{at}` prints; until it is fixed, take this comparison out of the job")
    return None


def local_plugins(root: Path) -> list[str]:
    """Folders of the plugins that the catalogue at `root` keeps in this repository.

    `source` is a path from the root, or an object for a plugin hosted elsewhere, which is not part
    of this tree. `metadata.pluginRoot` is prepended to a bare name.
    """
    try:
        data = as_dict(load_json(root / CATALOGUE))
    except (OSError, ValueError):
        return []                                        # missing, or said by `unreadable`
    prefix = as_dict(data.get("metadata")).get("pluginRoot")
    folders = set()
    for source in (as_dict(entry).get("source") for entry in as_list(data.get("plugins"))):
        if not isinstance(source, str):
            continue
        for base in ([root / prefix] if isinstance(prefix, str) else []) + [root]:
            try:
                path = (base / source).resolve()
                if (path == root or root in path.parents) and os.path.isdir(path):
                    folders.add(path.relative_to(root).as_posix())
                    break
            except (OSError, ValueError, RuntimeError):  # RuntimeError: a link to itself, before 3.13
                continue
    return sorted(folders)


def plugins_read(root: Path) -> list[str]:
    """Those of them that hold something to read: the ones worth a command."""
    return [p for p in local_plugins(root) if _any_inside(_plugin_files(root / p), boundary(root))]


def _commit(root: Path) -> str | None:
    """The commit checked out at `root`, or None without git and in a folder that commit does not hold."""
    try:
        r = subprocess.run(["git", "-C", str(root), *GIT_SAFE, "rev-parse", "HEAD", "HEAD:./"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.split()[0] if r.returncode == 0 and r.stdout.split() else None


def _looks_like_config(rel: str) -> bool:
    parts = [p.lower() for p in rel.split("/")]
    return any(p in PROJECT_NAMES | PLUGIN_NAMES for p in parts)


def _same_text(x: str, y: str) -> bool:
    """Whether two files differ by their line endings only, as two checkouts of one commit do where
    git writes CRLF (`core.autocrlf`, the default on Windows) and a tool wrote LF. Line by line."""
    with open(x, "rb") as a, open(y, "rb") as b:
        return all(p is not None and q is not None and p.replace(b"\r\n", b"\n") == q.replace(b"\r\n", b"\n")
                   for p, q in itertools.zip_longest(a, b))


def same_content(a: Path, b: Path) -> bool:
    """Whether two trees are the same: one commit without local changes, or, when one is outside git (an
    export), the same files, links and submodules, which an export has none of. Two empty lists of files say nothing, and are not the same.

    In git, the commit decides, not its content: a pull request that leaves this folder alone, or an
    empty commit, adds nothing and is `held`. Then every tracked file on disk, so that a local change
    is a change, unless only its line endings differ, and the untracked configuration. A report or a
    build output left in one tree is not a change. A submodule is held by the commit: what was edited inside it is not looked at.
    """
    ids = [_commit(root) for root in (a, b)]
    in_git = all(ids)
    if in_git and ids[0] != ids[1]:
        return False
    names = [{n for n in tracked_paths(root) if os.path.lexists(root / n)} if commit else walked(root)
             for root, commit in zip((a, b), ids)]
    if in_git:
        tracked = set(_index(a) or ()) | set(_index(b) or ())
        todo = {n for n in names[0] | names[1] if n in tracked or _looks_like_config(n)}
    else:
        if names[0] != names[1] or not names[0]:
            return False
        todo = names[0]
    pairs = [(os.path.join(a, n), os.path.join(b, n)) for n in sorted(todo)]
    pairs = [(x, y) for x, y in pairs if os.path.lexists(x) or os.path.lexists(y)]
    if in_git:
        pairs = [(x, y) for x, y in pairs if os.path.islink(x) or not os.path.isdir(x) or not os.path.isdir(y)]
    try:
        for x, y in pairs:                               # what costs nothing first
            if os.path.islink(x) or os.path.islink(y):
                if not (os.path.islink(x) and os.path.islink(y)) or os.readlink(x) != os.readlink(y):
                    return False
            elif os.path.isdir(x) or os.path.isdir(y) or os.access(x, os.X_OK) != os.access(y, os.X_OK):
                return False
        return all(os.path.islink(x) or filecmp.cmp(x, y, shallow=False) or _same_text(x, y)
                   for x, y in pairs)
    except OSError:
        return False
