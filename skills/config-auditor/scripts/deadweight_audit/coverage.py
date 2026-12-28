"""Whether an audit read anything: what makes a comparison worth nothing, whatever its counts.

A gate that compared nothing must not be green. That is all this module answers: it does not list
what an audit leaves unread beside what it read - the README does, under "What is not compared".
"""
from __future__ import annotations

import filecmp
import itertools
import json
import os
import re
import shlex
import subprocess
from pathlib import Path

from .context import AuditContext, STATE_DIR
from .layout import declared_skill_dirs, root_level_skills
from .parsing.shapes import as_dict, as_list, load_json, read_lenient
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


def _undeclared(top: Path, submodules: list[str]) -> list[str]:
    """Those of `submodules`, paths from the top of the checkout, that are a repository committed inside
    this one and no submodule: git holds a commit id for them and `.gitmodules` no address, so no
    checkout can bring their files. A sparse checkout may hold `.gitmodules` in the index only."""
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
    return [p for p in submodules if p not in known]


def _embedded(paths: list[str]) -> str:
    """What to do about them, as two commands."""
    first = shlex.quote(paths[0])
    return (f"{some(paths)}: committed as a repository inside this one, without its files. In the "
            f"checkout that has them, remove the `.git` in it, run from the top of that checkout `git rm -q --cached {first}` "
            f"then `git add {first}`, and commit")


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
    top = _checkout(ctx.root) or ctx.root
    nested = _undeclared(top, [(ctx.root / p).relative_to(top).as_posix() for p in absent if index[p][1] == "160000"])
    if nested:
        return "unreadable", (f"{_embedded(nested)}; changes are compared once their base has the "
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
    sources = (as_dict(entry).get("source") for entry in as_list(data.get("plugins")))
    return sorted({f for f in (_folder_of(root, prefix, s) for s in sources if isinstance(s, str)) if f})


def _folder_of(root: Path, prefix: object, source: str) -> str | None:
    """The folder below `root` that a `source` path leads to, links followed."""
    for base in ([root / prefix] if isinstance(prefix, str) else []) + [root]:
        try:
            path = (base / source).resolve()
            if (path == root or root in path.parents) and os.path.isdir(path):
                return path.relative_to(root).as_posix()
        except (OSError, ValueError, RuntimeError):      # RuntimeError: a link to itself, before 3.13
            continue
    return None


# Where a plugin hosted elsewhere is, by type of `source` (plugins/marketplace-reference, Plugin
# sources, read 2026-12-28): the fields each type requires. A path is no address: that plugin is here.
_URL = r"(?![A-Za-z]:)[^\s.~/\\]\S*:\S"
_REPO = r"[^\s.~/\\]\S*/\S"
_PACKAGE = r"(?!file:)[^\s.~/\\]"
REMOTE_SOURCES = {"github": {"repo": _REPO}, "url": {"url": _URL}, "archive": {"url": _URL}, "npm": {"package": _PACKAGE},
                  "git-subdir": {"url": f"{_URL}|{_REPO}", "path": r"\S"}, "command": {"command": r"\S"}}


def _hosted_elsewhere(source: dict) -> bool:
    """Whether this object says where the plugin is, outside this repository. A type this version does
    not know is taken at its word when it gives an address: Claude Code may learn one before we do."""
    def says(key: str, form: str) -> bool:
        return isinstance(source.get(key), str) and bool(re.match(form, source[key].strip()))
    kind = source.get("source")
    if not isinstance(kind, str) or not kind.strip():
        return False
    if kind in REMOTE_SOURCES:
        return all(says(key, form) for key, form in REMOTE_SOURCES[kind].items())
    return says("repo", _REPO) or says("url", f"{_URL}|{_REPO}") or says("package", _PACKAGE)


def _linked_out(root: Path, prefix: object, source: str) -> bool:
    """A path inside the marketplace that a link takes out of it, to a folder that is there: a limit
    the README states, not a path that leads nowhere."""
    for base in ([prefix] if isinstance(prefix, str) else []) + ["."]:
        rel = os.path.normpath(os.path.join(base, source))
        if not os.path.isabs(rel) and rel.split(os.sep)[0] != ".." and "\0" not in rel and os.path.isdir(root / rel):
            return True
    return False


# What makes a folder a plugin, at its top; and what an entry of a catalogue declares by itself.
_PLUGIN_SIGNS = (*sorted(PLUGIN_NAMES), ".claude-plugin/plugin.json", ".mcp.json", ".lsp.json", "SKILL.md", "settings.json",
                 "output-styles", "themes", "workflows", "monitors", "bin")
_ENTRY_COMPONENTS = frozenset({"commands", "agents", "skills", "hooks", "outputStyles", "themes", "workflows", "mcpServers",
                               "lspServers", "channels", "monitors", "settings", "userConfig", "experimental",
                               "dependencies"})


def _beside_the_plugin(folder: Path) -> bool:
    """Whether a listed folder is empty, or is no plugin and has below it what only a plugin holds. Its own
    name says nothing: a folder called `agents` may hold a README alone."""
    if any(os.path.lexists(folder / sign) for sign in _PLUGIN_SIGNS):
        return False
    empty = True
    for here, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in CONFIG_PRUNE_DIRS]
        if any(name in files for name in ("SKILL.md", "plugin.json", "hooks.json", ".mcp.json")):
            return True
        if {"agents", "commands"} & set(Path(here).relative_to(folder).parts) and any(
                name.lower().endswith(".md") and name.lower() != "readme.md" for name in files):
            return True
        empty = empty and not files
    return empty


