"""The audited repository as files: walking it, git's view of it, specimen directories."""
from __future__ import annotations

import fnmatch
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .parsing.markdown import ImportToken, import_tokens


# Prepended to every git call. `core.fsmonitor` names a program git runs to list changed
# files, and a repository's own `.git/config` may set it: `git ls-files` on a cloned or
# unpacked repository ran the script it named (measured on 0.27.0). The audit reads a
# repository; it must not run what that repository's configuration says.
GIT_SAFE = ("-c", "core.fsmonitor=false")


WALK_PRUNE_DIRS = {
    ".git", "node_modules", "dist", "build", "coverage", ".venv", "venv",
    "__pycache__", ".cache", ".output", ".next", ".nuxt", "out",
}


# Folders met under a configuration directory that hold no configuration: what a package
# manager, an interpreter or git wrote.
CONFIG_PRUNE_DIRS = frozenset({".git", "node_modules", "__pycache__"})


def dir_entries(folder: Path) -> list[Path]:
    """What `folder` holds, sorted; nothing when it cannot be listed.

    `Path.iterdir` raises on a folder the auditor may not enter, and up to Python 3.11
    `Path.glob` raises on a folder whose PARENT it may not enter. Called directly, one locked
    `skills/` stopped the four checks that list it, and one locked folder listed in
    `plugin.json` stopped the audit of every skill of the plugin (external audit, second
    pass, 2026-12-23). Every listing of the audited repository goes through these three.
    """
    try:
        return sorted(folder.iterdir())
    except OSError:
        return []


def dir_glob(folder: Path, pattern: str) -> list[Path]:
    """`folder.glob(pattern)`, sorted; nothing when it cannot be listed (dir_entries)."""
    try:
        return sorted(folder.glob(pattern))
    except OSError:
        return []


def dir_rglob(folder: Path, pattern: str) -> list[Path]:
    """`folder.rglob(pattern)`, sorted; nothing when it cannot be listed (dir_entries)."""
    try:
        return sorted(folder.rglob(pattern))
    except OSError:
        return []


def config_walk(base: Path, pattern: str = "*") -> list[Path]:
    """The files under `base` whose name matches `pattern`, sorted, minus what is not configuration.

    Every walk of `.claude/`, of a skill or of a plugin's folders went through `rglob`,
    which enters everything. Three kinds of folder were audited as configuration (0.39.0):

    - `.claude/worktrees/`, where Claude Code creates its worktrees - each a full copy of
      the repository, its own `.claude/` included. Measured on a toy with 20,000 files
      there: 5,000 ERRORs for broken links, none of them in the project's configuration;
    - `node_modules/`, under a skill that ships a script with dependencies, and a Python
      virtual environment, known by its `pyvenv.cfg` and not by its name: a skill may be
      called `venv`;
    - `__pycache__/`: a `.pyc` beside a script was reported as a script.

    A link is listed whether or not its target exists (47-dangling-symlink needs the dead
    ones); a linked directory is not entered, as with `rglob`.
    """
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(base):
        here = Path(dirpath)
        kept = []
        for name in dirnames:
            # os.path.isfile, not Path.is_file: up to Python 3.11 the latter raises
            # PermissionError on a folder that cannot be entered, and one such folder stopped
            # every check that walks (external audit, 2026-12-23).
            if (name in CONFIG_PRUNE_DIRS or (name == "worktrees" and here.name == ".claude")
                    or os.path.isfile(os.path.join(dirpath, name, "pyvenv.cfg"))):
                continue
            if os.path.islink(here / name):
                filenames.append(name)        # listed, not entered
                continue
            kept.append(name)
        dirnames[:] = kept
        found += [here / name for name in filenames if fnmatch.fnmatch(name, pattern)]
    return sorted(found)


# What a person writes stays small. Two walks read whatever they met, whole: a 150 MB binary
# under `bin/` and a 30 MB corpus under `src/` cost seconds and gigabytes for files no
# check has anything to say about (measured on 0.39.0: 5 s and 334 MB, 14 s and 4 GB).
def reference_pages(skills_dir: Path) -> list[Path]:
    """Every `<skill>/references/**/*.md`, by the walk every other check uses.

    `glob("*/references/**/*.md")` entered what config_walk leaves out: the README files of
    a `node_modules/` or of a virtual environment kept beside a reference script were
    measured as reference pages, each one a size finding (external audit, 2026-12-23).
    """
    return [f for d in sorted(dir_glob(skills_dir, "*/references")) if os.path.isdir(d)
            for f in config_walk(d, "*.md")]


