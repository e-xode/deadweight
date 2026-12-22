<!-- The worked examples in this file describe one fictional project: an online shop
     whose Cursor rules live under `.cursor/rules/`: `shop-api.mdc` (backend conventions)
     and `ui-components.mdc` (frontend conventions), organized into subfolders `api/` and
     `ui/`. It is invented, and deliberately not `foo`/`bar`: a placeholder with no domain
     teaches nothing about scoping or precedence. Where only the structure matters,
     <angle-bracket> placeholders are used instead. -->

# Cursor anatomy

Contents: [Where rules live](#where-rules-live) · [Frontmatter and the four rule types](#frontmatter-and-the-four-rule-types) · [`globs` syntax](#globs-syntax) · [`.cursorrules` (legacy)](#cursorrules-legacy) · [Size guidance](#size-guidance) · [What Cursor reads from a Claude Code configuration](#what-cursor-reads-from-a-claude-code-configuration) · [What audit.py checks, and what it does not](#what-auditpy-checks-and-what-it-does-not)

**Cursor is now Grok Build.** `cursor.com` shows the banner "Cursor is now Grok Build" and its
`/docs` and `/help` pages redirect (HTTP 308) to `docs.grok.com`, where the same pages now read
"Grok Build" where they read "Cursor" before. This file keeps the name Cursor for the product and
the `.cursor/` folders, and cites the pages at their new address. The docs now describe two
surfaces: the **Agents Window** (which reads `.mdc` rules in `.cursor/rules/`) and the **Terminal UI**
(which reads plain `.md` rules and, on the pages read 2026-12-22, `.mdc` rules as well, except
manual ones and those in subfolders; scoped ones only as a pointer to the file). The pages do not say which of the old Cursor products each one
replaces. Read again on 2026-12-22;
the quotes below were checked against the pages of that day. Before that: 2026-12-10 (when the
pages still said the Terminal UI does not read `.mdc` at all) and 2026-09-28.

Every claim below is tagged **Doc.** (an official Cursor page says it, quoted verbatim, with a
link) or **Not documented.** (the pages read for this file say nothing explicit about it — never
filled from memory). Sources: `docs.grok.com/build/agents-window/rules`,
`docs.grok.com/build/agents-window/help/customization/rules`,
`docs.grok.com/build/features/project-rules`,
`docs.grok.com/build/agents-window/help/customization/skills`,
`docs.grok.com/build/agents-window/subagents`.
No third-party blog, forum or repository is cited.

## Where rules live

**Doc.** Project rules "live in `.cursor/rules` as `.mdc` files and are version-controlled. They
are scoped using path patterns, invoked manually, or included based on relevance."
([Rules](https://docs.grok.com/build/agents-window/rules))

**Doc.** In the Agents Window the extension is mandatory; a `.md` file in the same folder is
silently ignored, not an error: "A plain `.md` file in `.cursor/rules` is ignored by the rules
system because it has no frontmatter to specify `description`, `globs`, and `alwaysApply`." and "If
you prefer plain markdown, use AGENTS.md instead."
([Rules](https://docs.grok.com/build/agents-window/rules)) — check `55-cursor-rule-ignored`.

**Doc.** The Terminal UI treats the same folder differently: "So a `.md` file you put in
`.cursor/rules` is ignored in the Agents Window and loaded in the Terminal UI. The Terminal UI
also reads the `.mdc` rules on this page, except those in subfolders."
([Rules](https://docs.grok.com/build/agents-window/rules)) A plain `.md` rule is therefore
dead weight for one surface and live for the other; an `AGENTS.md` is read by both, and so is a
`.mdc` rule that sits directly in `.cursor/rules/`. Until the pages of 2026-12-10 the same
sentence said the Terminal UI does not read `.mdc` at all.

The docs illustrate the trap with an annotated tree ([Rules](https://docs.grok.com/build/agents-window/rules)): in
`.cursor/rules/`, `react-patterns.mdc` is recognized as a project rule and `api-guidelines.md` is
ignored for its wrong extension; rules also nest in subfolders such as `frontend/`.

**Doc.** Rules are identified by full path, not filename: "Grok Build identifies rules by their full
file path, not their name alone. Two rules with the same filename in different folders both apply
if their conditions match. There are no conflicts or overrides based on filename."
([Rules, help center](https://docs.grok.com/build/agents-window/help/customization/rules)) — `api/shop-api.mdc` and a
hypothetical `ui/shop-api.mdc` are two distinct rules, not a collision.

## Frontmatter and the four rule types

**Doc.** Three frontmatter fields govern a rule: `description`, `globs`, `alwaysApply`. The docs
name four types: "Always Apply: Apply to every chat session. Apply Intelligently: When Agent
decides it's relevant based on description. Apply to Specific Files: When file matches a specified
pattern. Apply Manually: When @-mentioned in chat" ([Rules](https://docs.grok.com/build/agents-window/rules)).

The truth table, as the docs give it ([Rules](https://docs.grok.com/build/agents-window/rules)):

| `alwaysApply` | `description` | `globs` | Behavior |
| --- | --- | --- | --- |
| true | — | — | Always included; globs and description are ignored |
| false | — | provided | Auto-attached when a matching file is in context |
| false | provided | omitted | The agent reads the description and pulls the rule in when relevant |
| false | omitted | omitted | Included only when you @-mention the rule in chat |

| `alwaysApply` | `description` | `globs` | Type | Behavior |
| --- | --- | --- | --- | --- |
| `true` | — | — | Always Apply | always included; globs and description ignored |
| `false` | — | provided | Auto Attached | included when a matching file is in context |
| `false` | provided | omitted | Agent Requested | agent decides from the description |
| `false` | omitted | omitted | Manual | included only via `@`-mention |

**Doc.** The help center names the same four types differently — "Apply Intelligently" / "Apply to
Specific Files" / "Apply Manually" — and never uses "Auto Attached" or "Agent Requested"
([Rules, help center](https://docs.grok.com/build/agents-window/help/customization/rules)): two official pages, one
mechanism, two vocabularies.

**Doc.** The documented failure modes for the first two rows: "Why isn't my rule being applied?
Check the rule type. For Apply Intelligently, ensure a description is defined. For Apply to
Specific Files, ensure the file pattern matches referenced files."
([Rules](https://docs.grok.com/build/agents-window/rules)) → checks `55-cursor-rule-manual` and
`55-cursor-rule-glob`.

**Doc.** Rules also have a bounded surface: "Rules only apply to Agent (Chat). They do not apply
to Tab completion or Bugbot PR reviews."
([Rules, help center](https://docs.grok.com/build/agents-window/help/customization/rules)) The wording this reference
quoted before also named Inline Edit in that list; the page read on 2026-10-29 does not, so state
nothing about Inline Edit.

## `globs` syntax

**Doc.** "Use globs to scope a rule to specific files or directories. Separate multiple patterns
with commas." ([Rules](https://docs.grok.com/build/agents-window/rules)) Its pattern table gives the example `docs/**/*.md, docs/**/*.mdx` for `.md` and `.mdx` files
under `docs/`, comma-separated ([Rules](https://docs.grok.com/build/agents-window/rules)).

So `api/shop-api.mdc` scopes itself with something like `globs: api/**/*.ts, api/**/*.js` — one
string, comma-separated, no documented requirement to quote an individual pattern.

**Not documented.** A YAML list form (`globs: ["*.ts", "*.js"]`) for project rules. The page
describes the comma-separated string only. For *skills* — a separate mechanism, field `paths` —
a list is explicitly supported: "paths accepts a list or a comma-separated string of glob
patterns." ([Skills](https://docs.grok.com/build/agents-window/help/customization/skills)). Whether a YAML list works for
a rule's `globs` is untested behavior, not a documented shortcut, and is not assumed to work.

## `.cursorrules` (legacy)

**Doc.** Absent entirely from the current rules reference page; documented only on the help
center's migration FAQ: "The `.cursorrules` file in your project root is legacy and will be
deprecated." ([Rules, help center](https://docs.grok.com/build/agents-window/help/customization/rules)) Migration steps
given there: "Copy your `.cursorrules` content into the new rule file" ... "Delete the
`.cursorrules` file from your project root."
([Rules, help center](https://docs.grok.com/build/agents-window/help/customization/rules))

Read literally, "will be deprecated" is a future tense, not a statement that Cursor has already
stopped reading the file. **Not documented**: the date or version at which `.cursorrules` stops
being read. → check `55-cursorrules-legacy`.

## Size guidance

**Doc.** "Keep rules under 500 lines" / "Split large rules into multiple, composable rules"
([Rules](https://docs.grok.com/build/agents-window/rules)).

**Not documented**: a maximum number of rules per repository, a total budget in KB or tokens for
all of `.cursor/rules/`, or a size limit for `AGENTS.md` or `CLAUDE.md`.

## What Cursor reads from a Claude Code configuration

This is the section that matters most to a Claude Code user: Cursor does not confine itself to
`.cursor/`.

**Doc.** `AGENTS.md`, root and nested, combined by specificity: "AGENTS.md is a simple markdown
file for defining agent instructions. Place it in your project root as an alternative to
`.cursor/rules` for straightforward use cases." and "Grok Build supports AGENTS.md in the project root
and subdirectories." ([Rules](https://docs.grok.com/build/agents-window/rules)) Nested files combine rather than
override: "Nested AGENTS.md support in subdirectories is now available." and "Instructions from
nested AGENTS.md files are combined with parent directories, with more specific instructions
taking precedence." ([Rules](https://docs.grok.com/build/agents-window/rules))

**Doc.** `CLAUDE.md` is read the same way, automatically, at the root: "Grok Build reads CLAUDE.md
files the same way it reads AGENTS.md. Place a CLAUDE.md file in your project root and Grok Build
picks it up automatically." ([Rules, help center](https://docs.grok.com/build/agents-window/help/customization/rules))
It carries a stronger status than an ordinary rule, ignoring `alwaysApply` entirely: "CLAUDE.md
files are always applied to every conversation, regardless of any alwaysApply frontmatter
setting. This ensures compatibility with projects that also use Claude Code. If you need
conditional rules, use project rules in .cursor/rules/ instead."
([Rules, help center](https://docs.grok.com/build/agents-window/help/customization/rules))

Consequence: a `CLAUDE.md` written for Claude Code — it has no frontmatter, so it never declared
`alwaysApply` in the first place — becomes, inside Cursor, an implicit **Always Apply** rule on
every conversation in that repository. A persona, a protocol or a house style meant for one tool's
onboarding is applied by the other tool too, with no opt-out short of deleting or renaming the
file. Cursor's own fix for "I need this conditional" is to move that logic into `.cursor/rules/`
instead of `CLAUDE.md` — not to add a frontmatter field to `CLAUDE.md`, which the format does not
have.

**Doc.** The Terminal UI reads `AGENTS.md` and `CLAUDE.md` too, and a wider set of
names, in every directory from the repository root down to the working directory: "Within each
directory, Grok reads any of AGENTS.md, Agents.md, AGENT.md, CLAUDE.md, Claude.md, and
CLAUDE.local.md, plus every .md file in a .grok/rules/ directory."
([Terminal UI](https://docs.grok.com/build/features/project-rules)) It also reads
`.claude/rules/` and `.cursor/rules/` "for compatibility", with limits that the page states:
"Grok loads the plain *.md files sitting directly in those directories in every session:
frontmatter such as globs or alwaysApply is stripped rather than applied, and nested
subdirectories are not searched." It then reads `.mdc` rules too: "Grok also loads .mdc rules
sitting directly in .cursor/rules/: one with alwaysApply: true in full, and one with globs or a
description as a pointer to the file." ([Terminal UI](https://docs.grok.com/build/features/project-rules))
The Agents Window page sums it up in a table: a manual `.mdc` rule (no `alwaysApply`, `globs` or
`description`) does not load in the Terminal UI. So the same `.cursor/rules/` folder yields
different rules in the two surfaces: a path-scoped `.mdc` rule reaches the Terminal UI only as a
pointer to the file, not as an applied rule, and a `.mdc` in a subfolder (`api/shop-api.mdc`) does
not reach it at all.

**Not documented**: an explicit priority between `.cursor/rules`, `AGENTS.md` and `CLAUDE.md` when
all three exist at the root — only the *nested-AGENTS.md* precedence is stated, not the
cross-mechanism arbitration.

**Doc.** Skills are read from Claude Code's own folder for compatibility, alongside Cursor's:
"Skills are automatically loaded from .agents/skills/, .cursor/skills/, ~/.agents/skills/ (global
on the local machine), and ~/.cursor/skills/ (global on the local machine), including nested
project subdirectories" and "For compatibility, Grok Build also loads skills from Claude and Codex
directories: .claude/skills/, .codex/skills/, ~/.claude/skills/, and ~/.codex/skills/."
([Skills](https://docs.grok.com/build/agents-window/help/customization/skills)) A skill authored at
`.claude/skills/<name>/SKILL.md` for Claude Code is therefore also a Cursor skill, without being
copied or declared anywhere under `.cursor/`.

**Doc.** Subagents run the reverse precedence — a project's own `.cursor/` wins over the Claude
Code equivalent on a name collision: "Project subagents take precedence when names conflict. When
multiple locations contain subagents with the same name, .cursor/ takes precedence over .claude/
or .grok/." ([Subagents](https://docs.grok.com/build/agents-window/subagents)) A subagent named `<verifier>`
defined both at `.cursor/agents/<verifier>.md` and `.claude/agents/<verifier>.md` runs the
`.cursor/` prompt under Cursor; the same name under Claude Code alone still runs the `.claude/`
prompt — one name, two different prompts, depending on which tool is asked.

## What audit.py checks, and what it does not

Implemented in `audit.py` (0.20.0), measured on public repositories before release.

| Check | Reads | Fires on |
| --- | --- | --- |
| `55-cursor-rule-ignored` | `.cursor/rules/**` | a `.md` file present where only `.mdc` is read (WARN); a skill folder kept there, once per folder (WARN); a folder rule `<name>/RULE.md` (NOTICE: a format the current rules page does not name - it requires `.mdc` - so whether it loads depends on the Cursor version) |
| `55-cursor-rule-manual` | `.mdc` frontmatter | no `alwaysApply`, no `globs`, no `description`: never applied on its own (NOTICE) |
| `55-cursor-rule-glob` | `.mdc` `globs`, repository tree | a glob pattern matching no file in the repository (NOTICE: 79 % real on 98 public repositories, under the 90 % bar - the rest sat in repositories that distribute rules for others) |
| `55-cursorrules-legacy` | `.cursorrules` at the root | file present (NOTICE) |
| `55-cursor-reads-claude-md` | `./CLAUDE.md` only, with `.cursor/` present | `CLAUDE.md` names a Claude Code-only mechanism (a built-in slash command Cursor CLI does not document, the `Task` or `Skill` tool, `.claude/commands`) that Cursor applies to every conversation (NOTICE). Not counted, because Cursor has them: subagents, `.claude/skills/`, `.claude/agents/` (cursor.com/docs/context/subagents, Claude compatibility), `.claude/hooks/` and `.claude/settings*.json` (third-party hooks, on by default), and `/model`, `/clear`, `/resume`, `/rewind`, `/mcp`, `/plugin`, `/config` (Cursor CLI slash commands). |

**Not checked**: a `globs` value written as a YAML list rather than a comma-separated string —
its behavior is untested, so nothing is flagged as wrong either way; the content of a rule, a
skill, an `AGENTS.md` or a `CLAUDE.md` file, only their shape and presence.
