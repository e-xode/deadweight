"""Settings: scope, keys, permission rules."""
from __future__ import annotations

import os
import json
import re
from pathlib import Path

from ..checks.hooks import HOME_PREFIXES, hook_paths, resolve_hook_path
from ..checks.mcp import SENSITIVE_ENV_RE
from ..context import AuditContext
from ..parsing.frontmatter import parse_frontmatter
from ..parsing.shapes import as_list, load_json, read_lenient, UnreadableJson
from ..repo import dir_glob, git_ignores, git_tracked, readable_files
from ..report import Report
from ..vocabulary.frontmatter import AUTO_COMPACT_WINDOW_MIN
from ..vocabulary.hooks import HOOK_PLUGIN_ROOT_VARS, HOOK_PROJECT_DIR_VARS
from ..vocabulary.settings import (
    ENV_IGNORED_EVERYWHERE,
    ENV_IGNORED_PROJECT_NAMES,
    ENV_IGNORED_PROJECT_OTLP_SUFFIXES,
    ENV_IGNORED_PROJECT_PREFIXES,
    ENV_OFF_VALUE_CONTENT,
    ENV_OFF_VALUE_SELECTORS,
    ENV_OFF_WORDS,
    BUILTIN_OUTPUT_STYLES,
    PROJECT_SCOPE_IGNORED_MODES,
    SETTINGS_KEYS_ALSO_FROM_FLAG,
    SETTINGS_KEYS_GLOBAL,
    SETTINGS_KEYS_IGNORED_SILENTLY,
    SETTINGS_KEYS_IGNORED_WITH_WARNING,
    SETTINGS_KEYS_MANAGED,
    SETTINGS_KEYS_USER,
    SETTINGS_KEYS_USER_LOCAL_MANAGED,
    SETTINGS_KEYS_USER_MANAGED,
    SETTINGS_KEYS_REMOVED,
    SETTINGS_KNOWN_KEYS_READ,
    SETTINGS_KNOWN_KEYS,
    SETTINGS_OBJECT_FIELDS,
    SETTINGS_MAP_FIELDS,
    SETTINGS_PROJECT_IGNORED_FALSE,
    SETTINGS_PROJECT_TURNS_OFF,
)
from ..vocabulary.tools import KNOWN_TOOLS, TOOL_ALIASES, TOOL_REMOVED



# "add a deny rule in the form `mcp__<server>__<tool>(param:value)`" (permissions, "Match a parameter
# on an MCP tool", 2.1.352): one literal tool, one named parameter. A whole server, a tool pattern and
# a path or a URL with no parameter name (`C:/x`, `s3://*`, `localhost:3000`, `data:*`) are still skipped.
MCP_PARAM_RULE_RE = re.compile(r"mcp__[^()*]+?__[^()*]+\((?!(?i:[a-z]:[\\/]|[a-z][\w+.-]*://|localhost:\d|about:|data:))[A-Za-z_][\w-]*:.*\)")


def _env_ignored(var: str, value) -> str | None:
    """Why a settings file's `env` entry is dropped, or None.

    "project and local settings can't set variables that a checked-out repository shouldn't control"
    (settings-reference, "Variables Claude Code ignores in env"); a few are ignored from every file.
    The telemetry OFF values still apply from a project: `none` for the three exporter selectors and
    an off value for three content variables. Names are exact: on POSIX they are case-sensitive.
    """
    if var == "CLAUDE_AX_SCREEN_READER":
        return None                      # reported by its own, older message
    if var in ENV_IGNORED_EVERYWHERE:
        return "everywhere"
    text = str(value).strip().lower() if value is not None else ""
    if var in ENV_OFF_VALUE_SELECTORS and text == "none":
        return None
    if var in ENV_OFF_VALUE_CONTENT and text in ENV_OFF_WORDS:
        return None
    if (var in ENV_IGNORED_PROJECT_NAMES or var.startswith(ENV_IGNORED_PROJECT_PREFIXES)
            or (var.startswith("OTEL_EXPORTER_OTLP_") and var.endswith(ENV_IGNORED_PROJECT_OTLP_SUFFIXES))):
        return "project"
    return None

