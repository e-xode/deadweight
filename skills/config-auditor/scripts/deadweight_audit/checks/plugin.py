"""Plugins: manifest, variables, documented flags, companion skills."""
from __future__ import annotations

import os
import re
from pathlib import Path

from ..identity import instrument_source
from ..context import AuditContext
from ..parsing.frontmatter import frontmatter_keys, parse_frontmatter
from ..parsing.markdown import FENCE_RE, IMPORT_MEDIA_EXTENSIONS, fenced_spans, import_reads_as_file, in_spans
from ..parsing.shapes import as_dict, as_list, load_json, read_lenient
from ..repo import claude_md_path, config_walk, dir_glob, dir_rglob, git_ignored, readable_files, walk_imports
from ..report import Report


def check_documented_flags(ctx: AuditContext, report: Report) -> None:
    """Every flag the documentation shows must exist in the script.

    Removing a feature and leaving its documentation is the same defect as renaming
    a skill and leaving its mentions: the code is right, the reader is wrong, and
    nothing fails. Measured on this plugin on 2026-09-22, after `--record` was
    removed one release earlier: SIX live references survived, including two inside
    COMMAND BLOCKS a reader would copy and run, and a README that contradicted
    itself - one section said the feature was removed while two others described it
    as present. Thirty-six checks saw none of it.

    Only flags on a line that invokes the audit script are read. A document
    legitimately shows `claude plugin eval --allow-tools` or `git log -p`, and a
    check that flagged those would be noise - and noise is how a check gets skipped.
    """
    root = ctx.root
    # The audited copy of this auditor when there is one (this plugin auditing itself),
    # otherwise the running one. Its flags are declared in the package, not in audit.py.
    scripts = root / ctx.skills_dir / "config-auditor" / "scripts"
    own_copy = os.path.isfile(scripts / "audit.py")
    # None: the running auditor, canonicalised once per process (identity._own_source).
    sources = ([scripts / "audit.py"] + sorted(dir_rglob(scripts / "deadweight_audit", "*.py"))
               if own_copy else None)
    # Elsewhere, `audit.py` alone may be the project's own script, which this check never
    # reads: its real flags were reported against this auditor's. Only a line naming this
    # auditor's path (`config-auditor/scripts/audit.py`) is checked there.
    invoke_re = (r"(?<![\w.-])audit\.py\b" if own_copy
                 else r"config-auditor/scripts/audit\.py\b")
    # Canonical text (0.38.0): a flag named in a comment is not declared, and the sha, which
    # ignores comments, must cover everything this reads.
    try:
        src = instrument_source(sources)
    except (OSError, UnicodeDecodeError):
        return
    declared_flags = set(re.findall(r'add_argument\(\s*"(--[a-z0-9-]+)"', src))
    if not declared_flags:
        return
    base = root / ctx.skills_dir
    files = readable_files(config_walk(base, "*.md")) if os.path.isdir(base) else []
    for extra in ("README.md", "CHANGELOG.md"):
        p = root / extra
        if os.path.isfile(p):
            files.append(p)
    seen: dict[str, list[str]] = {}
    for f in files:
        try:
            content = read_lenient(f)
        except (OSError, UnicodeDecodeError):
            continue
        # FENCED CODE BLOCKS ONLY. A first version read any line containing
        # `audit.py` and returned five findings across the fleet, all five false:
        # « This is why `audit.py` has no `--fix` flag » - flagged for asserting
        # exactly what the check wants to be true - and two lines where prose put
        # two different commands side by side. The defect this check exists for is
        # a flag inside a block someone COPIES AND RUNS; prose that mentions a flag
        # is a lesser problem and not this one. A detector that is wrong five times
        # out of five is one nobody keeps.
        blocks, pos = fenced_spans(content), 0
        for i, line in enumerate(content.splitlines(keepends=True), 1):
            start, pos = pos, pos + len(line)
            if not in_spans(start, blocks) or FENCE_RE.match(line.rstrip("\r\n")) \
                    or not re.search(invoke_re, line):
                continue
            for flag in re.findall(r"(?<![\w-])(--[a-z0-9-]+)", line):
                if flag not in declared_flags:
                    seen.setdefault(flag, []).append(f"{f.relative_to(root)}:{i}")
    for flag, where_found in sorted(seen.items()):
        # The CHANGELOG is exempt: naming what was removed is its job.
        live_mentions = [x for x in where_found if not x.startswith("CHANGELOG.md")]
        if not live_mentions:
            continue
        report.add("37-documented-flag", "ERROR",
                   f"`{flag}` is shown with audit.py in {len(live_mentions)} place(s) "
                   f"({', '.join(live_mentions[:4])}) but the script does not accept it. A reader "
                   "copying that line gets an error, and nothing else fails.", str(root),
                   {root / x.rpartition(":")[0]: f"`{flag}` is shown with audit.py, which does not accept it"
                    for x in live_mentions})