def unfollowed(root: Path) -> tuple[str, str] | None:
    """(reason, sentence) when the catalogue at `root` lists a plugin that is neither found here nor
    hosted elsewhere: it was not audited, and no finding says so."""
    try:
        data = as_dict(load_json(root / CATALOGUE))
    except (OSError, ValueError):
        return None                                      # missing, or said by `unreadable`
    prefix = as_dict(data.get("metadata")).get("pluginRoot")
    lost, beside, absent, known = [], [], [], {}
    for n, entry in enumerate(as_list(data.get("plugins"))):
        source = as_dict(entry).get("source")
        name = f"`plugins[{n}]` ({json.dumps(as_dict(entry).get('name'))[:60]})"
        if isinstance(source, str) and source.strip():
            folder = _folder_of(root, prefix, source)
            missing = _absent(root / folder, known) if folder else None
            if missing:
                absent.append(missing)
            elif not folder and not _linked_out(root, prefix, source):
                lost.append(name)
            elif folder and not any(entry.get(k) for k in _ENTRY_COMPONENTS) and _beside_the_plugin(root / folder):
                beside.append(name)
        elif not isinstance(source, dict) or not _hosted_elsewhere(source):
            lost.append(name)
    at = shlex.quote(str(root / CATALOGUE))
    if lost:
        return "unreadable", (f"{at}: the `source` of {some(lost)} leads to no folder of this repository and gives no "
                              "address outside it, so that plugin was not audited. Write the path of its folder "
                              "from the root, starting with `./`, or an object with the fields its type requires; "
                              "check the folder out if it is in a submodule or a sparse checkout left it out")
    if absent:
        return "unreadable", f"{at} lists a plugin that is in the commit and not on disk. {_bring(absent)}"
    if beside:
        return "unreadable", (f"{at}: the `source` of {some(beside)} leads to a folder that is empty, or that is above or "
                              "below the plugin, so that plugin was not audited. Write the path of the folder that "
                              "holds its `skills/`, `agents/` or `.claude-plugin/`; a plugin without components needs "
                              "a folder of its own with a `.claude-plugin/plugin.json`")
    return None


def _absent(path: Path, known: dict) -> tuple[Path, str, bool] | None:
    """(repository, path in it, whether that is a submodule) when `path`, links followed, is in the commit
    and not on disk: in a submodule that is not checked out, whose folder may be there and empty, or
    left out by a sparse checkout. The repository is the nearest above: a submodule may hold others.
    `known` keeps the index of each from one call to the next."""
    repo = next((p for p in path.parents if os.path.lexists(p / ".git")), None)
    if repo is None:
        return None
    if repo not in known:
        known[repo] = _index(repo) or {}
    index = known[repo]
    rel = path.relative_to(repo).as_posix()
    parts = rel.split("/")
    for n in range(1, len(parts) + 1):
        above = "/".join(parts[:n])
        if index.get(above, ("", ""))[1] == "160000" and not os.path.lexists(repo / above / ".git"):
            return repo, above, True
    if not os.path.lexists(path) and any(tag == "S" and (p == rel or p.startswith(rel + "/"))
                                         for p, (tag, _) in index.items()):
        return repo, rel, False
    return None


