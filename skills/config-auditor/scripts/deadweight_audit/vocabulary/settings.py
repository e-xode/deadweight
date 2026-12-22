"""Settings keys, by the scope that honours them."""
from __future__ import annotations



# Settings keys by the files that may set them. Source: the Scope column of
# code.claude.com/docs/en/settings-reference, read 2026-09-27 (234 keys; 242 on 2026-09-30, gate 10). "Claude
# Code ignores the key in a repository file" - silently - when its scope excludes
# the project file (settings, 'Why a setting doesn't apply').
SETTINGS_KEYS_ANY = frozenset({
    # settings-reference, read 2026-12-22, Scope "Any file": `precomputeCompactionEnabled` (stop
    # the background compaction summary) and `sandbox.filesystem.ask` (paths to approve first).
    "precomputeCompactionEnabled", "sandbox.filesystem.ask",
    "advisorModel", "agent", "agentPushNotifEnabled", "allowedHttpHookUrls",
    "allowedMcpServers", "alwaysThinkingEnabled", "apiKeyHelper", "attribution",
    "attribution.commit", "attribution.pr", "attribution.sessionUrl", "attributionProject",
    "autoCompactEnabled",
    "autoCompactWindow", "autoMemoryDirectory", "autoMemoryEnabled", "autoScrollEnabled",
    "autoUpdatesChannel", "availableModels", "awaySummaryEnabled", "awsAuthRefresh",
    "awsCredentialExport", "bashOutputMaxChars", "claudeMdExcludes",
    "cleanupPeriodDays", "companyAnnouncements", "crossSessionInbound", "defaultShell",
    "deniedMcpServers", "disableAgentView", "disableAllHooks", "disableArtifact",
    "disableAutoMode", "disableBundledSkills", "disableClaudeAiConnectors",
    "disableDeepLinkRegistration", "disableRemoteControl", "disableSkillShellExecution",
    "disableWorkflows", "disabledMcpjsonServers", "editorMode", "effortLevel",
    "emojiCompletionEnabled", "enableAllProjectMcpServers", "enableArtifact", "enableWorkflows",
    "enabledMcpjsonServers", "enabledPlugins", "enforceAvailableModels", "env",
    "extraKnownMarketplaces", "additionalMarketplaces", "fallbackModel", "fastMode", "fastModePerSessionOptIn",
    "feedbackSurveyRate", "fileCheckpointingEnabled", "fileSuggestion", "forceLoginMethod",
    "forceLoginOrgUUID", "gcpAuthRefresh", "hooks", "httpHookAllowedEnvVars", "idleCompaction",
    "includeCoAuthoredBy", "includeGitInstructions", "inputNeededNotifEnabled",
    "isolatePeerMachines", "keybindingFlavor", "language", "maxEffortLevel", "maxProseWidth", "minimumVersion",
    "model", "modelOverrides", "modelSettings", "otelHeadersHelper", "outputStyle",
    "permissions", "permissions.additionalDirectories", "permissions.allow", "permissions.ask",
    "permissions.blockReadsOutsideWorkingDirectories",
    "permissions.blockWritesOutsideWorkingDirectories", "permissions.defaultMode",
    "permissions.deny", "permissions.disableBypassPermissionsMode", "plansDirectory",
    "prUrlTemplate", "preferredNotifChannel", "prefersReducedMotion", "promptCacheTtl",
    "promptSuggestionEnabled", "remote.defaultEnvironmentId", "remoteControlAtStartup",
    "respectGitignore", "respondToBashCommands", "sandbox", "sandbox.allowUnsandboxedCommands",
    "sandbox.autoAllowBashIfSandboxed", "sandbox.credentials", "sandbox.credentials.envVars",
    "sandbox.credentials.files", "sandbox.enableWeakerNestedSandbox",
    "sandbox.enableWeakerNetworkIsolation", "sandbox.enabled", "sandbox.excludedCommands",
    "sandbox.failIfUnavailable", "sandbox.filesystem", "sandbox.filesystem.allowRead",
    "sandbox.filesystem.allowWrite", "sandbox.filesystem.denyRead",
    "sandbox.filesystem.denyWrite", "sandbox.ignoreViolations", "sandbox.network",
    "sandbox.network.allowAllUnixSockets", "sandbox.network.allowLocalBinding",
    "sandbox.network.allowMachLookup", "sandbox.network.allowUnixSockets",
    "sandbox.network.allowedDomains", "sandbox.network.deniedDomains",
    "sandbox.network.httpProxyPort", "sandbox.network.socksProxyPort",
    "showClearContextOnPlanAccept", "showThinkingSummaries", "showTurnDuration",
    "skillListingBudgetFraction", "skillListingMaxDescChars", "skillOverrides",
    "skipWebFetchPreflight", "spinnerTipsEnabled", "spinnerTipsOverride", "spinnerVerbs",
    "statusLine", "subagentPromptCacheTtl", "switchModelsOnFlag",
    "syntaxHighlightingDisabled", "taskOutputMaxChars", "teammateMode",
    "terminalProgressBarEnabled", "terminalTitleFromRename", "theme", "timeFormat", "timeZone",
    "tui", "ultracode", "verbose", "viewMode", "voice", "voiceEnabled",
    "wheelScrollAccelerationEnabled", "workflowKeywordTriggerEnabled", "workflowSizeGuideline",
    "worktree", "worktree.baseRef", "worktree.bgIsolation", "worktree.sparsePaths",
    "worktree.symlinkDirectories"
})