def check_plugin_vars_in_project(ctx: AuditContext, report: Report) -> None:
    """`${CLAUDE_PLUGIN_ROOT}` / `${CLAUDE_PLUGIN_DATA}` in a project skill: never substituted.

    "Substituted only in plugin skills" (skills, § available string substitutions): in a
    project skill the model reads the variable literally, and a command built on it runs
    against an empty path. 8 of 600 public repositories, 2026-09-27.
    """
    root = ctx.root
    for skill_md in readable_files(dir_glob(root / ctx.skills_dir, "*/SKILL.md")):
        try:
            text = read_lenient(skill_md, "utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        # Uses only: in `allowed-tools`, or a `${CLAUDE_PLUGIN_ROOT}/<path>` whose file exists
        # beside the skill or in the repository. A skill that TEACHES plugins quotes the
        # variable as an example: 5 of 8 findings were that (600 public repositories).
        fm_text = text.split("\n---", 2)[0] if text.startswith("---") else ""
        seen = set()
        for mm in re.finditer(r"\$\{?(CLAUDE_PLUGIN_(?:ROOT|DATA))\}?(/[\w./-]+)?", text):
            in_tools = re.search(r"^allowed-tools:.*" + re.escape(mm.group(0)), fm_text, re.M)
            rest = (mm.group(2) or "").strip("/")
            exists_here = rest and (os.path.exists(skill_md.parent / rest) or os.path.exists(root / rest))
            if in_tools or exists_here:
                seen.add(mm.group(1))
        seen = sorted(seen)
        if seen:
            report.add("49-plugin-var-in-project", "ERROR",
                       f"Skill '{skill_md.parent.name}' uses {', '.join('${' + v + '}' for v in seen)}, "
                       "which Claude Code substitutes only in plugin skills: here it stays literal. "
                       "Use ${CLAUDE_SKILL_DIR} or ${CLAUDE_PROJECT_DIR} (skills).", str(skill_md))


# --- Plugin manifest ----------------------------------------------------------
# Every component key of the Fields table (plugins-reference, read 2026-10-17): `workflows`,
# `experimental.themes` and `experimental.monitors` too, and `themes` / `monitors` at the top
# level, which "still load, with a `claude plugin validate` warning". `experimental.evals` is
# "not a component path". Validate refuses `themes/` without `./` and a `..` in `monitors`
# (claude plugin validate, 2.1.302, 2026-10-17). `types` (a mod's `.d.ts`, Type "Path",
# plugins/manifest-reference, read 2026-11-22): measured with claude plugin validate 2.1.330,
# `"types": "state.d.ts"` -> "types: Invalid string: must start with \"./\"", and `../state.d.ts`
# -> "types must stay inside the plugin directory". `experimental.evals` stays out: "isn't a
# component path, so the rules in this section don't cover it" (`quality/evals` validates).
PLUGIN_PATH_FIELDS = ("skills", "agents", "commands", "hooks", "mcpServers", "outputStyles",
                      "lspServers", "workflows", "themes", "monitors", "types",
                      "experimental.themes", "experimental.monitors")


def check_plugin_manifest(ctx: AuditContext, report: Report) -> None:
    """What `claude plugin validate` does not say about a plugin's layout."""
    root = ctx.root
    cp = root / ".claude-plugin"
    for d in ("skills", "agents", "hooks", "commands"):
        if os.path.exists(cp / d):
            report.add("44-plugin-layout", "ERROR",
                       f".claude-plugin/{d}/ is not loaded: component directories belong at the "
                       "plugin root, not inside .claude-plugin/ (plugins/manifest-reference).",
                       str(cp / d))
    manifest = cp / "plugin.json"
    try:
        data = load_json(manifest) if os.path.isfile(manifest) else {}
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return                            # `claude plugin validate` says so: nothing to read here
    for key in PLUGIN_PATH_FIELDS:
        if key.startswith("experimental."):
            box = data.get("experimental")
            vals = box.get(key.split(".", 1)[1]) if isinstance(box, dict) else None
        else:
            vals = data.get(key)
        vals = vals if isinstance(vals, list) else [vals]
        for v in vals:
            if not isinstance(v, str):
                continue
            # "skills: also accepts '.'", and mcpServers "also accepts MCP bundle paths and
            # URLs" (plugins-reference, path rules): both were false ERRORs until 0.19.0.
            if (key == "skills" and v in (".", "./")) or (key == "mcpServers" and v.startswith("https://")):
                continue
            if key == "agents" and not v.endswith(".md"):
                report.add("44-plugin-path", "ERROR",
                           f"plugin.json 'agents': '{v}' - agents entries must be .md files; "
                           "\"Directories aren't accepted\" (plugins/manifest-reference).", str(manifest))
                continue
            if not v.startswith("./"):
                report.add("44-plugin-path", "ERROR",
                           f"plugin.json '{key}': '{v}' - every component path must be relative "
                           "and start with './' (plugins/manifest-reference).", str(manifest))
                continue
            try:
                inside = (root / v).resolve().is_relative_to(root.resolve())
            except (OSError, ValueError):
                inside = True
            if not inside:
                report.add("44-plugin-path", "ERROR",
                           f"plugin.json '{key}': '{v}' escapes the plugin directory, and that "
                           "component does not load (plugins/manifest-reference).", str(manifest))
    # Each default folder holds its own kind of file (plugins-reference, standard layout):
    # Markdown for agents, commands and output styles, `.js` workflows, JSON themes. Every
    # folder was globbed for `*.md`, so the workflow and theme branches could never fire.
    experimental = data.get("experimental") if isinstance(data.get("experimental"), dict) else {}
    for key, folder, pattern in (("agents", "agents", "*.md"), ("commands", "commands", "*.md"),
                                 ("outputStyles", "output-styles", "*.md"),
                                 ("workflows", "workflows", "*.js"), ("themes", "themes", "*.json"),
                                 ("experimental.themes", "themes", "*.json"),
                                 ("experimental.monitors", "monitors", "monitors.json")):
        vals = experimental.get(key.split(".", 1)[1]) if key.startswith("experimental.") \
            else data.get(key)
        if key == "experimental.monitors" and isinstance(vals, list):
            vals = []       # the inline array: the default file is not read either
        if isinstance(vals, dict):
            # `commands` "also accepts an object map" (plugins-reference): its sources count.
            vals = [x.get("source") if isinstance(x, dict) else x for x in vals.values()]
        if vals is None or not os.path.isdir(root / folder):
            continue
        listed = set()
        for v in (vals if isinstance(vals, list) else [vals]):
            try:
                listed.add((root / v).resolve())
            except (TypeError, OSError, ValueError):      # not a string, or a NUL in the path
                continue
        stray = [p for p in readable_files(dir_glob(root / folder, pattern))
                 if p.resolve() not in listed and p.parent.resolve() not in listed]
        if stray:
            report.add("44-plugin-path", "WARN",
                       f"plugin.json declares '{key}', which REPLACES the default {folder}/ "
                       f"directory: {len(stray)} file(s) there are not loaded ({stray[0].name}...).",
                       str(manifest), {p: f"not loaded: plugin.json declares '{key}', which REPLACES the "
                                          f"default {folder}/ directory" for p in stray})
    market = cp / "marketplace.json"
    if os.path.isfile(market) and data.get("version"):
        try:
            entries = as_list(as_dict(load_json(market)).get("plugins"))
        except (OSError, ValueError):
            entries = []
        for e in entries:
            if (isinstance(e, dict) and e.get("name") == data.get("name")
                    and e.get("version") and e["version"] != data["version"]):
                report.add("44-plugin-version", "WARN",
                           f"marketplace.json says {e['version']}, plugin.json says "
                           f"{data['version']}: plugin.json takes precedence, and only `claude plugin "
                           "validate` warns (plugins/marketplace-reference).", str(market))


def check_plugin_command_names(ctx: AuditContext, report: Report, skills: dict[str, dict]) -> None:
    """A plugin's `commands/<name>.md` beside a skill of the same name: one of them is out of reach.

    Both are `/<plugin>:<name>` (plugins/components). In a project the skill wins (skills, "Resolve
    skills that share a name"); for a plugin the page says nothing, and a user measured the reverse
    on 2.1.348: only the command is registered, and the Skill tool never returns the skill's text
    (anthropics/claude-code#118626). `claude plugin validate` lists both and does not warn (2.1.358,
    2026-12-30). With a `commands` key in plugin.json the default folder is not scanned: not read.
    """
    root = ctx.root
    cmd_dir = root / "commands"
    manifest = root / ".claude-plugin" / "plugin.json"
    if not os.path.isdir(cmd_dir):
        return
    try:
        data = as_dict(load_json(manifest)) if os.path.isfile(manifest) else {}
    except (OSError, ValueError):
        return
    if "commands" in data:
        return
    # In a plugin the frontmatter `name` replaces the folder in the command's name (skills).
    folders = {str(meta.get("name") or folder): folder for folder, meta in skills.items()}
    for p in readable_files(config_walk(cmd_dir, "*.md")):
        rel = p.relative_to(cmd_dir)
        name = ":".join(rel.with_suffix("").parts)
        if name not in folders or not os.path.exists(p):
            continue
        skill_md = root / ctx.skills_dir / folders[name] / "SKILL.md"
        if os.path.exists(skill_md) and os.path.samefile(p, skill_md):
            continue                      # a link to the skill: the same text either way
        report.add("45-skill-shadowed", "WARN",
                   f"commands/{rel.as_posix()} and the skill '{folders[name]}' have the same name in this "
                   f"plugin, '{name}': Claude Code keeps the command, and the skill's instructions never "
                   "load (reported on 2.1.348, anthropics/claude-code#118626; not documented). Rename "
                   "one of them, or delete the command: a skill runs by its name too.", str(p))


# --- Commands, rules, CLAUDE.md companions -----------------------------------
def check_companions(ctx: AuditContext, report: Report, skills: dict[str, dict]) -> None:
    """Files beside the configuration that change what it means."""
    root = ctx.root
    cmd_dir = root / ctx.claude_dir / "commands"
    if os.path.isdir(cmd_dir):
        for p in readable_files(config_walk(cmd_dir, "*.md")):
            if not os.path.exists(p):
                continue        # a dangling link: 47-dangling-symlink reports it
            # `frontend/deploy.md` is `/frontend:deploy` (skills, command names): the
            # subdirectory is part of the name, so it does not collide with skill `deploy`.
            rel = p.relative_to(cmd_dir)
            name = ":".join(rel.with_suffix("").parts)
            if name in skills:
                report.add("45-command-shadowed", "WARN",
                           f"commands/{rel.as_posix()} and the skill '{name}' share a name: the skill "
                           "wins, and the command never runs (skills).", str(p))
            fm, _ = parse_frontmatter(p.read_text(encoding="utf-8", errors="replace"))
            for key in ("name", "paths"):
                if fm and key in fm:
                    report.add("45-command-shadowed", "WARN",
                               f"commands/{p.name} sets '{key}', which a command file does not "
                               "support (skills, 'Command files').", str(p))
    rules_dir = root / ctx.claude_dir / "rules"
    if os.path.isdir(rules_dir):
        for p in readable_files(config_walk(rules_dir, "*.md")):
            if not os.path.exists(p):
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            for key in frontmatter_keys(text):
                if key != "paths":
                    report.add("14-rule-unknown-field", "WARN" if key in ("globs", "path", "glob") else "NOTICE",
                               f"Rule '{p.name}' sets '{key}': `paths` is the only field a rule "
                               "reads" + (" - `globs:` is Cursor's name for it" if key == "globs"
                                          else "") + " (memory).", str(p))
    ign = git_ignored(root)
    local = root / "CLAUDE.local.md"
    if os.path.isfile(local) and os.path.exists(root / ".git") and not ign("CLAUDE.local.md"):
        report.add("01-claude-local", "WARN",
                   "CLAUDE.local.md is not ignored by git: it holds personal, per-machine "
                   "instructions, and committed it becomes everyone's (memory).", str(local))
    md = claude_md_path(root)
    if os.path.isfile(md):
        _check_imports(root, md, ign, report)


# Where Claude Code reads no import (ImportToken.place), as the messages say it.
_NO_IMPORT_IN = {"image": "the text of an image", "link": "the target of a link", "html": "an HTML tag or block",
                 "block": "a code block, which the indentation of this line or a fence still open above it makes",
                 "comment": "an HTML comment", "definition": "a link definition"}


def _check_imports(root: Path, md: Path, ign, report: Report) -> None:
    """01-claude-md-import and 01-claude-md-import-syntax, on every file the import walk reads.

    The walk the budget uses (repo.walk_imports): CLAUDE.md, then the files it imports, up to
    the four hops Claude Code follows. Until 0.26.0 only CLAUDE.md was read, so a broken
    `@docs/nope.md` inside an imported docs/a.md gave no finding at all.
    """
    def label(p: Path) -> str:
        try:
            return Path(os.path.normpath(p)).relative_to(root).as_posix()
        except ValueError:
            return str(p)
    parent: dict[str, Path] = {}           # real path of an imported file -> who imported it
    for site in walk_imports(md):
        ref, token = site.token.ref, site.token
        if ref.startswith(("~/", "/")):
            continue                      # outside the repository: approval dialog, unverifiable
        by = parent.get(os.path.realpath(site.importer))
        via = f" ({label(site.importer)} is imported by {label(by)})" if by is not None else ""
        where = f"{label(site.importer)}{via}, line {token.line},"
        exists = os.path.isfile(site.target)
        spelled = ("./" if token.start else "") + ref.replace(" ", "\\ ")
        started = f"no import starts with '{token.start}'" if token.start else ""
        if exists and token.place in ("comment", "definition"):
            continue                      # commented out on purpose, or a link's own definition
        if token.never and exists:
            # Before what stops it: a space after the path would not make this file load.
            # A space after the path, never "remove": `renamed` may end on the next word's first letter.
            left = [f"remove the '{token.stop_before}' before the @" if token.stop_before else "",
                    "write a space after the path" if token.renamed else "",
                    f"write it outside {_NO_IMPORT_IN[token.place]}" if token.place in _NO_IMPORT_IN else "",
                    f"write it as a list item of its own, '- @{spelled[:-len(token.never)]}md'" if token.split
                    else f"write '@{spelled[:-len(token.never)]}md'" if token.start else ""]
            also = " and ".join(s for s in left if s)
            if token.never.lower() in IMPORT_MEDIA_EXTENSIONS:
                advice = ("To have Claude read what it says, write that in a '.md' file; to only name it, put "
                          "it in backticks")
            else:
                advice = (f"To load it, rename it to '.md'{f' and {also}' if also else ''}; to only name "
                          "it, put it in backticks")
            report.add("01-claude-md-import-syntax", "NOTICE",
                       f"{where} writes '{token.spelled}': '{label(site.target)}' exists, but Claude Code "
                       f"does not import a '.{token.never}' file (measured on 2.1.358). {advice}.",
                       str(site.importer))
            continue
        sides = [(c, s) for c, s in ((token.stop_before, "before the @"), (token.stop_after, "after the path")) if c]
        stops = (" and ".join(f"the '{c}' {s}" for c, s in sides)
                 + f" {'stop' if len(sides) > 1 else 'stops'} the import") if sides else started
        outside = _NO_IMPORT_IN.get(token.place, "")
        why = (f"it reads no import in {outside}" if outside
               else f"Markdown takes the '_' of '{token.split}' as emphasis, which cuts the path" if token.split else stops)
        if exists and not token.loads:
            # Claude Code reads no import here (evidence.json, 01-claude-md-import-syntax).
            advice = ("write it at the margin, outside any code block" if token.place == "block"
                      else f"write '@{spelled}' outside {outside}, on a line of its own between two blank lines" if outside
                      else f"write it as a list item of its own, '- @{spelled}', where the path is read as written"
                      if token.split
                      else " and ".join([f"write a space {' and '.join(s for _, s in sides)}"] * bool(sides)
                                        + [f"write '@{spelled}'"] * bool(started)))
            report.add("01-claude-md-import-syntax", "NOTICE",
                       f"{where} writes '{token.spelled}': '{label(site.target)}' exists, but Claude Code does "
                       f"not import it - {why} (measured on 2.1.358). To load the file, {advice}; "
                       "to only name it, put it in backticks.", str(site.importer))
            continue
        if exists:
            parent.setdefault(os.path.realpath(site.target), site.importer)
        if ign(os.path.normpath(os.path.relpath(site.target, root))):
            continue                      # generated or installed (node_modules/): machine-dependent
        # Relative to the importing file only (memory; measured, evidence.json). The
        # repository-root fallback hid a broken import in `.claude/CLAUDE.md` whenever the
        # path existed at the root.
        if not os.path.exists(site.target):
            if not import_reads_as_file(ref) or token.place == "code":
                continue                  # `@pytest.fixture`, `@v2.1.0`: a mention, not a file
            here = f", here '{label(site.target)}'" if site.hop > 1 else ""
            verb, also = "imports", ""
            if not token.loads:
                # Reported all the same: 0.41.0 said nothing of `|@docs/absent.md|`, which 0.40.0 reported.
                if not (outside or token.split or sides or started):
                    why = f"it imports no '.{token.never}' file"
                verb, also = "names", f". As written Claude Code would not import it either: {why} (measured on 2.1.358)"
            report.add("01-claude-md-import", "WARN",
                       f"{where} {verb} '@{ref}', which does not exist - the import resolves "
                       f"relative to the importing file{here} (memory){also}.", str(site.importer))