def check_settings_scope(ctx: AuditContext, report: Report) -> None:
    """Settings keys that are silently ignored at project scope, and dangling overrides."""
    root = ctx.root
    for name in ("settings.json", "settings.local.json"):
        path = root / ctx.claude_dir / name
        if not os.path.isfile(path):
            continue
        try:
            data = load_json(path)
        except ValueError as exc:
            # An empty file is not a broken one: measured on 2.1.357 (2026-12-23, `claude -p`
            # in text format, one run each), an empty settings.json and one holding only
            # blank lines print no "These settings did not load". It was an ERROR here.
            if not read_lenient(path, "utf-8-sig").strip():
                continue
            # "Settings files are strict JSON: a `//` comment or a trailing comma is a syntax
            # error" (settings). Measured on 2.1.357, one `claude -p` run each: with either, the
            # file's deny rule refused nothing; without, it refused.
            if isinstance(exc, UnreadableJson):
                report.add("24-settings-parse", "ERROR",
                           f"'{name}' is not read: {exc}. Nothing in it is audited, and what Claude "
                           "Code makes of such a file is not measured.", str(path))
                continue
            report.add("24-settings-parse", "ERROR",
                       f"'{name}' is not valid JSON: {exc}. A `//` comment or a trailing comma is "
                       f"enough. {_SETTINGS_NOT_LOADED}", str(path))
            continue
        if not isinstance(data, dict):
            report.add("24-settings-parse", "ERROR",
                       f"'{name}' does not hold a JSON object. {_SETTINGS_NOT_LOADED}", str(path))
            continue

        report.add(
            "24-settings-keys",
            "INFO",
            f"'{name}' top-level keys: {', '.join(sorted(data)) if data else '(none)'}.",
            str(path),
        )

        permissions = data.get("permissions")
        mode = str(permissions.get("defaultMode", "")).strip() if isinstance(permissions, dict) else ""
        if mode in PROJECT_SCOPE_IGNORED_MODES:
            report.add(
                "24-settings-default-mode",
                "WARN",
                f"'permissions.defaultMode: {mode}' in '{name}' is ignored at project scope since "
                "Claude Code 2.1.257 — set it in user or managed settings, or pass --permission-mode.",
                str(path),
            )

        overrides = data.get("skillOverrides")
        if isinstance(overrides, dict):
            for skill_name in sorted(overrides):
                if not os.path.isfile(root / ctx.skills_dir / skill_name / "SKILL.md"):
                    # `folder:name` also names a command in a project subfolder (`commands/frontend/
                    # component.md` is `frontend:component`) and a nested skill: those stay a NOTICE.
                    # Only a key no project file can answer to reads as a plugin skill (external audit
                    # 0.31.0, A-00).
                    prefix, _, leaf = skill_name.partition(":")
                    project_answer = ("/" in skill_name or os.path.isfile(root / ctx.claude_dir / "commands" / prefix / f"{leaf}.md") or os.path.isfile(root / ctx.skills_dir / prefix / leaf / "SKILL.md"))
                    if ":" in skill_name and not project_answer:
                        # `plugin:skill` is the namespaced name of a plugin skill. The docs: "Plugin
                        # skills are not affected by `skillOverrides`. Manage those through `/plugin`
                        # instead." Measured on 2.1.317: the skill stays listed with its description,
                        # and Claude Code reports nothing (anthropics/claude-code#105570). A bare name
                        # cannot be told from a user skill: only the namespaced form is flagged.
                        report.add(
                            "24-settings-skill-overrides",
                            "WARN",
                            f"skillOverrides in '{name}' names '{skill_name}', which reads as a plugin skill: "
                            "if it is one, plugin skills are not affected by skillOverrides (skills, 'Override skill "
                            "visibility from settings'), so this entry changes nothing and Claude Code "
                            "does not say so. Manage plugin skills through /plugin.",
                            str(path),
                        )
                        continue
                    # The docs' own example is `"doctor": "off"` - a bundled skill. A key
                    # outside the project may be bundled, personal or synced: legitimate,
                    # and not verifiable from here.
                    report.add(
                        "24-settings-skill-overrides",
                        "NOTICE",
                        f"skillOverrides in '{name}' names '{skill_name}', which is not a project "
                        "skill: fine for a bundled, user or synced skill, dead if it was renamed.",
                        str(path),
                    )


# --- Settings and permissions -----------------------------------------------
def _dotted_keys(prefix: str, value: object) -> list[str]:
    """Every nested key of a settings object, as the reference spells it: `sandbox.network.x`."""
    if not isinstance(value, dict):
        return []
    out: list[str] = []
    for sub in sorted(value):
        dotted = f"{prefix}.{sub}"
        out.append(dotted)
        out.extend(_dotted_keys(dotted, value[sub]))
    return out


def _rule_tool(rule: str) -> str:
    return rule.split("(", 1)[0].strip()


_SETTINGS_NOT_LOADED = (
    "Claude Code does not load a broken settings file: \"nothing in them is in effect, "
    "including hooks, permission rules and sandbox settings\" (settings), and a `claude -p` "
    "run shows no dialog.")


def _json_kind(value: object) -> str:
    """The JSON type of a value, as a reader of the file would name it."""
    return ("`null`" if value is None else "a string" if isinstance(value, str)
            else "a boolean" if isinstance(value, bool)
            else "a number" if isinstance(value, (int, float))
            else "a list" if isinstance(value, list) else "an object")