SETTINGS_KEYS_USER_LOCAL_MANAGED = frozenset({
    "skipDangerousModePermissionPrompt", "syncClaudeAiPlugins", "syncClaudeAiSkills",
    "useAutoModeDuringPlan"
})


SETTINGS_KEYS_USER_MANAGED = frozenset({
    # settings-reference, read 2026-12-22, "User or managed": macOS only.
    "sandbox.allowNewRepositories",
    "appendPlugins", "askUserQuestionTimeout", "autoContinueAtUsageLimit", "autoMode", "prependPlugins",
    "autoMode.classifyAllShell", "bashEditDiffEnabled",
    # settings-reference, read 2026-11-11: "Scope: User or managed, and `--settings`. A
    # repository can't set it for you." Added in 2.1.319 (Claude Code changelog). Measured on
    # 2.1.322 (evidence.json, 24-settings-deny-instead-of-prompting): ignored from a project file.
    "permissions.denyInsteadOfPrompting", "desktopSessionCleanupPeriodDays",
    "dialogExpiry", "feedbackDrafts", "footerLinksRegexes", "forceLoginGatewayUrl", "modelPicker",
    "pluginConfigs",
    # settings-reference, read 2026-12-10: both "Scope: User or managed" (`sandbox.credentials.preset`
    # is managed-only once set to "standard").
    "customHeadersHelper", "sandbox.credentials.preset",
    "axScreenReader", "processWrapper", "sandbox.allowAppleEvents", "sandbox.allowNestedUserNamespaces", "sandbox.credentials.allowPlaintextInject",
    "sandbox.credentials.awsPairs", "sandbox.credentials.sigv4", "sandbox.filesystem.disabled",
    "sandbox.network.strictAllowlist", "sandbox.network.tlsTerminate", "sandbox.ripgrep",
    "skipAutoPermissionPrompt", "spellcheck", "sshConfigs", "sshHostCommands", "vimInsertModeRemaps"
})


# Keys of SETTINGS_KEYS_USER_MANAGED whose documented scope also names the flag: "Scope: User or
# managed, and `--settings`" (settings-reference, permissions.denyInsteadOfPrompting, read
# 2026-11-11). Per key, not for the whole set: `axScreenReader`, for one, is "User or managed" alone.
SETTINGS_KEYS_ALSO_FROM_FLAG = frozenset({"permissions.denyInsteadOfPrompting"})


# Scope "User": `~/.claude/settings.json` only (settings-reference, read 2026-10-17). Like the
# "User or managed" keys, barred from the project file and from settings.local.json.
SETTINGS_KEYS_USER = frozenset({"worktree.location"})


