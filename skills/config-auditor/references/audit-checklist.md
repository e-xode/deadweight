<!-- The worked examples in these references (skill names like `shop-ssr`, `api-socket`,
     `ui-scss`) describe one fictional project: an online shop. It is invented, and it is
     deliberately not `foo`/`bar`: a model learns from the SHAPE of an example. -->

# Audit checklist

Contents: [How to run](#how-to-run) · [`CLAUDE.md`](#claudemd) · [Skills](#skills) · [References](#references) · [Evals](#evals) · [Agents](#agents) · [Rules](#rules) · [Hooks](#hooks) · [Settings and permissions](#settings-and-permissions) · [MCP](#mcp) · [Plugins](#plugins) · [Cross-cutting](#cross-cutting) · [Required exit](#required-exit)

Verified against the docs on 2026-09-23 (Claude Code 2.1.280). Each item is tagged `[AUTO]` with
the check id that covers it, or `[MANUAL]` — the qualitative half no script sees. Severity follows
one rule: **ERROR** when the harness rejects or silently ignores the thing, **WARN** for a probable
defect or a house convention the project opted into, **NOTICE** for what names a file without being a
defect (a house convention by default, what cannot be verified from the repository), **INFO** for a
measurement every run emits. Counters and the floor leave INFO out; a report never does.

## How to run

```bash
claude plugin validate --strict .        # upstream: manifests, SKILL.md frontmatter
python3 ${CLAUDE_SKILL_DIR}/scripts/audit.py
```

Then, in a fresh session, confirm what the harness actually loaded — `audit.py` reads files on disk:

- `[MANUAL]` `/context` and `/doctor` — the real cost of the listing and its biggest contributors.
- `[MANUAL]` `/skills`, `/skill-doctor` — per-skill cost and invocation counts.

## `CLAUDE.md`

- `[AUTO 01-claude-md-exists]` Present at `./CLAUDE.md` or `./.claude/CLAUDE.md`; an `AGENTS.md` alone is INFO.
- `[AUTO 01-claude-md-lines]` ≤ 200 lines — the documented target, for each of `./CLAUDE.md`, `./.claude/CLAUDE.md` and `./CLAUDE.local.md`.
- `[AUTO 01-claude-md-size]` ≤ 12 KB per memory file — house proxy, movable per project through the overlay.
- `[AUTO 01-claude-md-import]` Every `@path` import resolves, relative to the importing file, in `CLAUDE.md` and in the files it imports (four hops); a missing file is reported even where Claude Code would not import the path as written.
- `[AUTO 01-claude-md-import-syntax]` No `@path` is stopped by what sits next to it, or names a kind of file Claude Code never imports: behind a `.md` closing punctuation loads and anything else stops it, behind other files a `.` or a `,` stops it too, text left against the `@` - `(`, a quote, a `[` or `*` that Markdown does not pair - stops it, nothing loads from an image, a link target or HTML, and `.mdc`, `.markdown` and similar never load (tested on 2.1.358, `evidence.json`; the docs do not state it). Fix: a space or a line end after the path, or rename the file to `.md`; check with an `InstructionsLoaded` hook. See [claude-md-anatomy.md](./claude-md-anatomy.md#imports).
- `[AUTO 01-agents-md-unread]` An `AGENTS.md` beside a `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` is imported or it is not read; the path resolves from the importing file (`@../AGENTS.md` from `.claude/CLAUDE.md`), imports are followed four hops, and an `@` in code is not an import.
- `[AUTO 54-agents-md-import]` No `@path` import in an `AGENTS.md` or `AGENTS.override.md` read by both agents in a repository that carries an `AGENTS.override.md` (an `AGENTS.md` beside an override, and an override no `CLAUDE.md` imports, are skipped): Claude Code expands it, Codex passes the line as text (Codex source, read; not run).
- `[AUTO 54-agents-md-variant]` No `AGENTS.override.md` / `AGENTS.local.md` relied on for Claude Code: Claude Code reads neither, Codex reads `AGENTS.override.md`, and no agent documents reading `AGENTS.local.md`. Silent when a `CLAUDE.md` imports the file. See [agents-md-anatomy.md](./agents-md-anatomy.md).
- `[AUTO 01-claude-local]` `CLAUDE.local.md` is ignored by the repository's git rules.
- `[AUTO 12-no-code-comments]` No `//` or `/* */` outside code blocks (fenced or indented).
- `[MANUAL]` Every line passes the deletion test: "would removing this cause Claude to make mistakes?"
- `[MANUAL]` One `IMPORTANT` at most; nothing Claude already does without being told.
- `[MANUAL]` No section duplicates a skill; nothing contradicts a rule.

## Skills

- `[AUTO 02-skill-frontmatter]` Frontmatter parses; `name` and `description` present.
- `[AUTO 02-frontmatter-early-close]` No `---` before the closing line of a frontmatter, in a skill, agent, rule or command: Claude Code closes the frontmatter at the first `---` it meets, inside a value, quotes or a comment (2.1.309 for skills, agents, rules and commands; 2.1.317 for skills, an agent, a hook command and a comment line).
- `[AUTO 02-skill-unknown-field]` No field outside the twenty documented ones — an unknown field is ignored without an error.
- `[AUTO 02-skill-md-exists]` Every skill folder has a `SKILL.md`; no folder named `synced`, and no folder or `name` `anthropic-skills` / `anthropic-skills:*`, outside a plugin (reserved: ERROR); no `SKILL.md` in a category folder - `.claude/skills/<category>/<skill>/` in a project, `skills/<category>/<skill>/` in a plugin whose `plugin.json` does not list that folder under `skills` (not loaded: WARN). `02-skills-dir` (INFO) counts the plugin skills that load from outside the one directory the one-level checks read: the first path `plugin.json` lists (`"./"` being `skills/` when there is one, the root otherwise), or `skills/`. It also says when a `SKILL.md` at the plugin root is a skill Claude Code loads: no check reads that one.
- `[AUTO 03-skill-name-matches-folder]` `name` equals the folder name.
- `[AUTO 04-skill-description-length]` Description 80–1,024 chars; description + `when_to_use` ≤ 1,536 (listing cutoff).
- `[AUTO 04-skill-description-antitrigger]` An anti-trigger clause — house convention.
- `[AUTO 04-skill-description-brackets]` No `<` or `>` (claude.ai upload and `quick_validate` reject them): WARN in a plugin, NOTICE in a project.
- `[AUTO 05-skill-md-size]` / `[AUTO 21-skill-md-compaction]` ≤ 50 KB hard, ≤ ~20 KB effective (compaction re-attach).
- `[AUTO 06-skill-duplicate-name]` Unique `name` among the skills that load - in a plugin, across `skills/` and every directory `plugin.json` lists. A skill that sets no `name` answers to its folder's name and is compared under it.
- `[AUTO 15-skill-index]` A skill the model cannot reach by itself (`disable-model-invocation`, `skillOverrides` off) is named in the Skills index — house convention. A `paths:` skill surfaces on a matching read and is not required. A listed skill named in the index is a house NOTICE as well.
- `[AUTO 19-frontmatter-quoting]` Scalars containing `': '` are quoted (a ` #` comment is cut first); a plain value that opens and closes `[...]` or `{...}` and goes on is quoted. Read in skills, agents and commands (a command loads and runs with an unquoted `argument-hint: [--dry-run] [path]`, measured on 2.1.317: the defect is strict YAML, not loading; a public report says a strict parser dropped the whole command, anthropics/claude-plugins-official#6885, reporter's claim; what the unquoted hint does to the argument hint of the interactive menu was not measured).
- `[AUTO 28-skill-anchors]` Every repository path a skill names under the folders the check reads (`src/`, `server/`, `scripts/`, `electron/`, `docker/`, `app/`, `lib/`, `packages/`, `test/`, `tests/`) exists — paths elsewhere (`docs/`, `config/`...) are not checked; paths git ignores or outside the repository are listed as unverifiable, not counted. A path every mention of which reads "There is no `x`" is not an anchor: "there is/are no" opens the sentence (after `.`, `!`, `?` or a line start; after a label - Note, NB, FYI, Heads-up, Warning, Caution, Important, Reminder, Update, Deprecated, Removed, Changed, Remarque, Attention - only when the path then ends the clause with `.`, `!`, `)` or "in", "here", "anymore", "yet" ending the clause - not before a `,`, `;`, `:`, `?` or dash), only emphasis stands between it and the path, and after the path comes the end of the clause or "in", "here", "yet", "anymore" ("There is **no `src/seo.config.js`** in this project"). "There is no `x` file", a bare "no", "never" or "without" before a path, and "If there is no `x`" still are anchors. A path not on disk that reads as a template or a placeholder - a name in brackets or angle brackets (`src/api/[feature]/[action].js`, `src/<kind>/index.ts`), an elided `/.../`, a sample name - is counted neither live nor dead: the INFO line gives their number and the first of them. So is an absolute path holding a name in angle brackets (`/app/logs/<name>.log`).
- `[AUTO 32-skill-name-shape]` / `[AUTO 32-skill-name-reserved]` Lowercase, digits, single hyphens, ≤ 64; no `anthropic` / `claude`. Shape is a WARN (the spec rejects it on upload or packaging); a plugin's own `<name>:` prefix is accepted.
- `[AUTO 33-description-overlap]` Close descriptions exclude each other, `description` + `when_to_use` read together; a one-way exclusion names the missing side (WARN), a pair neither side separates is a NOTICE. An exclusion counts in its own clause: its sentence (past "e.g." and "i.e."), and a bulleted list under it. Known limit: an exclusion written in the NEXT sentence ("Do not use for refunds. Those go to `shop-refunds`.") is not seen.
- `[AUTO 40-skill-not-loaded]` No `SKILL.md` outside a location Claude Code loads.
- `[AUTO 48-agents-dir-skills]` No skill kept only in `.agents/skills/`: Claude Code does not load it. Link it into `.claude/skills/` to share it between tools.
- `[AUTO 55-cursor-*]` Cursor rules are `.mdc` (a `.md` in `.cursor/rules/` is ignored), each has `alwaysApply`, `globs` or a `description`, and every `globs` matches a file; no legacy `.cursorrules`. See [cursor-anatomy.md](./cursor-anatomy.md).
- `[AUTO 56-copilot-*]` Copilot instruction files end `.instructions.md`, each has `applyTo` or `description`, every `applyTo` matches a file; no chat mode left in `.github/chatmodes/`. See [copilot-anatomy.md](./copilot-anatomy.md).
- `[AUTO 55-cursor-reads-claude-md, 56-copilot-reads-claude-md]` Where Cursor or Copilot also works on the repository, `CLAUDE.md` does not give them Claude Code-only instructions (`/compact`, the `Task` tool, `.claude/agents/`): Cursor applies `CLAUDE.md` to every conversation, Copilot's agent reads it.
- `[MANUAL]` `CLAUDE.md` and the other agents' files (`AGENTS.md`, `copilot-instructions.md`) do not contradict each other. Gemini CLI: doctrine only, [gemini-anatomy.md](./gemini-anatomy.md).
- `[AUTO 49-plugin-var-in-project]` No `${CLAUDE_PLUGIN_ROOT}` / `${CLAUDE_PLUGIN_DATA}` used in a project skill: substituted only in plugin skills.
- `[AUTO 50-security-*]` Security family, own grade (high ERROR, medium WARN, low NOTICE): no allow rule granting arbitrary code execution, no unpinned stdio MCP server, no download-and-run command, no hidden bidi/tag character, no literal secret in settings `env`, no plain-http remote MCP server, no `additionalDirectories` wider than the project, no `claude -p` isolated by allow/deny lists alone. The `claude -p` check reads scripts of at most 1 MB and skips a line of more than 20,000 characters as written: a file nobody wrote by hand is not read as a script.
- `[AUTO 51-stale-command]` / `[AUTO 28-config-anchors]` / `[AUTO 52-claude-md-tree]` / `[AUTO 53-no-verification-command]` Instructions match the repository: named commands are defined, named paths exist, no file tree in CLAUDE.md, a verification command is named where the repository has one.
- `[MANUAL]` Twin skills name each other with a crossed anti-trigger in their descriptions (antipattern B6). A "Division of responsibilities" table is optional, kept once and pointed to, never copied into each twin.
- `[MANUAL]` Description says what and when, in the third person, without shouted imperatives.
- `[MANUAL]` `SKILL.md` is method + index; `allowed-tools` of a committed skill reviewed (not gated by workspace trust).
- `[MANUAL]` A `` !`cmd` `` injection cannot fail the whole invocation (`|| true` where exit 1 is normal).

## References

- `[AUTO 16-reference-size]` > 100 lines open with a `Contents:` block; > 300 lines split — house convention (the docs ask only for a table of contents).
- `[AUTO 25-orphan-reference]` Every reference (`references/`, `reference/`, or a `.md` at the skill's root) is linked from its own `SKILL.md` — one level deep. Only `SKILL.md` is read: a reference that a script or program of the skill names in its output is still reported, as the docs ask every reference to be linked from `SKILL.md` (best practices: "All reference files should link directly from SKILL.md"); exempt it with the reason when the program is how the skill routes.
- `[AUTO 07-skill-broken-link]` / `[AUTO 20-relative-links]` Relative links resolve, reference definitions included (`[label]: ./path`, when the page uses the label outside code). A link inside a quoted sentence is text to write, not a link: an odd number of `"` before it on its line and an odd number after it before its block ends (paragraph, list item, table row, heading). [limit] A link between two lone inch marks reads as quoted.
- `[MANUAL]` One topic per file; no critical rule lives only in a reference.
- `[AUTO 46-doctrine-copy]` A project reference named like one of this plugin's `*-anatomy.md` files or skill-runtime-mechanisms.md,
  or sharing most of its code terms with them (15 terms at least), restates the doctrine instead of recording the project's decisions.
  Known limit: a copy named `semantic-layer.md` or `runtime-data.md` is not matched by its name, since both are common names in data
  repositories; under 15 code terms it goes unseen.
  Keep the decisions and their reasons; point to this skill for how the harness works.

## Evals

- `[AUTO 26-evals-*]` Suite parses, ≥ 3 cases, ids consistent; coverage per skill. A missing `expected_output` is a NOTICE. At least one anti-trigger case (`should_trigger: false`, in any JSON of the skill's `evals/`) — house convention.
- `[AUTO 39-eval-*]` A suite can fail: a fact is graded by `tool_used`, not by a judge; not every grader is a judge (graders listed in `case.yaml` count); cases that measure files have a fixture (`scaffold_script` or `context.add_dirs`).
- `[MANUAL]` The anti-trigger case is a genuine near miss; a case passes WITH the skill and fails without it.

## Agents

- `[AUTO 08-agent-frontmatter]` Frontmatter in none of the eight shapes the validator rejects (ERROR: the agent does not load; the shapes are listed in agent-anatomy.md); `---` on line 1; `name` and `description` present; no `:` in `name`, no leading `-`, ≤ 256 chars; no duplicate `name`. In a plugin, an empty or unparsable frontmatter is a WARN: the agent loads under its filename.
- `[AUTO 08b-agent-description]` 80–900 chars with an anti-trigger clause — house convention.
- `[AUTO 09-*]` Listed in `## Agents directory` and back — house convention (WARN).
- `[AUTO 23-agent-tools]` Every tool resolves (tools-reference); `Task` is an alias (NOTICE); `Agent(<type>)` in a subagent definition is ignored (WARN), except for the agent the `agent` setting names; a tool removed from sub-agents, or from Claude Code (`TaskOutput`, 2.1.277), is a WARN; ERROR only when no entry resolves.
- `[AUTO 23-agent-model]` An alias (`sonnet`, `opus`, `haiku`, `fable`, `best`, `opusplan`, `inherit`; `[1m]` goes on an alias other than `inherit` or on a full name), an id starting with `claude-` (or after `.`, `/`, `:`) or a Bedrock ARN; anything else is a NOTICE (a provider deployment name is free-form).
- `[AUTO 23-agent-permission-mode]` A documented mode; `bypassPermissions` declared by a subagent is not honoured.
- `[AUTO 23-agent-skills-preload]` Preload targets exist (a `plugin:skill` target is INFO).
- `[AUTO 23-agent-frontmatter-keys]` No key outside the nineteen documented (`autoCompactWindow` since 2.1.296); in a plugin, no `hooks` / `mcpServers` / `permissionMode`; `autoCompactWindow` is a plain integer of `100000` or more (WARN otherwise: `200k` reads as 200 and the field is ignored, sub-agents).
- `[MANUAL]` `tools` is the minimum; `memory` re-enables Read, Write and Edit.
- `[MANUAL]` The delegation carries an objective, an output format, the tools and sources, and boundaries.

## Rules

- `[AUTO 14-rule-no-paths]` A frontmatter block holds a non-empty `paths:`.
- `[AUTO 14-rule-unknown-field]` `paths` is the only field read (`globs:` is ignored).
- `[AUTO 22-rule-glob-match]` Every glob matches a file (`\[` escapes; an unclosed `[` matches nothing); a glob into a directory git ignores is NOTICE, not in the floor.
- `[AUTO 14-rule-size]` / `[AUTO 14-rule-code-comments]` / `[AUTO 14-rule-english-only]` House conventions.
- `[AUTO 14-ondemand-file-size]` (NOTICE) A subdirectory `CLAUDE.md` / `CLAUDE.local.md` (found beside any tracked file, git-ignored or not), a rules file of a subdirectory's `.claude/rules/`, or a path-scoped rule of the project, over 40,000 characters (counted as `wc -m` does: a CRLF is two): past the per-file limit Claude receives only its start (memory, v2.1.309). 40,000 is the 200K-window limit; a 1M window allows 150,000 to 200,000, which the audit cannot see. `@path` imports are not added, and a folder that holds no tracked file is not visited; the rules of a subdirectory are read from the disk.
- `[MANUAL]` A rule meant to guard file **creation** does not rely on `paths:` — since 2.1.288 a `Write` loads it, but with the tool's result, after the file is written (measured 2.1.302; `evidence.json`, `manual-rule-guards-creation`).
- `[MANUAL]` Two rules never contradict each other: Claude may pick one arbitrarily.

## Hooks

- `[AUTO 35-hooks-skill-event]` A skill's frontmatter declares none of `PreCompact`, `PostCompact`, `SessionEnd`, `InstructionsLoaded`, `CwdChanged`, `SubagentStop`: accepted, never fired (measured 2.1.309 and 2.1.317; the docs list no such restriction).
- `[AUTO 35-hooks-parse]` / `[AUTO 35-hooks-shape]` Valid JSON; known handler type with its required field; `onFailure` is `continue` or `block`, and `block` sits where it acts - a command, http or mcp_tool (2.1.328+) hook, not on `Stop`/`SubagentStop`/`TaskCompleted`/`TeammateIdle`, not on an `async` one (NOTICE).
- `[AUTO 35-hooks-event]` One of the thirty-five events.
- `[AUTO 35-hooks-matcher]` No matcher on a matcherless event; no bare `mcp__<server>` (use `mcp__<server>__.*`); no permission rule (`Bash(git *)`) as a matcher or as one of its `|` alternatives (it goes in `if`).
- `[AUTO 35-hooks-if]` `if` only on tool events, one rule, no `&&` / `||`.
- `[AUTO 35-hooks-timeout]` NOTICE: no explicit timeout where the default is long; the per-event default is named. Not reported on an `async: true` hook.
- `[AUTO 35-hooks-command]` The script exists; a script run directly is executable; no `CLAUDE_PLUGIN_ROOT` in a project hook; no `./` path in a skill's hook (it resolves from the working directory).
- `[AUTO 35-hooks-relative-path]` No script run by a relative path: it is read from the current directory, which follows Claude when it changes folder (WARN where the failure can block and in a plugin, NOTICE elsewhere). Write `"$CLAUDE_PROJECT_DIR"/…`, or `"${CLAUDE_PLUGIN_ROOT}"/…` in a plugin.
- `[AUTO 35-hooks-context]` What a context-injecting event prints is paid every session.
- `[MANUAL]` A blocking policy exits 2, not 1. Hooks inline in `plugin.json` are reviewed by hand — `audit.py` does not read them; skill and agent frontmatter hooks are read.

## Settings and permissions

- `[AUTO 24-settings-parse]` Valid JSON object - strict JSON: a `//` comment or a trailing comma is a syntax error, and Claude Code then loads nothing from the file, its deny rules and hooks included (documented; measured on 2.1.357). An empty file, or one holding only blank lines, is not an error (measured on 2.1.357). A file this auditor cannot read - a number of thousands of digits, a nesting past its recursion limit - is reported as not read, not as invalid.
- `[AUTO 24-settings-scope]` No key outside its documented scope, nested keys (`sandbox.*`, `permissions.denyInsteadOfPrompting`: user or managed settings and `--settings` only) included; no opt-out `false` the shared file cannot set. No `env` entry a project's settings cannot set (`XDG_*`, `CLAUDE_CODE_TMPDIR`, the OpenTelemetry exporter variables...): Claude Code drops it, with a warning under `--debug` (an interactive session also notes the telemetry group; `-p` shows none).
- `[AUTO 24-settings-default-mode]` No `bypassPermissions` / `auto` default mode in a project file.
- `[AUTO 24-settings-env]` No credential or request-routing variable in the shared file.
- `[AUTO 24-settings-local]` `settings.local.json` ignored by the repository's git rules.
- `[AUTO 24-settings-skill-overrides]` Keys name a project skill, or are NOTICE (bundled, user, synced); a `plugin:skill` key is WARN, plugin skills are not affected by `skillOverrides`.
- `[AUTO 24-settings-statusline]` / `[AUTO 24-settings-output-style]` The script exists, `refreshInterval` ≥ 1; the style name matches exactly.
- `[AUTO 42-permissions-conflict]` No rule both allowed and denied or asked.
- `[AUTO 42-permissions-rule]` Allow rules name known tools, no unanchored glob, no `mcp__…(…)` other than a deny or ask `mcp__server__tool(param:value)`, `:*` only at the end of a `Bash` or `PowerShell` pattern; a whole-tool `Agent` allow rule has no effect (NOTICE); a path rule never starts with `$HOME/`, which is not expanded (write `~/`); a path rule names `Edit` or `Read`, never `Write`, `NotebookEdit`, `MultiEdit`, `Glob` or `Grep` (ERROR; `*` alone is no path, nor is a parameter in deny or ask, `Grep(glob:*.env)`); a removed tool (`TaskOutput`) approves nothing (WARN); `mcp__<server>` for a `.mcp.json` server whose name contains `__` or ends in `_` approves none of its tools - write `mcp__<server>__*` (WARN); `allow`, `ask` and `deny` are lists and `permissions` is an object - a list written as a string or as `null`, or `permissions` written as a list, is a value Claude Code rejects, and the whole file stops loading (ERROR; measured on 2.1.357 for a string under each of the three, for `null` under `allow`, and for `permissions` as a list). `"permissions": null` was not measured and is not reported.
- `[AUTO 42-permissions-path-anchor]` An absolute path in a `Read` or `Edit` rule starts with `//`, not with a single `/` (WARN). For a drive letter the documented form is `//c/Users/**`; `C:/Users/**` is a NOTICE.
- `[AUTO 24-settings-unknown-subkey]` Every field of a closed object (`attribution`, `permissions`…) is documented (WARN when the unknown subkey of `permissions` holds `deny` or `ask`: those rules never apply; measured for `deny` on 2.1.309 and 2.1.317, `ask` is the same mechanism, not measured), and every field of a `modelSettings.<model>` entry. `"attribution": false` is valid since 2.1.281.
- `[AUTO 24-settings-value]` `autoCompactWindow`, at the top level or under `modelSettings.<model>`, is a number of tokens of at least `100000` (or `"auto"` under a model; "Claude Code caps the value at your model's context window"); otherwise a NOTICE - the page does not say what Claude Code does with another value.
- `[AUTO 24-settings-unknown-key]` A key the reference lists as removed (`taskOutputMaxChars`, 2.1.277) has no effect (NOTICE).
- `[MANUAL]` A rule the prose states and a setting can enforce is in the setting too — commit attribution first: a
  CLAUDE.md that forbids a co-author trailer, with no `attribution` in settings, holds only while the rule is read.
- `[MANUAL]` A Bash deny is not a security boundary; sandboxing is.

## MCP

- `[AUTO 43-mcp-shape]` `.mcp.json` parses (a valid file this auditor cannot load - a number of 5,000 digits, nesting past the interpreter's limit - is said "not read", here and for `hooks/hooks.json` and a settings file); a `url` has a `type`; no `"type": "sdk"` entry, which Claude Code skips (ERROR); SSE is deprecated (NOTICE).
- `[AUTO 43-mcp-secret]` No literal credential — reference `${VAR}`.
- `[AUTO 43-mcp-credential-var]` No protected credential variable in a remote `url` or header (read as empty): the five the docs name, and eight more measured on Claude Code 2.1.294.
- `[AUTO 43-mcp-approval]` No server approval committed in the shared settings file.

## Plugins

- `[AUTO 44-plugin-agent-bare-name]` A plugin's command, skill or agent asks for `subagent_type` by the bare name of an agent the plugin ships: Claude Code registers it as `<plugin>:<name>` (NOTICE; `claude --agent <bare name>` is the documented exception).
- `[AUTO 44-plugin-layout]` No component directory inside `.claude-plugin/`.
- `[AUTO 44-plugin-path]` Component paths start with `./` and stay inside the plugin (`workflows`, `themes`, `monitors` and their `experimental.` forms included since 0.26.0); a field that replaces a default directory (`agents`, `commands`, `outputStyles`, `workflows`, `experimental.themes`, `experimental.monitors`) lists every file in it.
- `[AUTO 44-plugin-version]` `plugin.json` and the marketplace entry agree.
- `[AUTO 30-plugin-cost]` / `[AUTO 36-foreign-skill]` The listing cost consumers cannot trim; no routing to a skill the plugin does not ship.
- `[AUTO 45-command-shadowed]` In a project, no command sharing a skill's name; no `name` / `paths` in a command file.
- `[AUTO 45-skill-shadowed]` In a plugin, no file of `commands/` sharing a skill's name: the command is the one that runs (reported on 2.1.348, not documented).

## Cross-cutting

- `[AUTO 17-always-loaded-budget]` / `[AUTO 29-listing-budget-derived]` House ratchet and the harness-derived ceiling.
- `[AUTO 13-no-global-scripts]` Scripts live under the skill that runs them — house convention. A script that a hook, the `statusLine`, the `subagentStatusLine`, the `fileSuggestion` command or a credential helper (`apiKeyHelper`, `awsAuthRefresh`, `awsCredentialExport`, `gcpAuthRefresh`, `otelHeadersHelper`) of `.claude/settings.json` runs, or that a hook in an agent's or a skill's frontmatter runs, is exempt; a permission rule, an `env` value or a description naming it does not exempt it.
- `[AUTO 18-see-skill-target]` Every `➜ See skill:` target exists (a skill or a `.claude/commands/` name).
- `[MANUAL]` Configuration disabled by renaming (`settings._json`, `*.disabled`, `*.bak` beside a live
  file) loads nothing and misleads a reader: restore it or delete it; git keeps the history.
- `[AUTO 11-english-only]` One declared language — house convention, exemptable. Heuristic on distinct marker words; a `.md` in a skill marked French by its name (.fr.md, `-fr.md`, `_fr.md`) or folder (`fr/`) is left alone; another locale marker (`-it.md`, `-de.md`) is not, since `ship-it.md` is an English name. A text of more than 1 MB under `src/` is not read.
- `[AUTO 58/59-semantic-*]` With `scripts/semantic.py`: contradictions and duplicates between files, read by a model, every quote checked; never counted, never in the floor.
- `[AUTO 57-runtime-*]` With `--runtime <InstructionsLoaded log>`: path-scoped rules and nested `CLAUDE.md` never loaded over the recorded sessions, rules loaded unscoped. The log is the maintainer's hook, never the agent's.
- `[AUTO 31-overlay-*]` / `[AUTO 34-*]` Exemptions carry a reason and a date, and still excuse something (`31-overlay-unused`); the floor compares one instrument only (`34-floor`; `34-audit-sha` is its alias), and names an ERROR or WARN id it did not record.

## Comparisons

A gate that compared nothing must not be read as a pass. Pick by the question asked:

| Question | Command | Nothing compared |
| --- | --- | --- |
| Did the counts rise since the floor was set? | `--check-floor` | exit 0, or 1 when `floor.json` is damaged or the audit has an ERROR; `34-floor` says it |
| The same, as a gate | `--require-floor` | exit 3 |
| Does this change add an ERROR or a WARN? | `--root <head> --against <base>` | exit 3 |

- Exit 1 is a regression, exit 2 a wrong command line. With `--json`, `comparison.state` is "held", "regressed" or "not_compared", and `comparison.reason` says why nothing was compared, or what the change declares that could not be read (a dead link in place of `.claude`, a settings file that is not valid JSON, a marketplace entry that leads nowhere).
- `--against` audits two directories of one project with the same auditor and reads neither the overlay nor the floor of either: an exemption added by the change weighs nothing. It compares check by check and file by file, so a finding fixed elsewhere does not pay for a new one.
- Get the base with `git worktree add --detach ../base <commit>`, beside the head, not inside it. `<commit>` is HEAD^1 on the merge commit of a pull request job, and on a branch what `git merge-base <target branch> HEAD` prints. Compare two clean checkouts: local files that git ignores, such as `.claude/settings.local.json`, are read too.
- "not_compared" is not a defect of the configuration: fix the job, or, for the change that adds or removes the whole configuration, have a person decide. Never answer it by going back to `--check-floor`.
- Read the findings listed as "changed": same count, other text, old and new. A defect swapped for another of the same check in the same file is there, and so is a file over its limit that grew: neither fails. A guard that was removed (a deny rule, a hook) is no finding and is listed nowhere: read the diff of the settings.
- "held" covers the root and, with `--against`, the plugins a marketplace keeps in the repository. A folder below the root, components declared in a manifest or a marketplace entry, hosted plugins and folders linked into `.claude/rules/`, `.claude/agents/` or `.claude/commands/` are not compared and nothing says so: when the diff touches one, say it, and audit that folder on its own with `--root`.

## Required exit

1. `audit.py` exits `0`. Its last lines say how many checks ran, how many had no subject in this kind of repository and, when a check stopped, how many did not run because they read its list (`Ran N checks (M skipped: …; K not run: …)`).
2. Resolve each new WARN, or exempt it in `.claude/audit.local.json` with its `reason` and `date`.
3. Propose corrections to the user. **Never auto-apply.**