HAND_WRITTEN_MAX_BYTES = 1_000_000


def hand_written(path: Path) -> bool:
    """False for a file too large to be a script or a page someone wrote."""
    try:
        return path.stat().st_size <= HAND_WRITTEN_MAX_BYTES
    except OSError:
        return False


def exists_from_root(root: Path, link: str) -> bool:
    """A bare link (`docs/x.md`, no `./` or `../`) that exists from the repository root.

    The model reads a command, an agent or a skill from the working directory, which is
    the root: `docs/infra-guide.md` cited in `.claude/commands/plan.md` is a file it
    finds. Resolving it from the file's folder called 27 live links dead on a second
    public sample (2026-09-27). `./` and `../` say "next to me" and stay strict.
    """
    return not link.startswith(("./", "../")) and os.path.exists(root / link)


def leaves_repo(origin: Path, link: str, root: Path) -> bool:
    """True when `link` climbs above the repository root.

    `../../../-/issues/174` is a GitLab issue reference that resolves on the
    forge, never on disk. Nothing outside the repository can be checked here,
    so claiming it is broken states an opinion the auditor cannot hold.
    """
    try:
        target = (origin / link).resolve()
        resolved_root = root.resolve()
    except OSError:
        return True
    return resolved_root != target and resolved_root not in target.parents


def repo_files(root: Path) -> list[str]:
    """Every repo-relative file path, minus build output and vendored trees.

    Dependency and build directories are pruned deliberately: a rule glob whose
    only matches live in `node_modules/` guards nothing the project writes, so
    counting those matches would hide exactly the inert globs check 22 exists
    to find.
    """
    files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in WALK_PRUNE_DIRS)
        rel = os.path.relpath(dirpath, root)
        prefix = "" if rel == "." else rel.replace(os.sep, "/") + "/"
        for name in sorted(filenames):
            files.append(prefix + name)
    return files