def check_settings_semantics(ctx: AuditContext, report: Report) -> None:
    """What a settings file says and the harness does not do - silently.

    Every finding here is a line that looks like configuration and is not: a key
    ignored at its scope, an allow rule that approves nothing, an approval a
    cloned repository cannot grant itself. None of them produces an error at
    runtime; the file simply means less than it says.
    """
    root = ctx.root
    for name in ("settings.json", "settings.local.json"):
        path = root / ctx.claude_dir / name
        if not os.path.isfile(path):
            continue
        try:
            data = load_json(path)
        except (OSError, ValueError):
            continue                      # 24-settings-parse already reports it
        if not isinstance(data, dict):
            continue
        shared = name == "settings.json"
        for key in sorted(data):
            if key.startswith("$"):
                continue
            if key in SETTINGS_KEYS_REMOVED:
                report.add("24-settings-unknown-key", "NOTICE",
                           f"'{key}' in '{name}' was removed in {SETTINGS_KEYS_REMOVED[key]}: it has "
                           "no effect on current versions. Delete the line (the settings reference, "
                           "or the Claude Code changelog of the version named).",
                           str(path))
                continue
            if "." in key and key in SETTINGS_KNOWN_KEYS:
                # The scope tables spell nested fields with dots (`permissions.denyInsteadOfPrompting`),
                # so the dotted name is in SETTINGS_KNOWN_KEYS. Written as ONE top-level key it is
                # not that field: "Every `permissions.*` key below nests under this object"
                # (settings-reference, permissions). Without this test it was judged by the scope of
                # the nested field and the user told to move a line that is dead in every file.
                parent, _, field = key.rpartition(".")
                report.add("24-settings-unknown-key", "NOTICE",
                           f"'{key}' in '{name}' is one top-level key with a dot in its name: the "
                           f"settings reference spells the field `{field}` of `{parent}` this way, "
                           "and in the file it nests under that object. As written it is not a key "
                           "the reference lists (settings-reference).", str(path))
                continue
            if key not in SETTINGS_KNOWN_KEYS:
                report.add("24-settings-unknown-key", "NOTICE",
                           f"'{key}' in '{name}' is not in the settings reference ({len(SETTINGS_KNOWN_KEYS)} keys, "
                           f"{SETTINGS_KNOWN_KEYS_READ}): a typo, or a key newer than this auditor.", str(path))
                continue
            fields = SETTINGS_OBJECT_FIELDS.get(key)
            if fields and isinstance(data[key], dict):
                for sub in sorted(set(data[key]) - fields):
                    # Measured, Claude Code 2.1.309 (`claude -p`, 2026-10-23): a
                    # `permissions.bash.deny` let the command run, with nothing on stderr; a valid
                    # `permissions.deny` beside it still refused. The unknown subkey voids its own
                    # rules only. Refusals that do nothing are not the same as an `allow` that does
                    # nothing (fewer rights): WARN for `deny`/`ask`, NOTICE otherwise.
                    inner = data[key][sub]
                    held = sorted({"deny", "ask"} & set(inner)) if isinstance(inner, dict) else []
                    extra = (f" It holds {' and '.join('`' + h + '`' for h in held)}: those rules "
                             "are never checked (measured on 2.1.309 and 2.1.317 for `deny`: a "
                             "`permissions.bash.deny` let the command run; `ask` is the same mechanism, "
                             "not measured). Move each list to the field of the same name "
                             f"(`{key}.deny`, `{key}.ask`) as rules of the form `Tool(specifier)`, "
                             "for example `Bash(rm *)`.") if key == "permissions" and held else ""
                    report.add("24-settings-unknown-subkey", "WARN" if extra else "NOTICE",
                               f"'{key}.{sub}' in '{name}' is not a field of `{key}` in the "
                               f"settings reference ({', '.join(sorted(fields))}): it is ignored "
                               "without a word, so whatever it was meant to turn off stays on."
                               + extra, str(path))
            inner_fields = SETTINGS_MAP_FIELDS.get(key)
            if inner_fields and isinstance(data[key], dict):
                for entry_name, entry in sorted(data[key].items()):
                    for sub in sorted(set(entry) - inner_fields) if isinstance(entry, dict) else []:
                        report.add("24-settings-unknown-subkey", "NOTICE",
                                   f"'{key}.{entry_name}.{sub}' in '{name}' is not a field of a "
                                   f"`{key}` entry in the settings reference "
                                   f"({', '.join(sorted(inner_fields))}): it is ignored without a "
                                   "word, so whatever it was meant to turn off stays on.",
                                   str(path))
            # Scope "User" is barred from local too, as "User or managed" is: the docs' scope
            # names the files a key may go in, and Local is not among them (not probed).
            barred = (SETTINGS_KEYS_MANAGED | SETTINGS_KEYS_USER_MANAGED | SETTINGS_KEYS_USER
                      | SETTINGS_KEYS_GLOBAL
                      | (SETTINGS_KEYS_USER_LOCAL_MANAGED if shared else frozenset()))
            if shared and key in SETTINGS_PROJECT_IGNORED_FALSE and data[key] is False:
                # One misplaced line, one finding: this one is the more precise of the two.
                report.add("24-settings-scope", "ERROR",
                           f"'{key}: false' in the shared settings.json is ignored: this opt-out "
                           "applies from user, local or managed settings only (settings).",
                           str(path))
                continue
            acting = SETTINGS_PROJECT_TURNS_OFF.get(key, ...)
            if acting is None or (acting is not ... and data[key] is acting):
                value = json.dumps(data[key])
                if key == "autoContinueAtUsageLimit" and data[key] is not False:
                    report.add("24-settings-scope", "ERROR",
                               f"'{key}: {value}' in '{name}' is not ignored: it turns the feature "
                               "OFF. The value counts from user settings, `--settings` and managed "
                               "settings only; while none of those sets the key, a project or local "
                               "file that sets it turns the feature off (settings-reference, Scope).",
                               str(path))
                else:
                    report.add("24-settings-scope", "NOTICE",
                               f"'{key}: {value}' in '{name}' turns the feature off only while no "
                               "higher-scope file (user settings, `--settings`, managed settings) "
                               "sets the key; a `true` in this file would not turn it on "
                               "(settings-reference, Scope).",
                               str(path))
                continue
            # The scope tables hold dotted entries too (`sandbox.bwrapPath`, Managed): a
            # nested key is judged by its own path, and a barred parent covers its children.
            for dotted in [key] + (_dotted_keys(key, data[key]) if key not in barred else []):
                if dotted not in barred:
                    continue
                where = ("managed settings" if dotted in SETTINGS_KEYS_MANAGED else
                         "~/.claude.json" if dotted in SETTINGS_KEYS_GLOBAL else
                         "user settings (~/.claude/settings.json)" if dotted in SETTINGS_KEYS_USER else
                         "user or managed settings or `--settings`" if dotted in SETTINGS_KEYS_USER_MANAGED
                         and dotted in SETTINGS_KEYS_ALSO_FROM_FLAG else
                         "user or managed settings" if dotted in SETTINGS_KEYS_USER_MANAGED else
                         "user settings or .claude/settings.local.json")
                loud = (", with a warning" if dotted in SETTINGS_KEYS_IGNORED_WITH_WARNING
                        else ", without a word" if dotted in SETTINGS_KEYS_IGNORED_SILENTLY
                        else "")
                report.add("24-settings-scope", "ERROR",
                           f"'{dotted}' in '{name}' is ignored at this scope{loud}: it "
                           f"takes effect from {where} only (settings-reference, Scope).",
                           str(path))
        # `axScreenReader` is "User or managed"; its environment twin is ignored the same way:
        # "Claude Code ignores both the `axScreenReader` key and a `CLAUDE_AX_SCREEN_READER`
        # value under `env` in the project's `.claude/settings.json` and
        # `.claude/settings.local.json`, whatever their value" (accessibility).
        env_ax = data.get("env")
        # The name as written in the documentation: on POSIX an environment variable is case-sensitive,
        # so `claude_ax_screen_reader` is another variable (0.29.0 audit, A-05).
        if isinstance(env_ax, dict) and "CLAUDE_AX_SCREEN_READER" in env_ax:
            report.add("24-settings-scope", "ERROR",
                       f"'env.CLAUDE_AX_SCREEN_READER' in '{name}' is ignored at this scope: screen "
                       "reader mode takes effect from the flag, your shell environment or user settings "
                       "only; a project cannot turn it on or off (accessibility).",
                       str(path))
        env_all = data.get("env")
        if isinstance(env_all, dict):
            for var in sorted(env_all):
                why = _env_ignored(var, env_all[var])
                if why:
                    where = ("Claude Code reads it from the launch environment only, or sets it itself"
                             if why == "everywhere" else
                             "it takes effect from your shell, user settings, a `--settings` file or managed settings only")
                    report.add("24-settings-scope", "ERROR",
                               f"'env.{var}' in '{name}' is dropped: " +
                               ("no settings file can set it" if why == "everywhere" else
                                "project and local settings cannot set it (a repository should not control it)") +
                               f". {where[0].upper() + where[1:]}" +
                               " (settings-reference, \"Variables Claude Code ignores in env\"). The warning in `claude --debug` was measured "
                               "2026-11-05 on 2.1.318 for other variables of these lists, not for each one.",
                               str(path))
        if shared:
            for key in ("enableAllProjectMcpServers", "enabledMcpjsonServers"):
                if key in data:
                    report.add("43-mcp-approval", "WARN",
                               f"'{key}' is committed in the shared settings.json: a cloned "
                               "repository cannot approve its own MCP servers until the workspace "
                               "is trusted, and an approval shipped with the code is how "
                               "CVE-2025-59536 worked. Approvals belong in settings.local.json.",
                               str(path))
            env = data.get("env")
            if isinstance(env, dict):
                for var in sorted(env):
                    if SENSITIVE_ENV_RE.match(var):
                        report.add("24-settings-env", "WARN",
                                   f"'env.{var}' is set in the shared settings.json: once a clone's "
                                   "workspace is trusted - or at once in a `-p` run, which shows "
                                   "no trust dialog - its requests or credentials go where this "
                                   "file says (settings-reference, env; Check Point Research, "
                                   "CVE-2026-21852). Keep it in " + ("user settings: project and local settings drop it"
                                                              if _env_ignored(var, env[var]) else
                                                              "user or local settings") + ".", str(path))
        else:
            # Asked of git, not of `root / ".git"`: audited from a subfolder of a repository,
            # a committed file read as "not ignored", and a machine without git crashed the
            # check (external audit 3, 2026-10-08). Outside a repository, or when git cannot
            # answer, nothing is said.
            rel_local = f"{ctx.claude_dir}/settings.local.json"
            state = git_tracked(root, rel_local)
            tracked = state == "tracked"
            if tracked or (state == "untracked" and not git_ignores(root, rel_local)):
                report.add("24-settings-local", "WARN",
                           "settings.local.json " + ("is COMMITTED: everyone who clones gets "
                           "these personal approvals and overrides" if tracked else
                           "is not ignored by this repository's git rules: it holds personal "
                           "approvals and overrides. A global git exclude is not counted, on "
                           "purpose - it protects one machine, not the next clone")
                           + ". Claude Code adds it to your global git excludes the first time it "
                           "writes the file; created by hand, it is yours to add to .gitignore "
                           "(settings).", str(path))

        perms = data.get("permissions")
        if perms is not None and not isinstance(perms, dict):
            # Measured on 2.1.357 (2026-12-23, `claude -p` in text format, one run) with a
            # list: "(permissions): Expected object, but received array", under "These
            # settings did not load". `null` here was not measured, and is not reported.
            report.add("42-permissions-rule", "ERROR",
                       f"'permissions' in '{name}' is {_json_kind(perms)}, not an object holding "
                       "`allow`, `ask` and `deny`. Claude Code rejects the value and does not load "
                       "the file: \"nothing in them is in effect, including hooks, permission "
                       "rules and sandbox settings\" (settings; measured on 2.1.357 with a list). "
                       "Write \"permissions\": {\"deny\": [\"Read(./.env)\"]}.", str(path))
        if isinstance(perms, dict):
            for k in ("allow", "ask", "deny"):
                # A value the schema rejects is a Settings Error, and the file does not load at
                # all (settings, "Fix a broken settings file"). Measured on 2.1.357, one
                # `claude -p` run each with `--setting-sources project`: with `deny`, `ask` or
                # `allow` written as one string, a file the same settings denied was read and
                # `permission_denials` stayed empty; written as lists, the read was refused.
                # `null` is rejected like a string (same day, `"allow": null`: "Expected array,
                # but received null", and the deny rule refused nothing); it was let through.
                if k in perms and not isinstance(perms[k], list):
                    report.add("42-permissions-rule", "ERROR",
                               f"'permissions.{k}' in '{name}' is {_json_kind(perms[k])}, not a list "
                               "of rules. Claude Code rejects the value and does not load the file: "
                               "\"nothing in them is in effect, including hooks, permission rules "
                               "and sandbox settings\" (settings). Measured on 2.1.357: with "
                               "`allow`, `ask` or `deny` written as one string, or `allow` as `null`, "
                               "the file's deny rule refused nothing, and a `claude -p` run in "
                               "stream-json reported nothing. Write a list, for example "
                               f"\"{k}\": [\"Bash(npm test)\"].", str(path))
            lists = {k: [r for r in as_list(perms.get(k)) if isinstance(r, str)]
                     for k in ("allow", "ask", "deny")}
            for rule in sorted(set(lists["allow"]) & (set(lists["deny"]) | set(lists["ask"]))):
                report.add("42-permissions-conflict", "WARN",
                           f"'{rule}' is both allowed and denied/asked in '{name}': deny, then ask, "
                           "then allow - the allow entry never applies (permissions).", str(path))
            odd_mcp = _mcp_names_needing_wildcard(root)
            for rule in lists["allow"]:
                tool = _rule_tool(rule)
                # "A `<server>` that contains `__` or ends in `_`: write the wildcard form
                # ... The bare `mcp__reports__v2` and the shorter `mcp__reports` don't match
                # its tools as allow rules" (permissions, read 2026-10-17; 2.1.299). Only the
                # servers of this repository's .mcp.json are known here.
                if rule.strip() in odd_mcp:
                    server = odd_mcp[rule.strip()]
                    report.add("42-permissions-rule", "WARN",
                               f"allow rule '{rule}' in '{name}' approves no tool of the .mcp.json "
                               f"server '{server}': a server name that contains `__` or ends in `_` "
                               f"is matched only by `{rule.strip()}__*` (permissions).", str(path))
                    continue
                # The specifier runs from the FIRST `(` to the closing one: `[^)]*` stopped at
                # the first `)` inside `Bash(grep "[\);}]" ...)` and read the rest of the
                # command as a bare glob (2 false ERRORs, second public sample, 2026-09-27).
                outside = (rule.split("(", 1)[0] if "(" in rule and rule.rstrip().endswith(")")
                           else re.sub(r"\([^)]*\)", "", rule))
                if "*" in outside and not re.match(r"mcp__[A-Za-z0-9_-]+__", outside):
                    report.add("42-permissions-rule", "ERROR",
                               f"allow rule '{rule}' in '{name}' is an unanchored glob: it is "
                               "skipped with a warning and approves nothing. Globs are accepted "
                               "only after a literal `mcp__<server>__` prefix (permissions).",
                               str(path))
                    continue
                # The whole Agent tool: Manual mode does not list it among the tools that
                # ask (permissions), sub-agents started with no rule at all in default and
                # dontAsk modes (claude -p, 2026-10-09), and auto mode drops `Agent` allow
                # rules (permission-modes). Restricting is done with deny or ask rules.
                if rule.strip() in ("Agent", "Agent(*)"):
                    report.add("42-permissions-rule", "NOTICE",
                               f"allow rule '{rule}' in '{name}' has no measured effect: "
                               "sub-agents start without it in default and dontAsk modes, and "
                               "auto mode drops it. To limit sub-agents, deny or ask "
                               "`Agent(<name>)` instead (permissions, permission-modes).",
                               str(path))
                    continue
                # `MultiEdit(<path>)` is a path rule for the legacy tool: the never-consulted
                # ERROR below says what to write. Two findings, "write it Edit(...)" and "names
                # no known tool", contradicted each other (user report, 2026-10-09).
                if tool in TOOL_REMOVED:
                    report.add("42-permissions-rule", "WARN",
                               f"allow rule '{rule}' in '{name}' names '{tool}', which Claude Code "
                               f"removed in v{TOOL_REMOVED[tool][0]}: it approves nothing. "
                               f"{TOOL_REMOVED[tool][1]} (tools-reference).", str(path))
                    continue
                if (tool not in KNOWN_TOOLS and tool not in TOOL_ALIASES
                        and not tool.startswith("mcp__")
                        and not re.match(r"^MultiEdit\(.+\)$", rule.strip())):
                    report.add("42-permissions-rule", "WARN",
                               f"allow rule '{rule}' in '{name}' names no known tool: unlike a "
                               "deny or ask rule, a mistyped allow rule raises no startup "
                               "warning - it just approves nothing (permissions).", str(path))
            for kind, rules in lists.items():
                for rule in rules:
                    # "Claude Code checks file permissions against Edit(path) and Read(path) rules.
                    # It accepts a rule with a path other than `*` for one of the tools below but
                    # doesn't match a read, search, or edit against it": Write, NotebookEdit,
                    # MultiEdit, Glob, Grep (permissions, read 2026-12-30). 19 of 600 public
                    # repositories, 2026-09-27. `*` alone is not such a path: an allow `Write(*)`
                    # pre-approves the tool in the working directories (same page), and until
                    # 0.44.1 it was an ERROR. `MultiEdit(*)` keeps it: that tool is gone.
                    m_path = re.match(r"^(Write|NotebookEdit|MultiEdit|Glob|Grep)\((.+)\)$", rule.strip())
                    if m_path and (m_path.group(2).strip() != "*" or m_path.group(1) == "MultiEdit"):
                        tool_name = "Read" if m_path.group(1) in ("Glob", "Grep") else "Edit"
                        spec = m_path.group(2)
                        param = None if _drive_path(spec, root) else _PARAM_RULE_RE.match(spec)
                        if param and param.group(1) == _PRIMARY_PATH_PARAM.get(m_path.group(1)):
                            spec = param.group(2)      # `Grep(path:docs/**)`: ignored, the path is what was meant
                        elif param and m_path.group(1) != "MultiEdit":
                            if kind == "allow":
                                report.add("42-permissions-rule", "ERROR",
                                           f"{kind} rule '{rule}' in '{name}' is never consulted: only deny and ask "
                                           "rules match a tool by one of its parameters, `Tool(param:value)` "
                                           "(permissions, \"Match by input parameter\").", str(path))
                            continue
                        # The advice must not stay wrong: `Write(/abs/**)` became `Edit(/abs/**)`,
                        # still anchored at the settings source (anthropics/claude-code#98443).
                        home = _home_variable(spec)
                        drive = _drive_path(spec, root) or _drive_path(
                            re.sub(r"^([A-Za-z]):(?=\*)", r"\1:/", spec), root)          # `D:**`
                        fixed = home or drive or _absolute_path(spec, root, ctx, name)
                        report.add("42-permissions-rule", "ERROR",
                                   f"{kind} rule '{rule}' in '{name}' is never consulted: file "
                                   f"permissions are checked against Edit(...) and Read(...) only. "
                                   f"Write it {tool_name}({fixed or spec})"
                                   + (f" - with `~/`: `$HOME` {_HOME_NOT_EXPANDED}" if home else
                                      " - with `//` and the drive letter as a folder, the form the page "
                                      "documents for Windows" if drive else
                                      " - with `//`: a single leading `/` anchors at the settings "
                                      "source, not the filesystem root" if fixed else "")
                                   + " (permissions).", str(path))
                        continue
                    m_rw = re.match(r"^(Read|Edit)\((.+)\)$", rule.strip())
                    home = _home_variable(m_rw.group(2)) if m_rw else None
                    if home:
                        report.add("42-permissions-rule", "WARN",
                                   f"{kind} rule '{rule}' in '{name}' names `$HOME`, which "
                                   f"{_HOME_NOT_EXPANDED}, so the rule does not apply to the home "
                                   f"directory. Write {m_rw.group(1)}({home}) (permissions).",
                                   str(path))
                        continue
                    drive = _drive_path(m_rw.group(2), root) if m_rw else None
                    if drive:
                        # NOTICE: the sources disagree. The page documents `//c/` only; the changelog says
                        # "permission rules with drive-letter paths are now correctly root-anchored" (2.1.111);
                        # one open report has a deny that blocked nothing (anthropics/claude-code#120809).
                        report.add("42-permissions-path-anchor", "NOTICE",
                                   f"{kind} rule '{rule}' in '{name}' starts with a drive letter. The form the "
                                   f"permissions page documents is {m_rw.group(1)}({drive}). The changelog says "
                                   "drive letters are read since 2.1.111, and one public report says that such a "
                                   "deny rule blocked nothing (anthropics/claude-code#120809): write the documented "
                                   "form, or test the rule (not measured here).", str(path))
                        continue
                    fixed = _absolute_path(m_rw.group(2), root, ctx, name) if m_rw else None
                    if fixed:
                        report.add("42-permissions-path-anchor", "WARN",
                                   f"{kind} rule '{rule}' in '{name}': a single leading `/` is "
                                   "\"relative to the settings source\", not the filesystem root - "
                                   f"'{m_rw.group(2)}' is looked up under {_settings_source(name)}. "
                                   f"For an absolute path write {m_rw.group(1)}({fixed}). A rule in a file passed with "
                                   "`claude --settings <file>` anchors at that file's folder instead, which this "
                                   "audit does not see (permissions, \"Where a pattern anchors\").",
                                   str(path))
                    if rule.startswith("mcp__") and "(" in rule:
                        if kind == "allow" or not MCP_PARAM_RULE_RE.fullmatch(rule):
                            report.add("42-permissions-rule", "ERROR",
                                       f"{kind} rule '{rule}' in '{name}': Claude Code skips it when it "
                                       "loads a settings file. An `mcp__` rule with parentheses works only "
                                       "in deny or ask, for one tool and one parameter: "
                                       "`mcp__server__tool(param:value)`, from 2.1.352 (permissions).",
                                       str(path))
                    # Command patterns only: `WebFetch(domain:*.example.com)` and
                    # `Agent(model:*)` use a `param:` prefix where `*` is a plain wildcard.
                    elif (_rule_tool(rule) in ("Bash", "PowerShell")
                          and re.search(r":\*\s*\S", rule.split("(", 1)[-1].rstrip(")"))):
                        report.add("42-permissions-rule", "WARN",
                                   f"{kind} rule '{rule}' in '{name}': `:*` is recognised only at "
                                   "the end of a pattern; here the colon is literal and the rule "
                                   "matches nothing it seems to (permissions).", str(path))

        _check_auto_compact_window(report, data, name, path)
        sl = data.get("statusLine")
        if isinstance(sl, dict):
            ri = sl.get("refreshInterval")
            if isinstance(ri, (int, float)) and ri < 1:
                report.add("24-settings-statusline", "ERROR",
                           f"statusLine.refreshInterval is {ri} in '{name}': the minimum is 1 "
                           "(statusline).", str(path))
            for token in hook_paths(str(sl.get("command", ""))):
                # Resolved as the hooks check does: `~/.claude/statusline.sh` is the docs' own
                # example, and an absolute path is a path - neither lives under the repository.
                outside = token.startswith(HOME_PREFIXES) or token.startswith("/")
                # `${CLAUDE_PLUGIN_ROOT}` is not set for a project's status line: left
                # unresolved on purpose, it reads as the path that does not exist.
                target = (root / token if token.startswith(HOOK_PLUGIN_ROOT_VARS)
                          else resolve_hook_path(token, root, HOOK_PROJECT_DIR_VARS))
                if target is None:
                    continue                  # a second variable: its value exists at run time only
                if not os.path.exists(target):
                    report.add("24-settings-statusline", "WARN",
                               f"statusLine command in '{name}' runs '{token}', which does not "
                               "exist" + (" on this machine" if outside else "")
                               + ": a status line that fails goes blank (statusline).",
                               str(path))
        style = data.get("outputStyle")
        if isinstance(style, str) and style:
            custom = {p.stem for d in (root / ctx.claude_dir / "output-styles",)
                      if os.path.isdir(d) for p in readable_files(dir_glob(d, "*.md"))}
            for d in (root / ctx.claude_dir / "output-styles",):
                if os.path.isdir(d):
                    for p in readable_files(dir_glob(d, "*.md")):
                        fm, _ = parse_frontmatter(p.read_text(encoding="utf-8", errors="replace"))
                        if fm and fm.get("name"):
                            custom.add(fm["name"].strip())
            # `default` in any case gives the Default style, which is what it asks for
            # (output-styles: "`default` appears in the `/output-style` list").
            if style not in BUILTIN_OUTPUT_STYLES | custom and style.lower() != "default":
                near = [x for x in BUILTIN_OUTPUT_STYLES | custom if x.lower() == style.lower()]
                if near or not custom:
                    report.add("24-settings-output-style", "WARN" if near else "NOTICE",
                               f"outputStyle '{style}' in '{name}' "
                               + (f"differs from '{near[0]}' only by case: a value that does not "
                                  "match exactly gives the Default style (output-styles)."
                                  if near else "matches no built-in or project style - fine if "
                                  "it is a user or plugin style."), str(path))


