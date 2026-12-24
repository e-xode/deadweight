"""Which container is audited - project, plugin, marketplace, library, none - and where it keeps things."""
from __future__ import annotations

import os
from pathlib import Path

from .context import AuditContext
from .parsing.shapes import as_dict, as_list, load_json
from .repo import dir_entries, dir_glob


# Two containers hold skills, and they are not the same object.
#
#   project : CLAUDE.md + settings + agents + rules + skills at .claude/skills/
#   plugin  : a manifest + skills at skills/ (and optionally agents/)
#
# The SKILL-level checks - description length, compaction slice, reference TOCs,
# orphan references, anti-triggers, evals, broken links - apply to any SKILL.md
# wherever it lives. The PROJECT-level checks do not apply to a plugin at all.
# Splitting them is what lets this script audit a plugin, including its own.

LIBRARY_MIN_SKILLS = 3   # 1 or 2 root skills beside a CLAUDE.md were strays on two samples; 30 and 72 were libraries


def _memory_file_in_other_case(root: Path) -> bool:
    """A `claude.md` alone is a project whose instructions Linux never loads, not `none`.

    exists() is case-sensitive on Linux: before this, such a repository was reported as
    having nothing to audit and nothing missing (2026-10-06).
    """
    try:
        # claude.local.md too: a public repository holding only claude.local.md was reported as
        # `none` and never audited (sample of 44, 2026-10-08).
        return any(n.lower() in ("claude.md", "claude.local.md") for n in os.listdir(root))
    except OSError:
        return False


def claude_signs(root: Path) -> list[str]:
    """What in this repository says it is meant for Claude Code."""
    return [n for n in ("CLAUDE.md", ".claude", ".claude-plugin") if os.path.exists(root / n)]


def root_level_skills(root: Path) -> list[Path]:
    """Directories at the root that hold a SKILL.md directly.

    Claude Code finds skills by LOCATION, never by content: `~/.claude/skills/`,
    `.claude/skills/`, and `skills/` at a plugin root. Measured 2026-09-23 from the
    session's `init` event: a `<name>/SKILL.md` at the repository root is loaded
    neither when the repository is opened as a project nor when it is passed as
    `--plugin-dir`, where `skills/<name>/SKILL.md` beside it is.
    """
    skip = {".claude", ".claude-plugin", ".git", "skills"}
    return sorted(d for d in dir_entries(root)
                  if os.path.isdir(d) and d.name not in skip and os.path.isfile(d / "SKILL.md"))


def detect_layout(root: Path) -> str:
    """Which container this is: `marketplace`, `plugin`, `project`, `library` or `none`.

    A repository whose root carries a marketplace manifest and whose plugins live in
    subdirectories is NEITHER a project NOR a plugin. Measured 2026-09-22 on 15
    public plugins from the community catalogue: auditing one as a project produced
    two confident errors - "CLAUDE.md not found" and ".claude/skills/ not found" -
    about files a marketplace has no reason to carry. An auditor that does not know
    a shape reports its own ignorance as the subject's defect.
    """
    if os.path.isfile(root / ".claude-plugin" / "plugin.json"):
        return "plugin"
    if os.path.isfile(root / ".claude-plugin" / "marketplace.json"):
        return "marketplace"
    # Everything below was measured on 15 public repositories created after
    # 2026-09-22: 6 of the 7 errors reported there were this auditor mistaking a
    # shape it did not know for a project missing its CLAUDE.md.
    if os.path.exists(root / "CLAUDE.md") or os.path.isdir(root / ".claude") or os.path.exists(root / "AGENTS.md") \
            or _memory_file_in_other_case(root):
        return "project"
    # The manifest is optional: `skills/<name>/SKILL.md` at the root loads under
    # `--plugin-dir`, named after the folder, and `claude plugin validate` passes.
    if os.path.isdir(root / "skills") and any(dir_glob(root / "skills", "*/SKILL.md")):
        return "plugin"
    # Skills kept at the root load nowhere as they stand. Their content is still
    # worth auditing - they are meant to be copied somewhere that does load them.
    if root_level_skills(root):
        return "library"
    # A project that shares only MCP servers: "Check `.mcp.json` into version control so
    # everyone on your team gets the same MCP tools" (mcp). After the plugin tests - a
    # plugin may ship a root .mcp.json too. Classed `none`, it was never audited.
    if os.path.isfile(root / ".mcp.json"):
        return "project"
    # A SKILL.md under `.devin/` or `tests/fixtures/` is not a Claude configuration,
    # and "CLAUDE.md not found" there is the auditor's ignorance, not a defect.
    return "none"


