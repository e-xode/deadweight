"""Hook events, types, fields and timeouts."""
from __future__ import annotations



# Hook vocabulary. Source: code.claude.com/docs/en/hooks, read 2026-09-22.
# An event name that is not in this set never fires and never complains: the
# harness has nothing to match it against, so a typo is silent forever. That is
# the whole reason this is a hard-coded list and not a shape check.
KNOWN_HOOK_EVENTS = frozenset({
    "SessionStart", "Setup", "UserPromptSubmit", "UserPromptExpansion",
    "PreToolUse", "PermissionRequest", "PermissionDenied", "PostToolUse",
    "PostToolUseFailure", "PostToolBatch", "Notification", "MessageDisplay",
    "SubagentStart", "SubagentStop", "TaskCreated", "TaskCompleted",
    "Stop", "StopFailure", "TeammateIdle", "InstructionsLoaded",
    "ConfigChange", "CwdChanged", "DirectoryAdded", "FileChanged",
    "WorktreeCreate", "WorktreeRemove", "PreCompact", "PostCompact",
    "PreModelSwitch", "PostModelSwitch", "Elicitation", "ElicitationResult",
    "SessionEnd",
    # "Before a skill's injected shell command runs. Can block the command" (hooks, read
    # 2026-12-09); "Requires Claude Code v2.1.332 or later" - an earlier version warns "Unknown
    # hook event ... was ignored" at each interactive start.
    "PreSkillShellCommand",
    # "When an interrupt ends the main conversation's turn" (hooks, read 2026-12-22). Its
    # matcher is the interrupt source (`user`, `session`, `system`); `async` is ignored on it.
    "Interrupt",
})


# "For most events, Claude Code writes stdout to the debug log and doesn't show
# it in the transcript. The exceptions are UserPromptSubmit, UserPromptExpansion,
# SessionStart, and PostModelSwitch, where Claude Code adds plain-text stdout as
# context that Claude can see and act on." Everything a hook on one of these four
# prints is paid for in tokens, in every session, in every project that has it -
# while `claude plugin details` reports a hook as "harness-only, no model context
# cost", which is true of the declaration and false of the output.
CONTEXT_INJECTING_HOOK_EVENTS = frozenset({
    "UserPromptSubmit", "UserPromptExpansion", "SessionStart", "PostModelSwitch",
})


# These events always fire. A `matcher` on them reads as a filter to every human
# who opens the file, and is not one.
MATCHERLESS_HOOK_EVENTS = frozenset({
    "CwdChanged", "UserPromptSubmit", "PostToolBatch", "Stop", "TeammateIdle",
    "TaskCreated", "TaskCompleted", "WorktreeCreate", "WorktreeRemove",
    "MessageDisplay",
})


HOOK_DEFAULT_TIMEOUT = 600          # seconds, for `command`, `http` and `mcp_tool`


# "Claude Code lowers the command, http, and mcp_tool default to 30 on
# UserPromptSubmit, PreModelSwitch, and PostModelSwitch, and to 10 on
# MessageDisplay. SessionEnd hooks share a 1.5-second budget" (hooks, 2026-09-23).
# The page now says it in a section "Timeouts" ("These events have their own defaults:
# UserPromptSubmit, Interrupt, PreModelSwitch, and PostModelSwitch: 30 seconds", read 2026-12-22).
HOOK_EVENT_TIMEOUT = {"UserPromptSubmit": 30, "Interrupt": 30, "PreModelSwitch": 30,
                      "PostModelSwitch": 30, "MessageDisplay": 10, "SessionEnd": 1.5}


HOOK_TYPE_FIELDS = {"command": ("command",), "http": ("url",), "mcp_tool": ("server", "tool"),
                    "prompt": ("prompt",), "agent": ("prompt",)}


# "Only evaluated on `PreToolUse`, `PostToolUse`, `PostToolUseFailure`, `PermissionRequest`,
# `PermissionDenied`, and `PreSkillShellCommand`. On other events, a hook with `if` set doesn't
# run" (hooks, common fields, read 2026-12-09; the page said "tool events" with a list of five
# until then).
HOOK_TOOL_EVENTS = {"PreToolUse", "PostToolUse", "PostToolUseFailure", "PermissionRequest",
                    "PermissionDenied", "PreSkillShellCommand"}


# Handler types each event runs; an unsupported one "Claude Code skips" (hooks, § prompt-
# based hooks, read 2026-09-27). Events not listed here take all five types.
_CMD_HTTP_MCP = frozenset({"command", "http", "mcp_tool"})


HOOK_EVENT_TYPES = {
    "PermissionRequest": frozenset({"command", "http", "mcp_tool", "prompt"}),
    # "`Setup` supports only `command` hooks. `SessionStart` supports only `command` and `mcp_tool`
    # hooks"; "A `type: \"mcp_tool\"` hook on `Setup` is always skipped" (hooks, read 2026-11-22).
    "SessionStart": frozenset({"command", "mcp_tool"}), "Setup": frozenset({"command"}),
    **{e: _CMD_HTTP_MCP for e in (
        "ConfigChange", "CwdChanged", "DirectoryAdded", "Elicitation", "ElicitationResult",
        "FileChanged", "InstructionsLoaded", "Interrupt", "MessageDisplay", "Notification", "PostCompact",
        "PostModelSwitch", "PreCompact", "PreModelSwitch", "PreSkillShellCommand", "SessionEnd",
        "StopFailure",
        "SubagentStart", "WorktreeCreate", "WorktreeRemove")},
}


# `onFailure` (2.1.295+): "continue", the default, or "block", on a `command`, `http` or
# `mcp_tool` hook (`mcp_tool`: 2.1.328+, read 2026-11-22). "The field has no effect on these hooks: Stop, SubagentStop, TaskCompleted, and
# TeammateIdle hooks [...] Background command hooks: command hooks that set `async` or
# `asyncRewake`" (hooks, Block the action when a hook fails, read 2026-10-17).
HOOK_ONFAILURE_VALUES = ("continue", "block")
HOOK_ONFAILURE_NO_EFFECT_EVENTS = frozenset({"Stop", "SubagentStop", "TaskCompleted", "TeammateIdle"})


HOOK_PLUGIN_ROOT_VARS = ("${CLAUDE_PLUGIN_ROOT}", "$CLAUDE_PLUGIN_ROOT")


HOOK_PROJECT_DIR_VARS = ("${CLAUDE_PROJECT_DIR}", "$CLAUDE_PROJECT_DIR")


# Events a hook declared in a SKILL's frontmatter accepts and never fires. Measured, Claude
# Code 2.1.309 and again 2.1.317 (Linux, `claude -p`, 2026-10-23 and 2026-11-03, a project skill, matcher or none): the same
# event declared in settings.json fired in the same session, the skill's did not, while the
# skill's PreToolUse kept firing after a compaction. The docs ("Hooks in skills and agents")
# list no restriction, so this is a measurement on one version, not a rule: the list holds
# only the six measured silent; the sixteen events not produced in the probe are absent.
SKILL_FRONTMATTER_IGNORED_EVENTS = frozenset({
    "PreCompact", "PostCompact", "SessionEnd", "InstructionsLoaded", "CwdChanged",
    "SubagentStop",
})