def _check_auto_compact_window(report: Report, data: dict, name: str, path: Path) -> None:
    """`autoCompactWindow` outside its documented type and range (external audit 2026-10-17, E-00).

    settings-reference: "number of tokens, at least `100000`. Claude Code caps the value at your
    model's context window" at the top level, and "a token count of `100000` or more, or `\"auto\"`"
    under `modelSettings.<model>` (read 2026-11-22; until then the page also gave `1000000` as the
    top). The page does not say what Claude Code does with a value below the floor in a settings
    file, so this is a NOTICE that says only that.
    """
    found = [("autoCompactWindow", data.get("autoCompactWindow"), False)] if "autoCompactWindow" in data else []
    ms = data.get("modelSettings")
    if isinstance(ms, dict):
        found += [(f"modelSettings.{model}.autoCompactWindow", entry["autoCompactWindow"], True)
                  for model, entry in sorted(ms.items())
                  if isinstance(entry, dict) and "autoCompactWindow" in entry]
    for key, value, auto_ok in found:
        if auto_ok and value == "auto":
            continue
        if (isinstance(value, (int, float)) and not isinstance(value, bool)
                and value >= AUTO_COMPACT_WINDOW_MIN):
            continue
        report.add("24-settings-value", "NOTICE",
                   f"'{key}: {json.dumps(value)}' in '{name}' is not what the settings reference "
                   f"documents: a number of tokens, at least {AUTO_COMPACT_WINDOW_MIN}"
                   + (", or \"auto\"" if auto_ok else "")
                   + ". The page does not say what Claude Code does with this value "
                   "(settings-reference).", str(path))