def rule_scope_files(root: Path) -> list[str]:
    """The files a rule's `paths:` glob is tested against: the pruned walk PLUS git's list.

    The walk of repo_files() sees what is on disk - files git ignores but Claude reads
    (generated clients, local env files), checked-out submodules, nested repositories, a
    project folder its enclosing repository ignores. Testing against git's list alone
    reported working rules as inert on all of these (external audit of 0.24.0). But the
    walk drops any folder named like build output whatever git says: a project that
    commits its configuration under `docker/build/` had 13 tracked files under a rule's
    glob, and was told the glob matched nothing (0.24.0). So both: the walk, and every
    file git tracks or would add (`ls-files --cached --others --exclude-standard`), with
    the repository's own ignore rules only (`core.excludesFile=`: a user's global ignore
    file must not change the verdict on another machine). Names are decoded leniently -
    a Latin-1 file name crashed the whole check. No repository, or no git: the walk alone.
    """
    files = set(repo_files(root))
    try:
        r = subprocess.run(["git", "-C", str(root), *GIT_SAFE, "-c", "core.excludesFile=", "ls-files", "-z",
                            "--cached", "--others", "--exclude-standard"],
                           capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        r = None
    if r is not None and r.returncode == 0:
        files.update(f for f in r.stdout.decode("utf-8", "surrogateescape").split("\0") if f)
    return sorted(files)


def claude_md_path(root: Path) -> Path:
    """The project CLAUDE.md: `./CLAUDE.md` or `./.claude/CLAUDE.md`, both official.

    "A project CLAUDE.md can be stored in either ./CLAUDE.md or ./.claude/CLAUDE.md"
    (memory, 2026-09-23). Looking only at the root reported "CLAUDE.md not found" as
    an ERROR on a project that had one.
    """
    for p in (root / "CLAUDE.md", root / ".claude" / "CLAUDE.md"):
        if os.path.isfile(p):
            return p
    return root / "CLAUDE.md"


def project_memory_files(root: Path) -> list[Path]:
    """Every project memory file that exists: ./CLAUDE.md, ./.claude/CLAUDE.md, ./CLAUDE.local.md.

    claude_md_path() picks ONE, for the checks that need the file a table lives in. What
    loads is all of them: "All discovered files are concatenated into context rather than
    overriding each other", and CLAUDE.local.md "loads alongside CLAUDE.md and is treated
    the same way" (memory). Measuring the first only let a 300-line .claude/CLAUDE.md pass
    beside a one-line ./CLAUDE.md (audit externe 2026-10-08, P2-A--06).
    """
    # Each file once, by real path: a .claude/CLAUDE.md linked to ./CLAUDE.md is one file,
    # and was reported twice by 01 while 17 counted it once (audit externe 3, g4-06).
    seen: set[str] = set()
    out: list[Path] = []
    for p in (root / "CLAUDE.md", root / ".claude" / "CLAUDE.md", root / "CLAUDE.local.md"):
        real = os.path.realpath(p)
        if os.path.isfile(p) and real not in seen:
            seen.add(real)
            out.append(p)
    return out


IMPORT_MAX_HOPS = 4   # "a maximum depth of four hops" (memory)


@dataclass(frozen=True)
class ImportSite:
    """One `@path` token read in a file whose imports Claude Code follows."""
    importer: Path           # the file the token is written in
    token: ImportToken       # what it says, its line, whether it is an import at all
    target: Path             # where it resolves: relative to the importer (memory)
    hop: int                 # 1 for a token of the memory file itself


def walk_imports(path: Path) -> list[ImportSite]:
    """Every `@path` token Claude Code reads from a memory file and the files it imports.

    "Imported files are expanded and loaded into context at launch"; "Relative paths
    resolve relative to the file containing the import, not the working directory";
    "a maximum depth of four hops" (memory). Measured on 2.1.302 (evidence.json,
    01-claude-md-import-syntax): a chain of six loaded the first four files and not the
    fifth, and `@docs/x.md` inside docs/h1.md did not load ./docs/x.md. So the tokens of a
    file at hop 4 are not read: the file loads, its imports do not. `~/` and absolute paths
    are not followed: they depend on the machine. Each file read once, by real path.

    The single traversal: the budget (17, through expand_imports) and the broken-import
    check (01-claude-md-import) both read it, so they cannot disagree on what loads.
    """
    seen = {os.path.realpath(path)}
    sites: list[ImportSite] = []
    frontier = [path]
    for hop in range(1, IMPORT_MAX_HOPS + 1):
        nxt = []
        for f in frontier:
            try:
                text = f.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for token in import_tokens(text):
                target = f.parent / token.ref
                sites.append(ImportSite(f, token, target, hop))
                if not token.loads or token.ref.startswith(("~/", "/")):
                    continue
                real = os.path.realpath(target)
                if real in seen or not os.path.isfile(target):
                    continue
                seen.add(real)
                nxt.append(target)
        frontier = nxt
    return sites


def expand_imports(path: Path) -> list[Path]:
    """The files a memory file pulls in at launch through `@path` imports, recursively.

    The loaded targets of walk_imports(), in the order met; the importing file excluded.
    """
    seen = {os.path.realpath(path)}
    found: list[Path] = []
    for site in walk_imports(path):
        if not site.token.loads or site.token.ref.startswith(("~/", "/")):
            continue
        real = os.path.realpath(site.target)
        if real not in seen and os.path.isfile(site.target):
            seen.add(real)
            found.append(site.target)
    return found


def is_vendored_skill(skill_dir: Path) -> bool:
    """A skill shipping its own LICENSE is upstream code vendored verbatim.

    Project size and split budgets do not apply to files we must be able to
    re-sync from upstream; a table of contents is still required so the file
    stays navigable.
    """
    return os.path.isfile(skill_dir / "LICENSE.txt") or os.path.isfile(skill_dir / "LICENSE")


def readable_files(paths) -> list[Path]:
    """The files of a glob that can be read, sorted: a dangling link is listed and cannot.

    One helper for every walk, because 25 walks each read what `glob` returned, and a
    committed link to its author's disk crashed the audit (2026-09-27). The link itself
    is 47-dangling-symlink's to report.
    """
    return sorted(p for p in paths if os.path.exists(p))


def tracked_paths(root: Path) -> list[str]:
    """Repository-relative paths of the working tree: tracked, or new and not ignored.

    Not `ls-files` alone: a file created and not yet added is there for the model,
    and calling an anchor to it dead was wrong on the first negative control.
    """
    # Git absent or failing falls back to the walk: it raised FileNotFoundError, and the
    # checks that list the tree crashed on a machine without git (external audit 3, 2026-10-08).
    try:
        # `-z`: without it git quotes and octal-escapes a non-ASCII name when core.quotePath
        # is true (its default) - `"apps/caf\303\251/package.json"` - and the file could not
        # be opened (external audit of 0.24.0, se-02).
        r = subprocess.run(["git", "-C", str(root), *GIT_SAFE, "ls-files", "-z", "--cached", "--others",
                            "--exclude-standard"], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        r = None
    if r is not None and r.returncode == 0:
        return [f for f in r.stdout.decode("utf-8", "surrogateescape").split("\0") if f]
    return [str(p.relative_to(root)) for p in dir_rglob(root, "*")
            if os.path.isfile(p) and ".git" not in p.parts]


def walked(root: Path) -> set[str]:
    """The files and the links of a folder that is no checkout, links to a folder included."""
    found = {p.relative_to(root) for p in dir_rglob(root, "*") if os.path.islink(p) or os.path.isfile(p)}
    return {p.as_posix() for p in found if ".git" not in p.parts}


def nested_prefix(rel: str, tracked: list[str]) -> str | None:
    """The directory under which `rel` exists, when it does not exist at the root."""
    return next((t[: -len(rel)] for t in tracked if t.endswith("/" + rel)), None)


def git_tracked(root: Path, rel: str) -> str:
    """What git says of `rel` (relative to `root`): "tracked", "untracked", "outside" (no
    repository) or "unknown" (git missing, timed out or failing otherwise).

    Asked of git, which finds the enclosing repository even when `root` is a subfolder of
    it: testing `root / ".git"` read a file committed above the audit root as untracked
    (external audit 3, 2026-10-08). Each caller decides what "unknown" is worth.
    """
    try:
        r = subprocess.run(["git", "-C", str(root), *GIT_SAFE, "ls-files", "--error-unmatch", "--", rel],
                           capture_output=True, text=True, timeout=10,
                           env={**os.environ, "LC_ALL": "C", "LANGUAGE": "C"})
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    if r.returncode == 0:
        return "tracked"
    if "not a git repository" in r.stderr:
        return "outside"
    return "untracked" if r.returncode == 1 else "unknown"


def git_ignores(root: Path, rel: str) -> bool:
    """Whether the repository's own rules ignore `rel`, whatever folder of it `root` is.

    Outside a repository, or without git, nothing is ignored.
    """
    try:
        # The REPOSITORY's rules only: a user's global excludes file made the
        # same commit read differently on two machines (measured 2026-09-23 -
        # `**/.claude/settings.local.json` sat in ~/.config/git/ignore).
        r = subprocess.run(["git", "-C", str(root), *GIT_SAFE, "-c", "core.excludesFile=",
                            "check-ignore", "-q", "--", rel],
                           capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


def git_ignored(root: Path):
    """A predicate: is this repository-relative path ignored by git?

    Asked of git itself rather than of a hand-written list of build folders: a
    project that generates into `out/` or `.next/` is covered by its own
    .gitignore. Only the repository's own rules count - never the user's global
    excludes. Outside a git repository nothing is ignored.
    """
    cache: dict[str, bool] = {}
    if not os.path.exists(root / ".git"):
        return lambda rel: False

    def ignored(rel: str) -> bool:
        if rel not in cache:
            cache[rel] = git_ignores(root, rel)
        return cache[rel]
    return ignored


SPECIMEN_DIRS = frozenset({
    "vendor", "vendors", "third_party", "third-party", "3rdparty", "3rd_party", "external",
    "extern", "bower_components",
    "template", "templates", "scaffold", "scaffolds", "skeleton", "skeletons", "boilerplate",
    "boilerplates",
    "example", "examples", "sample", "samples", "demo", "demos", "fixture", "fixtures",
    "__fixtures__", "testdata", "test-data", "test_data",
})


def is_specimen_path(rel: str) -> bool:
    """Whether a repository-relative path lies under a specimen folder (SPECIMEN_DIRS)."""
    parts = rel.lower().split("/")[:-1]
    return any(p in SPECIMEN_DIRS or p.endswith(".xctemplate") for p in parts)
