"""Vocabulary drift: the lists the auditor hard-codes, against the raw Claude Code docs.

    python3 .github/scripts/vocabulary_drift.py                # report; exit 1 on drift
    python3 .github/scripts/vocabulary_drift.py --json         # the same, as JSON
    python3 .github/scripts/vocabulary_drift.py --pages DIR    # read DIR/<page>.md, no network
    python3 .github/scripts/vocabulary_drift.py --markdown     # the issue section
    python3 .github/scripts/vocabulary_drift.py --attach FILE --repo OWNER/NAME [--issue-url URL]
                                                               # CI only: put FILE in an issue

Why. An auditor that enumerates what is valid drifts toward false as the harness moves:
every tool, field or setting the docs add becomes a false positive in every project that
uses it, with no change to the plugin. A date written next to a list is not a check.

Each list is read from the package as checked out
(skills/config-auditor/scripts/deadweight_audit/vocabulary) and compared with names
extracted by a fixed pattern from the RAW Markdown page (https://code.claude.com/docs/en/
<page>.md), never from a summary: a paraphrase cannot be diffed. Deterministic, standard
library only, no model and no API key.

Verdicts, per list:
  ok         the two sets are equal;
  drift      they differ (both directions are listed);
  unparsed   the page was read but the pattern found nothing: the page changed shape and
             this script must be fixed - counted as drift, it needs a maintainer;
  unchecked  the page could not be downloaded: NOT drift, nothing is known.

Exit status: 10 if any list is drift or unparsed; otherwise 3 if any is unchecked; 0.
Drift is 10, not 1, because Python exits 1 on any uncaught exception: a crash must never
be read as drift (the workflow attaches the section only on 10). --attach exits 2, and
touches no issue, when FILE is empty or is not one whole section between the markers.

Prose is read too where it has a fixed shape: the `env` variables Claude Code ignores (a
bullet list under a fixed title), the hook timeouts (one table cell), the handler types of
the events that "support only" some of them, the bounds of `autoCompactWindow`. A list the
docs do not give in any readable shape is named in NOT_COMPARED with its reason, and a test
holds that every list of the vocabulary package is either compared or named there: a list
added to the package without a decision fails the tests.
"""
from __future__ import annotations

import argparse
import http.client
import importlib
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent.parent
SCRIPTS = Path("skills") / "config-auditor" / "scripts"

sys.path.insert(0, str(HERE))
import claude_code_watch as watch  # noqa: E402  - label, body limit, gh, issue creation

DOCS = "https://code.claude.com/docs/en/{}.md"
START = "<!-- vocabulary-drift:start -->"
END = "<!-- vocabulary-drift:end -->"
STANDING_TITLE = f"{watch.TITLE_PREFIX}: documentation vocabulary"  # no version: not a range
NAMES_SHOWN = 40
EXIT_DRIFT, EXIT_UNCHECKED = 10, 3   # 1 is what a traceback exits with

# Docs Scope column -> the package list that holds the keys of that scope.
SCOPE_LISTS = {
    "Any file": "SETTINGS_KEYS_ANY",
    "User, local, or managed": "SETTINGS_KEYS_USER_LOCAL_MANAGED",
    "User": "SETTINGS_KEYS_USER",
    "User or managed": "SETTINGS_KEYS_USER_MANAGED",
    "Managed": "SETTINGS_KEYS_MANAGED",
    "Global config": "SETTINGS_KEYS_GLOBAL",
}
CMD_HTTP_MCP = frozenset({"command", "http", "mcp_tool"})


# ---------- the only network access ----------