def _bring(absent: list[tuple[Path, str, bool]]) -> str:
    """How to have on disk what `_absent` found, one repository at a time."""
    repo = absent[0][0]
    submodules = sorted({p for r, p, is_submodule in absent if r == repo and is_submodule})
    embedded = _undeclared(repo, submodules)
    if embedded:
        return (f"In {shlex.quote(str(repo))}, {_embedded(embedded)}. Or declare it in .gitmodules. What is found in it "
                "counts as new until the base has the files")
    at = f"git -C {shlex.quote(str(repo))}"
    if submodules:
        return f"Check out {some(submodules)}, with `{at} submodule update --init`"
    return f"Check out {some([p for _, p, _ in absent])}, with `{at} sparse-checkout disable`"


# One place each, of which nothing at all is read when it leads nowhere. Not the two personal files,
# CLAUDE.local.md and settings.local.json: absent from everyone else's checkout is what they are.
_ROOT_PLACES = {"claude.md": "file", "agents.md": "file", ".claude": "folder", ".claude-plugin": "folder"}
_CLAUDE_PLACES = {"claude.md": "file", "settings.json": "file", "loop.md": "file", "skills": "folder",
                  "agents": "folder", "commands": "folder", "rules": "folder", "output-styles": "folder",
                  "workflows": "folder"}


def _reads_mcp(ctx: AuditContext) -> bool:
    """Whether a comparison reads `.mcp.json`: not at the root of a marketplace that is no project."""
    return ctx.reads_project or ctx.layout in ("plugin", "library")


def _manifest_skills(root: Path) -> list[Path]:
    """The folders `plugin.json` names under `skills`, there or not. One that is out of the plugin is
    44-plugin-path's to report."""
    try:
        value = as_dict(load_json(root / CATALOGUE.parent / "plugin.json")).get("skills")
    except (OSError, ValueError):
        return []
    rels = [os.path.normpath(v) for v in ([value] if isinstance(value, str) else as_list(value))
            if isinstance(v, str) and v.strip() and "\0" not in v]
    return [root / r for r in rels if not os.path.isabs(r) and r.split(os.sep)[0] != ".."]


def _leads_nowhere(ctx: AuditContext, whole: bool) -> list[Path]:
    """Places of the configuration that are there and are not what they should be: a link to a target
    that is missing, or the text file git writes for a link where the system has none; and the skills
    folders a manifest names that are not there. A single skill, agent or rule that is a dead link is
    left to 47-dangling-symlink."""
    def wrong(path: Path, kind: str) -> bool:
        return not (os.path.isdir(path) if kind == "folder" else os.path.isfile(path))
    root, out = ctx.root, []
    places = dict(_ROOT_PLACES) if whole else {".claude-plugin": "folder"}
    if _reads_mcp(ctx):
        places[".mcp.json"] = "file"
    out += [p for p in dir_entries(root) if p.name.lower() in places and wrong(p, places[p.name.lower()])]
    if whole:
        out += [p for p in dir_entries(root / STATE_DIR)
                if p.name.lower() in _CLAUDE_PLACES and wrong(p, _CLAUDE_PLACES[p.name.lower()])]
    if ctx.layout == "plugin":
        # A file named `hooks` may be a script: only a link says that it is the folder.
        out += [root / d for d in sorted(PLUGIN_NAMES) if os.path.lexists(root / d) and wrong(root / d, "folder")
                and (d != "hooks" or os.path.islink(root / d))]
        out += [p for p in _manifest_skills(root) if wrong(p, "folder") and p not in out]
        hooks = root / "hooks" / "hooks.json"
        out += [hooks] if os.path.lexists(hooks) and wrong(hooks, "file") else []
    return out