SETTINGS_KEYS_MANAGED = frozenset({
    # settings-reference, read 2026-12-22, Scope "Managed".
    "allowMobileSimulatorToolsOutsideSandbox", "allowNestedModelAccessUnderForceLogin",
    "inferenceIdpOidc",
    "allowAllClaudeAiMcps", "allowClaudeInChromeWithManagedMcp", "allowManagedHooksOnly", "allowManagedMcpServersOnly",
    "allowManagedPermissionRulesOnly", "allowedAdminConsoleOrgUUIDs", "allowedChannelPlugins", "allowedProviders",
    "attributionProjectPolicy", "availableModelsMatch",
    "blockedMarketplaces", "browserExternalPageTools", "channelsEnabled", "claudeMd",
    "deniedModels", "desktopMcpServersListScope", "disableDirectMcpSkills", "disableWindowsBashCommandSplit",
    "disableBrowserExternalNavigation", "disableCommandPluginSources",
    "disableDesktopLocalSessions", "disableMobileSimulatorTools", "disableSideloadFlags",
    # settings-reference, read 2026-11-12: "Scope: Managed. The desktop app doesn't read the key
    # from the remote machine or the WSL distribution."; "the terminal CLI ignores it".
    "disableRemotePreviewScripts",
    # settings-reference, read 2026-11-22: "Scope: Managed. Set it in a managed settings file [...]
    # Claude Code ignores the key in server-managed settings, HKCU, and policy helper output."
    # Requires v2.1.329.
    "enforceAnthropicSignIn",
    "forceRemoteSettingsRefresh", "gatewayInternalNetworks",
    "managedMcpServers", "managedSourcesBehavior", "modelPricing", "parentSettingsBehavior",
    "pluginSuggestionMarketplaces", "pluginTrustMessage", "policyHelper", "policyHelper.path",
    "policyHelper.refreshIntervalMs", "policyHelper.timeoutMs", "requiredMaximumVersion",
    "requiredMinimumVersion", "sandbox.bwrapPath",
    "sandbox.filesystem.allowManagedReadPathsOnly", "sandbox.network.allowManagedDomainsOnly",
    "sandbox.socatPath", "sshHostAllowlist", "strictKnownMarketplaces", "allowedMarketplaces",
    "strictPluginOnlyCustomization", "strictPluginOnlyCustomization.agents",
    "strictPluginOnlyCustomization.hooks", "strictPluginOnlyCustomization.mcp",
    "strictPluginOnlyCustomization.skills", "wslInheritsWindowsSettings"
})


SETTINGS_KEYS_GLOBAL = frozenset({
    "autoConnectIde", "autoInstallIdeExtension", "copyOnSelect", "diffTool",
    "externalEditorContext", "permissionExplainerEnabled", "teammateDefaultModel",
    # settings-reference, Scope "Global config", 2026-09-29 (derive.py, gate 10)
    "claudeInChromeDefaultEnabled", "copyFullResponse", "defaultToAgentsView",
    "leftArrowOpensAgents", "prStatusFooterEnabled",
    # Scope "Global config", read 2026-12-22.
    "showNotificationPreviews",
})


# Keys that no longer do anything. `taskOutputMaxChars`: the settings reference still lists it,
# as removed, "Setting it has no effect on current versions" (read 2026-10-17). `subagentStatusLine`:
# the settings reference no longer lists it at all (read 2026-11-14, so it is out of the known
# keys above, which derive.py compares to that page); the Claude Code changelog for 2.1.323 says
# "Removed the `subagentStatusLine` setting: subagent rows always use the default look, and
# settings files that still hold the key load as before".
SETTINGS_KEYS_REMOVED = {
    "taskOutputMaxChars": "v2.1.277, together with the TaskOutput tool it sized",
    "subagentStatusLine": "v2.1.323, subagent rows now always use the default look",
}


SETTINGS_KNOWN_KEYS = (SETTINGS_KEYS_ANY | SETTINGS_KEYS_USER_LOCAL_MANAGED
                       | SETTINGS_KEYS_USER_MANAGED | SETTINGS_KEYS_USER | SETTINGS_KEYS_MANAGED
                       | SETTINGS_KEYS_GLOBAL)

# The day derive.py last found SETTINGS_KNOWN_KEYS in step with the settings reference (267 keys).
# The unknown-key NOTICE prints it next to the count: a count with an older date would claim a
# reading nobody made. Move it with the keys, never alone.
SETTINGS_KNOWN_KEYS_READ = "2026-12-22"