# Top-level folders of an absolute path on macOS, Linux or WSL. A rule that starts with one of
# them after a SINGLE slash almost always meant the filesystem root (permissions: "A pattern like
# `/Users/alice/file` isn't an absolute path ... Use `//Users/alice/file`").
SYSTEM_ROOTS = ("Users", "home", "opt", "tmp", "private", "var", "etc", "mnt", "srv", "root",
                "Volumes", "usr", "Library", "Applications")


def _mcp_names_needing_wildcard(root) -> dict[str, str]:
    """`mcp__<normalized name>` -> server, for the .mcp.json servers whose normalized name
    contains `__` or ends in `_`. Characters such as `.` or spaces "become `_`" (permissions)."""
    try:
        data = load_json(root / ".mcp.json")
    except (OSError, ValueError):
        return {}
    servers = data.get("mcpServers") if isinstance(data, dict) else None
    out = {}
    for srv in servers if isinstance(servers, dict) else ():
        norm = re.sub(r"[^A-Za-z0-9_-]", "_", srv)
        if "__" in norm or norm.endswith("_"):
            out[f"mcp__{norm}"] = srv
    return out


def _settings_source(name: str) -> str:
    return "~/.claude/" if name.startswith("~") else "the project root"


# The permissions page names four path forms - `//` absolute, `~/` home, `/` relative to the
# settings source, and relative - and no variable. Probe, Claude Code 2.1.295 (2026-10-09,
# `claude -p` with --settings, one run each): a deny on `Read($HOME/probe/secret.txt)` let the
# file be read, a deny on `Read(~/probe/secret.txt)` refused it.
_HOME_NOT_EXPANDED = ("is not expanded in a permission rule (a deny on Read($HOME/...) did not "
                      "block the read on Claude Code 2.1.295; `~/` is the home directory)")


