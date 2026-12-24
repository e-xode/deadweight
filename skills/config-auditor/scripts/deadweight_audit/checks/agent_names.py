"""44-plugin-agent-bare-name: a plugin asks for its own agent by the name Claude Code does not register."""
from __future__ import annotations

import re

from ..context import AuditContext
from ..parsing.frontmatter import parse_frontmatter
from ..parsing.shapes import as_dict, load_json, read_lenient
from ..repo import config_walk, dir_glob, readable_files
from ..report import Report

# sub-agents, Built-in subagents (read 2026-11-22: `web-fetch` joined the "Other" table).
BUILTIN_AGENTS = frozenset({"general-purpose", "Explore", "Plan", "statusline-setup", "claude",
                            "claude-code-guide", "web-fetch"})
# `subagent_type: x`, `subagent_type: "x"`, `"subagent_type": "x"`, `subagent_type=x`.
_ASK_RE = re.compile(r"""subagent_type["'`]?\s*[:=]\s*["'`]?([A-Za-z0-9_.:-]+)""")
TESTED = "2.1.317"


def check_plugin_agent_bare_name(ctx: AuditContext, report: Report) -> None:
    """Measured, Claude Code 2.1.309 (`--plugin-dir`, 2026-10-23): `subagent_type: "security-auditor"`
    answers "Agent type 'security-auditor' not found" and lists `<plugin>:security-auditor`.
    `claude --agent <bare>` is the documented exception and is not read here."""
    root = ctx.root
    try:
        manifest = load_json(root / ".claude-plugin" / "plugin.json")
        plugin = as_dict(manifest).get("name")
    except (OSError, ValueError):
        return
    if not isinstance(plugin, str) or not plugin:
        return
    agents_dir = root / ctx.agents_dir
    expected: dict[str, str] = {}
    for p in readable_files(config_walk(agents_dir, "*.md")):
        try:
            fm, _ = parse_frontmatter(read_lenient(p, "utf-8-sig"))
        except (OSError, UnicodeDecodeError):
            continue
        name = (fm or {}).get("name") or p.stem
        parts = list(p.relative_to(agents_dir).parent.parts)
        expected[name] = ":".join([plugin, *parts, name])
    if not expected:
        return
    files = []
    files += readable_files(config_walk((root / "commands"), "*.md"))
    files += readable_files(dir_glob(root / ctx.skills_dir, "*/SKILL.md"))
    files += readable_files(config_walk(agents_dir, "*.md"))
    for p in files:
        try:
            text = read_lenient(p, "utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        seen: set[str] = set()
        for m in _ASK_RE.finditer(text):
            bare = m.group(1).rstrip(".:-")   # a sentence-ending period is not part of the name
            if ":" in bare or bare in BUILTIN_AGENTS or bare not in expected or bare in seen:
                continue
            seen.add(bare)
            report.add("44-plugin-agent-bare-name", "NOTICE",
                       f"'{p.relative_to(root)}' asks for subagent_type '{bare}', an agent this plugin "
                       f"ships: Claude Code {TESTED} registers it as '{expected[bare]}' and answers the "
                       f"bare name with \"Agent type '{bare}' not found\" when the tool is called as written; "
                       "in 9 of 9 command runs (Haiku and Sonnet) the model used the scoped name from its "
                       "first call, so a failed call is possible but was not seen there. "
                       "Write the scoped name (`claude --agent <name>` is the one place the bare name works).", str(p))