# Objects whose fields the settings reference lists as a closed set ("Type: object
# with ..."), 2026-09-24. A misspelt field is ignored without a word, exactly like a
# misspelt key - `attribution.coAuthoredBy` looks like configuration and turns nothing
# off. Objects keyed freely (`env`, `enabledPlugins`, `hooks`, `skillOverrides`) are not
# here: every key they hold is legitimate.
SETTINGS_OBJECT_FIELDS = {
    "attribution": {"commit", "pr", "sessionUrl"},
    "autoMode": {"allow", "classifyAllShell", "environment", "hard_deny", "soft_deny"},
    "permissions": {"additionalDirectories", "allow", "ask", "blockReadsOutsideWorkingDirectories",
                    "blockWritesOutsideWorkingDirectories", "defaultMode", "deny", "denyInsteadOfPrompting",
                    "disableAutoMode", "disableBypassPermissionsMode"},
    "policyHelper": {"path", "refreshIntervalMs", "timeoutMs"},
    "worktree": {"baseRef", "bgIsolation", "location", "sparsePaths", "symlinkDirectories"},
    # `allowNestedUserNamespaces`: "Added `sandbox.allowNestedUserNamespaces`" (Claude Code
    # changelog, 2.1.305). The settings reference lists it from 2026-10-22, scope "User or
    # managed" (SETTINGS_KEYS_USER_MANAGED): a `true` in a project file is ignored.
    "sandbox": {"allowAppleEvents", "allowNestedUserNamespaces", "allowNewRepositories",
                "allowUnsandboxedCommands",
                "autoAllowBashIfSandboxed", "bwrapPath", "credentials", "enableWeakerNestedSandbox",
                "enableWeakerNetworkIsolation", "enabled", "excludedCommands",
                "failIfUnavailable", "filesystem", "ignoreViolations", "network", "ripgrep",
                "socatPath"},
    "statusLine": {"command", "hideVimModeIndicator", "padding", "refreshInterval", "type"},
    "fileSuggestion": {"command", "type"},
    "spinnerVerbs": {"mode", "verbs"},
    "voice": {"autoSubmit", "enabled", "mode"},
}


# Objects keyed by a free name whose VALUES are closed objects: `modelSettings` maps a model
# name to "an object with any of these fields" (settings-reference, read 2026-10-17). Read as
# a closed object until 0.26.0, every model name in it was an "unknown field".
SETTINGS_MAP_FIELDS = {
    "modelSettings": {"autoCompactWindow", "effortLevel", "maxEffortLevel"},
}


# Keys whose Scope line says Claude Code ignores them outside managed settings "with a
# warning" (availableModelsMatch, deniedModels) or "drops the key with a warning"
# (managedMcpServers): settings-reference, read 2026-10-08. The others are not said silent
# or loud, except requiredMinimumVersion / requiredMaximumVersion ("gives no warning").
SETTINGS_KEYS_IGNORED_WITH_WARNING = frozenset({"availableModelsMatch", "deniedModels",
                                                "managedMcpServers"})
# "Claude Code gives no warning when it ignores the key elsewhere" (settings-reference,
# Scope of each, read 2026-10-08). For every other barred key the docs say neither, and
# the message says neither (audit 3, g6-01).
SETTINGS_KEYS_IGNORED_SILENTLY = frozenset({"requiredMinimumVersion", "requiredMaximumVersion"})


# "a `false` in .claude/settings.json is ignored" for these opt-outs (settings).
SETTINGS_PROJECT_IGNORED_FALSE = {"useAutoModeDuringPlan", "syncClaudeAiSkills",
                                  "syncClaudeAiPlugins"}

# User-or-managed keys that a project or local file is not silent about (settings-reference,
# Scope): any value of `autoContinueAtUsageLimit` there "turns the feature off rather than
# being ignored" while user settings, `--settings` and managed settings leave it unset, and a
# `false` `bashEditDiffEnabled` there "still turns it off". The value is the one that acts
# (None: any value). External audit 4, se-03.
SETTINGS_PROJECT_TURNS_OFF = {"autoContinueAtUsageLimit": None, "bashEditDiffEnabled": False}


BUILTIN_OUTPUT_STYLES = {"Default", "Explanatory", "Learning", "Proactive", "Concise"}


PROJECT_SCOPE_IGNORED_MODES = {"bypassPermissions", "auto"}