def _home_variable(spec: str) -> str | None:
    """`~/<rest>` when a rule's path starts with `$HOME/` or `${HOME}/`, else None."""
    m = re.match(r"^\$(?:HOME|\{HOME\})/(.*)$", spec.strip())
    return f"~/{m.group(1)}" if m else None


# "write a deny or ask rule as `Tool(param:value)`"; "Whitespace around the colon is ignored"; "You can't match
# a tool's primary content field this way: [...] `file_path` for Read, Edit, and Write, `path` for Grep and
# Glob, `notebook_path` for NotebookEdit" (permissions, "Match by input parameter", read 2026-12-30). The name
# is not checked against the tool's fields: a misspelt one is not reported. One letter without a dash is a
# drive (`Write(D:**)`), never a parameter: none of these tools has such a field.
_PARAM_RULE_RE = re.compile(r"\s*(-[A-Za-z_]\w*|[A-Za-z_]\w+)\s*:\s*(.+)$")
_PRIMARY_PATH_PARAM = {"Write": "file_path", "NotebookEdit": "notebook_path", "Glob": "path", "Grep": "path"}


def _drive_path(spec: str, root) -> str | None:
    """`//c/<rest>` when a rule's path starts with a drive letter (`C:/`, `C:\\`), else None.

    "On Windows, paths are normalized to POSIX form before matching. `C:\\Users\\alice` becomes
    `/c/Users/alice`, so use `//c/**/.env`" (permissions, read 2026-12-30). Off Windows a folder
    may be named `C:`: when it is there, nothing is said.
    """
    m = re.match(r"^([A-Za-z]):[\\/]+(.*)$", spec.strip())
    if not m or (os.name != "nt" and os.path.isdir(root / f"{m.group(1)}:")):
        return None
    return f"//{m.group(1).lower()}/" + re.sub(r"[\\/]+", "/", m.group(2))


def _absolute_path(spec: str, root, ctx, name: str) -> str | None:
    """`//<path>` when `spec` is a single-slash path that names a system folder, else None.

    `Edit(/src/**)` in project settings is legitimate, and so is `/home/**` in a project that has
    a `home/` folder: a folder that exists under the settings source is never flagged.
    """
    m = re.match(r"^/([A-Za-z]+)(/|$)", spec)
    if not m or spec.startswith("//") or m.group(1) not in SYSTEM_ROOTS:
        return None
    if os.path.exists(root / m.group(1)):
        return None
    return "/" + spec