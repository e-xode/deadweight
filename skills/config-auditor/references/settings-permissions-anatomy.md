<!-- The worked examples in this file (names like `shop-ssr`, `api-socket`,
     `ui-scss`) describe one fictional project: an online shop, Node SSR, with a
     design system, a socket API and a content team. It is invented, and it is
     deliberately not `foo`/`bar`: a model learns from the SHAPE of an example, and a
     placeholder with no domain teaches nothing about naming, scoping or overlap.
     Where only the structure matters, the examples use <angle-bracket> placeholders
     instead, which cannot rot into dead references. -->

# Settings and permissions anatomy

Verified against the docs on 2026-09-23 (Claude Code 2.1.280).

Contents: [Reading this page](#reading-this-page) · [Files and precedence](#files-and-precedence) · [Key scope: a key that is valid and inert](#key-scope-a-key-that-is-valid-and-inert) · [Rule order: deny, ask, allow](#rule-order-deny-ask-allow) · [Rule syntax per tool](#rule-syntax-per-tool) · [Rules rejected silently vs. reported](#rules-rejected-silently-vs-reported) · [Workspace trust](#workspace-trust) · [What a repository should not carry](#what-a-repository-should-not-carry) · [`settings.local.json` and git](#settingslocaljson-and-git) · [Status line and output style](#status-line-and-output-style) · [A Bash deny is not a security boundary](#a-bash-deny-is-not-a-security-boundary) · [Not checked by audit.py](#not-checked-by-auditpy)

## Reading this page

A settings file fails by **meaning less than it says**: a key ignored at its scope, an allow rule
that approves nothing, a deny that stops one spelling of a command. None raises an error at runtime.

Tags as in [hooks-anatomy.md](./hooks-anatomy.md): **[doc]** cites the page under `code.claude.com/docs/en/`
and its section, **[house]** is this plugin's convention, **[inference]** follows from the doc without being
stated. Check ids name the audit.py control; audit.py reads `.claude/settings.json` and
`.claude/settings.local.json` of the audited root, nothing else — not user, managed or `--settings` values.

## Files and precedence

[doc] `settings § Settings precedence`, highest first:

1. **Managed** (`managed-settings.json`, MDM, server-managed) — nothing overrides it, `--settings` included,
   apart from a few security keys where a stricter lower value wins (`settings § Exceptions to managed settings precedence`).
2. **Command line** (`--settings`, `--model`, `--permission-mode`…) — one session.
3. **Project local** `.claude/settings.local.json`.
4. **Shared project** `.claude/settings.json`.
5. **User** `~/.claude/settings.json`.

Environment variables are not a level; each variable/key pair has its own rule (`settings`). A
fifth file, `~/.claude.json`, holds trust decisions, MCP configurations and the *Global config* keys.

- [doc] **Lists merge** instead of overriding (`permissions.allow` from every file combine), except `fallbackModel`,
  `modelPicker`, `availableModels` and `modelSettings`, which have their own rules
  (`settings § Lists merge instead of overriding`). A project cannot remove a user's allow rule; it can only add a deny.
- [doc] Shared `.claude/settings.json` is read from the session's primary working directory: a file
  committed at the repository root does not apply to a session started in `api-socket/`
  (`settings § Where Claude Code keeps the local file`).
- **`24-settings-parse`** — invalid JSON or not an object. [doc] "Settings files are strict JSON: a
  `//` comment or a trailing comma is a syntax error". Interactive start-up shows a Settings Error
  dialog; a `-p` run goes on without the file, and `claude doctor` says what was dropped
  (`settings § Fix a broken settings file`). [doc] "a value the schema rejects" has the same effect:
  the file does not load, "including hooks, permission rules and sandbox settings".
  [measured] 2.1.357, one `-p` run each: with a `//` comment, a trailing comma,
  `"cleanupPeriodDays": "thirty"`, `allow`, `ask` or `deny` written as one string, or
  `"allow": null`, the file's deny rule refused nothing; an unknown key cost nothing. In the default
  text format stderr named the file for the comment, for `allow` written as a string or as `null`,
  and for `permissions` written as a list; with `--output-format stream-json` it stayed empty
  (`evidence.json`, `24-settings-parse` and `42-permissions-rule`). [doc] Not every bad value costs
  the file: elsewhere "only individual entries fail, such as a malformed permission rule or an
  unknown hook event name" (same section).
  [measured] An empty file, or one holding only blank lines, raised no error; a file saved in Latin-1
  or behind a byte order mark kept its deny rule (`evidence.json`, `files-not-utf8`). `audit.py`
  reads such a file as Claude Code does, and reports nothing for an empty one.
  `audit.py` reports a wrong type for the three permission lists and for `permissions` itself
  (`42-permissions-rule`, ERROR), and under `hooks` (`35-hooks-shape`, ERROR). For the other keys it
  holds no table of the type each expects.
- **`24-settings-keys`** (INFO) lists the top-level keys, for the reader to compare with intent.

## Key scope: a key that is valid and inert

[doc] `settings-reference § Settings index`: each of the 234 keys carries a **Scope** — `Any file`,
`User, local, or managed`, `User or managed`, `User` (`~/.claude/settings.json` only), `Managed`, or
`Global config` (`~/.claude.json`).
A key outside its scope is ignored; the table is not reproduced here, audit.py carries it.

- **`24-settings-unknown-key`** (NOTICE) — a key absent from the reference: a typo, or a key newer
  than the auditor; or a key the reference lists as removed (`taskOutputMaxChars`, "Removed in v2.1.277", no effect).
- **`24-settings-unknown-subkey`** (NOTICE; **WARN** when the unknown subkey is under `permissions` and holds
  `deny` or `ask`) — [measured, 2.1.309 and 2.1.317, `claude -p`] `permissions.bash.deny: ["Bash(touch *)"]`
  let `touch` run with nothing on stderr, while a valid `permissions.deny` beside an unknown subkey still
  refused: the unknown subkey voids its own rules, not the block or the file. An unknown `allow` only gives fewer rights,
  hence the NOTICE. Interactive start-up warning: not measured. — a field absent from a closed object (`attribution`,
  `permissions`, `autoMode`, `sandbox`, `statusLine`, `worktree`…), or from a `modelSettings.<model>`
  entry: ignored like a misspelt key, one level down. Freely keyed (`env`, `enabledPlugins`, `hooks`): not checked.
  `sandbox.allowNestedUserNamespaces` (changelog 2.1.305) is listed by the reference from 2026-10-22, scope "User or
  managed": "Claude Code ignores a `true` in a project's `.claude/settings.json` or `.claude/settings.local.json`"
  (settings-reference), "which a repository can't turn on" (sandboxing). In a project file it is
  `24-settings-scope`'s (ERROR), not check 50's. `axScreenReader` is the same: "Claude Code ignores the key in project
  and local settings" (settings-reference; accessibility, "project settings can't turn it on").
- **`24-settings-value`** (NOTICE) — `autoCompactWindow` not "number of tokens, at least `100000`" (or
  `"auto"` per model; above the model's window the value is capped, so it is not reported) [doc]; the effect of another value is not documented.
- [doc] Hiding all commit and PR attribution: `"attribution": false` since 2.1.281; earlier
  versions reject it and skip the **whole** settings file that holds it, so a file read by older
  versions too keeps the object form, all three fields: `"attribution": {"commit": "", "pr": "",
  "sessionUrl": false}` (`settings-reference § attribution`, read 2026-10-17). `includeCoAuthoredBy` is
  deprecated and ignored once `commit` or `pr` is set. A CLAUDE.md or memory rule about
  attribution also wins over these lines, except in managed settings — but through the model,
  which reads the rule, not through the harness: the setting holds when the rule is not read.
- **`24-settings-scope`** (ERROR) — a key ignored in the file it sits in. Examples [doc]:
  - `modelPicker` — *User or managed*: a cloned repository cannot relabel the picker.
  - `permissions.denyInsteadOfPrompting` (v2.1.319+) — *User or managed*, and `--settings`: "A repository can't set it
    for you" (settings-reference, the key's entry, read 2026-11-11). Set, a call that would wait on
    a permission prompt is denied and the turn goes on. [measured, 2.1.322, Linux, Haiku, one run per arm, under `-p`] in a
    project's `.claude/settings.json` it changed nothing (a `touch` got the ordinary denial); from `--settings` the denial
    read "no approval surface"; `--debug` logged no line about the project key. Under `-p` a call that would prompt is
    denied either way, so only the text of the denial tells the two arms apart. Up to 0.34.0 the auditor reported it as
    an unknown field of `permissions` (`24-settings-unknown-subkey`).
  - `env` entries — a project's or local `env` block cannot set the variables that choose where Claude Code writes its
    files (`CLAUDE_CONFIG_DIR`, `CLAUDE_CODE_TMPDIR`, `HOME`, `TMPDIR`, the `XDG_*` family), the OpenTelemetry exporter
    variables (apart from their telemetry-off values: `none` for the three selectors, an off value for the three
    content ones), the start-up and sync variables (`CLAUDE_CODE_PROCESS_WRAPPER`, `CLAUDE_CODE_PLUGIN_CACHE_DIR`...),
    the sign-in variables, `CLAUDE_AX_*` and a few more; a handful are ignored from every file
    (`CLAUDE_CODE_REMOTE`, `CLAUDE_CODE_RESTRICTED`...). [doc] settings-reference, "Variables Claude Code ignores in
    env", which also bounds them by version (2.1.251, 2.1.282, 2.1.290): the check does not read the version.
    Claude Code "logs a warning you can see with `claude --debug`" [doc]. [measured, 2.1.318, Linux, one run] a `-p`
    run prints nothing, and `XDG_CONFIG_HOME`, `CLAUDE_CODE_TMPDIR` and `CLAUDE_CODE_PLUGIN_CACHE_DIR` set in a
    project's env did not reach a Bash command while a control variable did. Names are exact (POSIX is case-sensitive).
  - `worktree.location` — *User*, "in `~/.claude/settings.json` on the remote machine": a
    project file cannot move Desktop SSH worktrees. The auditor bars it from `settings.local.json`
    too, as it does the *User or managed* keys (the Scope lists no Local; not probed).
  - `skipDangerousModePermissionPrompt` — *User, local, or managed*: a repository cannot skip the dialog for you.
  - `allowManagedHooksOnly`, `claudeMd` — *Managed* only.
  - `autoConnectIde`, `diffTool` — *Global config*: they live in `~/.claude.json`, never in a settings file.
  - `useAutoModeDuringPlan`, `syncClaudeAiSkills`, `syncClaudeAiPlugins`: a **`false` in the shared
    `settings.json` is ignored** — the opt-out is honoured from user, local, managed or
    `--settings` only (`settings § Exceptions to managed settings precedence`). One such line
    gives one finding.
  - `autoContinueAtUsageLimit` — *User or managed*, but not ignored in a project or local file:
    while user settings, `--settings` and managed settings leave it unset, a project or local file
    that sets it "turns the feature off rather than being ignored" (`settings-reference §
    autoContinueAtUsageLimit`). A `true` there turns it off (ERROR); a `false` there does what it
    says until a higher scope sets the key (NOTICE). A `false` `bashEditDiffEnabled` in a repository
    file "still turns it off" the same way (NOTICE); its `true` is ignored.
  Nested keys are read too: a dotted path (`sandbox.bwrapPath`, `sandbox.network.strictAllowlist`)
  is compared with the scope table like a top-level key. `availableModelsMatch`, `deniedModels` and
  `managedMcpServers` are ignored outside their scope *with a warning*, as their Scope line says.
- **`24-settings-default-mode`** (WARN) — `permissions.defaultMode` set to `auto` or
  `bypassPermissions` in project or local settings: ignored there since v2.1.257; set it in user
  settings or pass `--permission-mode` (`settings-reference § permissions.defaultMode`). Other modes
  work from a project file for terminal sessions; the VS Code extension reads only user, managed and
  `--settings` for the starting mode (`permission-modes`). See
  [antipatterns.md](./antipatterns.md) § G1.
- **`24-settings-skill-overrides`** (NOTICE) — a `skillOverrides` key naming no project skill: fine
  for a bundled, user or synced skill, dead if the skill was renamed [house].
  (WARN) — a key of the form `plugin:skill`: **Doc** (skills, "Override skill visibility from
  settings"): "Plugin skills are not affected by `skillOverrides`. Manage those through `/plugin`
  instead." **Measured** on 2.1.317: `"probe:alpha": "off"` on a skill loaded with `--plugin-dir`
  leaves it listed with its full description, while an entry with another key on a project skill hides it, and
  Claude Code reports nothing. A bare name is not flagged: it cannot be told from a user skill.

## Rule order: deny, ask, allow

[doc] `permissions § Manage permissions`: rules are evaluated **deny, then ask, then allow**; the
first match decides, and specificity does not reorder them. `Bash(aws *)` in deny blocks
`aws s3 ls` even with `Bash(aws s3 ls)` in allow; an ask rule prompts over a narrower allow.

- **`42-permissions-conflict`** (WARN) — the same rule string in `allow` and in `deny`/`ask` of one
  file: the allow entry never applies. Limit: exact string equality within one file. A broader deny
  shadowing a narrower allow, or a deny in user settings shadowing a project allow ([doc] "deny
  rules from any scope are evaluated before allow rules", `permissions § Settings precedence`), is
  not detected.
- [doc] "Yes, and don't ask again" writes an allow rule to the local file; it does not outrank a
  project or managed ask rule, so the prompt comes back (`settings § Permission rules combine…`).
- [doc] A bare-name deny (`Bash`, `Bash(*)`, a glob like `mcp__*`) removes the tool from Claude's
  context; a scoped deny leaves it visible and blocks matching calls.
- [doc] Deny rules hold in every mode, `bypassPermissions` included (`settings-reference §
  permissions.defaultMode`).
- [doc] What `bypassPermissions` still stops (`permission-modes § Skip all checks with
  bypassPermissions mode`): a critical-path removal (`rm -rf ~`, an unguarded `rm -rf "$DIR"/*`)
  prompts, and nesting it in `( … )`, `$( … )` or `{ …; }` does not hide it; with
  `permissions.blockReadsOutsideWorkingDirectories` on, reads outside the working directories
  prompt. The mode cannot be entered from a session started without it, and cloud sessions ignore
  it from settings files, silently. It is not a safety mode: it offers no protection against
  prompt injection.

## Rule syntax per tool

[doc] `permissions § Permission rule syntax` and `§ Tool-specific permission rules`. Form: `Tool` or
`Tool(specifier)`; parentheses inside the specifier are literal.

- **Bash — space vs. `:*`.** `Bash(npm run *)`: everything before the first `*` is literal, and a
  trailing ` *` also matches the bare command. The space counts: `Bash(ls *)` misses `lsof`,
  `Bash(ls*)` hits it. `:*` is an equivalent trailing wildcard, **recognised only at the end**:
  in `Bash(git:* push)` the colon is literal and the rule matches nothing it seems to (doc, read
  2026-10-17; **measured** on 2.1.302, one run each: a deny `Bash(git:* status)` did not stop
  `git status` nor `git -C . status`, a deny `Bash(echo:* hello)` stopped `echo:x hello`). Since
  2.1.282 such a rule is applied from settings files too, where it was skipped (changelog; the
  startup warning it announces did not show in a `claude -p` debug log) →
  **`42-permissions-rule`** (WARN), for `Bash` and `PowerShell` patterns only: in
  `WebFetch(domain:*.x)` or `Agent(model:*)` the `param:` prefix is not a command wildcard.
- **Bash — compound commands.** An allow rule must match each subcommand (`&&`, `||`, `;`, `|`,
  newlines); deny and ask match any subcommand, including inside `$()`. A small fixed set of
  wrappers is stripped (`timeout`, `nice`, `nohup`…); runners like `npx`, `docker exec`,
  `devbox run` are not — `Bash(npx *)` approves whatever follows.
- [doc] A `*` before the subcommand in an allow rule (`Bash(git * main)`) draws a start-up warning.
- **Read / Edit — gitignore paths.** `//abs`, `~/home`, `/relative-to-the-settings-source`,
  `path` or `./path` relative to the current directory. A single leading `/` is **not** absolute:
  in `.claude/settings.json` it anchors at the working directory, in `~/.claude/settings.json` at
  `~/.claude/`. No variable is listed: `$HOME/...` is not expanded (measured on 2.1.295, a deny on
  `Read($HOME/...)` did not block the read where `Read(~/...)` did) - `[42-permissions-rule]` warns.
  On Windows, a path is put in POSIX form, drive letter first, before the comparison: the documented form is
  `Read(//c/Users/**)`. `Read(C:/Users/**)` → `42-permissions-path-anchor` (NOTICE): the changelog says such rules are
  anchored since 2.1.111, one public report says a deny blocked nothing (anthropics/claude-code#120809); not measured.
  `Edit` rules cover every built-in editing tool; a path rule on `Write`, `Glob`, `Grep`,
  `NotebookEdit` or `MultiEdit` is accepted and never consulted → `42-permissions-rule` (ERROR). The errors page
  describes a start-up warning for all of them but `Grep`. `*` alone is no such path: an allow `Write(*)` or `NotebookEdit(*)`
  pre-approves the tool in the working directories (permissions, read 2026-12-30). An allow rule
  whose path is not a usable gitignore pattern approves nothing. Not checked by audit.py.
- **Negation `!`** (deny and ask only) carves paths out of the `path`/`./path` rules listed
  **before** it, in the **same source**: `Read(*.env)` then `Read(!sample.env)`. A `!` rule listed
  first carves nothing; one in project settings does not reopen a managed deny; `!~/…` cannot reach
  an anchored rule; a carve-out cannot reopen a file under a directory denied as a whole. Not checked.
- **MCP** — `mcp__<server>` or `mcp__<server>__*` (every tool of the server), `mcp__<server>__<tool>`.
  In allow, a glob is accepted only after a literal `mcp__<server>__` prefix. **An `mcp__` rule with
  parentheses is skipped when the file loads** → **`42-permissions-rule`** (ERROR), except a deny or
  ask rule on one parameter of one tool, `mcp__<server>__<tool>(param:value)`, from 2.1.352
  (permissions, "Match a parameter on an MCP tool", read 2026-12-26). Note the divergence with hook matchers: bare
  `mcp__<server>` matches all its tools here, and none in a matcher. **Except** for a server whose
  normalized name (`.` and spaces become `_`) contains `__` or ends in `_`: as an allow rule, only
  `mcp__<whole name>__*` reaches its tools - `mcp__reports__v2` and `mcp__reports` are read as rules
  for a server named `reports` (permissions, read 2026-10-17; changelog 2.1.299). For the servers of
  the repository's `.mcp.json` → **`42-permissions-rule`** (WARN). Not measured: it needs a server.
- **WebFetch** — `WebFetch(domain:shop.example)`; `*.shop.example` covers subdomains but not the
  apex; a middle `*` never crosses a dot. Bare `WebFetch` and `WebFetch(domain:*)` differ: only the
  `domain:` form feeds the sandbox network list.
- **Parameters** — `Tool(param:value)` works in deny and ask on built-in tools
  (`Agent(model:opus)`) and, from 2.1.352, on an MCP tool; on a tool's primary field (`Bash(command:rm *)`,
  `Grep(path:docs/**)`) it is ignored with a start-up warning. An allow rule takes no parameter. For `Write`,
  `NotebookEdit`, `Glob` and `Grep`, those two are `42-permissions-rule` (ERROR); a misspelt parameter name is not
  reported.
- Use canonical tool names (`tools-reference`), not transcript labels.

## Rules rejected silently vs. reported

[doc] `permissions § Tool name wildcards`. The asymmetry is the audit's point:

| Defect | deny / ask | allow |
| :--- | :--- | :--- |
| tool name matching no known tool | start-up warning (names with `_` or `*` exempt) | no warning documented [inference: silent] → **`42-permissions-rule`** (WARN) |
| unanchored glob `"*"`, `"B*"`, `"mcp__*"` | valid: matches every tool / every MCP tool | **skipped with a warning, approves nothing** → **`42-permissions-rule`** (ERROR) |
| `mcp__…(…)`, a parameter rule on one tool excepted | skipped at load, listed in the invalid-settings dialog and `claude doctor` | same → **`42-permissions-rule`** (ERROR) |
| the whole `Agent` tool (`"Agent"`, `"Agent(*)"`) | `Agent(<name>)` restricts: the documented use | no effect seen [tested]: sub-agents start with no rule in default and dontAsk modes, and auto mode drops it [doc] → **`42-permissions-rule`** (NOTICE) |

[doc] Warnings appear at **interactive** start-up; a `-p` run shows no dialog (`settings § Fix a
broken settings file`). A rule nobody saw warned about is the common case in CI.

## Workspace trust

[doc] `permissions § Project allow rules and workspace trust`; `§ What runs before you trust a
folder`; `settings § A committed key doesn't reach teammates`.

- `permissions.allow`, `additionalDirectories`, `extraKnownMarketplaces` and most `env` values from
  the shared file wait for the trust dialog. `deny` and `ask` apply at once — they only restrict.
- Trust is keyed on the git repository root; nested repositories need their own.
- `claude -p` and the SDK never show the dialog: shared **allow rules are not used** (a stderr
  warning says so), while **hooks, `env`, `apiKeyHelper` and `.mcp.json` servers are used**. A
  pipeline that relies on project allow rules is running on prompts it cannot answer [inference].
- A skill's `allowed-tools` is never gated by trust.

## What a repository should not carry

- **`24-settings-env`** (WARN) — `env` in the shared file setting a variable that routes requests or
  carries a credential (`ANTHROPIC_BASE_URL`, `ANTHROPIC_API_KEY`, `*_TOKEN`, `*_SECRET`…). [doc]
  `env` values are plain text, reach every subprocess, and from a project file apply after trust —
  or at once in `-p` (`settings-reference § env`). Some variables are dropped from project and local
  `env` since v2.1.251 (`CLAUDE_CONFIG_DIR`, `HOME`, `TMPDIR`, `XDG_*`…); the credential and endpoint
  variables above are not among them. [house] The warning cites CVE-2026-21852 (Check Point
  Research) — an external source, not the docs.
- **`43-mcp-approval`** (WARN) — `enableAllProjectMcpServers` or `enabledMcpjsonServers` committed
  in the shared file. [doc] In an untrusted folder the shared file's approval is ignored; after trust
  it is honoured, and in `-p` `.mcp.json` servers connect "approved or not"
  (`settings-reference § enableAllProjectMcpServers`; `permissions § What runs before…`). Claude
  Code itself writes these keys to `settings.local.json`. [house] An approval shipped with the code
  is how CVE-2025-59536 worked (external source); approvals stay local.
- [doc] Keys a repository cannot set for you at all are the `24-settings-scope` findings above.
- **`50-security-broad-allow`** — allow rules that grant arbitrary code execution. [doc] Entering auto
  mode, Claude Code drops "broad allow rules that grant arbitrary code execution": blanket
  `Bash(*)` or `PowerShell(*)`, wildcarded interpreters like `Bash(python*)`, package-manager run
  commands, `Agent` allow rules, `Monitor` allow rules; "narrow rules like `Bash(npm test)` stay in
  effect" ([permission-modes](https://code.claude.com/docs/en/permission-modes)). Committed in the
  shared file, each approves that code for everyone who clones and trusts the repository, with no
  prompt. Same for a bare `WebFetch` or `WebFetch(domain:*)`: every host is reachable
  ([permissions](https://code.claude.com/docs/en/permissions)). High when every command passes
  (`Bash`, `Bash(*)`), medium for the rest. `Agent` is the exception, and this check does not
  report it: the Manual-mode table of [permissions](https://code.claude.com/docs/en/permissions)
  does not list the Agent tool among those that ask, its `Agent(<name>)` rules are documented for
  deny (and parameter rules for deny and ask), and [tested] a sub-agent started and answered with
  no rule at all, in default and in dontAsk mode, while a deny on `Agent(general-purpose)` refused
  the call. A whole-tool `Agent` allow rule is therefore reported as a rule with no effect
  (`42-permissions-rule`, NOTICE), not as code execution. The fix is narrowing, not deleting: name the exact
  commands the team runs (`Bash(npm test)`, `Bash(npm run lint)`) and the domains it fetches
  (`WebFetch(domain:docs.shop.example)`); a person who wants broader approvals keeps them in their
  own `settings.local.json` or user settings. A named subagent (`Agent(Explore)`) or a folder of
  scripts (`Bash(pwsh scripts/*)`) is narrower and not reported. In a `settings.local.json` git does
  not track, the same rule is a WARN about your own sessions of the project, not an ERROR for
  everyone.

## `settings.local.json` and git

[doc] `settings § Keep personal settings out of a repository`.

- Claude Code adds `**/.claude/settings.local.json` to the **global** git excludes the first time
  **it** writes the file; a file created by hand is not ignored until someone adds it.
- Since v2.1.211 the file lives at the **repository root** even when the session starts in a
  subdirectory (not in a worktree: the main checkout's root).
- A **tracked** local file (or a symlinked `.claude`) is treated as repository-supplied: its allow
  rules wait for trust (`permissions § When your local settings file needs trust`).
- **`24-settings-local`** (WARN) — the file exists and the **repository's own** ignore rules do not
  cover it. audit.py disables `core.excludesFile` on purpose [house]: a global exclude protects one
  machine, and the same repository reads differently on the next clone. The message says the global
  exclude is not counted, and that a file created by hand must be added to `.gitignore`. A file already
  tracked by git is reported as COMMITTED, even when an ignore rule covers it since. Both answers come
  from git itself, so a package audited from a subfolder of its repository is judged by that
  repository; outside a repository, or when git is missing, nothing is said.

## Status line and output style

- **`24-settings-statusline`** — (WARN) the `statusLine` command names a script that does not exist;
  (ERROR) `refreshInterval` below 1, the documented minimum (`statusline § Manually configure`).
  [doc] A script that exits non-zero or prints nothing gives a **blank** line, not an error; the
  status line also stays blank until the folder is trusted (debug log: `Status line command skipped:
  workspace trust not accepted`), and is off when `disableAllHooks` is `true` outside managed
  settings (`statusline § Troubleshooting`).
- **`24-settings-output-style`** — [doc] `outputStyle` is **case-sensitive**; a value that does not
  match exactly (`explanatory`) gives the **Default** style, silently, while `/output-style` ignores
  case (`output-styles`). WARN when the value differs from a known style by case only; NOTICE when it
  matches no built-in and no project style (it may be a user or plugin style). Built-ins: `Default`,
  `Explanatory`, `Learning`, `Proactive`, `Concise`.

## A Bash deny is not a security boundary

[doc] `permissions § What a Bash rule doesn't match`: a Bash rule matches the command text Claude
writes. `Bash(curl *)` in deny does not stop `/usr/bin/curl …` or `sh -c 'curl …'`; `Bash(git push *)`
does not stop `git -C . push`. Read/Edit denies cover built-in tools and recognised file commands
(`cat`, `sed`, redirections), not `grep -r` nor a script that opens files itself.

For enforcement that does not depend on spelling, the doc points to **sandboxing** (OS-level,
filesystem and network, Bash and its children) and to a `PreToolUse` hook for custom inspection
(`permissions § How permissions interact with sandboxing`). With the sandbox on and
`autoAllowBashIfSandboxed` set to `true`, a bare `Bash` ask rule no longer prompts for sandboxed
commands; content-scoped ask rules and explicit denies still apply. The default of that key is
`false` since v2.1.324 ("Before v2.1.324, the default was `true`", settings-reference; the Claude Code
changelog lists the change in its 2.1.325 section and has no 2.1.324 one): where no settings file (managed,
user, project or local; the key is "Any file") sets it to `true`, sandboxed commands go through the regular
permission flow, a bare ask rule included. [house] A deny list guards the
model's usual spelling; "secrets protected by `Read(./.env)`" is only true together with the sandbox.

- **`50-security-sandbox-weakened`** (NOTICE) — `true`, in the project or local file, for a key that weakens the sandbox ("Each one weakens the sandbox", sandboxing; what each does, settings-reference):
  `enableWeakerNestedSandbox` (in an unprivileged container the inner sandbox bind-mounts the container's /proc, which "exposes process information"), `enableWeakerNetworkIsolation` (macOS TLS trust service: "a potential data exfiltration path"),
  `network.allowAllUnixSockets` (every Unix socket), `network.allowLocalBinding` (macOS: listen on ports, reach any localhost port; no effect on Linux).
  `allowNestedUserNamespaces` is not here: it is "User or managed" and ignored in a repository's files (above).
  What the sandboxing page says of two of them [doc]: `enableWeakerNestedSandbox` - "Only use this setting when the outer container already provides the isolation boundary you need, since the setting exposes process information to sandboxed commands that a fresh `/proc` mount would hide"; `network.allowLocalBinding` on macOS - "A localhost service that doesn't require authentication, such as a debugger, can then act for the command outside the sandbox".
  Exempt the file (all its keys) with the reason, e.g. a CI container. Under an admin-required sandbox the four's `true` is ignored in a repository's files (sandboxing); audit.py cannot see managed settings.

## Not checked by audit.py

User, managed and `--settings` files; a broad deny shadowing a narrower allow, and conflicts across
files; path rules on `Write`/`Glob`; unusable gitignore patterns; `!` ordering and cross-source
carve-outs; `Bash(command:…)` parameter rules; wildcards before the subcommand; a tracked
`settings.local.json`; allow rules a `-p` pipeline depends on. Confirm what loaded with `/status`
(setting sources), `/permissions` (each rule and its file) and `claude doctor` (what was dropped).