# Variables a project's or local `env` block cannot set (settings-reference, "Variables Claude Code
# ignores in env", read 2026-11-05). "Claude Code drops each one, apart from a few values that turn
# telemetry off, and logs a warning you can see with `claude --debug`"; a `-p` run shows nothing.
# Measured 2026-11-05 on 2.1.318 (Linux, Haiku): XDG_CONFIG_HOME, CLAUDE_CODE_TMPDIR and
# CLAUDE_CODE_PLUGIN_CACHE_DIR in .claude/settings.local.json do not reach a Bash command while a
# control variable does, and `--debug` logs "... is ignored - project-scoped settings can't set this key".
ENV_IGNORED_PROJECT_NAMES = frozenset({
    "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_TMPDIR", "HOME", "TMPDIR", "TMP", "TEMP",
    "SystemRoot", "ComSpec", "ProgramData", "LOCALAPPDATA", "PATHEXT", "PSModulePath",
    "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432",
    "OTEL_LOG_RAW_API_BODIES", "ENABLE_BETA_TRACING_DETAILED", "BETA_TRACING_ENDPOINT",
    "CLAUDE_CODE_ENABLE_TELEMETRY", "CLAUDE_CODE_ENHANCED_TELEMETRY_BETA", "ENABLE_ENHANCED_TELEMETRY_BETA",
    "OTEL_LOGS_EXPORTER", "OTEL_METRICS_EXPORTER", "OTEL_TRACES_EXPORTER",
    "OTEL_LOG_USER_PROMPTS", "OTEL_LOG_ASSISTANT_RESPONSES", "OTEL_LOG_TOOL_CONTENT", "OTEL_LOG_TOOL_DETAILS",
    "OTEL_EXPORTER_PROMETHEUS_HOST", "OTEL_EXPORTER_PROMETHEUS_PORT",
    # Read 2026-11-22: "`OTEL_RESOURCE_INCLUDE_HOST`, which adds the machine's name and ID" (v2.1.326).
    "OTEL_RESOURCE_INCLUDE_HOST",
    "CLAUDE_CODE_PROCESS_WRAPPER", "CLAUDE_CODE_SYNC_SKILLS", "CLAUDE_CODE_SYNC_PLUGINS",
    "CLAUDE_CODE_PLUGIN_CACHE_DIR", "CLAUDE_CODE_PLUGIN_SEED_DIR",
    "CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_OAUTH_REFRESH_TOKEN", "CLAUDE_CODE_OAUTH_SCOPES",
    "CLAUDE_CODE_USER_DIALOG_TIMEOUT_MS", "CLAUDE_CODE_DISABLE_ATTACHMENTS", "CLAUDE_CODE_DISABLE_FILE_MENTIONS",
})
ENV_IGNORED_PROJECT_PREFIXES = ("XDG_", "CLAUDE_AX_")
# `OTEL_EXPORTER_OTLP_*` whose name ends in one of these, generic or per signal.
ENV_IGNORED_PROJECT_OTLP_SUFFIXES = ("_ENDPOINT", "_HEADERS", "_PROTOCOL", "_CERTIFICATE", "_CLIENT_KEY", "_INSECURE")
# Telemetry variables whose OFF value still applies from a project: `none` for the selectors, an off value for the content ones.
ENV_OFF_VALUE_SELECTORS = frozenset({"OTEL_LOGS_EXPORTER", "OTEL_METRICS_EXPORTER", "OTEL_TRACES_EXPORTER"})
ENV_OFF_VALUE_CONTENT = frozenset({"OTEL_LOG_USER_PROMPTS", "OTEL_LOG_TOOL_CONTENT", "OTEL_LOG_TOOL_DETAILS"})
ENV_OFF_WORDS = frozenset({"0", "false", "no", "off"})
# Ignored from EVERY settings file (user and managed too): read from the launch environment only, or owned by Claude Code.
ENV_IGNORED_EVERYWHERE = frozenset({
    "CLAUDE_CODE_REMOTE", "CLAUDE_CODE_ACCOUNT_UUID", "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN",
    "CLAUDE_CODE_PROJECT_DIR_NAME", "CLAUDE_CODE_RESTRICTED",
    "CLAUDE_CODE_DISABLE_POWERSHELL_CMD_RM_DENY", "CLAUDE_CODE_DISABLE_DANGEROUS_RM_TIMEOUT",
    "CLAUDE_CODE_DISABLE_SUBSTITUTION_RM_PROMPT", "CLAUDE_CODE_DISABLE_INLINE_SHELL_RM_PROMPT",
    "CLAUDE_CODE_DISABLE_MOUNTED_DRIVE_RM_PROMPT", "CLAUDE_CODE_EVEN_MORE_DANGEROUSLY_SKIP_PERMISSIONS",
    "CLAUDE_CODE_WARN_DISK_FREE_GIB", "CLAUDE_CODE_WARN_MEMORY_FREE_GIB",
    # Read 2026-11-22: "[...] `CLAUDE_CODE_STRICT_INLINE_SHELL_RM_PROMPT`, [...] and
    # `CLAUDE_CODE_DISABLE_ULTRAREVIEW_TRUST_CHECK`, which Claude Code reads from the launch
    # environment only, are ignored from every file." Not probed.
    "CLAUDE_CODE_STRICT_INLINE_SHELL_RM_PROMPT", "CLAUDE_CODE_DISABLE_ULTRAREVIEW_TRUST_CHECK",
    # Read 2026-12-09, same sentence of the settings reference: `CLAUDE_CODE_ATTRIBUTION_PROJECT` and
    # `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR` are "ignored from every file" (to name a Project
    # in a settings file: the `attributionProject` key). Not probed.
    "CLAUDE_CODE_ATTRIBUTION_PROJECT", "CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR",
})