def declared_skill_dirs(root: Path) -> list[Path]:
    """The directories `plugin.json` lists under `skills`: inside the plugin, on disk, in order.

    "Directories to scan for skills, each a directory of `<name>/SKILL.md` folders or one
    folder holding `SKILL.md` directly. `"."` names the plugin root. Adds to the default
    `skills/` scan" (plugins-reference). A path that is missing or leaves the plugin
    "doesn't load", and is not returned: "a path that resolves outside the plugin root
    doesn't load" (same page), which a listed link to another repository does. Returned
    resolved, as paths under `root`.

    The manifest only. A marketplace entry whose `source` is this root may list `skills`
    too, and then "only those subdirectories load, and the plugin's default `skills/`
    directory isn't scanned" (same page): another set of loaded skills, for the same files,
    when the plugin is installed from that marketplace. Not read here, as before 0.40.0.
    """
    try:
        value = as_dict(load_json(root / ".claude-plugin" / "plugin.json")).get("skills")
    except (OSError, ValueError):
        return []
    top = root.resolve()
    out: list[Path] = []
    seen: list[Path] = []
    for raw in ([value] if isinstance(value, str) else as_list(value)):
        if not isinstance(raw, str):
            continue
        try:
            target = (root / raw).resolve()
            inside = target == top or top in target.parents
            if not inside or target in seen or not os.path.isdir(target):
                continue
        except (OSError, ValueError):
            continue
        seen.append(target)
        out.append(root / target.relative_to(top))
    return out


def plugin_skills_home(root: Path) -> str:
    """The directory of a plugin that the checks walking skills one level deep read.

    The first path `plugin.json` lists under `skills`, read as 0.39.0 read it, so that
    nothing it reported there is lost: a leading `./` and a trailing `/` dropped, `"./"`
    being `skills/` and `"."` the plugin root; the default `skills/` when the manifest lists
    none. A first rewrite chose another directory in two layouts, and findings 0.39.0 gave
    rightly went missing: with `"./"` the root became the home, and a listed folder that is
    itself one skill was passed over, with the dead links of its `references/` (external
    audit, second pass, 2026-12-23). Two differences are kept: a path that is not a folder
    of this plugin, or that leaves it, is not a home - "a path that resolves outside the
    plugin root doesn't load" (plugins-reference) - and `skills/` is read instead.
    The skills that load from the other directories go through check_skills, which says so.
    """
    try:
        value = as_dict(load_json(root / ".claude-plugin" / "plugin.json")).get("skills")
    except (OSError, ValueError):
        return "skills"
    first = value[0] if isinstance(value, list) and value else value
    if not isinstance(first, str):
        return "skills"
    rel = (first[2:] if first.startswith("./") else first).rstrip("/")
    if not rel:
        # `"./"`: 0.39.0 read `skills/`. Without one it read nothing: then the root, which is
        # what the path means ("Both `"."` and `"./"` denote the plugin root", plugins-reference).
        return "skills" if os.path.isdir(root / "skills") else "."
    try:
        top, target = root.resolve(), (root / rel).resolve()
        if not (target == top or top in target.parents) or not os.path.isdir(target):
            return "skills"
    except (OSError, ValueError):
        return "skills"
    return Path(os.path.normpath(rel)).as_posix()


def has_project_config(root: Path) -> bool:
    """A project configuration beside a manifest - not an `.claude/audit/` floor alone."""
    claude = root / ".claude"
    return (os.path.isfile(root / "CLAUDE.md") or os.path.isfile(claude / "CLAUDE.md")
            or any(os.path.exists(claude / d) for d in ("skills", "agents", "commands", "rules",
                                                    "hooks", "settings.json",
                                                    "settings.local.json")))


def apply_layout(ctx: AuditContext, layout: str) -> None:
    """Point the context at the configuration of one container."""
    ctx.layout = layout
    if layout == "plugin":
        # The manifest's `skills` ADDS to the default scan: "The `skills/` directory is still
        # scanned, and the listed directories load alongside it" (plugins-reference; measured
        # on 2.1.357, 2026-12-23: with `"skills": ["./skills/media"]` the skills of `skills/`
        # and those of `skills/media/` both load). Until 0.40.0 the first listed path REPLACED
        # `skills/` here, and the skills of the other directories were never audited. One
        # directory is still the home (plugin_skills_home); check_skills reads the others.
        ctx.claude_dir, ctx.skills_dir, ctx.agents_dir = ".", plugin_skills_home(ctx.root), "agents"
    elif layout == "marketplace":
        # A marketplace carries a catalogue, not a configuration. It has no CLAUDE.md,
        # no settings and no skills of its own - the plugins it lists have those.
        # Pointing the project paths at it would report every absence as a defect.
        ctx.claude_dir, ctx.skills_dir, ctx.agents_dir = ".", "skills", "agents"
    elif layout in ("library", "none"):
        ctx.claude_dir, ctx.skills_dir, ctx.agents_dir = ".", ".", "agents"
    else:
        ctx.claude_dir, ctx.skills_dir, ctx.agents_dir = ".claude", ".claude/skills", ".claude/agents"
