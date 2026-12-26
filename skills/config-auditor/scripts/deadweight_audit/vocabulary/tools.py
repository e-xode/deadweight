"""Tool names, their aliases, and model tiers."""
from __future__ import annotations

import re


# Vocabulary lists are the fastest-rotting part of an auditor: every tool, model
# or field the harness adds becomes a false positive in every project, with no
# change to this plugin. Each list names its source page; `derive.py` on the
# maintainer side compares them to the live docs before a release.
# Source: code.claude.com/docs/en/tools-reference, read 2026-09-23 (46 names); 53 names read
# 2026-11-22: ListPlugins, ListSkills, SearchPlugins, SearchSkills, SuggestPluginInstall and
# SuggestSkills ("Available in the same sessions as `ListPlugins`": a cloud session or the
# desktop app), REPL ("Runs the JavaScript that Claude writes in Code Mode. Available only when
# Code Mode is on", tools-reference, read 2026-12-09), and propose_skills ("Available in some cloud sessions"). A name the table lists is
# not a typo, whatever session it runs in. The table still lists TaskOutput, as "Removed in
# v2.1.277" (2026-10-17): it stays a name the docs know, and every check that grants or approves
# through it reads TOOL_REMOVED first.
# 2026-12-22 (tools-reference): CodeHost (comments and checks on GitLab or Azure DevOps, available
# during a /ship or /steward watch on GitLab, Bitbucket or Azure DevOps), McpEvents and ReadNotifications (MCP events, cloud and Remote Control
# sessions), and ListConnectors, SearchMcpRegistry and SuggestConnectors ("Cloud sessions only").
KNOWN_TOOLS = {
    "Agent", "Artifact", "AskUserQuestion", "Bash", "CronCreate", "CronDelete", "CronList",
    "CodeHost", "Edit", "EndConversation", "EnterPlanMode", "EnterWorktree", "ExitPlanMode",
    "ExitWorktree", "Glob", "Grep", "ListAgents", "ListConnectors", "ListMcpResourcesTool",
    "ListPlugins", "ListSkills", "LSP", "McpEvents", "Monitor", "NotebookEdit", "PowerShell",
    "propose_skills", "PushNotification", "Read", "ReadMcpResourceTool", "ReadNotifications",
    "RemoteTrigger", "REPL", "ReportFindings", "ScheduleWakeup", "SearchMcpRegistry",
    "SearchPlugins", "SearchSkills", "SendFeedback", "SendMessage", "SendUserFile",
    "ShareOnboardingGuide", "Skill", "SubagentHandback", "SuggestConnectors",
    "SuggestPluginInstall", "SuggestSkills", "TaskCreate",
    "TaskGet", "TaskList", "TaskOutput", "TaskStop", "TaskUpdate", "TodoWrite", "ToolSearch",
    "WaitForMcpServers", "WebFetch", "WebSearch", "Workflow", "Write",
}


# Renamed tools that still resolve. The sub-agents page said: "In version 2.1.63, the Task tool
# was renamed to Agent. Existing `Task(...)` references ... still work as aliases." The sentence
# is gone from the documentation (read 2026-10-08); the alias still works - tested on 2.1.293:
# a `deny: ["Task"]` rule removes the Agent tool, as `deny: ["Agent"]` does, and no rule leaves it.
TOOL_ALIASES = {"Task": "Agent"}


# Tools Claude Code has removed: the name resolves to nothing. tools-reference, read
# 2026-10-17: "TaskOutput | Removed in v2.1.277 ... Claude reads a background task's output
# file with `Read` instead". Tested on 2.1.302 (claude -p, Haiku): an agent with
# `tools: TaskOutput` is refused ("would be spawned with zero tools ... unrecognized
# [TaskOutput]"), one with `tools: Read, TaskOutput` runs with Read alone. The permissions
# page exempts these names from the startup warning on deny and ask rules.
TOOL_REMOVED = {"TaskOutput": ("2.1.277", "Claude reads a background task's output file with Read instead")}


# Source: code.claude.com/docs/en/sub-agents, `model` field, read 2026-09-23.
KNOWN_MODEL_TIERS = {"haiku", "sonnet", "opus", "fable", "inherit"}

# The same field "Accepts the same values as the `--model` flag" (sub-agents), and
# model-config lists more aliases than the five above: `best`, `opusplan`, and the
# `[1m]` forms (read 2026-10-08). `default` was left out while model-config called it "Not
# itself a model alias"; the table of 2026-12-09 no longer says it ("With the `--model` flag or
# `/model` command, reverts to the runtime default for your account") and the page lists it with
# `inherit`, `opusplan` and `haiku` as values to set, so it is a known value. Provider names are open-ended - a Bedrock inference profile
# ARN, a Foundry deployment name, a Vertex version name - so a value outside this
# vocabulary is not proven wrong.
KNOWN_MODEL_ALIASES = KNOWN_MODEL_TIERS | {"best", "default", "opusplan"}


def is_documented_model(value: str) -> bool:
    """An alias (with an optional `[1m]`), an Anthropic model id, or a Bedrock ARN.

    `[1m]` goes "with model aliases or full model names" (model-config); `inherit` is
    neither, it names the main conversation's model (sub-agents). `claude-` counts as the
    start of an id or of a provider segment (`us.anthropic.claude-...`, `.../claude-...`),
    not anywhere: `my-claude-x` matched before (audit 3, g3-02). In any casing: model-config
    reads the `claude-` prefix "in any casing" (external audit 4, te-00).
    """
    v = value.strip()
    one_m = v.lower().endswith("[1m]")
    base = v[:-4] if one_m else v
    if base in KNOWN_MODEL_ALIASES:
        return not (one_m and base == "inherit")
    return bool(re.search(r"(^|[./:])claude-", v, re.IGNORECASE)) or v.startswith("arn:aws:bedrock:")


# Removed from every subagent "even when listed in the `tools` field" (sub-agents,
# read 2026-10-08; `propose_skills` added to the list by 2026-11-22). ExitPlanMode stays when the
# subagent's permissionMode is `plan`; Agent is removed only at the depth limit, so it is not
# listed here. `CodeHost` joined the list by 2026-12-22 (sub-agents).
SUBAGENT_REMOVED_TOOLS = {"AskUserQuestion", "CodeHost", "EndConversation", "EnterPlanMode", "ExitPlanMode",
                          "propose_skills", "ScheduleWakeup", "WaitForMcpServers", "Workflow"}


def is_known_tool(entry: str) -> bool:
    """Accept a bare tool, a parameterised `Tool(...)` form, `mcp__*`, or `*`."""
    name = entry.strip()
    if not name:
        return False
    if name == "*" or name.startswith("mcp__"):
        return True
    return name.split("(", 1)[0].strip() in KNOWN_TOOLS

# Named by the changelog for hooks and absent from tools-reference, so not in KNOWN_TOOLS: "use a
# `PreToolUse` hook on `StructuredOutput`" (2.1.354). Not measured.
HOOK_ONLY_TOOLS = {"StructuredOutput"}