def fetch_page(name: str) -> str:
    """One raw docs page. The docs host answers 403 to urllib's default User-Agent."""
    request = urllib.request.Request(DOCS.format(name), headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def directory_reader(directory: Path) -> Callable[[str], str]:
    """A page reader over saved pages: DIR/<page>.md. A missing file raises, as a 404 would."""
    def read(name: str) -> str:
        return (directory / f"{name}.md").read_text(encoding="utf-8")
    return read


# ---------- the package side ----------

def load_vocabulary(root: Path) -> dict[str, set[str]]:
    """Every list compared below, from the vocabulary package under `root`."""
    sys.path.insert(0, str(root / SCRIPTS))
    tools = importlib.import_module("deadweight_audit.vocabulary.tools")
    front = importlib.import_module("deadweight_audit.vocabulary.frontmatter")
    hooks = importlib.import_module("deadweight_audit.vocabulary.hooks")
    settings = importlib.import_module("deadweight_audit.vocabulary.settings")
    plugin = importlib.import_module("deadweight_audit.checks.plugin")
    agent_names = importlib.import_module("deadweight_audit.checks.agent_names")
    other_agents = importlib.import_module("deadweight_audit.checks.other_agents")
    typed = hooks.HOOK_EVENT_TYPES
    s = settings
    vocab = {
        "KNOWN_TOOLS": set(tools.KNOWN_TOOLS),
        "AGENT_KNOWN_KEYS": set(front.AGENT_KNOWN_KEYS),
        "SKILL_KNOWN_KEYS": set(front.SKILL_KNOWN_KEYS),
        "KNOWN_HOOK_EVENTS": set(hooks.KNOWN_HOOK_EVENTS),
        "KNOWN_MODEL_TIERS": set(tools.KNOWN_MODEL_TIERS),
        "SETTINGS_KNOWN_KEYS": set(settings.SETTINGS_KNOWN_KEYS),
        "HOOK_HANDLER_TYPES": set(hooks.HOOK_TYPE_FIELDS),
        "HOOK_EVENTS_ALL_TYPES": set(hooks.KNOWN_HOOK_EVENTS) - set(typed),
        "HOOK_EVENTS_CMD_HTTP_MCP": {e for e, t in typed.items() if set(t) == CMD_HTTP_MCP},
        "AGENT_PERMISSION_MODES": set(front.AGENT_PERMISSION_MODES),
        "SETTINGS_SCOPES": set(SCOPE_LISTS),
        # Lists 18 onward (0.38.0): each one dropped by a release without any ticket saying so.
        "TOOL_REMOVED": set(tools.TOOL_REMOVED),
        "SUBAGENT_REMOVED_TOOLS": set(tools.SUBAGENT_REMOVED_TOOLS),
        "KNOWN_MODEL_ALIASES": set(tools.KNOWN_MODEL_ALIASES),
        "MATCHERLESS_HOOK_EVENTS": set(hooks.MATCHERLESS_HOOK_EVENTS),
        "CONTEXT_INJECTING_HOOK_EVENTS": set(hooks.CONTEXT_INJECTING_HOOK_EVENTS),
        "HOOK_TOOL_EVENTS": set(hooks.HOOK_TOOL_EVENTS),
        "HOOK_ONFAILURE_VALUES": set(hooks.HOOK_ONFAILURE_VALUES),
        "HOOK_ONFAILURE_NO_EFFECT_EVENTS": set(hooks.HOOK_ONFAILURE_NO_EFFECT_EVENTS),
        "HOOK_EVENT_TIMEOUT": {f"default={hooks.HOOK_DEFAULT_TIMEOUT:g}"}
        | {f"{e}={t:g}" for e, t in hooks.HOOK_EVENT_TIMEOUT.items()},
        "HOOK_EVENT_TYPES_PROSE": {f"{e}={'+'.join(sorted(t))}" for e, t in typed.items()
                                   if set(t) != CMD_HTTP_MCP},
        # 0.38.0 dropped AUTO_COMPACT_WINDOW_MAX with the docs' upper bound; an older tree still has it.
        "AUTO_COMPACT_WINDOW_BOUNDS": {f"min={front.AUTO_COMPACT_WINDOW_MIN}"}
        | ({f"max={front.AUTO_COMPACT_WINDOW_MAX}"} if hasattr(front, "AUTO_COMPACT_WINDOW_MAX") else set()),
        "PLUGIN_AGENT_IGNORED_KEYS": set(front.PLUGIN_AGENT_IGNORED_KEYS),
        "SETTINGS_OBJECT_FIELDS": {f"{o}|{f}" for o, fs in s.SETTINGS_OBJECT_FIELDS.items() for f in fs},
        "SETTINGS_MAP_FIELDS": {f"{o}|{f}" for o, fs in s.SETTINGS_MAP_FIELDS.items() for f in fs},
        # The docs write a family as a prefix (`XDG_*`, names that start with `CLAUDE_AX_`).
        "ENV_IGNORED_PROJECT": set(s.ENV_IGNORED_PROJECT_NAMES)
        | {f"{p}*" for p in s.ENV_IGNORED_PROJECT_PREFIXES} | {"OTEL_EXPORTER_OTLP_*"},
        "ENV_IGNORED_PROJECT_OTLP_SUFFIXES": set(s.ENV_IGNORED_PROJECT_OTLP_SUFFIXES),
        "ENV_OFF_VALUE_SELECTORS": set(s.ENV_OFF_VALUE_SELECTORS),
        "ENV_OFF_VALUE_CONTENT": set(s.ENV_OFF_VALUE_CONTENT),
        "ENV_IGNORED_EVERYWHERE": set(s.ENV_IGNORED_EVERYWHERE),
        "BUILTIN_OUTPUT_STYLES": set(s.BUILTIN_OUTPUT_STYLES),
        "PLUGIN_PATH_FIELDS": set(plugin.PLUGIN_PATH_FIELDS),
        "BUILTIN_AGENTS": set(agent_names.BUILTIN_AGENTS),
        "CLAUDE_SLASH": set(other_agents.CLAUDE_SLASH),
    }
    for name in SCOPE_LISTS.values():
        vocab[name] = set(getattr(settings, name))
    return vocab


# Package lists with no comparison, each with the reason: the docs do not give them in a
# shape a fixed pattern can read, or they do not come from the docs at all. A test holds
# that every list of the vocabulary package (and the three lists of checks/ named above) is
# either the source of a comparison or named here.
NOT_COMPARED: dict[str, str] = {
    "TOOL_ALIASES": "the docs no longer state the alias (gone 2026-10-08); held by a measurement on 2.1.293",
    "HOOK_ONLY_TOOLS": "a matcher name the changelog gives (2.1.354) and tools-reference does not list",
    "HOOK_PLUGIN_ROOT_VARS": "two spellings of one variable, not a list the docs enumerate",
    "HOOK_PROJECT_DIR_VARS": "two spellings of one variable, not a list the docs enumerate",
    "SKILL_FRONTMATTER_IGNORED_EVENTS": "a measurement (2.1.309, 2.1.317); the docs list no restriction",
    "SETTINGS_KEYS_ALSO_FROM_FLAG": "a clause inside one key's Scope line",
    "SETTINGS_KEYS_REMOVED": "keys the docs no longer list: absent from the page by definition",
    "SETTINGS_KNOWN_KEYS_READ": "a date beside the key count, not a list of names",
    "SETTINGS_KEYS_IGNORED_WITH_WARNING": "a clause inside each key's Scope line, worded differently each time",
    "SETTINGS_KEYS_IGNORED_SILENTLY": "a clause inside each key's Scope line, worded differently each time",
    "SETTINGS_PROJECT_IGNORED_FALSE": "a clause inside each key's Scope line, worded differently each time",
    "SETTINGS_PROJECT_TURNS_OFF": "a clause inside each key's Scope line, worded differently each time",
    "PROJECT_SCOPE_IGNORED_MODES": "prose of the permission-mode pages, no list",
    "ENV_OFF_WORDS": "the docs give one example (\"an off value such as `0`\"), not a list",
    "AGENT_VALIDATED_KEYS": "the same object as AGENT_KNOWN_KEYS",
    "DOCTRINE_REFERENCE_NAMES": "generated from this plugin's references (vocabulaire-46), not from the docs",
    "DOCTRINE_CODE_TERMS": "generated from this plugin's references (vocabulaire-46), not from the docs",
}


# ---------- the docs side: one extractor per list ----------

def names(text: str, pattern: str) -> set[str]:
    return set(re.findall(pattern, text, re.M))


def table_cell(text: str, row_prefix: str, index: int) -> str:
    """Cell `index` (split on '|') of the first line starting with row_prefix, or ''."""
    line = next((raw for raw in text.splitlines() if raw.startswith(row_prefix)), "")
    cells = line.split("|")
    return cells[index] if len(cells) > index else ""


def _only_evaluated_on(cell: str) -> str:
    """The events the `if` row says it is evaluated on: "Only evaluated on tool events: `A`, `B`.
    On other events [...]" until 2026-11-22, "Only evaluated on `A`, `B`, and `C`. On other events
    [...]" on 2026-12-09. '' when neither sentence is there, so the list reads UNPARSED."""
    m = re.search(r"Only evaluated on (?:tool events: )?(.*?)\. On other events", cell, re.S)
    return m.group(1) if m else ""


def bullets_after(text: str, lead: str) -> set[str]:
    """The `* `Name`` bullets of the list that follows the paragraph starting with lead."""
    lines = text.splitlines()
    start = next((i for i, raw in enumerate(lines) if raw.startswith(lead)), None)
    found: set[str] = set()
    if start is None:
        return found
    for raw in lines[start + 1:]:
        item = re.fullmatch(r"[*-] `([A-Z][A-Za-z]+)`\s*", raw)
        if item:
            found.add(item.group(1))
        elif raw.strip() and found:
            break
        elif raw.strip():
            return set()
    return found


def settings_rows(text: str) -> dict[str, str]:
    """key -> its Scope cell (the last column of the settings-reference key table)."""
    rows: dict[str, str] = {}
    for raw in text.splitlines():
        head = re.match(r"^\| \[`([A-Za-z][A-Za-z0-9.]*)`\]", raw)
        if head:
            rows[head.group(1)] = raw.rstrip().rstrip("|").split(" | ")[-1].strip()
    return rows


def settings_aliases(text: str) -> set[str]:
    """Aliases written in prose: "you can write `extraKnownMarketplaces` as `additional...`"."""
    return {alias for raw in text.splitlines() if "you can write `" in raw
            for alias in re.findall(r"`[A-Za-z]+` as `([A-Za-z]+)`", raw)}


def model_tiers(text: str) -> set[str]:
    cell = table_cell(text, "| `model`", 3)
    found = set(re.findall(r"`([a-z]+)`", cell)) - {"model"}
    return found | {"inherit"} if found else found


def handler_types(text: str) -> set[str]:
    """The `type` row of the common hook fields, the one listing the most values."""
    best: set[str] = set()
    for raw in text.splitlines():
        if raw.startswith("| `type` | yes |"):
            values = set(re.findall(r'`"([a-z_]+)"`', raw))
            if len(values) > len(best):
                best = values
    return best


def first_column(text: str, header: str, pattern: str = r"`([A-Za-z][A-Za-z0-9_]*)`") -> dict[str, str]:
    """name -> its whole row, for the table whose header line starts with `header`.

    The tools reference holds other tables below the tool table (a WebSocket input with `url`
    and `protocols` fields): read row by row over the whole page, a lowercase name pattern
    took them for tools. `propose_skills` is the reason the pattern is not `[A-Z]...` any more.
    """
    rows: dict[str, str] = {}
    lines = text.splitlines()
    start = next((i for i, raw in enumerate(lines) if raw.startswith(header)), None)
    if start is None:
        return rows
    for raw in lines[start + 2:]:                     # skip the header and the | :- | line
        if not raw.startswith("|"):
            break
        cell = raw.split("|")[1].strip()
        m = re.match(pattern, cell) or re.match(r"\[" + pattern + r"\]", cell)
        if m:
            rows[m.group(1)] = raw
    return rows


def section(text: str, heading: str) -> str:
    """From the heading line matching `heading` (a regex) to the next heading of its level or above."""
    m = re.search(heading, text, re.M)
    if not m:
        return ""
    level = len(m.group(0)) - len(m.group(0).lstrip("#"))
    rest = text[m.end():]
    nxt = re.search(r"^#{1,%d} " % level, rest, re.M)
    return rest[:nxt.start()] if nxt else rest


def top_bullets(block: str) -> list[str]:
    """The top-level `* ` items of a block, each with its indented continuation lines."""
    items: list[str] = []
    for raw in block.splitlines():
        if raw.startswith("* "):
            items.append(raw)
        elif items and (raw.startswith(" ") or not raw.strip()):
            items[-1] += "\n" + raw
        elif items and raw.strip():
            items.append("")                        # a paragraph ends the current item
    return [i for i in items if i]


def bullet_heads(text: str, lead: str) -> set[str]:
    """First backticked name of each bullet of the list after the line containing `lead`.

    A bullet that names its condition as a depth limit is left out: the package keeps
    `Agent` off the removed list on purpose (removed only at the depth limit)."""
    lines = text.splitlines()
    start = next((i for i, raw in enumerate(lines) if lead in raw), None)
    found: set[str] = set()
    if start is None:
        return found
    for raw in lines[start + 1:]:
        m = re.match(r"\s*[*-] (?:\*\*)?\[?`([A-Za-z][A-Za-z0-9_]*)`", raw)
        if m:
            if "depth limit" not in raw:
                found.add(m.group(1))
        elif raw.strip() and found and not raw.startswith((" ", "\t")):
            break                                   # a wrapped bullet continues on an indented line
    return found


ENV_TOKEN = r"`([A-Z][A-Za-z0-9_]*(?:\(x86\))?\*?)`"


def env_items(text: str) -> tuple[str, list[str]]:
    """(the project-and-local item, the other items) of "Variables Claude Code ignores in env"."""
    block = section(text, r"^#+ Variables Claude Code ignores in `env`\s*$")
    items = top_bullets(block)
    project = next((i for i in items if "Project and local settings can't set" in i), "")
    return project, [i for i in items if i is not project]


def env_ignored_project(text: str) -> set[str]:
    """Names of the project item; `CLAUDE_AX_` and `XDG_*` as prefixes, their examples dropped."""
    project, _ = env_items(text)
    names = {n + "*" if n.endswith("_") else n for n in re.findall(ENV_TOKEN, project)}
    wild = {n[:-1] for n in names if n.endswith("*")}
    return {n for n in names if n.endswith("*") or not any(n.startswith(w) for w in wild)}


def env_otlp_suffixes(text: str) -> set[str]:
    return set(re.findall(r"`(_[A-Z][A-Z_]*)`", env_items(text)[0]))


def env_off_content(text: str) -> set[str]:
    line = next((raw for raw in env_items(text)[0].splitlines() if "Only these values still apply" in raw), "")
    return set(re.findall(ENV_TOKEN, line))


def env_off_selectors(text: str) -> set[str]:
    line = next((raw for raw in env_items(text)[0].splitlines() if "exporter selectors `" in raw), "")
    return set(re.findall(ENV_TOKEN, line))


def env_ignored_everywhere(text: str) -> set[str]:
    return {n for item in env_items(text)[1] if "ignored from every file" in item
            for n in re.findall(ENV_TOKEN, item)}


def env_family_members(text: str) -> set[str]:
    """Package names the docs cover as "the `ProgramFiles` family" without spelling them."""
    return {"ProgramFiles(x86)", "ProgramW6432"} if "the `ProgramFiles` family" in text else set()


def type_line(sec: str) -> str:
    m = re.search(r"^\* \*\*Type\*\*: (.*)$", sec, re.M)
    return m.group(1) if m else ""


def object_fields(text: str) -> set[str]:
    """`object|field` for every key whose Type line reads "object with ..." (closed objects),
    plus the first segment of its dotted rows in the key table (`worktree.location`)."""
    found: set[str] = set()
    rows = settings_rows(text)
    for m in re.finditer(r"^### `([A-Za-z.]+)`\s*$", text, re.M):
        obj = m.group(1)
        line = type_line(section(text[m.start():], r"^### .*$"))
        if not line.startswith("object with"):
            continue
        fields = set(re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)`", line)) - {"true", "false", "null"}
        fields |= {k[len(obj) + 1:].split(".")[0] for k in rows if k.startswith(obj + ".")}
        found |= {f"{obj}|{f}" for f in fields}
    return found


def map_fields(text: str) -> set[str]:
    """`object|field` for keys mapping a free name "to an object with any of these fields"."""
    found: set[str] = set()
    for m in re.finditer(r"^### `([A-Za-z.]+)`\s*$", text, re.M):
        sec = section(text[m.start():], r"^### .*$")
        if "to an object with any of these fields" not in type_line(sec):
            continue
        found |= {f"{m.group(1)}|{f}" for f in bullet_heads(sec, "to an object with any of these fields")}
    return found


def bounds(snippet: str) -> set[str]:
    """`min=`/`max=` of a token count written "from `a` to `b`", "at least `a`" or "`a` or more",
    and a maximum written "at most `b`" or "up to `b`"."""
    m = re.search(r"from `(\d+)` to `(\d+)`", snippet)
    if m:
        return {f"min={m.group(1)}", f"max={m.group(2)}"}
    found: set[str] = set()
    m = re.search(r"at least `(\d+)`|`(\d+)` or more", snippet)
    if m:
        found.add(f"min={m.group(1) or m.group(2)}")
    m = re.search(r"(?:at most|up to) `(\d+)`", snippet)
    if m:
        found.add(f"max={m.group(1)}")
    return found


def hook_timeouts(text: str) -> set[str]:
    """`Event=seconds` from the `timeout` row of the common fields, and `default=`."""
    cell = table_cell(text, "| `timeout` |", 3)
    found: set[str] = set()
    m = re.search(r"Defaults: (\d+) for `command`", cell)
    if m:
        found.add(f"default={m.group(1)}")
    lowered = cell.split("default to ", 1)[1].split(". ", 1)[0] if "default to " in cell else ""
    for part in re.split(r",? and to ", lowered):
        n = re.match(r"(\d+(?:\.\d+)?) on ", part)
        if n:
            found |= {f"{e}={float(n.group(1)):g}" for e in re.findall(r"`([A-Z][A-Za-z]+)`", part)}
    found |= {f"{e}={float(s):g}" for e, s in
              re.findall(r"`([A-Z][A-Za-z]+)`\]?(?:\([^)]*\))? hooks share a ([\d.]+)-second budget", cell)}
    return found | _timeouts_section(text)


def _timeouts_section(text: str) -> set[str]:
    """The same values from the "Timeouts" section the page has had since 2026-12 (the `timeout`
    row now only points to it): "**Command, HTTP, and MCP tool hooks**: 600 seconds", then
    "* [`A`](#a) and [`B`](#b): 30 seconds" under "These events have their own defaults", then
    "[`SessionEnd`](#x): hooks share a 1.5-second budget"."""
    block = section(text, r"^#### Timeouts\s*$")
    found: set[str] = set()
    own = block.split("own defaults", 1)[1] if "own defaults" in block else ""
    for seconds in re.findall(r"^\* \*\*Command[^:\n]*\*\*: ([\d.]+) seconds?\b", block, re.M):
        found.add(f"default={float(seconds):g}")
    # Only the bullets after "These events have their own defaults", and not a bold hook-type
    # bullet that happens to name an event; a trailing remark ("10 seconds, unless async") still reads.
    for head, seconds in re.findall(r"^\* (?!\*\*)(.+?): ([\d.]+) seconds?\b", own, re.M):
        found |= {f"{e}={float(seconds):g}" for e in re.findall(r"`([A-Z][A-Za-z]+)`", head)}
    found |= {f"{e}={float(s):g}" for e, s in
              re.findall(r"`([A-Z][A-Za-z]+)`\]?(?:\([^)]*\))?:? hooks share a ([\d.]+)-second budget", block)}
    return found


def hook_types_prose(text: str) -> set[str]:
    """`Event=type+type` from sentences "`Event` supports [only] `a`, `b`, and `c` hooks"."""
    found: set[str] = set()
    for event, types in re.findall(r"`([A-Z][A-Za-z]+)` supports (?:only )?((?:`[a-z_]+`(?:,? and |, )?)+) hooks", text):
        found.add(f"{event}={'+'.join(sorted(re.findall(r'`([a-z_]+)`', types)))}")
    # The page also says it as a bullet, "* **`Setup`**: only `command` hooks" (2026-12).
    for event, types in re.findall(r"^\* \*\*`([A-Z][A-Za-z]+)`\*\*: only ((?:`[a-z_]+`(?:,? and |, )?)+) hooks",
                                  text, re.M):
        found.add(f"{event}={'+'.join(sorted(re.findall(r'`([a-z_]+)`', types)))}")
    return found


def bold_names(text: str, marker: str) -> set[str]:
    """Backticked names inside the bold lead of the bullet that contains `marker`."""
    line = next((raw for raw in text.splitlines() if raw.startswith("* **") and marker in raw), "")
    lead = line.split("**")[1] if line.count("**") >= 2 else ""
    return set(re.findall(r"`([A-Z][A-Za-z]+)`", lead))


def model_aliases(text: str) -> set[str]:
    """The alias table of model-config, `[1m]` forms folded, `default` ("Not itself a model alias") out."""
    rows = first_column(text, "| Model alias", r"\*\*`([a-z]+)(?:\[1m\])?`\*\*")
    return {a for a, row in rows.items() if "Not itself a model alias" not in row}


def output_styles(text: str) -> set[str]:
    return set(re.findall(r"^### ([A-Z][A-Za-z]+)\s*$", section(text, r"^## Built-in output styles\s*$"), re.M))


def plugin_path_fields(text: str) -> set[str]:
    """Manifest fields whose Type cell starts with "Path", less those the page says are not
    component paths ("`experimental.evals` isn't a component path, so the rules in this section
    don't cover it", read 2026-11-22): the path rules the package checks do not apply to them."""
    rows = first_column(text, "| Field | Type |", r"`([A-Za-z$][A-Za-z.]*)`")
    exempt = set(re.findall(r"`([A-Za-z.]+)` isn't a component path", text))
    return {n for n, row in rows.items() if row.split("|")[2].strip().startswith("Path")} - exempt


def legacy_plugin_keys(text: str) -> set[str]:
    """Top-level keys the manifest still loads with a warning: "A top-level `themes` key still loads"."""
    return set(re.findall(r"A top-level `([a-z]+)` key still loads", text))


def builtin_agents(text: str) -> set[str]:
    """Tab labels and the "Other" table of § Built-in subagents, in the case the page writes the name."""
    sec = section(text, r"^## Built-in subagents\s*$")
    names = {label.lower() if f"`{label.lower()}` subagent" in text else label
             for label in re.findall(r"^> \[tab\] (\S+)\s*$", sec, re.M) if label != "Other"}
    rows = first_column("\n".join(raw[2:] for raw in sec.splitlines() if raw.startswith("> |")),
                        "| Agent |", r"([a-z][a-z-]*)")
    return names | set(rows)


def slash_commands(text: str) -> set[str]:
    return set(re.findall(r"^\| `/([a-z][a-z-]*)", text, re.M))


def scope_extractor(label: str) -> Callable[[str], set[str] | None]:
    """Keys of one scope; None when the key table itself is gone (unparsed)."""
    def extract(text: str) -> set[str] | None:
        rows = settings_rows(text)
        return {key for key, scope in rows.items() if scope == label} if rows else None
    return extract


@dataclass(frozen=True)
class Comparison:
    name: str
    page: str
    extract: Callable[[str], set[str] | None]   # None or an empty set: unparsed
    drop_from_ours: Callable[[str], set[str]] | None = None   # package names this table omits
    note: str = ""
    may_be_empty: bool = False  # an empty set is a verdict (a scope the docs no longer use)
    key: str = ""               # the vocabulary entry, when two pages are read against one list
    sources: tuple[str, ...] = ()   # package constants this comparison covers, beyond `name`
    subset: bool = False        # the package keeps a chosen part of the docs' list: only extras count
    ours_groups_only: bool = False  # `group|name` items: compare only the groups the package lists

    @property
    def vocab_key(self) -> str:
        return self.key or self.name


COMPARISONS: tuple[Comparison, ...] = (
    # The six of the maintainer's derive.py, with the same patterns.
    Comparison("KNOWN_TOOLS", "tools-reference", lambda t: set(first_column(t, "| Tool |")),
               note="first column of the table under `| Tool |`, any case (`propose_skills`)"),
    Comparison("AGENT_KNOWN_KEYS", "sub-agents",
               lambda t: names(t, r"^\| `([a-zA-Z]+)`(?:\.[a-zA-Z]+)? +\| (?:Yes|No) ")),
    Comparison("SKILL_KNOWN_KEYS", "skills",
               lambda t: names(t, r"^\| `([a-z_-]+)` +\| (?:Yes|No|Recommended) ")),
    Comparison("KNOWN_HOOK_EVENTS", "hooks",
               lambda t: names(t, r"^### ([A-Z][A-Za-z]+)\s*$")
               & set(re.findall(r"`([A-Z][A-Za-z]+)`", t))),
    Comparison("KNOWN_MODEL_TIERS", "sub-agents", model_tiers,
               note="the `model` row of the frontmatter table, plus `inherit`"),
    Comparison("SETTINGS_KNOWN_KEYS", "settings-reference",
               lambda t: names(t, r"^\| \[`([A-Za-z][A-Za-z0-9.]*)`\]") | settings_aliases(t),
               note="the key table plus the aliases written in prose"),
    # Not in derive.py: lists the docs give as a table row or a bullet list.
    Comparison("HOOK_HANDLER_TYPES", "hooks", handler_types, sources=("HOOK_TYPE_FIELDS",),
               note="the `type` row of the common hook fields; package: HOOK_TYPE_FIELDS"),
    Comparison("HOOK_EVENTS_ALL_TYPES", "hooks",
               lambda t: bullets_after(t, "Events that support all five hook types"),
               note="package: events absent from HOOK_EVENT_TYPES"),
    Comparison("HOOK_EVENTS_CMD_HTTP_MCP", "hooks",
               lambda t: bullets_after(t, "Events that support `command`, `http`, and "
                                          "`mcp_tool` hooks but not"),
               note="package: HOOK_EVENT_TYPES entries equal to command, http, mcp_tool"),
    Comparison("AGENT_PERMISSION_MODES", "sub-agents",
               lambda t: set(re.findall(r"`([A-Za-z]+)`", table_cell(t, "| `permissionMode`", 3)))
               - {"permissionMode"},
               note="the `permissionMode` row of the frontmatter table"),
    Comparison("SETTINGS_SCOPES", "settings-reference",
               lambda t: set(settings_rows(t).values()),
               note="the Scope values of the key table; package: the lists this script maps"),
    *(Comparison(list_name, "settings-reference", scope_extractor(label),
                 drop_from_ours=settings_aliases, may_be_empty=True,
                 note=f"keys whose Scope is \"{label}\"; prose aliases left out")
      for label, list_name in SCOPE_LISTS.items()),
    # 0.38.0: lists that had no detector, and drifted without a ticket saying so.
    Comparison("TOOL_REMOVED", "tools-reference",
               lambda t: {n for n, row in first_column(t, "| Tool |").items()
                          if row.split("|")[2].strip().startswith("Removed in v")},
               note="tool rows whose description starts \"Removed in v\""),
    Comparison("SUBAGENT_REMOVED_TOOLS", "sub-agents",
               lambda t: bullet_heads(t, "The first filter removes these tools"),
               note="the first filter's bullets; `Agent` (depth limit only) left out"),
    Comparison("KNOWN_MODEL_ALIASES", "model-config", model_aliases,
               drop_from_ours=lambda t: {"inherit"},
               note="the alias table, `[1m]` folded; `inherit` is a sub-agents value"),
    Comparison("MATCHERLESS_HOOK_EVENTS", "hooks",
               lambda t: {e for raw in t.splitlines() if raw.startswith("| `")
                          and raw.split("|")[2].strip() == "no matcher support"
                          for e in re.findall(r"`([A-Z][A-Za-z]+)`", raw.split("|")[1])},
               note="matcher table rows reading \"no matcher support\""),
    Comparison("CONTEXT_INJECTING_HOOK_EVENTS", "hooks",
               lambda t: bold_names(t, "adds plain-text stdout as context"),
               note="the bullet whose events add plain-text stdout as context"),
    Comparison("HOOK_TOOL_EVENTS", "hooks",
               lambda t: set(re.findall(r"`([A-Z][A-Za-z]+)`", _only_evaluated_on(table_cell(t, "| `if` |", 3)))),
               note="the tool events of the `if` row of the common fields"),
    Comparison("HOOK_ONFAILURE_VALUES", "hooks",
               lambda t: set(re.findall(r'`"([a-z]+)"`', table_cell(t, "| `onFailure` |", 3))),
               note="the quoted values of the first `onFailure` row"),
    Comparison("HOOK_ONFAILURE_NO_EFFECT_EVENTS", "hooks",
               lambda t: bold_names(t, "exit code 2 on these events sends Claude back"),
               note="the events of \"The field has no effect on these hooks\""),
    Comparison("HOOK_EVENT_TIMEOUT", "hooks", hook_timeouts, sources=("HOOK_DEFAULT_TIMEOUT",),
               note="the `timeout` row and the \"Timeouts\" section: the default, the lowered defaults, the SessionEnd budget"),
    Comparison("HOOK_EVENT_TYPES_PROSE", "hooks", hook_types_prose, sources=("HOOK_EVENT_TYPES",),
               note="\"`Event` supports [only] ... hooks\" or the bullet \"**`Event`**: only ... hooks\"; package: HOOK_EVENT_TYPES entries "
                    "other than command, http, mcp_tool"),
    Comparison("AUTO_COMPACT_WINDOW_SETTINGS", "settings-reference",
               lambda t: bounds(type_line(section(t, r"^### `autoCompactWindow`\s*$"))),
               key="AUTO_COMPACT_WINDOW_BOUNDS",
               sources=("AUTO_COMPACT_WINDOW_MIN",),
               note="bounds in the Type line of `autoCompactWindow`"),
    Comparison("AUTO_COMPACT_WINDOW_AGENT", "sub-agents",
               lambda t: bounds(table_cell(t, "| `autoCompactWindow`", 3)),
               key="AUTO_COMPACT_WINDOW_BOUNDS",
               sources=("AUTO_COMPACT_WINDOW_MIN",),
               note="bounds in the `autoCompactWindow` row of the frontmatter table"),
    Comparison("SETTINGS_OBJECT_FIELDS", "settings-reference", object_fields, ours_groups_only=True,
               note="the backticked fields of each \"object with\" Type line, plus dotted rows; "
                    "only the objects the package lists (others are not validated, not drift)"),
    Comparison("SETTINGS_MAP_FIELDS", "settings-reference", map_fields, ours_groups_only=True,
               note="the bullets under \"to an object with any of these fields\""),
    Comparison("ENV_IGNORED_PROJECT", "settings-reference", env_ignored_project,
               drop_from_ours=env_family_members,
               sources=("ENV_IGNORED_PROJECT_NAMES", "ENV_IGNORED_PROJECT_PREFIXES"),
               note="the project-and-local bullet of \"Variables Claude Code ignores in env\"; "
                    "a prefix as `NAME_*`; the unspelt `ProgramFiles` family left out"),
    Comparison("ENV_IGNORED_PROJECT_OTLP_SUFFIXES", "settings-reference", env_otlp_suffixes,
               note="the `_SUFFIX` names of the same bullet"),
    Comparison("ENV_OFF_VALUE_SELECTORS", "settings-reference", env_off_selectors,
               note="the exporter selectors of the same bullet"),
    Comparison("ENV_OFF_VALUE_CONTENT", "settings-reference", env_off_content,
               note="the names of \"Only these values still apply\""),
    Comparison("ENV_IGNORED_EVERYWHERE", "settings-reference", env_ignored_everywhere,
               note="the bullets that say \"ignored from every file\""),
    Comparison("PLUGIN_AGENT_IGNORED_KEYS", "plugins/components",
               lambda t: set(re.findall(r"`([A-Za-z]+)`", next(
                   (raw for raw in t.splitlines() if raw.startswith("* **Ignored fields**:")), "")
                   .split(". ", 1)[0])),
               note="the \"Ignored fields\" bullet of a plugin agent's frontmatter"),
    Comparison("BUILTIN_OUTPUT_STYLES", "output-styles", output_styles,
               note="the headings of \"Built-in output styles\""),
    Comparison("PLUGIN_PATH_FIELDS", "plugins/manifest-reference", plugin_path_fields,
               drop_from_ours=legacy_plugin_keys,
               note="manifest fields of type Path (checks/plugin.py); top-level keys that "
                    "\"still load\" with a warning left out"),
    Comparison("BUILTIN_AGENTS", "sub-agents", builtin_agents,
               note="the tabs and the helper table of \"Built-in subagents\" (checks/agent_names.py)"),
    Comparison("CLAUDE_SLASH", "commands", slash_commands, subset=True,
               note="a chosen part of the command table (checks/other_agents.py): only a name "
                    "the table no longer has counts"),
)


# ---------- comparing ----------

@dataclass
class Result:
    name: str
    page: str
    verdict: str                      # ok | drift | unparsed | unchecked
    docs: int = 0
    ours: int = 0
    missing: list[str] = field(default_factory=list)   # in the docs, not in the package
    extra: list[str] = field(default_factory=list)     # in the package, not in the docs
    error: str = ""
    note: str = ""


def describe(error: BaseException) -> str:
    code = getattr(error, "code", None)
    return (type(error).__name__ + (f" {code}" if code else "") + f": {error}")[:200]


def compare(read: Callable[[str], str], vocab: dict[str, set[str]],
            comparisons: tuple[Comparison, ...] = COMPARISONS) -> list[Result]:
    pages: dict[str, str | BaseException] = {}
    results: list[Result] = []
    for comp in comparisons:
        if comp.page not in pages:
            try:
                pages[comp.page] = read(comp.page)
            except (urllib.error.URLError, OSError, UnicodeDecodeError, ValueError,
                    http.client.HTTPException) as error:   # IncompleteRead: a partial download
                pages[comp.page] = error
        text = pages[comp.page]
        ours = set(vocab.get(comp.vocab_key, set()))
        if isinstance(text, BaseException):
            results.append(Result(comp.name, comp.page, "unchecked", ours=len(ours),
                                  error=describe(text), note=comp.note))
            continue
        if comp.drop_from_ours:
            ours -= comp.drop_from_ours(text)
        doc = comp.extract(text)
        if doc is None or (not doc and not comp.may_be_empty):
            results.append(Result(comp.name, comp.page, "unparsed", ours=len(ours),
                                  note=comp.note))
            continue
        if comp.ours_groups_only:
            groups = {n.split("|", 1)[0] for n in ours}
            doc = {n for n in doc if n.split("|", 1)[0] in groups}
        missing, extra = sorted(doc - ours), sorted(ours - doc)
        if comp.subset:
            missing = []
        results.append(Result(comp.name, comp.page, "drift" if missing or extra else "ok",
                              docs=len(doc), ours=len(ours), missing=missing, extra=extra,
                              note=comp.note))
    return results


def exit_code(results: list[Result]) -> int:
    if any(r.verdict in ("drift", "unparsed") for r in results):
        return EXIT_DRIFT
    if any(r.verdict == "unchecked" for r in results):
        return EXIT_UNCHECKED
    return 0


# ---------- output ----------

def shown(items: list[str]) -> str:
    head = ", ".join(items[:NAMES_SHOWN])
    return head + (f" (+{len(items) - NAMES_SHOWN} more)" if len(items) > NAMES_SHOWN else "")


def render_text(results: list[Result]) -> str:
    out: list[str] = []
    for r in results:
        if r.verdict == "ok":
            out.append(f"  ok        {r.name:34} {r.docs}")
        elif r.verdict == "drift":
            out.append(f"  DRIFT     {r.name:34} docs {r.docs}, package {r.ours}")
            if r.missing:
                out.append(f"            in the docs, not in the package: {shown(r.missing)}")
            if r.extra:
                out.append(f"            in the package, not in the docs: {shown(r.extra)}")
        elif r.verdict == "unparsed":
            out.append(f"  UNPARSED  {r.name:34} nothing extracted from {r.page}.md - "
                       "the page changed shape; fix the pattern")
        else:
            out.append(f"  UNCHECKED {r.name:34} could not read {r.page}.md ({r.error})")
    drift = sum(r.verdict in ("drift", "unparsed") for r in results)
    unchecked = sum(r.verdict == "unchecked" for r in results)
    out += ["", f"{drift} list(s) out of step with the docs, {unchecked} could not be checked, "
            f"{len(results)} compared."]
    return "\n".join(out)


def render_markdown(results: list[Result]) -> str:
    bad = [r for r in results if r.verdict in ("drift", "unparsed")]
    unchecked = [r for r in results if r.verdict == "unchecked"]
    out = [START, f"## Vocabulary out of step with the documentation ({len(bad)} of "
           f"{len(results)} lists)", "",
           "Generated by `.github/scripts/vocabulary_drift.py`, without a model: the lists of "
           "`skills/config-auditor/scripts/deadweight_audit/vocabulary` against names extracted "
           "from the raw docs pages. Each item is a lead to check, not a finding.", ""]
    for r in bad:
        if r.verdict == "unparsed":
            out.append(f"- [ ] `{r.name}` ({r.page}): nothing extracted - the page changed "
                       "shape, the pattern needs fixing.")
            continue
        line = f"- [ ] `{r.name}` ({r.page}): docs {r.docs}, package {r.ours}."
        if r.missing:
            line += " In the docs, not in the package: " + shown([f"`{n}`" for n in r.missing]) + "."
        if r.extra:
            line += " In the package, not in the docs: " + shown([f"`{n}`" for n in r.extra]) + "."
        out.append(watch.neutralise(line))   # no length cut: shown() bounds the names
    if not bad:
        out.append("None.")
    if unchecked:
        out += ["", "Could not be checked (page not downloaded - not drift): "
                + ", ".join(f"`{r.name}` ({r.page})" for r in unchecked) + "."]
    ok = [r.name for r in results if r.verdict == "ok"]
    if ok:
        out += ["", "In step: " + ", ".join(f"`{n}`" for n in ok) + "."]
    out += ["", END]
    return "\n".join(out)


def as_json(results: list[Result]) -> str:
    return json.dumps({"exit": exit_code(results), "results": [r.__dict__ for r in results]},
                      indent=1)


# ---------- the issue (CI only) ----------

def merge_section(body: str, section: str) -> str:
    """Replace a previous section, or append one; keep the body under GitHub's limit."""
    if START in body and END in body:
        before, rest = body.split(START, 1)
        body = before.rstrip() + "\n\n" + rest.split(END, 1)[1].lstrip()
    room = watch.BODY_LIMIT - len(body) - 4
    if len(section) > room:
        cut = section.rfind("\n", 0, max(room - 120, 0))
        section = (section[:cut] + "\n\n_(truncated: run the script locally for the full list)_\n"
                   + END) if cut > 0 else ""
    return body.rstrip() + ("\n\n" + section + "\n" if section else "\n")


def find_standing_issue(repo: str) -> str:
    issues = json.loads(watch.gh("issue", "list", "--repo", repo, "--label", watch.LABEL,
                                 "--state", "open", "--limit", "200", "--json", "title,url"))
    return next((i["url"] for i in issues if i.get("title") == STANDING_TITLE), "")


def valid_section(section: str) -> bool:
    """One whole --markdown output: starts with START, ends with END, something between."""
    text = section.strip()
    return (text.startswith(START) and text.endswith(END) and text.count(START) == 1
            and text.count(END) == 1 and len(text) > len(START) + len(END) + 1)


def attach(section: str, repo: str, issue_url: str) -> str:
    """Put the section in the watch's issue, or in the one standing vocabulary issue."""
    if not valid_section(section):
        raise ValueError("not a vocabulary section: empty, or markers missing")
    target = issue_url or find_standing_issue(repo)
    if not target:
        url = watch.create_issue(repo, STANDING_TITLE, merge_section("", section))
        watch.write_output(drift_issue_url=url)
        return url
    body = json.loads(watch.gh("issue", "view", target, "--repo", repo, "--json", "body"))["body"]
    subprocess.run(["gh", "issue", "edit", target, "--repo", repo, "--body-file", "-"],
                   input=merge_section(body or "", section), capture_output=True, text=True,
                   check=True)
    watch.write_output(drift_issue_url=target)
    return target


# ---------- main ----------

def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("--root", type=Path, default=PLUGIN, help="plugin root (default: this checkout)")
    p.add_argument("--pages", type=Path, help="read saved pages DIR/<page>.md instead of fetching")
    out = p.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help="print the results as JSON")
    out.add_argument("--markdown", action="store_true", help="print the issue section")
    p.add_argument("--attach", type=Path, metavar="FILE",
                   help="CI only: put FILE (a --markdown output) in an issue, then exit")
    p.add_argument("--repo", default="", help="owner/name for --attach")
    p.add_argument("--issue-url", default="",
                   help="the watch's issue for this run; empty: the standing vocabulary issue")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.attach:
        if not args.repo:
            print("--attach needs --repo", file=sys.stderr)
            return 2
        section = args.attach.read_text(encoding="utf-8") if args.attach.is_file() else ""
        if not valid_section(section):
            print(f"::error::--attach: {args.attach} is empty or not one vocabulary section; "
                  "no issue was touched")
            return 2
        print(attach(section, args.repo, args.issue_url))
        return 0
    read = directory_reader(args.pages) if args.pages else fetch_page
    results = compare(read, load_vocabulary(args.root))
    if args.json:
        print(as_json(results))
    elif args.markdown:
        print(render_markdown(results))
    else:
        print(render_text(results))
    return exit_code(results)


if __name__ == "__main__":
    sys.exit(main())