def _into_what_is_absent(ctx: AuditContext, whole: bool) -> list[tuple[Path, tuple[Path, str, bool]]]:
    """Links of the configuration, and skills folders a manifest names, that lead into what is in the
    commit and not on disk, each with what `_absent` says of it. The folder of a submodule that is not
    checked out is there, and empty: the link is not a dead one."""
    names = {*(_config_names(ctx) if whole else {".mcp.json", ".claude-plugin"}),
             *(PLUGIN_NAMES if ctx.layout == "plugin" else ())}
    places = [p for p in dir_entries(ctx.root) if p.name.lower() in names]
    paths = [p for place in places for p in (place, *config_walk(place)) if os.path.islink(p)]
    paths += _manifest_skills(ctx.root) if ctx.layout == "plugin" else []
    top = _checkout(ctx.root) if paths else None
    if top is None:
        return []
    top, out, known = Path(os.path.realpath(top)), [], {}
    for path in paths:
        try:
            target = Path(os.path.realpath(path))
        except ValueError:                               # half a surrogate pair in a manifest: no such path
            continue
        found = _absent(target, known) if top in target.parents else None
        if found:
            out.append((path, found))
    return out


def _servers_in(data: dict) -> bool:
    """Whether an object holds MCP servers, by name, or one of its values does (`{"servers": {...}}`)."""
    def is_server(value: object) -> bool:
        return any(isinstance(as_dict(value).get(k), str) for k in ("command", "url"))
    return any(is_server(v) or any(map(is_server, as_dict(v).values())) for v in data.values())


def unparsed(ctx: AuditContext) -> list[tuple[Path, str]]:
    """The JSON files of the configuration that no check could look into, each with why. A finding may
    say that the file is broken; it is the same one whatever is written in the file."""
    claude, out = ctx.root / STATE_DIR, []
    files = [claude / "settings.json", claude / "settings.local.json"] if ctx.reads_project else []
    files += [ctx.root / "hooks" / "hooks.json"] if ctx.layout == "plugin" else []
    files += [ctx.root / ".mcp.json"] if _reads_mcp(ctx) else []
    for path in files:
        if not os.path.isfile(path):
            continue
        key = "mcpServers" if path.name == ".mcp.json" else "hooks"
        try:
            data = load_json(path)
        except (OSError, ValueError) as exc:
            # An empty settings file is one without settings (24-settings-parse).
            if path.parent != claude or isinstance(exc, OSError) or read_lenient(path, "utf-8-sig").strip():
                out.append((path, str(exc)))
            continue
        if not isinstance(data, dict):
            out.append((path, "it does not hold a JSON object"))
        elif not isinstance(data.get(key), (dict, type(None))):
            out.append((path, f"its `{key}` is not an object"))
        elif path.name == ".mcp.json" and ctx.layout != "plugin" and data.get(key) is None and _servers_in(data):
            # A plugin's may hold its servers without that key; a project's may not.
            out.append((path, "its servers are not under `mcpServers`, which an empty `mcpServers` settles when "
                              "the file is for another tool"))
    return out


def uncompared(ctx: AuditContext, whole: bool = True) -> tuple[str, str] | None:
    """(reason, sentence) when a part of the configuration at the root is declared and was not read, so
    that a verdict without a regression says nothing of it. Not a reason to compare nothing: what
    was read is compared first, and a regression found there stands. `whole` is False for a plugin of
    a marketplace, whose CLAUDE.md and `.claude/` are not part of it."""
    def named(paths: list[Path]) -> str:
        return some([shlex.quote(str(p)) for p in paths])
    absent = _into_what_is_absent(ctx, whole)
    if absent:
        return "unreadable", (f"{named([p for p, _ in absent])}: leads to what is in the commit and not on disk, so "
                              f"nothing was read there. {_bring([found for _, found in absent])}")
    nowhere = _leads_nowhere(ctx, whole)
    if nowhere:
        return "unreadable", (f"{named(nowhere)}: not there, a link whose target is missing, or not the file or folder "
                              "that goes there, so nothing was read. Restore it, or remove what names it")
    broken = unparsed(ctx)
    if broken:
        return "unreadable", (f"{named([p for p, _ in broken])} cannot be read as configuration ({broken[0][1]}), so what "
                              "it holds was not compared. Fix it: when the base cannot be read either, "
                              "what is found in it then counts as new")
    return None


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
