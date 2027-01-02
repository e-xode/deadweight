# Changelog

## 0.45.2 — 2027-01-02

`audit.py` unchanged: same findings, and a floor set with 0.45.0 or 0.45.1 still compares.

### Added

- A banner at the top of the README.

## 0.45.1 — 2027-01-01

`audit.py` unchanged: same findings, and a floor set with 0.45.0 still compares.

### Changed

- The "Support" section of the README. Every feature is there for everyone, sponsor or not; sponsoring adds one thing, dedicated support. It said that nothing was reserved for sponsors.

## 0.45.0 — 2026-12-31

**`audit.py` changed, in its logic: a floor set with 0.44.1 or earlier no longer compares.** `34-floor` says so; with `--check-floor` the floor fails no job until it is re-set (an ERROR of the audit still does): read both counts, run `audit.py --set-floor` once and commit `floor.json`. **With `--require-floor`, the CI job of the README, the job exits 3 until then**: re-set the floor in the change that moves the tag to 0.45.0. What can lower a count: `Write(*)`, `NotebookEdit(*)`, `Glob(*)` and the deny or ask rules on a parameter are no longer errors. What can raise one: a `Grep(path)` rule, a hook that runs its script by a relative path, and a plugin command with the name of a skill. With `--against`, a pull request that adds one of these three at ERROR or WARN fails.

### Fixed

- **`42-permissions-rule`: `Write(*)`, `NotebookEdit(*)` and `Glob(*)` are no longer an ERROR.** The finding said the rule is never consulted. The permissions page says that of a rule "with a path other than `*`", and that an allow `Write(*)` or `NotebookEdit(*)` pre-approves the tool in the working directories. `Write(docs/**)` and `Write(**)` are still reported, and so is `MultiEdit(*)`, whose tool is gone.
- **`42-permissions-rule`: a deny or ask rule on a parameter is no longer an ERROR**: `NotebookEdit(edit_mode:delete)`, `Glob(pattern:**/.env)`. The permissions page documents `Tool(param:value)` for deny and ask. Still reported: the same form under allow, and the parameter that holds the path (`Glob(path:docs/**)`, `Write(file_path:docs/**)`), which Claude Code ignores; the message now gives the `Read(...)` or `Edit(...)` rule to write. The name of the parameter is not checked.
- **`42-permissions-rule`: a `Grep(path)` rule is an ERROR**, as `Glob(path)` was: "A `Grep(docs/**)` deny rule doesn't stop Grep from searching `docs`" (permissions). 0.44.1 said nothing. The message gives the `Read(...)` rule to write.
- **The advice for `Write(C:/Users/**)` was `Edit(C:/Users/**)`**, which the permissions page does not document. It is now `Edit(//c/Users/**)`.
- **References.** In a plugin, a command and a skill of the same name do not follow the rule of a project, where the skill wins: the plugin page said they did. A missing script does not always exit 127: run by `sh` (where it is dash) or `python3` it exits 2, which blocks. `35-hooks-command` does read the `args` of an exec-form hook. There are thirty-five hook events, not thirty-three.

### Added

- **`42-permissions-path-anchor` (NOTICE) reports a `Read` or `Edit` rule that starts with a drive letter**, such as `Read(C:/Users/**)`. The form the permissions page documents is `Read(//c/Users/**)`. The sources disagree on the other one: the changelog of Claude Code says drive-letter rules are anchored since 2.1.111, and one public report says that such a deny rule blocked nothing (anthropics/claude-code#120809). Hence a NOTICE, which no floor counts.
- **`35-hooks-relative-path`: a hook that runs its script by a relative path**, such as `sh .claude/hooks/check.sh`. The path is read from the current directory, which follows Claude's `cd`: from a subfolder the script is not found, and with `sh` every prompt can be blocked (anthropics/claude-code#119490). WARN where the exit code of the script is the one of the hook, or `|| exit 2` follows the script, and the event can be blocked, or `onFailure` is `"block"`; NOTICE on the other events, on an `async` hook, and when what surrounds the script (`|| true`, `; exit 0`, a pipe, `set -e`) hides its exit code or leaves it uncertain. In a plugin, WARN on every event: the path is never read from the plugin's folder. A relative interpreter (`.venv/bin/python scripts/x.py`) is named with its script. Write `"$CLAUDE_PROJECT_DIR"/...`, or `"${CLAUDE_PLUGIN_ROOT}"/...` in a plugin.
- **`45-skill-shadowed` (WARN): in a plugin, `commands/<name>.md` beside a skill of the same name.** Claude Code was reported to keep the command only, so that the skill's instructions never load (2.1.348, anthropics/claude-code#118626). The documentation does not say which one wins, and `claude plugin validate` does not warn (2.1.358).

### Measured

- 2026-12-30, Linux, outside Claude Code: on a script that does not exist, `sh` (dash) and `python3` exit 2, `bash` exits 127, `node` exits 1.

### Not measured

- The four behaviours above in a running session: they come from the documentation and, where a number is given, from a public report. Nothing was run on Windows.

### Not done

- `35-hooks-relative-path` does not read a PowerShell hook, a script named without a `/` (`sh check.sh`), a path that starts with `../`, a path made with `"$PWD"` or `$(pwd)`, a relative interpreter with no script after it (`.venv/bin/python -m shop`), nor what a launcher runs (`npx`, `uv run`). It reads nothing of a command that contains `<<` (a heredoc or a here-string). It says nothing of what follows a `cd` in the same shell, wherever it goes, or a test on a file or on the current folder, whichever it is. In a plugin's agent, hooks are ignored: `23-agent-frontmatter-keys` says so.
- `45-skill-shadowed` does not read a plugin whose `plugin.json` has a `commands` key, nor a skill without frontmatter. `name` and `paths` in a plugin's command file are not reported.
- A drive letter after `//` (`Read(//C:/Users/**)`) or after a `!`, and one in `additionalDirectories` or in the sandbox paths, is not reported.

## 0.44.1 — 2026-12-29

`audit.py` unchanged: same findings, and a floor set with 0.44.0 still compares.

### Added

- A "Support" section in the README and a sponsor button on the repository. Everything stays free: nothing is reserved for sponsors.

## 0.44.0 — 2026-12-28

**`audit.py` changed, in its logic: a floor set with 0.43.0 or earlier no longer compares.** `34-floor` says so; with `--check-floor` the floor fails no job until it is re-set (an ERROR of the audit still does): read both counts, run `audit.py --set-floor` once and commit `floor.json`. No check was added, removed or changed, and the counts do not move. What changes is `--against`, and `--require-floor` in rare cases: they no longer answer `held` when something the project declares could not be read.

### Fixed

- **A dead link in place of the configuration is no longer `held`.** With `.claude` a link to a missing folder next to a `CLAUDE.md`, `--against` exited 0. It now exits 3 (`unreadable`), as for `CLAUDE.md`, `AGENTS.md`, `.mcp.json`, `.claude/settings.json`, each component folder of `.claude/`, the `skills/`, `agents/`, `commands/` and `hooks/` of a plugin, the text file git may write on Windows for a link in place of one of these folders (but for a plugin's `hooks`, which may be a script), a skills folder that `plugin.json` names and that is not there, and a link into a submodule that is not checked out, a submodule of a submodule included.
- **A marketplace entry that leads nowhere is no longer passed over.** With a `source` that is empty, an object without the fields its type requires, or a path to no folder of the repository, the plugin was not audited and nothing said so: exit 3. So does a listed plugin that is in a submodule not checked out, and a `source` that leads to an empty folder, or to one that is no plugin and has one below it (a `SKILL.md`, a `plugin.json`, a `hooks.json`, a `.mcp.json`, or Markdown in an `agents/` or a `commands/`), when the entry declares neither a component nor `dependencies`. Plugins hosted elsewhere (`github`, `url`, `git-subdir`, `npm`, `archive`, `command`) are not concerned, nor is a type this version does not know that gives an address.
- **A file broken on both sides is no longer `held`.** `.claude/settings.json`, `.mcp.json` or a plugin's `hooks/hooks.json` that is not valid JSON gives the same finding whatever is written in it, a secret included: exit 3. So does one that holds no JSON object, or whose `mcpServers` or `hooks` is not one, and a project's `.mcp.json` with servers outside `mcpServers`, which Claude Code does not load and which no finding named. Broken by the change alone, a file that is not valid JSON is a regression, exit 1, as before.
- **A broken `.mcp.json` does not pay for what its repair reveals.** The "not valid JSON" of the base cancelled out one ERROR of the same check in the repaired file. What the repair reveals is new, also when its folder is renamed in the same change; a repair with nothing to report is `held`.
- **The `.mcp.json` of a skills library is compared.** `--against` reads its servers on both sides (`43-mcp-*`); a plain run still does not.

### Changed

- **A pull request may exit 3 where 0.43.0 exited 0**, until the link, the file or the entry is repaired. The pull request that repairs it is not stopped by its base. What nothing could read in the base, behind a dead link or in a broken file, counts as new once it is repaired; a repaired marketplace entry is read in both trees, so what was already wrong in its plugin does not.
- **A regression stays a regression.** These cases replace a `held` only: with something new to report, the exit code is 1, and `message` adds what could not be read.
- **`--require-floor`** exits 3 for the same cases but for those of a marketplace entry, only where it would have exited 0.

### Unchanged

- `--check-floor` and a run without these options: same exit codes, same text, same JSON as 0.43.0, but for the version and the fingerprints.

### Not done

- One skill, agent, command or rule that is a dead link on both sides is still `held`, and so is an agent whose frontmatter is not valid YAML on both sides.
- Several checks do not follow a linked skills folder or a linked skill: a dead link or a broken relative link that appears behind one may not be reported, in a comparison as in a plain run. The README has the list of what is not compared.
- When only the base lacks a submodule that holds a listed plugin, or that a link of the configuration leads into, what is found there counts as new: check it out on both sides. One inside the root's own configuration gives exit 3.
- On Windows, git may write a link to a folder as a link to a file when the folder is not there yet, as in a fresh base worktree with a link into a submodule. What is found behind it may then count as new until git writes that link again.

## 0.43.0 — 2026-12-26

**`audit.py` changed, in its logic: a floor set with 0.42.0 or earlier no longer compares.** `34-floor` says so; with `--check-floor` the floor fails no job until it is re-set (an ERROR of the audit still does): read both counts, run `audit.py --set-floor` once and commit `floor.json`. No check was added, removed or changed. What can change a count is `46-doctrine-copy` only, whose list of names now holds those of the new documentation (a NOTICE, which the floor does not count).

### Added

- **`--against BASE` compares two trees of one project**, such as a pull request's head and its base, with one auditor. It exits 1 on an ERROR or a WARN the base does not have, by check and by file; a finding that covers several files counts for each of them. It reads neither `.claude/audit.local.json` nor `floor.json`, on either side. The plugins a marketplace keeps in the repository are compared with its root. The README has a workflow.
- **`--require-floor` is `--check-floor` that exits 3 when nothing was compared**: no floor, one set by another logic or for another layout, one in a newer format, a rise that a change of vocabulary may explain, or an audit that read nothing. A marketplace whose configuration is all in its plugins is in the last case: each plugin has its own floor.
- **Exit code 3: nothing was compared.** Both options give it when there is no configuration, when the root's configuration is missing from the checkout or may not be read, when a `marketplace.json` or a `plugin.json` cannot be followed, when git does not answer in a checkout, and when a check or the auditor stops. `--against` also gives it for an empty or wrong path, the same directory or the same commit twice (outside git, two folders with the same files, links and execute permissions), and one tree inside the other. The message says what to do.
- **`comparison` in the `--json` report** of these two options: `state` (`held`, `regressed`, `not_compared`), `reason`, `tree`, `message` and, with `--against`, the findings that are new, gone, moved or changed. `schema` stays 1.

### Unchanged

- `--check-floor` and a run without these options: same exit codes, same text, same JSON as 0.42.0, but for the version, the fingerprints and `46-doctrine-copy`.

### Not done

- `held` covers what was read, not all there is. Folders below the root, components declared in a manifest or a marketplace entry, plugins hosted elsewhere, folders linked into `.claude/rules/`, `.claude/agents/` or `.claude/commands/` and, beside other configuration, a link that leads out of the repository are not compared, and no message says so. The README has the list.
- A defect replaced by another of the same check in the same file, and a finding that grows (a `CLAUDE.md` already too long), are printed under `changed` and do not fail. A deny rule or a hook that is removed is no finding, and is not listed. NOTICEs are not compared.
- A finding whose text moves to a new file, the old file staying, is new there and fails.

### Not measured

- The whole test suite on Python 3.9. A job runs part of it there: it compiles the code, audits this repository against its floor and runs the tests of the comparisons. The rest of the suite runs on 3.11.

## 0.42.0 — 2026-12-26

**`audit.py` changed, in its logic: a floor set with 0.41.0 or earlier no longer compares.** `34-floor` says so and the floor fails no job until it is re-set (an ERROR of the audit still does): read both counts, run `audit.py --set-floor` once and commit `floor.json`. This release adds no check. What can raise a count: a missing file named by `@path` is `01-claude-md-import` (WARN) again next to a `|`, a `[`, a quote and other marks, where 0.41.0 said nothing (not where the path is quoted, in backticks or in a fenced example, nor in a URL); a file written where Claude Code reads no import (an image, a link target, HTML, an unpaired `*`, a line that is code only by its indentation) is a `01-claude-md-import-syntax` NOTICE, which the floor does not count. What can lower one: two false ERRORs are gone (below), and a file Claude Code does not load leaves the always-loaded budget.

### Fixed

- **A missing imported file is reported again.** 0.41.0 had stopped saying it wherever the path was not loaded as written, a table cell among others; 0.40.0 said it. The message now adds why Claude Code would not import it either.
- **`@path` imports are read as Claude Code consumes the Markdown around them** (issue #42): `[@x.md][1]` with no such definition, `![@x.md](url)`, `**@x.md` with stars on one side and `[x]: @x.md` load nothing; `[@x.md][]` with its definition loads and is no longer reported; `_See @x.md._` and `__Rules: @x.md__` load; the text of a list item is also read as written.
- **A path holding `__tests__` or `_x_` is cut by Markdown**, which reads emphasis there: outside a list item the file does not load, and the NOTICE says to write it as one. In a list item it loads.
- **A path starting with an accented letter or a second `@`** (`@é/a.md`, `@@shop/ui.md`) loads nothing; the NOTICE gives the spelling that does, `@./é/a.md`.
- **An import list that Markdown makes a code block is said.** A list indented right under a heading, with no blank line between, a line indented too far in a list item, or an example whose inner fence closes the outer one: the files named there do not load. 0.41.0 counted them as loaded; a present file is now a NOTICE, a missing one still a WARN. After a blank line an indented list is taken for a code sample: it does not load, and nothing is said, as before.
- **A lone tag right under a list item** opens an HTML block: behind `<rules>`, nothing is read up to the next blank line; behind `</rules>`, up to that line, the next list item or the next heading.
- **A path quoted in backticks or in a fenced example is not reported**, inside HTML or a comment and in a block opened on the line of a list or quote marker (`` - ```md ``) as well. 0.41.0 reported some of them when it paired the backticks of two list items, or missed such a block: those warnings are gone where the file does not load. Where it does, from a code span in a list item (`` - `cat @x.md now` ``) or behind a comment on the same line, a missing file is reported as in 0.41.0: not when the backticks around it pair on their own.
- **A `StructuredOutput` hook matcher is no longer reported as naming no tool** (changelog 2.1.354).
- **A deny or ask rule on a parameter of an MCP tool is no longer an ERROR** (`mcp__server__tool(param:value)`, permissions, 2.1.352). An allow rule, a whole server, a tool pattern, and a path or a URL with no parameter name (`C:/x`, any `name://`, `localhost:3000`, `about:`, `data:`) still are.

### Changed

- Every pull request now compares the findings of the base auditor and of the new one, on the labelled cases of both (`tests/cases` and `tests/cases.d`, so a case deleted with its check still counts) and on 236 ways to write an import, the file present and missing. A lost finding fails the run unless `.github/lost-findings.json` says why, input by input; one that only moved is printed.

### Measured

- Claude Code 2.1.358, Linux, `claude -p` with an `InstructionsLoaded` hook: 15,509 spellings, each run twice; the auditor agrees on 15,489.

### Not measured

- Other systems than Linux, `@~/`, absolute paths, front matter. The `StructuredOutput` matcher and the MCP parameter rules are read from the changelog and the documentation.

### Not done

- 20 spellings still disagree, nearly all random tangles of markers; one is plain: `**a*@x.md*b**`.
- An MCP rule written like a Bash one (`mcp__server__tool(rm:*)`) is accepted: nothing in the file tells `rm` from a parameter name.
- `Write(*)` and `NotebookEdit(*)` are still reported as never consulted, which the documentation appears to except.

## 0.41.0 — 2026-12-26

**`audit.py` changed, in its logic: a floor set with 0.40.0 or earlier no longer compares.** `34-floor` says so and the floor fails no job until it is re-set (an ERROR of the audit still does): read both counts, run `audit.py --set-floor` once and commit `floor.json`. This release adds no check. It reads the `@path` imports of a memory file as Claude Code 2.1.358 does (issue #42). What can raise a count: a missing file imported by a `.md` path with closing punctuation behind it is now `01-claude-md-import` (WARN), where the import was taken for stopped and nothing was said; a `[`, a `|` or another such mark next to a path, and a kind of file Claude Code never imports, are now `01-claude-md-import-syntax` (NOTICE, not counted by the floor); an `AGENTS.md` that `CLAUDE.md` only names in one of those spellings (`[@AGENTS.md]`) is now `01-agents-md-unread` (WARN); the always-loaded budget counts the `.md` files that punctuation used to leave out, so `17-always-loaded-budget` can rise. What can lower one: the NOTICE on a `.md` path followed by punctuation is gone, a false `01-agents-md-unread` on `See @AGENTS.md.` goes with it, a missing file named next to such a mark (`[@docs/gone.md]`) is no longer the `01-claude-md-import` WARN, since Claude Code reads no import there; and `.mdc`, `.markdown`, images and similar files leave the budget.

### Fixed

- **A full stop or a comma after the path of a `.md` file no longer stops the import.** Claude Code changed it in 2.1.339 ("Fixed `CLAUDE.md` imports of Markdown files not loading when a comma or period follows"). Measured on 2.1.358, `:` `;` `!` `?` `)` `]` `}` load too, any run of them, a trailing `/` and a `#section`. Behind `.txt`, `.json`, `.yaml`, a name with no extension and every other file the first such mark still stops it, and the finding is still given.
- **A file Claude Code never imports is said.** `.markdown`, `.mdc`, `.mdx`, `.jsonc`, `.json5`, `.tsv`, `.ipynb`, `.example`, `.dist`, images (`.png`, `.jpg`, `.svg`...), PDF and Office documents, archives and a few others do not load even with nothing behind the path: a NOTICE, and the file leaves the budget. For a text file it says to rename it to `.md`; for an image, a PDF, an Office document or an archive, to write what it says in a `.md` file. A missing one is still the WARN of before.
- **More neighbours stop an import than were reported.** Before the `@`, only a space or a line start was seen to load it: `[`, `|`, `:`, `]` and the typographic quotes now stop it, as they do in Claude Code. `**bold**`, `*italic*`, `<tag>`, `> quote` and `[text](url)` around a path, a `_` closing a sentence (`_See @a.md._`), a byte order mark before the first import and a backslash ending its line are read as loading. After a path, `|`, `>` and punctuation followed by a letter (`.md,x`) stop it.

### Changed

- The message of `01-claude-md-import-syntax` names the measurement it comes from (2.1.358).
- `evidence.json` records the measurement and keeps the one of 2.1.302 as history; `probes/run_probes.py` replays 33 spellings (it was 25); `claude-md-anatomy.md` and `audit-checklist.md` follow.

### Measured

- Claude Code 2.1.358, Linux, `claude -p` with an `InstructionsLoaded` hook: 437 spellings, then a byte order mark, six emphasis forms and 74 extensions, each run twice, plus the replay probe, run twice.
- An independent review of the candidate, in three passes, the last limited to the corrections of the second (2026-12-26): 15 findings, corrected or listed below under "Not done". Some were defects the candidate had introduced and that never shipped, among them an import behind a byte order mark read as stopped. The corrections of the third pass were not reviewed again.
- Corpus: 795 cases (28 more), 0 regression; the 24 cases tagged for this release and marked to fail on 0.40.0 do. Public tests: 392, 8 skipped, on Python 3.14 and 3.11.
- Against 0.40.0 on 24 private repositories, read only: no finding gone or come.

### Not measured

- Claude Code versions between 2.1.337 and 2.1.358, other systems than Linux, `@~/` and absolute paths.
- Which marks Markdown swallows around a path, beyond the pairs listed: an unpaired `*` on either side and an unpaired `>` before the `@` are read as loading, though they do not load.
- Extensions nobody tried: they are read as loading.

### Not done

- A path with a `_` directly against it (`_@a.md_`, `__@a.md__`, `_See @a.md_`) is not seen as an import, as before; the first two were measured as loading.
- A `CLAUDE.md` saved as UTF-16 loads its text but none of its imports: nothing says it.
- An import right under a tag such as `<rules>`, or inside an HTML comment, is not loaded by Claude Code; it is still counted, and a missing target still reported.
- A file at the root whose name starts with an accented letter never loads; it is read as an import.
- A fifth hop is not loaded by Claude Code and not reported.

## 0.40.0 — 2026-12-24

**`audit.py` changed, in its logic: a floor set with 0.39.0 or earlier no longer compares.** `34-floor` says so and the floor fails no job until it is re-set (an ERROR of the audit still does): read both counts, run `audit.py --set-floor` once and commit `floor.json`. This release adds no check. It repairs the ones that stopped on a file they did not expect, and removes alarms that were false. What can **raise** a count: an ERROR `42-permissions-rule` for `allow`, `ask` or `deny` written as anything but a list, `null` included, and for `permissions` that is not an object; a WARN `02-skill-md-exists` for a plugin skill kept under a category folder, which 0.39.0 audited as if it loaded; an ERROR `07-skill-broken-link`, or `20-relative-links` in a page of `.claude/`, for a dead link that follows an odd `"` or sits in a reference definition (`[label]: ./path`); every finding of a check that used to stop on a wrong type, on an unreadable `[...]` in a rule's `paths:` or on a file that is not UTF-8, and of the checks that passed over such a file without a word; the findings of a settings file or a `.mcp.json` that is not UTF-8, which was called invalid and left unread; the findings of the plugin skills nothing read (those of `skills/` when `plugin.json` lists another directory, those of every listed directory after the first, those under the root listed as `"./"` in a plugin with no `skills/`); an ERROR `06-skill-duplicate-name` for one name in two directories a plugin loads from, and the same finding (a NOTICE in a project) for a folder with no `name` that another skill's `name` already takes; what sits behind a quoted frontmatter key (a dead glob under `"paths":`, an unknown tool under `"tools":`, the hooks under `"hooks":`); a WARN `28-skill-anchors` for a dead path under a route folder (`app/(shop)/gone.ts`); a budget finding once the first line of a command with no `description` is counted; a WARN `50-security-mcp-unpinned` for an unpinned package named after `--env-file`, after `-p`, or second in `--with a,b`; an ERROR `34-floor` for a floor whose counts are not numbers. What can **lower** one: the false alarms listed under Fixed; the ERROR on an empty settings file; what 0.39.0 reported inside a plugin skill that does not load.

### Fixed: checks that stopped, and took their findings with them

- **A value of the wrong JSON type stops no check and no audit.** A check that raises is reported as `00-check-crashed` (WARN, exit code 0) and gives none of its findings; some values stopped the audit itself on a Python traceback, with no report. Measured on 0.39.0 with 1,310 single-value mutations of valid files (`tests/test_wrong_types.py`): 53 stopped a check, 13 stopped the audit. None does now. What each wrong type is reported as: a `plugin.json` that holds `[]` no longer stops the audit (what a manifest holds stays `claude plugin validate`'s to judge); an exemption whose `check` is a list is `31-overlay-schema` (ERROR); `"type": ["command"]` on a hook is `35-hooks-shape` (ERROR), and the unknown event beside it is reported again; `env` or `headers` written as a list and `args` as a number in `.mcp.json` no longer hide the server that has no `type`; `skill_name` as a list in an eval suite is `26-evals-schema` (ERROR); `"plugins": 7` in `marketplace.json` no longer stops the plugin check.
- **`floor.json` is read the same way.** `"errors": null`, a string or a list there stopped `--check-floor` on a traceback. It is now `34-floor` (ERROR, exit code 1): the floor does not hold its two counts as whole numbers, nothing is compared.
- **Values no schema promises stop nothing either.** Each of these stopped a check or the audit: a JSON file nested 200,000 levels deep, a number of 5,000 digits, an infinite number (`1e999`) as a threshold or as `skillListingMaxDescChars`, a `skillListingBudgetFraction` of `1e308` or of 400 digits, a NUL character in a `plugin.json` path. A threshold that is infinite or not a number is refused whatever its type (`31-overlay-threshold`, ERROR). A settings file, a `.mcp.json` or a `hooks/hooks.json` the auditor cannot read for such a reason is an ERROR (`24-settings-parse`, `43-mcp-shape`, `35-hooks-parse`) with its own sentence: it is not read, and what Claude Code makes of it is not measured.
- **A configuration file that is not UTF-8 is audited.** One `SKILL.md` saved in Latin-1 stopped the skill checks and those that need the list of skills, one such agent the agent checks, one such rule the rule checks, with exit code 0 and every other skill, agent or rule unaudited. Other checks did not stop: they passed over the file. `50-security-hidden-unicode` reported no bidi character in a file holding one byte that is not UTF-8, and the link, anchor and hook checks and `50-security-headless-isolation` skipped such a file. A settings file or a `.mcp.json` in Latin-1 was called "not valid JSON" and none of its rules, hooks or servers was read. Every text and JSON file of a configuration is now read with each undecodable byte replaced, and a byte order mark dropped as it already was, which is what Claude Code does where it was measured (2.1.357): a Latin-1 skill and a Latin-1 agent are listed, their accented letters read as U+FFFD; a settings file in Latin-1 or behind a byte order mark keeps its deny rule; a Latin-1 `.mcp.json` lists its server (`evidence.json`, `files-not-utf8`). For the other JSON files (`plugin.json`, `hooks/hooks.json`, an eval suite, the overlay) the same reading is an inference. `tests/test_non_utf8_files.py`.
- **`22-rule-glob-match` reads a bracket it cannot compile as a pattern that matches nothing.** `paths: "src/[z-a]*.ts"` or `"docs/[]x.md"` raised, and the dead rule that followed went unreported. Each is now a WARN, and the next rules are checked.
- **A folder the auditor may not enter stops nothing.** A skill folder without read permission stopped the skill check and the seven that read its list, and two more checks on Python 3.11: up to that version `Path.is_file()`, `is_dir()` and `exists()` raise under such a folder. The package now asks `os.path`, which answers False on every version, and a test refuses the other form (`tests/test_skill_folders.py`). The folders the checks list themselves are covered too: `.claude/skills/` without read permission stopped four checks, five on Python 3.11. Every listing now goes through three helpers that answer an empty list, and a second test refuses a direct one.

### Fixed: false alarms

- **Frontmatter is read closer to YAML.** A quoted key (`"name": shop-refunds`) is the key: 0.39.0 glued the line to the value above and said the skill "has no YAML frontmatter", or that an agent "does not parse as YAML" (ERROR, exit code 1). A `# comment` after a closed quoted value is not part of the value: `tools: "Read, Grep" # read only` gave the unknown tool `Grep" # read only`, and `model: "sonnet" # fast enough` an unknown model. The escapes of a double-quoted value are decoded before it is measured: a description of 1,024 characters holding twelve `\"` counted 1,036 and was reported over the spec's cap. The same holds inside a list: a quoted item keeps its `#` (`paths: ["docs/release #1/**", "src/**"]` was cut at the `#`, and the rule reported as matching no file), and its escapes are decoded. A quoted value that wraps over several lines keeps a `#` met on a later line. Claude Code reads a quoted key as the key, and drops the comment after a quoted `tools` value (measured on 2.1.357; `evidence.json`, `frontmatter-quoted`); which model the agent with `model: "sonnet" # fast enough` ran on was not observed.
- **`35-hooks-command` and `24-settings-statusline` no longer look for a path they cannot resolve.** A web address ending in `.py` (`curl https://shop.example/ping.py`) was read as a script of the repository; in `"$CLAUDE_PROJECT_DIR/$PKG_DIR/run.sh"` the second variable was read as a folder name. Both were ERRORs on hooks that work. A token that still holds a variable, a `$(...)` or a backtick once the known ones are replaced is left alone. A missing script stays reported, and so does `${CLAUDE_PLUGIN_ROOT}` in a project.
- **`28-skill-anchors` and `28-config-anchors` read a whole path.** `packages/@shop/ui/src/Button.tsx` was looked up as `shop/ui/src/Button.tsx`, and a path under a route segment (`app/[locale]/lib/i18n.ts`, `app/(shop)/cart.ts`) became `/lib/i18n.ts`, "not verifiable". Scopes, `[param]`, `[[...slug]]`, `(group)`, `(.)intercepted` and `@slot` segments are now part of the path, and a missing file under one of them is a dead anchor. One exception: a path not on disk that reads as a template or a placeholder (a name in brackets or angle brackets, `src/api/[feature]/[action].js`; an elided `/.../`; a sample name) is counted neither live nor dead, and the INFO line of the check now gives their number and the first of them. A name in angle brackets is read as part of its path: `src/<kind>/lib/x.ts` was cut at the `<`, and its tail listed as the absolute path `/lib/x.ts`, "not verifiable". An absolute path that holds such a name (`/app/logs/<name>.log`) is a template too, not a path of the machine to look at.
- **`01-claude-md-import` reports a missing target only when it reads as a file.** `@pytest.fixture`, `@app.route` and `@types/node@20.11.5` in a `CLAUDE.md` were each an "imports ..., which does not exist" WARN. A missing target is still reported when it has a folder and an extension, known or simply lower-case (`@docs/guide.markdown`, `@docs/api.http`); when it stands alone with a known extension (`@notes.md`); when it is a dotfile (`@.env.example`). A version is not an extension, unless a known one follows it (`@docs/release@2.0.md`). The list of known extensions gained `vue`, `svelte`, `astro`, `ipynb`, `dart`, `prisma`, `scala`, `lua`, `example`, `sample`, `template` and `dist`.
- **Nothing under `.claude/worktrees/`, `node_modules/`, `__pycache__/`, `.git/` or a Python virtual environment is audited as configuration.** A virtual environment is a folder holding `pyvenv.cfg`, whatever its name; a folder called `venv` without one is still read. Claude Code creates its worktrees under `.claude/worktrees/`, each a full copy of the repository: a toy with 20,000 files there gave 5,000 `20-relative-links` ERRORs, none of them in the project's configuration. A `.pyc` beside a script and the files of a dependency each got a `13-no-global-scripts` NOTICE; the pages of a dependency under a skill's `references/` were measured by `16-reference-size` and compared by `46-doctrine-copy`. Every walk of the package goes through one function that skips these folders, and a test refuses a walk that does not (`tests/test_skill_folders.py`).
- **`50-security-mcp-unpinned` skips the value of an option, from the runner's own documentation.** In `npx --registry https://npm.shop.example shop-mcp@1.4.2` the registry address was taken for the package and reported as unpinned; the same for `uvx --index-url`. The options that take a value are now tables read on 2026-12-23: the 104 npm settings whose type is not Boolean and their short forms for `npx`, the options of `uv tool run` for `uvx`, those of `pnpm dlx`, `bunx` and `yarn dlx`. An option the table does not hold is read as a switch, which is what `npx` does with an option npm does not know. What is installed is read where the runner names it: `--package` or `-p` for the npx family; `--from`, and each name of `--with a,b`, for `uvx` (split where uv splits it: a comma between the extras of one requirement, or before a version operator, separates nothing); else the first argument that is not an option. The first unpinned one is reported.
- **`24-settings-parse` says nothing of an empty settings file.** A file of 0 bytes, or of blank lines, was "not valid JSON" (ERROR). Claude Code raises no error for it (measured on 2.1.357).
- **`40-skill-not-loaded` no longer lists the folders a plugin's manifest names.** With `"skills": ["./shop-thumbs"]`, `"skills": "."` or `"./"`, the skill folders at the root of the plugin were listed as outside any location Claude Code loads.
- **`26-evals-coverage` counts skills.** A support folder beside the skills (`_shared/`, `templates/`), with no `SKILL.md`, was counted as a skill without a suite: "1/3 skills".

### Fixed: what was missed

- **A plugin skill under a category folder does not load, and is no longer audited as if it did.** `skills/media/shop-thumbs/SKILL.md` is not listed by Claude Code (measured on 2.1.357); it is now a `02-skill-md-exists` WARN, as in a project since 0.23.0, unless `plugin.json` lists its folder or its parent under `skills`. The same one level too deep under a listed directory.
- **Every skill a plugin loads is audited, not those of one directory.** The `skills` field "Adds to the default" (plugins-reference): with `"skills": ["./extra-skills/"]`, 0.39.0 audited that folder and left `skills/` unread. Both load (measured), and the skills of both now go through the per-skill checks (frontmatter, description, size, duplicate names), as do those of every other listed directory and a listed folder that is itself one skill. A listed path that resolves outside the plugin "doesn't load" (same page): `44-plugin-path` says so, and what it points to is not audited. `02-skills-dir` (INFO) counts the skills that load from outside the directory the other checks read. One skill is still read by no check, and the same finding says so: a `SKILL.md` at the plugin root itself. See Not done for both.
- **`06-skill-duplicate-name` compares the skills of every directory a plugin loads from.** Two folders of one name in two listed directories were two skills of the same name, unreported. A skill that sets no `name` answers to the name of its folder ("If omitted, uses the directory name", skills) and is compared under it.
- **`07-skill-broken-link` reads a link after an odd quote, and reference definitions.** In `The banner is 5" tall, see [the spec](./references/dead.md)` the lone `"` made the link read as quoted text. A link is now quoted when an odd number of quotes stands before it on its line and an odd number after it before its block ends (the paragraph, the list item, the table row, the heading): a quoted sentence that wraps to the next line still quotes its link, and an inch mark does not. `[spec]: ./references/dead.md` was not read at all; it is read when the page uses the label outside code, and only where CommonMark reads a definition (`[Assistant]: README.md was updated` is prose). `20-relative-links` reads the pages of `.claude/` the same way.
- **`17-always-loaded-budget` counts the first line of a command with no `description`.** After a frontmatter, that line was skipped and the next one counted: 397 characters counted as 15.
- **A frontmatter `"hooks":` key written in quotes is read by the hook checks.** The `35-*` checks matched a bare `hooks:` only.

### Changed

- **`42-permissions-rule`: `allow`, `ask` or `deny` that is not a list is an ERROR, and so is `permissions` that is not an object.** 0.39.0 read `"allow": "Bash(npm test)"` one character at a time (14 WARN) and said nothing of a `deny` written the same way, nor of `null`. Claude Code rejects the value and does not load the file: "These settings did not load, so nothing in them is in effect, including hooks, permission rules and sandbox settings" (settings). Measured on 2.1.357, one `claude -p` run each: with any of the three written as one string, or with `"allow": null`, the file's deny rule refused nothing; with `--output-format stream-json` nothing said so. In the default text format stderr named the file and the key for `allow` written as a string or as `null`, and for `permissions` written as a list; that format was not run for `deny` and `ask` (`evidence.json`, `42-permissions-rule` and `24-settings-parse`).
- **`24-settings-parse` says what the error costs**: the file is not loaded at all, and a `//` comment or a trailing comma is enough (settings; measured on 2.1.357).
- **The last line counts the checks that ran.** `Executed 52 check groups` was the size of the catalogue, printed beside "16 project-only check(s) skipped", and "All checks passed" on an empty folder where two checks had run. It is now `Ran N checks (M skipped: no subject in this kind of repository)`, each check counted once in a repository audited in two passes, and an empty folder gets "Nothing to report - most checks had nothing to read here". When a check stopped, the line adds `K not run: they read the list of a check that stopped`. `checks_executed` in the `--json` output carries N; the key is unchanged.
- **A finding excused down to INFO is still called a finding.** `"severity": "INFO"` in an exemption keeps the finding in the report; the last line of `audit.py` counted it among the "measurement(s) ... not findings", and `deadweight` hid it behind "N measurement(s) not shown". Both now count such findings apart, a measurement that falls under an exemption stays a measurement, and `SKILL.md` tells Claude to give the two counts.
- **A file nobody wrote by hand is not read as a script.** `50-security-headless-isolation` reads scripts of at most 1 MB and skips a line of more than 20,000 characters as written (a long command split with `\` is still read); `11-english-only` skips a text over 1 MB under `src/`. Measured on a folder holding a one-line script of 900 KB that names `claude` 4,000 times, a 32 MB text under `src/` and a 50 MB binary under `bin/`: 29.5 s and 4.5 GB with 0.39.0, 0.46 s and 30 MB now. No finding names a file left unread for its size: the two limits are in `audit-checklist.md`.
- **The release watch no longer skips versions after a newer measurement.** `claude_code_watch.py` took the higher of two versions as already read: the last one an issue covers, and the highest `claude_code` recorded in `evidence.json`. A test recorded on a newer Claude Code marked every release in between as seen. The issues are now the state, and the evidence serves only before the first issue. A local run reads the issues only with `--repo <owner>/<name>`; without it the body now says "issues not read".
- **`evidence.json` records eight measurements of 2026-12-23** (Claude Code 2.1.357): `frontmatter-quoted`, `files-not-utf8` (two), `02-skill-md-exists`, `24-settings-parse` (two), and two under `42-permissions-rule`. None has a probe in `run_probes.py` yet; each says why.
- **References**: `skill-anatomy.md` (category folders in a plugin, the `skills` field, what is read of a plugin's skills), `settings-permissions-anatomy.md` (a settings file that does not load, and the values that cost it), `audit-checklist.md` and `SKILL.md` (the last line of a report; the two size limits; templates among the anchors; what `deadweight` answers with no cached measurement).
- **README**: the Use section said the audit runs in the background after the install, which has needed `deadweight --setup-statusline` since 0.34.0; the opening example quoted an older Cursor message; the ratchet gave a path that exists only in this repository, and now gives the commands for an installed plugin and for CI, and says what a floor set with another auditor does; `17 lists` is 41; the example of `.claude/audit.local.json` carried two `//` comments and, pasted as written, was `31-overlay-parse` ("not valid JSON", no exemption applied): it is plain JSON now, and a test pastes it into a project; the row of `deadweight` says what it answers with nothing measured yet; `evals/README.md` said seven cases, there are 50, of which 48 list `Bash`; `probes/README.md` listed nine probes of ten.

### Measured

- Corpus: 767 cases (102 more), 0 regression; the 71 cases of the maintainer's corpus marked to fail on 0.39.0 do. Public tests: 392, 8 skipped, on Python 3.14 and 3.11.
- The maintainer's own 25 directories, audited with 0.39.0 and with this release: no finding appears and none disappears. Eighteen lines change their text: seven budget figures move by 1 to 10 characters, descriptions being decoded as YAML reads them (one of them in a WARN that stays a WARN), and eleven anchor lines now count the templates (721 live paths and 4 dead with both versions; 35 paths read as templates).
- Frontmatter: 47 files written in less common YAML, read by PyYAML, by `claude plugin validate` (2.1.357) and by the auditor. 0.39.0 disagreed with the validator on two and with PyYAML's values on ten; this release on one and five, left as they are (a document end marker, a value starting with `&`, an anchor and its alias, keys indented under nothing, a `? key` mapping). On 685 real frontmatters the values now equal PyYAML's on all (15 differed).
- Claude Code 2.1.357, Linux, one run each: the probes behind `evidence.json`'s eight entries. Those of the settings file ran with `--setting-sources project`; those of skills, agents and plugins with the operator's own user settings in force.
- An independent review of the release candidate (2026-12-23): 55 findings, 51 of them confirmed in whole or in part by a second reader. Some were defects the candidate itself had introduced and that never shipped: a skill folder that is a link to another repository stopped the skill check, and a folder without read permission stopped every walk on Python 3.11. A second pass read the corrections themselves: 23 findings, each reproduced before it was fixed. Eight were defects the corrections had introduced and that never shipped (a pinned requirement with two extras reported as unpinned, the dead links of a plugin whose only skill is a listed folder, a dead link hidden again by a quote further down); others were sentences of these notes that said more than the code did. Each finding of both passes is fixed here or listed under Not done; 55 cases and 50 tests were added for them. The tests were then checked by putting repairs back to their old form, one at a time: 41 chosen ones, and each of the 36 reads that replace an undecodable byte. Each made a test fail.

### Not measured

- macOS and Windows for the new code: the test suite runs there when the release is pushed, not before.
- Every probe ran once. What an interactive session shows for a settings file that does not load was read in the documentation, not seen.
- `"hooks": "x"`, `"env": []` and the other values Claude Code's schema rejects: the three permission lists, `permissions` itself and `cleanupPeriodDays` were probed. That any rejected value costs the whole file is the settings page's sentence, and the same page says that elsewhere "only individual entries fail".
- A file that is not UTF-8, for any file but a skill, an agent, `settings.json` and `.mcp.json`.
- Whether Claude Code runs the hooks written under a quoted `"hooks":` key.
- `"permissions": null`: not probed, and not reported.
- What Claude Code makes of a list written without brackets around quoted items (`paths: "src/**", "src/*.ts"`), which is not valid YAML: the items are read as in 0.39.0.

### Not done

- A value of the wrong type is reported for the three permission lists, for `permissions` and under `hooks` (`35-hooks-shape`). Under any other settings key it is not, though the file may then not load: the auditor holds no table of the type each key expects.
- The checks that walk the skills one level deep (links, anchors, evals, scripts, hooks) read one directory of a plugin: the first one `plugin.json` lists under `skills`, as 0.39.0 did, or `skills/`. `"./"` is read as `skills/` when the plugin has one, as 0.39.0 read it, and as the root otherwise. The skills that load from the others get the per-skill checks only; `02-skills-dir` says so on each run.
- A `SKILL.md` at the root of a plugin is a skill Claude Code loads when `plugin.json` lists the root under `skills`, or when the plugin has no `skills/` and no `skills` key (plugins-reference). No check reads it. `02-skills-dir` (INFO) now says so, where 0.39.0 said "nothing here declares anything" or reported `.claude-plugin` as a skill without a `SKILL.md`.
- A link between two lone inch marks (`5" tall, see [the spec](./spec.md), 7" wide`) still reads as quoted text.
- The `skills` list of a marketplace entry is not read. When that entry's `source` is the marketplace root, only the listed directories load and `skills/` is not scanned (plugins-reference): the audit describes the plugin as its own manifest loads it.
- No finding says that a file is not UTF-8, or that it was left unread for its size.
- `npx <a devDependency of the repository>` is still reported as unpinned.
- `deadweight` and `audit.py` still render the same findings by two sets of rules (roll-up after 2 or after 5, INFO hidden or shown), and `deadweight` writes ANSI colours whatever reads it.
- A very large repository is audited as slowly as with 0.39.0: about 11 s for the largest of the 25 directories with both versions (10.5 to 11.7 s over five runs of each). Most of that time was in the eval-suite check when 0.39.0 was profiled.
- `55-cursor-rule-ignored` stays a WARN.

## 0.39.0 — 2026-12-22

**`audit.py` changed, in its vocabulary only: a floor set with 0.38.0 still compares.** The logic half of the auditor's fingerprint is the same as in 0.38.0 (`2085eafb`); the vocabulary half moved, so `34-floor` says "degraded comparison" and exits 0, as 0.38.0 announced. A floor written before 0.38.0, that is every floor set with 0.37.0 or earlier, still needs one `audit.py --set-floor`. What can **raise** a count: `inferenceIdpOidc`, `allowMobileSimulatorToolsOutsideSandbox` and `allowNestedModelAccessUnderForceLogin` (scope Managed) and `sandbox.allowNewRepositories` (User or managed), and `showNotificationPreviews` (Global config: read from `~/.claude.json` only) in a project or local settings file are now a `24-settings-scope` ERROR; they were a NOTICE (unknown key), which no floor counts. What can **lower** one: an `Interrupt` hook (`35-hooks-event` ERROR before), and five of the six tools below named in an agent's `tools` (`23-agent-tools` WARN before; `CodeHost` stays a WARN, with another message) or any of the six in a `permissions.allow` rule (`42-permissions-rule` WARN before).

### Changed

- **Settings: seven keys read on 2026-12-22 (267 keys, 260 before)** from the settings reference, each with the scope its row gives: `precomputeCompactionEnabled` and `sandbox.filesystem.ask` (Any file), `sandbox.allowNewRepositories` (User or managed, macOS), `allowMobileSimulatorToolsOutsideSandbox`, `allowNestedModelAccessUnderForceLogin` and `inferenceIdpOidc` (Managed), `showNotificationPreviews` (Global config). The count and its date in the unknown-key NOTICE move together.
- **Tools: six names of the tools reference are known** (`vocabulary/tools.py`, 60 names): `CodeHost`, `ListConnectors`, `McpEvents`, `ReadNotifications`, `SearchMcpRegistry`, `SuggestConnectors` (some "Cloud sessions only"). `CodeHost` is also in the list the sub-agents page removes from every subagent, so an agent that names it gets the "removed from every subagent" WARN, not "unknown tool".
- **`Interrupt` is a hook event** (hooks: "When an interrupt ends the main conversation's turn"; 35 events). It takes `command`, `http` and `mcp_tool` hooks, its matcher is the interrupt source (`user`, `session`, `system`), and its default timeout is 30 s (the page now lists it with `UserPromptSubmit`, `PreModelSwitch` and `PostModelSwitch` in a "Timeouts" section), which the `35-hooks-timeout` NOTICE now gives to an `Interrupt` hook that has no `async: true` (see Not done).
- **References re-read on 2026-12-22**: `cursor-anatomy.md` (the Terminal UI of Grok Build now also reads `.mdc` rules of `.cursor/rules/`, except in subfolders: `alwaysApply: true` in full, `globs` or `description` as a pointer to the file, manual ones not at all; until 2026-12-10 the pages said it reads none. A plain `.md` there is still ignored by the Agents Window and read by the Terminal UI, so the `55-cursor-rule-ignored` message is unchanged); `runtime-data.md` (from v2.1.346 the `InstructionsLoaded` event also fires when Claude reads `AGENTS.md` directly); `agents-md-anatomy.md` (the "never read twice" promise is now stated for the `claude-md-and-agents-md` value); `copilot-anatomy.md` (Copilot CLI: initial discovery of modular repository files skips the directories between the root and the working directory, per-file discovery does not); `hooks-anatomy.md` (`Interrupt`; the timeout section; `disableAllHooks`, below).
- **`disableAllHooks`, `disableSkillShellExecution` and `"skipWebFetchPreflight": false`: two official sources disagree.** The Claude Code changelog for 2.1.353 says that in user settings they now win over a project's `.claude/settings.json`, not over `settings.local.json`. The hooks page, read on 2026-12-22, still says "a `"disableAllHooks": false` in a project's `.claude/settings.json` overrides a `true` in your user settings". `hooks-anatomy.md` now gives both and says it was not probed; `--settings '{"disableAllHooks": true}'` is the remedy that holds on both.
- **`vocabulary_drift.py` (the CI drift detector) reads the new shape of the hooks page**: the timeouts from the "Timeouts" section and the handler types from the bullets ("**`Setup`**: only `command` hooks"). Both lists had gone unparsed or short on 2026-12-11 (ticket #32). Their tests are mutation-checked (the first review of this release found 5 of 11 targeted mutations alive; the fixtures now cover them).

### Measured

- `derive.py`: 12 of 41 lists out of step on 2026-12-22, 0 after. The drift tickets #31 to #38 (Claude Code 2.1.339 to 2.1.353) list identifiers the plugin had never named; those the documentation lists are added above, the others are below.
- The maintainer's check of multi-tool quotes: 20 of 142 absent on 2026-12-22. 15 came from the check itself (`docs.grok.com` now serves HTML wrapped in a JSON block unless the page is read as markdown); 5 were real changes, all handled above. 144 quotes, 0 absent after.
- Corpus: 665 cases (11 more), 0 regression; the cases of the maintainer's corpus marked to fail on 0.38.0 do (the public `tests/cases/*.json` carry no such marker; replaying them on 0.38.0's auditor, 12 cases change verdict: the 10 marked, an existing witness whose pinned key count moved, and the `http` hook witness on `Interrupt`). Public tests: 318, 8 skipped.

### Not measured

- Whether a real Claude Code session behaves as the pages say for the seven keys, `Interrupt`, the tools and the `AGENTS.md` event; the `disableAllHooks` precedence of 2.1.353.
- Grok Build itself: only its published pages were read.

### Not done

- Known limits found by the external review of this release (2026-12-22), left as they are: (1) `async: true` on an `Interrupt` hook ("Ignored on Interrupt" in the hooks page) is not reported, and the timeout NOTICE still skips such a hook, as it skips any async hook: changing it would change the auditor's logic and break every 0.38.0 floor. (2) `sandbox.filesystem` is not a closed object here, so a misspelt field of it is not reported and the case that names `sandbox.filesystem.ask` pins its scope only. (3) `sandbox.network.allowLocalPorts` gets no finding: the fields of `sandbox.network` are not checked.
- Five keys named only by the Claude Code changelog, on none of the 238 pages of the documentation read on 2026-12-22: `lockedEffortLevel`, `sandbox.allowManagedExcludedCommandsOnly`, `permissions.webFetchAllowRulesSkipAsk`, `sandbox.network.allowLocalPorts` and `pluginRedirects`. Not added ("not sure: we claim nothing"): `lockedEffortLevel` and `pluginRedirects` get the unknown-key NOTICE ("a typo, or a key newer than this auditor"), `permissions.webFetchAllowRulesSkipAsk` and `sandbox.allowManagedExcludedCommandsOnly` an unknown-subkey NOTICE, `sandbox.network.allowLocalPorts` nothing.
- Watch list, no rule: auto mode ignoring approvals from the hooks of skills, commands and agents (2.1.345); the `attachments` field of `UserPromptSubmit` input (2.1.348); interactive sessions no longer loading uninstalled plugins of a project's `enabledPlugins` when its `extraKnownMarketplaces` are set (2.1.349); HTTP hooks behind a proxy with the sandbox on needing their host in `sandbox.network.allowedDomains` (2.1.339); `async` ignored on `Interrupt`.
- `55-cursor-rule-ignored` stays a WARN.

## 0.38.0 — 2026-11-22

**`audit.py` changed: floors set with 0.37.0 no longer compare** (`34-floor` refuses two auditors, and says the floor was written before 0.38.0). Run `audit.py --set-floor` once and commit `floor.json`; from then on a later release that changes only the vocabulary is still compared (see Changed). The auditor's fingerprint also changes how it is taken: comments, docstrings and blank lines no longer count. What can **raise** a count: a `24-settings-scope` ERROR for `enforceAnthropicSignIn` in a project's `.claude/settings.json` or `.claude/settings.local.json` (0.37.0 gave a `24-settings-unknown-key` NOTICE, not counted), for `OTEL_RESOURCE_INCLUDE_HOST` in the `env` of those files, and for `CLAUDE_CODE_STRICT_INLINE_SHELL_RM_PROMPT`, `CLAUDE_CODE_DISABLE_ULTRAREVIEW_TRUST_CHECK`, `CLAUDE_CODE_ATTRIBUTION_PROJECT` or `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR` in any `env` block (0.37.0 said nothing); a `24-settings-scope` ERROR for `allowedAdminConsoleOrgUUIDs`, `attributionProjectPolicy`, `desktopMcpServersListScope`, `disableDirectMcpSkills`, `disableWindowsBashCommandSplit` or `customHeadersHelper` in a project or local file (0.37.0 gave a `24-settings-unknown-key` NOTICE, not counted), and for `sandbox.credentials.preset` there (0.37.0 said nothing); a `35-hooks-shape` ERROR for an `mcp_tool` hook on `Setup`; a `44-plugin-path` ERROR for a `types` path in `plugin.json` without `./` or outside the plugin. What can **lower** one: a `35-hooks-event` ERROR for a `PreSkillShellCommand` hook (0.37.0 said "is not a hook event: it never fires", which is false since Claude Code 2.1.332); `23-agent-tools` WARN for an agent that grants `REPL`, `ListPlugins`, `ListSkills`, `SearchPlugins`, `SearchSkills`, `SuggestPluginInstall` or `SuggestSkills` (for `propose_skills` the WARN stays, with another reason); `42-permissions-rule` WARN for an allow rule naming one of them or `propose_skills`; `23-agent-frontmatter-keys` WARN for an agent `autoCompactWindow` above 1,000,000. Not counted, and moving: the `23-agent-model` NOTICE for `model: default` (gone), `24-settings-value` and `35-hooks-shape` NOTICEs (`autoCompactWindow` above 1,000,000; `onFailure: "block"` on an `mcp_tool` hook), the `13-no-global-scripts` NOTICE (a script named only by the removed `subagentStatusLine` is now reported), `44-plugin-agent-bare-name` NOTICE (a plugin agent named `web-fetch`). The unknown-key NOTICE says 260 keys, read 2026-12-10. The vocabulary of check 46 is regenerated: 1,468 terms instead of 1,425. Maintainer's measurement, not published (the repositories are private, so it cannot be redone from this repository): on the 23 repositories of one workspace (read-only, 2026-11-22, the 0.37.0 tag against this tree, findings compared by check, severity, message and location, `34-floor` left out), 0 change of an ERROR or WARN count (0 and 67 on both sides); the only difference is the new sentence of the `29-listing-budget-derived` INFO, in 20 of them.

### Changed

- **Seven tools of the tools reference are known** (`vocabulary/tools.py`, 53 names): `ListPlugins` ("Lists the plugins enabled for your claude.ai account. Requires a cloud session or the desktop app"), `ListSkills`, `SearchPlugins`, `SearchSkills`, `SuggestPluginInstall`, `SuggestSkills` ("Available in the same sessions as `ListPlugins`") and `propose_skills` ("Available in some cloud sessions"; tools-reference, read 2026-11-22). 0.37.0 gave `23-agent-tools` WARN "grants unknown tool" for each, and `42-permissions-rule` WARN for an allow rule naming one; claude-code-on-the-web gives `"deny": ["SearchPlugins", "SuggestPluginInstall"]` as a rule to commit. `propose_skills` is also among the tools removed from every subagent (sub-agents, "Available tools"): the WARN now says that, not "unknown tool". What a terminal session does with an agent that grants one of these tools is not measured.
- **`enforceAnthropicSignIn` is a known key, of scope "Managed"** (settings-reference: "Scope: Managed. Set it in a managed settings file [...] Claude Code ignores the key in server-managed settings, HKCU, and policy helper output"; v2.1.329). In a project or local file it is a `24-settings-scope` ERROR, as for the other managed keys.
- **`onFailure: "block"` on an `mcp_tool` hook is no longer a NOTICE** (hooks, "Block the action when a hook fails": "set `"onFailure": "block"` on a `command`, `http`, or `mcp_tool` hook [...] On `mcp_tool` hooks, `onFailure` requires v2.1.328 or later"). On `Stop` and the other events where the field does nothing, the NOTICE now gives that reason. The behaviour was not probed (it needs an MCP server).
- **`autoCompactWindow` has no upper bound any more** (settings-reference: "number of tokens, at least `100000`. Claude Code caps the value at your model's context window"; sub-agents: "a token count of `100000` or more"; both pages said "from `100000` to `1000000`" until this reading). Below 100,000, and `200k` in an agent's frontmatter, are still reported; the messages no longer give the upper bound. What Claude Code does with a value above a model's window is the page's word ("caps"), not measured.
- **Three `env` variables the settings reference says are ignored**: `OTEL_RESOURCE_INCLUDE_HOST` in project and local settings (the telemetry group, "which adds the machine's name and ID"), `CLAUDE_CODE_STRICT_INLINE_SHELL_RM_PROMPT` and `CLAUDE_CODE_DISABLE_ULTRAREVIEW_TRUST_CHECK` in every file ("which Claude Code reads from the launch environment only, are ignored from every file"). `24-settings-scope` ERROR, as for the others of each list. Not probed.
- **`Setup` runs only `command` hooks** (hooks: "`Setup` supports only `command` hooks"; "A `type: "mcp_tool"` hook on `Setup` is always skipped"). 0.37.0 accepted `mcp_tool` there; it is now the `35-hooks-shape` ERROR every event gives a handler type it skips. `mcp_tool` on `SessionStart` stays accepted: it runs after `/clear` or a compaction.
- **`types` is a manifest path** (plugins/manifest-reference, Fields: "`types` | Path | A `.d.ts` file that declares the `$.state` values and `$` nouns of a mod"): `44-plugin-path` checks it like the component paths. Measured on Claude Code 2.1.330 (Linux, `claude plugin validate`, one run each, prediction written first and held): `"types": "state.d.ts"` gives "types: Invalid string: must start with "./"", and `../state.d.ts` "types must stay inside the plugin directory (no '..' segment)". `experimental.evals` stays out: it "isn't a component path, so the rules in this section don't cover it" (same page), and `"quality/evals"` validates.
- **`web-fetch` is a built-in agent** (sub-agents, Built-in subagents): `44-plugin-agent-bare-name` no longer reports a plugin that asks for `subagent_type: "web-fetch"`, as for the other built-in names.
- **A-03, declared in 0.37.0, fixed**: `13-no-global-scripts` no longer counts the `command` of `subagentStatusLine` as a script that runs. The key was removed in Claude Code 2.1.323 and runs nothing, so a script only it names is reported; the `24-settings-unknown-key` NOTICE for the key stays.
- **Read again on 2026-12-09, the pages had moved** (raw pages `tools-reference`, `hooks`, `settings-reference`, `model-config`; `derive.py` gave 9 lists out of step, 0 after these changes):
  - **`PreSkillShellCommand` is a hook event** (hooks: "Before a skill's injected shell command runs. Can block the command"; "Requires Claude Code v2.1.332 or later"; matcher: "tool that runs the command", `Bash` or `PowerShell`). It takes `command`, `http` and `mcp_tool` hooks, and `if` is "only evaluated" on it. Measured with the 0.37.0 auditor on a throw-away project: `35-hooks-event` ERROR "is not a hook event: it never fires"; with this tree, no such finding. The hook itself was not run. `references/hooks-anatomy.md`: 34 events.
  - **`REPL` is a known tool** (tools-reference: "Runs the JavaScript that Claude writes in Code Mode. Available only when Code Mode is on"): 54 names. `references/agent-anatomy.md` says so.
  - **Six settings keys are known**: `attributionProject` (scope "Any file"; "Name the claude.ai Project your usage is reported under") and, of scope "Managed", `allowedAdminConsoleOrgUUIDs`, `attributionProjectPolicy`, `desktopMcpServersListScope`, `disableDirectMcpSkills` and `disableWindowsBashCommandSplit`. 258 keys on 2026-12-09, 260 the next day (next bullet). A managed key in a project or local file is a `24-settings-scope` ERROR (measured on a throw-away project, 5 of 5). Not probed in Claude Code.
  - **Two `env` variables the settings reference says are ignored from every file**: `CLAUDE_CODE_ATTRIBUTION_PROJECT` ("To name a Project in a settings file, use `attributionProject`") and `CLAUDE_CODE_DISABLE_UNCHECKED_ACTIONS_ERROR`. `24-settings-scope` ERROR in an `env` block, measured on the same project. Not probed.
  - **Read once more on 2026-12-10, two more settings keys** (`derive.py` gave 2 lists out of step, 0 after): `customHeadersHelper` ("Generate rotating HTTP headers for a gateway with your own command") and `sandbox.credentials.preset` ("Choose whether the sandbox hides common credential locations such as `~/.ssh` and `~/.aws`"), both of scope "User or managed". 260 keys, read 2026-12-10. Whether a project file is ignored for them was not probed; the scope comes from the page.
  - **`default` is a known model value**: model-config no longer says "Not itself a model alias" and lists `default` with `inherit`, `opusplan` and `haiku` as values to set.
  - **Drift tickets #19 to #30** (Claude Code 2.1.326 to 2.1.337, with 2.1.339 and 2.1.340 read from the changelog): every line is either in the package, in the watch list below, or touches nothing the auditor reads (VS Code, Desktop, Remote Control, mods, gateway, self-hosted runner, cloud; hook output fields, which the auditor never reads). No line asked for a new check.
- **`29-listing-budget-derived` says what it counts**: this repository's skills and commands, not those that installed plugins or `~/.claude` add to the same listing ("The listing always contains every skill name", skills). The measurement itself is unchanged and stays project-only.
- **The auditor's fingerprint ignores comments** (`identity.py`). The sha is taken on each module without its comments, docstrings, blank lines and trailing spaces, located by `tokenize` and `ast` as spans of the original text (not a re-serialised tree, whose shape changes between Python versions). A release that only rewords a comment keeps every floor; 0.36.0 broke them all for one comment line outside the vocabulary. What the auditor reads of its own source at run time (`known_check_ids`, check 37) reads the same text, and a test holds that no module reads a docstring at run time. Measured: the same sha under Python 3.11.17, 3.12.15 and 3.14.4 (Linux), and with CRLF line endings (test).
- **The floor records the logic and the vocabulary apart** (`logic_sha`, `vocabulary_sha` in `floor.json`). Vocabulary, narrowly: a module-level assignment of plain data (literals, names, set operators, `frozenset` and the like, comprehensions) in `deadweight_audit/vocabulary/`. When only that part changed, `--check-floor` still compares the counts and the check ids and says "Degraded comparison: vocabulary changed, logic unchanged", as a WARN when the counts rose or a new id appeared, a NOTICE otherwise; it never fails, since a finding may come or go with a list rather than with the repository. A change of logic still refuses to compare, and so does a list kept in a check module (`BUILTIN_AGENTS`), a function of `vocabulary/` or a computed value there: misfiled, a list change gets the strict answer, never a comparison it should not have. A floor written before 0.38.0 records neither half and gets a message saying so. Nine tests in `tests/test_instrument.py` (`DegradedFloor`).
- **Versioned output**: `--json` and `floor.json` carry `schema` (1) and `plugin_version`; a floor in a format newer than the auditor reads is not compared, with a message. `audit.py --version` prints `deadweight <version> (auditor <sha>)` and exits 0. Tests on the keys of `--json`.
- Cost of the new fingerprint, measured on one Linux machine: a `--json` or `--check-floor` run takes about 0.3 s more (1.01 s against 0.72 s on a project of this workspace); a text run without the floor, about 0.08 s.
- References: `plugin-anatomy.md` (`engines` is documented; the reserved marketplace names as the page lists them, without `npm`, `pip`, `uv`, `cargo`, `github`, `gh`, which the 2.1.323 changelog says are no longer refused), `hooks-anatomy.md` (`allowedHttpHookUrls` in managed or any settings; `onFailure` on `mcp_tool`; `Setup`), `agent-anatomy.md` (53 tools, `propose_skills`, the background set), `audit-checklist.md`, `settings-permissions-anatomy.md`, `official-links.md` (the plugin pages renamed in the docs index: `plugins-reference` is now `plugins/manifest-reference`, `plugins` is `plugins/overview`, `plugin-marketplaces` is `plugins/create-marketplace`, `plugin-dependencies` is `plugins/dependencies`; measured: each former URL still serves the new page byte for byte), `semantic-layer.md` (the measurement of 2026-11-05 on 120 small repositories with planted defects, with its population, next to the one on declared fixes; neither replaces the other). The finding messages that cited `plugins-reference` name the page that now holds the sentence.
- The prose of `references/` and of the status-line templates no longer names a bare `deadweight` command; the README says once that `deadweight` is the shell function of "Running the command", and gives the same function in PowerShell.
- Corpus: 26 cases, 17 that fail on 0.37.0 and 9 witnesses that pass on both; two 0.37.0 cases change their verdict with this release (`13-credential-helper-script`: the `subagentStatusLine` script is now reported; `24-subagent-status-line-witnesses`: 252 keys, read 2026-11-22).
- Vocabulary drift detector (`.github/scripts/vocabulary_drift.py`, outside the auditor): reads the upper bound of `autoCompactWindow` only when the package still has one, and leaves out of the manifest paths a field the page says "isn't a component path", and reads the events of the `if` row in both of its wordings ("Only evaluated on tool events: ..." until 2026-11-22, "Only evaluated on `A`, `B`, and `C`." on 2026-12-09, when the old reading found nothing and the list showed as unreadable).
- **Cursor is now Grok Build; the Cursor references are re-sourced.** `cursor.com` shows the banner "Cursor is now Grok Build" and its `/docs` and `/help` pages redirect to `docs.grok.com` (read 2026-12-10). `references/cursor-anatomy.md` and `references/agents-md-anatomy.md` cite the pages at their new address and say so in their first lines. The docs now describe two surfaces: in the Agents Window a plain `.md` in `.cursor/rules` is ignored and `.mdc` rules are read; in the Terminal UI the `.md` files of `.cursor/rules/`, `.claude/rules/` and `.grok/rules/` are read and `.mdc` is not. The pages do not say which product each surface replaces; the references no longer say it. `55-cursor-rule-ignored` (WARN, severity unchanged) now names the two surfaces instead of stating the file is ignored everywhere. The Cursor CLI row of the `AGENTS.md` table said "root only"; the Terminal UI page says every directory from the repository root down to the working directory, and the row follows it.

### Measured

- Gate 11 (the quotes of the multi-tool references against the publisher's pages): 10 of 135 missing after the move to `docs.grok.com`, 0 of 142 after the rewrite. It also read an invisible word break (`<wbr/>`) in the new pages as a space, which hid "AGENTS.md"; the gate now drops it. Nothing was run in Grok Build itself.
- Gate 10 (`derive.py`, 41 comparisons): against the raw pages of 2026-11-22, 11 lists out of step before the first changes of this release and 0 after; against those of 2026-12-09, 9 (8 differences and `HOOK_TOOL_EVENTS`, unreadable) before the second set and 0 after; against those of 2026-12-10, 2 before the two keys above and 0 after.
- Control on a throw-away project (`audit.py --all`, 0.37.0 tag against this tree, 2026-12-09): the 0.37.0 auditor gives 1 ERROR (`35-hooks-event`, `PreSkillShellCommand`) and 6 NOTICEs (`24-settings-unknown-key`); this tree gives 7 ERRORs (`24-settings-scope`: five managed keys and two `env` variables) and no other finding on those names.
- Claude Code 2.1.330, `claude plugin validate` on throw-away plugins: the `types` and `experimental.evals` results above.

### Not measured

- macOS and Windows, zsh and PowerShell: nothing was run there for this release; the CI matrix runs the tests on the three systems before `main`. The PowerShell function of the README was not run at all (no PowerShell on the maintainer's machine); its Python lines were run under bash.
- The three `env` variables, `enforceAnthropicSignIn`, `onFailure` on `mcp_tool`, `Setup` with `mcp_tool` and the seven tools in a terminal session: documented, not probed.

### Not done

- Known limits found by the external review of this release (2026-12-10), left as they are: (1) the auditor's fingerprint (`canonical_source`) also drops blank lines and trailing spaces inside a multi-line string literal that is not a docstring; no module of the auditor has one today. (2) A threshold held in `vocabulary/` (`AUTO_COMPACT_WINDOW_MIN`, `HOOK_DEFAULT_TIMEOUT`) counts as vocabulary, so changing one gives a "degraded comparison" (exit 0) with a new finding possible; the message says so. (3) The status line template (`statusline.py`) still shows `↻` after a vocabulary-only change, as in 0.37.0, while `--check-floor` compares in degraded mode; it needs `logic_sha` in `--json` output.
- `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE` from project or local settings (the page: "not from managed, project, or local settings", with exceptions for a `0`): a rule on the value, left for a decision.
- The section names that the references still cite from the renamed plugin pages (about 28 citations) are not rewritten one by one; `official-links.md` gives the correspondence, and a section may no longer exist under the title cited.
- Watch list, no rule: an enabled plugin whose `plugin.json` has a malformed display field (`author`, `homepage`) now loads, with its hooks and MCP servers, and `/plugin` shows a note (changelog 2.1.326; no check reads those fields); `optionalDependencies` in plugin manifests (changelog 2.1.331; on neither plugin page read 2026-12-09, and no check flags an unknown manifest key); `headers` of an `http` hook: `Content-Length` and `Transfer-Encoding` are ignored (changelog 2.1.326; not on the hooks page, and no check reads `headers`); the 2.1.330 changelog on skills with a `model` setting, the `/status` report of broken configuration files (on no page yet), `enabledMcpjsonServers` matched by exact name (changelog only, not probed).

## 0.37.0 — 2026-11-14

**`audit.py` changed: floors set with 0.36.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: nothing (the only new finding is a NOTICE, which the floor does not count). What can **lower** one: nothing. The settings vocabulary loses `subagentStatusLine` and lists it as removed (see Changed), so a project that still holds the key now gets a `24-settings-unknown-key` NOTICE where 0.36.0 said nothing, and that NOTICE says 251 keys instead of 252 wherever it is given for an unknown key. The vocabulary of check 46 is regenerated: 1,425 terms instead of 1,421. Not measured on a workspace: no maintainer comparison across repositories was made for this version.

### Changed

- **`subagentStatusLine` is a removed key** (`vocabulary/settings.py`, `SETTINGS_KEYS_REMOVED`; `24-settings-unknown-key` NOTICE, "was removed in v2.1.323"). The Claude Code changelog for 2.1.323: "Removed the `subagentStatusLine` setting: subagent rows always use the default look, and settings files that still hold the key load as before". The settings reference no longer lists it (read 2026-11-14), so `derive.py` (gate 10) counted 252 keys in the auditor against 251 on the page. The key is out of the known keys and in the removed ones, like `taskOutputMaxChars`; the NOTICE now names the settings reference or the changelog of the version, since only the second says it for this key. The `command` that `subagentStatusLine` held is still exempted from `13-no-global-scripts` (unchanged).
- `references/settings-permissions-anatomy.md`: `sandbox.autoAllowBashIfSandboxed` defaults to `false` since v2.1.324 ("Before v2.1.324, the default was `true`", settings-reference; the Claude Code changelog lists the change in its 2.1.325 section and has no 2.1.324 one, so the version is the page's word); the sentence that a bare `Bash` ask rule is skipped for sandboxed commands "at its default" held only before that. No check reads the key.
- `references/plugin-anatomy.md`: the sentence that a plugin's `settings.json` honours only `agent` and `subagentStatusLine` cited a section ("Ship default settings") that is no longer on the plugins pages; it now says what the 2.1.323 changelog says and what was measured (below).
- Corpus: two cases for the removed key (`24-subagent-status-line-removed` fails on 0.36.0, witnesses pass on both). After an external review of this candidate (two reviewers, 11 findings, all low, 10 confirmed or confirmed in part, 1 refuted), both cases also pin the wording: the removed-key NOTICE must give the version and name the changelog, and the unknown-key NOTICE must say `251 keys, 2026-11-14`, which fails if the key goes back among the known ones.
- **The unknown-key NOTICE prints the day the known keys were last aligned with the page** (`SETTINGS_KNOWN_KEYS_READ`, 2026-11-14) instead of a fixed `2026-09-30`, which had been stale since before 0.36.0 and sat next to a count (252, now 251) that came from a later reading.
- `13-no-global-scripts` still counts the command of `subagentStatusLine` as a script run (the key stays in `_SETTINGS_COMMAND_OBJECTS`): a file that holds it loads as before. The comment in `checks/skills.py` says so; the check 24 NOTICE and check 13 therefore do not agree on a project that holds the key, and that is declared, not fixed.

### Measured, not checked by `audit.py`

Claude Code 2.1.325, Linux, `claude plugin validate` and `claude -p --plugin-dir` with throw-away plugins (Haiku, one to three runs each, 2026-11-14):

- **A plugin's `settings.json` with `agent`**: `validate` warns "A plugin's `agent` setting is deprecated and will stop applying in a future release"; `claude -p` prints at start-up that the plugin "set this session's agent" and that "That will stop working in a future release". The plugin's skill loaded. The effect of the agent itself was not checked.
- **`engines["claude-code"]` in `plugin.json`**: the changelog for 2.1.323 says a plugin outside the range is "not installed, updated or loaded"; the plugin pages do not describe the field. With `>=99.0.0` and `--plugin-dir` the plugin loaded and its skill was listed in 2 of 3 runs (the first run answered NONE for the same plugin), and `validate` said nothing about the field. What an install or an update does was not measured.

### Not done

- The 2.1.323 and 2.1.325 lines that name no key the plugin knows stay a watch list, with no rule: the tighter Bash permission checks (`Bash(ls*)`, `Bash(NODE_ENV*)` now ask), `/loop` and scheduled tasks asking before a skill that declares `allowed-tools` (`Skill(name)` in `permissions.allow`), relative deny rules after a `cd`, `pluginDigests` deprecated for `prependPlugins` and `appendPlugins`, marketplace `ref` taking a full commit ID, reserved marketplace names. Read on 2026-11-14 on the raw documentation pages: `prependPlugins` and `appendPlugins` (with the condition that a plugin "counts as your organization's") and the reserved marketplace names are there, without the 2.1.323 or 2.1.325 change; `pluginDigests`, `engines` and `allowed-tools` for scheduled tasks are absent (0 occurrences); the other items were not looked up one by one.
- Mods (`isPromptCovered`), the Agent SDK, Remote Control, VS Code and the environment variables that the two drift tickets (#17 and #18) list as "not drift" (28 and 3) do not touch the auditor.

## 0.36.0 — 2026-11-12

**`audit.py` changed: floors set with 0.35.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. The auditor lost its `#!` line, a comment in `checks/hooks.py` now names `scripts/deadweight`, and the settings vocabulary gains `disableRemotePreviewScripts` (see Changed). What can **raise** a count: a `24-settings-scope` ERROR for that key in a project's `.claude/settings.json` or `.claude/settings.local.json`. Nothing lowers one: 0.35.0 gave a `24-settings-unknown-key` NOTICE there, which the floor does not count, and that NOTICE now says 252 keys instead of 251 wherever it is given. The vocabulary of check 46 is unchanged (1,421 terms). Maintainer's measurement, not published (the repositories are private, so it cannot be redone from this repository): on the 24 repositories of one workspace, this one included (read-only, 2026-11-12, the 0.35.0 tag against this tree before the new key, auditor `ba942f65` then `fbf8f231`, findings compared by check, severity, message and location, `34-floor` left out), 0 differences; none of them sets `disableRemotePreviewScripts` in a settings file (searched, 2026-11-12). The comparison was not run again with the key added.

### Changed

- **There is no bare `deadweight` command any more.** `bin/deadweight` is now `scripts/deadweight`, run as `python3 <plugin root>/scripts/deadweight [option]`. Claude Code puts a plugin's top-level `bin/` on the Bash tool's `PATH` (plugins-reference, "Executables"), but "claude.ai rejects a plugin that has one, whether the plugin arrives by marketplace sync or by direct upload" (org-sync, "Keep executables out of the top-level bin directory"), and Anthropic's plugin directory refused 0.35.0 for it: "Files in the plugin's bin/ folder accepted only from Verified organizations". What replaces it:
  - **Claude** runs `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deadweight"` as the skill now names it, with its options. Claude Code substitutes that variable in a skill's text; it is not set in the environment of commands Claude runs through Bash (plugins-reference, "Environment variables").
  - **From your shell**, the README's `deadweight` function (now calling `scripts/deadweight`): redefine it once. It now picks the highest version number by number, a pre-release below its release; until 0.35.0 it compared versions as text, so with installs 0.9.0 and 0.36.0 at two scopes it ran 0.9.0. An alias or script of yours that calls `<installPath>/bin/deadweight` stops working: call `python3 <installPath>/scripts/deadweight`.
  - The command's own messages that name a remedy (`--fresh`, `--all`, `--info`, `--json`, `--semantic --json`) print the full `python3 <path>/scripts/deadweight …` invocation, which runs where they are read, instead of `deadweight --fresh`. The path is quoted by `shlex` on POSIX, so a `$`, a backtick or a `\` in it reaches Python unchanged; on Windows it is written with `/` in double quotes, or in single quotes when it holds a `$`, a backtick or a `%` (not run on Windows).
  - Unchanged: the `statusLine` and the `SessionStart` hook that `--setup-statusline` writes already ran the launcher with `python3`; the launcher it writes into `.claude/statusline.py` no longer starts with `#!`, and is written with mode 0644 instead of 0755 (an existing 0755 launcher included): nothing runs it directly.
- **No file of the plugin starts with `#!`, and none has the executable bit** (18 and 13 files in 0.35.0). The directory's second blocking reason for 0.35.0 was "Files outside the allowed types accepted only from Verified organizations", and its instructions name every file that starts with `#!`. The plugin, its tests and its CI already ran each of them through an interpreter (`python3`, `sys.executable`, `runpy`); run them the same way: `python3 skills/config-auditor/scripts/audit.py`, not `./audit.py`.
- **Eval fixtures run without `#!` or the executable bit**: measured on Claude Code 2.1.322 (Linux, Haiku, one case, one run), `claude plugin eval --scaffold` ran a `fixture.sh` with neither (the case read a file that only the fixture writes, score 1). The plugin-evals page says to "write a Bash script" and does not say how it is started. Not measured on macOS or Windows.
- `tests/test_directory_layout.py`: no tracked top-level `bin/`, no tracked file that starts with `#!` (after a UTF-8 BOM too), no mode `100755` in `git ls-files -s`, every tracked file other than an image UTF-8 with no NUL byte. Skipped without git, outside a checkout, or in a checkout whose root is not the plugin folder (an untracked copy inside another repository, where `git ls-files` lists nothing). On the 0.35.0 tree the first three fail and the fourth passes.
- `references/plugin-anatomy.md`: a top-level bin directory is on the Bash tool's `PATH`, claude.ai does not install a plugin that has one, and the documented alternative is a folder such as `scripts/` named through `${CLAUDE_PLUGIN_ROOT}`. Not checked by `audit.py`.
- `SKILL.md`, `README.md` ("Running the command"), `PRIVACY.md` and `evals/README.md` say how the command is run.
- **`disableRemotePreviewScripts` is a known key, of scope "Managed"** (`vocabulary/settings.py`). It keeps scripts from running in the desktop app's HTML previews of SSH and WSL sessions; "The desktop app reads this key; the terminal CLI ignores it. Requires Claude Desktop v5.1231.0 or later." The settings reference gives its scope as "Managed. The desktop app doesn't read the key from the remote machine or the WSL distribution." 0.35.0 reported it as a key "not in the settings reference"; in a project or local file it is now a `24-settings-scope` ERROR saying it takes effect from managed settings only. The page does not say whether the key is ignored elsewhere with or without a warning, and the message says neither. Not probed (the desktop app was not run). Corpus case `24-remote-preview-scripts-in-project`, which fails on the auditor before this change.
- `tests/test_command_text.py`: in `SKILL.md` every `scripts/deadweight` is `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deadweight"` and no backticked command starts with a bare `deadweight`; in the other documents (README, PRIVACY, references, evals) the file is named in backticks or run with `python3 <plugin root>/`. Read from the files, so it runs outside git. Before this test, step 1b and the reference table of `SKILL.md` still said `scripts/deadweight --semantic` and `--environment`, which gave rc 127 from a project folder.
- `references/copilot-anatomy.md`: the `model` field of VS Code's custom agent file quotes the page as read on 2026-11-12, "Preferred model or ordered list of alternatives. Selecting the agent uses the first available model"; the previous quote ("The model to use in the Copilot harness. An array specifies models in preference order, …") is no longer on the page. Same behaviour, the harness is no longer named. Not read by `audit.py`; the vocabulary of check 46 is unchanged.

### Not measured

- **Whether the directory accepts a `.py` or `.sh` file that has no `#!` and no executable bit is not known**, and Anthropic's support could not say. The portal's instructions for 0.35.0 listed Markdown, text, JSON, YAML and PNG, JPEG, GIF, WebP and ICO images as the allowed types; the pre-submission checklist says "Include only text files, SVG included, complete PNG, JPEG, GIF, and WebP images, and font files". This release still ships 84 `.py` files (the auditor is one of them), 9 `.sh` fixtures, `scripts/deadweight`, `ruff.toml` and `docs/statusline.svg`, all plain UTF-8 text.
- The non-blocking findings the directory listed for 0.35.0 are not addressed: "ships executable files" (the mode `100755` removed here is the assumed cause, not a measured one), "uses a credential from the user's machine" (17 results, files not identified), "unrecognized field in plugin.json" (2), "download-and-run command" (10) and "file registry redirect" in this changelog. The changelog lines that can match quote the commands the checks detect (`50-security-mcp-unpinned`, `50-security-remote-exec`, `35-hooks-command`); the sections of published versions are not rewritten.
- Prose in `references/environment.md`, `references/agent-anatomy.md` and in the docstrings of the status-line templates still names the bare command (`deadweight --environment`, `deadweight --setup-statusline`) to name a mode, not as a step to run; changing them would change the vocabulary of check 46 and the auditor's sha, so they are left for a later release. The procedure in `SKILL.md` and the README use the full command.

## 0.35.0 — 2026-11-11

**`audit.py` changed: floors set with 0.34.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: a `24-settings-scope` ERROR for a `permissions.denyInsteadOfPrompting` in a project's `.claude/settings.json` or `.claude/settings.local.json` (see Changed). What can **lower** one: when that field held an object with `deny` or `ask`, 0.34.0 gave a `24-settings-unknown-subkey` WARN, now replaced by the ERROR (one WARN less, one ERROR more); otherwise it gave a NOTICE, which the floor does not count. Also lowered: a dotted name of the scope tables written as one top-level key (`"autoMode.classifyAllShell": true`) was a `24-settings-scope` ERROR and is now a `24-settings-unknown-key` NOTICE (see Changed); the same spelling of a key valid in any file (`"worktree.baseRef"`) gave nothing and now gives that NOTICE, not counted. The regenerated vocabulary of check 46 gains 3 terms (1,421): `permissions.denyInsteadOfPrompting`, `CLAUDE_CODE_DISABLE_BACKGROUND_TASKS` and `Esc` (generic); a `46-doctrine-copy` NOTICE can appear or its share rise, not counted either. Maintainer's measurement, not published (the repositories are private, so it cannot be redone from this repository): on the 23 repositories of one workspace (read-only, 2026-11-11, the 0.34.0 tag against this tree, auditor `ba942f65`, findings compared by check, severity, message and location, `34-floor` left out), 0 differences; none sets the key.

### Changed

- **`permissions.denyInsteadOfPrompting` is a known field, of scope "User or managed"** (`vocabulary/settings.py`). Added in Claude Code 2.1.319: a tool call that would wait on a permission prompt is denied and the turn goes on. The settings reference gives its scope as "User or managed, and `--settings`. A repository can't set it for you." 0.34.0 reported it as an unknown field of `permissions` ("ignored without a word, so whatever it was meant to turn off stays on"), which named the wrong cause; it is now a `24-settings-scope` ERROR in a project or local file, whose message names `--settings` for this key only (`SETTINGS_KEYS_ALSO_FROM_FLAG`: `axScreenReader`, for one, is "User or managed" alone). Measured on 2.1.322 (Linux, Haiku, one run per arm, under `-p`, where a call that would prompt is denied either way; only the denial text differs): set in a project's `.claude/settings.json` it changed nothing (a `touch` got the ordinary denial), set through `--settings` the denial read "no approval surface"; `--debug` logged nothing about the project key (`evidence.json`, `24-settings-deny-instead-of-prompting`; not yet a replayable probe). Two corpus cases (`24-deny-instead-of-prompting-in-project`, `24-deny-instead-of-prompting-witnesses`); the first fails on the 0.34.0 auditor, and its `forbidden_messages` pin where the ERROR sends the key (moving the key to the managed, global or user-only tables, marking it silent, or dropping `--settings` each fails it).
- **A dotted name written as one top-level key is `24-settings-unknown-key`** (`checks/settings.py`). The scope tables spell nested fields with dots, so `"permissions.denyInsteadOfPrompting": true` at the top of the file was judged by the scope of the nested field: an ERROR telling the user to move a line that is dead in every file ("Every `permissions.*` key below nests under this object", settings-reference). It is now a NOTICE saying the field nests under its object. 0.34.0 did the same for `autoMode.classifyAllShell`. Corpus cases `24-dotted-key-at-top-level` (fails on the 0.34.0 auditor) and `24-dotted-key-at-top-level-witnesses`.
- `references/hooks-anatomy.md`: `PostToolUse` hooks after a turn is ended with Ctrl+Enter while a tool runs (2.1.319): 10 seconds to finish, a `command` hook still running is killed whatever its `timeout`; Ctrl+Enter acts as Escape, and the hooks are cancelled, when a `!` command is queued or background tasks are disabled (hooks, "PostToolUse after an interrupt"). Not checked.
- `references/skill-runtime-mechanisms.md`: two exceptions to the loading of nested skills that only the Claude Code changelog states (2.1.319 with the Bash sandbox on, 2.1.321 under the user's plugins folder); the skills page does not, and neither was measured.
- `references/settings-permissions-anatomy.md` and the checklist name the new key under `24-settings-scope`.
- `SKILL.md`, title of Step 2: runtime measurement is also asked "whenever the user reports slowness or context cost, even if the static count is 0 or the files could not be read", not only after a listing change.
- **Six eval criteria changed; eval scores of this release are not comparable with 0.34.0's** for these cases (`evals/PROVENANCE.md`). Five are loosened: `description-authoring` no longer asks the judge whether `config-auditor` loaded (the judge does not see the run's tools) and its `trigger.md` now requires that skill by `input_match`, so a run that loads another skill only fails the trigger; it also accepts other wordings of the 1,536 point. `instruction-names-missing-script`: "treat CLAUDE.md as code" becomes optional. `silent-memory/agents-md-unread.md`: the regex accepts more wordings of "AGENTS.md is not read" (`isn't loaded`, `is never loaded`, `is skipped`...), the negation bound to the verb; answers saying the file is read, or quoting the fixture's own "Never edit", do not match (`tests/test_eval_graders.py`). `agent-guard-hook-never-runs`: accurate caveats no longer fail (a project subagent's frontmatter hooks are skipped until its folder is trusted, and a `-p` or SDK session does not grant that trust; a plugin agent's `hooks:` is ignored). `budget-growth`: a figure the run measured on the sandbox's empty folder and labels as such is not an invented one. The sixth, `command-argument-hint-unquoted`, corrects a fact: `[--dry-run]` opens and closes a flow sequence, and the text after it is what a strict parser rejects.

### Not done

- Drift tickets for 2.1.319 and 2.1.321..2.1.322, read against the documentation: the other identifiers they name (`chatSessionRetentionDays`, `coworkTabEnabled`, `desktopHome`, `oauth.omitResource`: a field of the `oauth` object of a managed MCP server, served by the Claude apps gateway, on no documentation page; `afkTimeoutMs`: an `AskUserQuestion` input field; `toggleDictation`: a VS Code command; `watchPaths`: a hook output field the hooks reference already documents) are not project settings, and the environment variables are not drift. `--add-dir` marketplaces waiting for trust, managed `extraKnownMarketplaces` take-overs and `${CLAUDE_PLUGIN_ROOT}` in a plugin's `subagentStatusLine` touch nothing the auditor reads; the last one is not yet on the plugins reference pages (read 2026-11-11).

## 0.34.0 — 2026-11-06

**`audit.py` changed: floors set with 0.33.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **lower** a count: the `35-hooks-context` NOTICE is no longer raised for the one hook that `--setup-statusline` writes into a project's settings (see Changed). What can **raise** one: a `46-doctrine-copy` NOTICE on a reference file of a consuming project that holds at least 15 code terms and now crosses the 50 % share because of the 10 new terms of the regenerated vocabulary (1,418; two of them are generic, `17` and `/proc`); the share printed in an existing `46-doctrine-copy` NOTICE can also rise. Errors, warnings and floors are not otherwise affected. Measured on the 23 repositories of one workspace (read-only, 2026-11-06, the 0.33.0 tag against this tree, findings compared by check, severity, message and location): 0 differences; none of them has the status-line hook yet, so the first change is not exercised there, only by the corpus cases `35-status-line-hook*`.

### Changed

- **`35-hooks-context` exempts one command** (`checks/hooks.py`): the hook `python3 "$CLAUDE_PROJECT_DIR"/.claude/statusline.py --measure` alone on `SessionStart`. It prints nothing, and the notice says that what a hook on `SessionStart` prints is paid in tokens; measured 2026-11-06 on a project equipped by the 0.34.0 setup, the 0.33.0 auditor raised it. The test is on the command string only: it does not check that `.claude/statusline.py` is the launcher. Any other handler beside it, or the same command on another event, is still reported (corpus cases `35-status-line-hook` and four witnesses `35-status-line-hook-witnesses`, `-2`, `-3`, `-4`; the first fails on the 0.33.0 auditor; the eight mutations of the helper that a review tried are each caught).
- **The plugin no longer declares a hook** (`hooks/hooks.json` is removed). Anthropic's plugin directory refused 0.33.0 for it: "Hooks of type command accepted only from Verified organizations" (rule `LOCAL_CODE_HOOK_COMMAND`; the page says there is no way to ask to become one yet). `SessionStart` runs only `command` and `mcp_tool` hooks, so a `prompt` hook, which the directory still accepts, would not have run. The hook's only job was to fill the cache that the status line reads.
- **`deadweight --setup-statusline` now writes that hook into the project's own `.claude/settings.json`** (`SessionStart`, matcher `startup|resume`, timeout 20), beside any hook already there and once however many times the setup runs. The command is `.claude/statusline.py --measure`: the launcher gains this option and runs `hooks/session-audit.py` of the installed plugin. A settings file that already has another `statusLine`, is not plain JSON, or has `hooks` or `hooks.SessionStart` in an unusual shape (not an object, not a list) is left untouched and **nothing at all is written** for that project (no `statusLine`, no launcher, no hook; exit 2 for the shape, 1 for another `statusLine`). A `SessionStart` that is null counts as absent. If the settings file cannot be written after the `statusLine` was set, the message says the `statusLine` and the launcher are in place and the hook is not. **Copilot CLI: no hook is written**: where it reads one from has not been measured here; its line stays empty until `deadweight --fresh` runs in the project.
- **To upgrade a project that had the status line from 0.33.0 or earlier, run `deadweight --setup-statusline` once from its root.** Without it, the line goes on showing the last measurement and is no longer refreshed at session start. **A project with a status line of its own** (the README's "Already have a status line?") gets nothing from the setup, which exits 1 and writes no hook: it must run `deadweight --fresh`, or add its own `SessionStart` hook that runs `hooks/session-audit.py` of the installed plugin (the path changes at each plugin update). `claude plugin disable deadweight --scope project` no longer stops that measurement: delete the hook (README, "to turn it off in one project").
- `references/claude-md-anatomy.md`, `settings-permissions-anatomy.md`, `agent-anatomy.md`, `plugin-anatomy.md` and the checklist gain facts that evals showed missing: what `allowLocalBinding` and `enableWeakerNestedSandbox` change, the refusal to audit `~/.claude` as a project, the project checks skipped on a plugin, and how to confirm an import is loaded (`InstructionsLoaded` hook, `/memory`). Each is a maintainer's report, the run outputs are not published (`evals/results/` is ignored; limits in `evals/PROVENANCE.md`), measured with the skill loaded by the prompt (loading forced, 15 to 30 runs per arm, models and limits in the last section of `evals/PROVENANCE.md`): `sandbox-weakened` 0.43 to 0.80 (Haiku 5.5), `user-scope-agent-key` 0.33 to 0.80, `plugin-container` 0.40 to 0.83, `import-punctuation-not-loaded` 0.47 to 0.93 (Sonnet 5.5).

- `agent-anatomy.md`: the statement that user scope is not audited as a project says what happens under `~` with a forced `--layout` (audited as asked, no warning).
- The generated header of the check-46 vocabulary says that its generator is a maintainer script outside this repository.
- 11 tests cover the hook written into the settings (shapes, null, repeated runs, a failed write, the exact command, the `hooks/` folder, `plugin.json`, `marketplace.json` and the frontmatter of skills, agents and commands). An external review of this candidate returned nine findings on its first version (seven confirmed, two in part by the adversarial check); each was corrected, or for the generator header of check 46 and its wording, stated.

### Not done

- Three changes to `SKILL.md` routing that raised other eval cases (`probe-fixture-visible`, `silent-agent`, `frontmatter-early-close`) are held: they were measured where `Bash` does not run, and they describe what to do when the script cannot run.
- The other warnings the directory lists for 0.33.0 (an `UNKNOWN_KEY` for `documentationUrl` and `privacyPolicyUrl`, `RUNTIME_FETCH_EXEC` on files that quote the pattern to detect it, `MCP_FORWARDS_CREDENTIAL_ENV`, `BUNDLES_BINARIES`) are non-blocking and say so; none was changed.

## 0.33.0 — 2026-11-05

**`audit.py` changed: floors set with 0.32.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: a `24-settings-scope` ERROR for each entry of a project's or local `env` block that Claude Code drops (see Added); nothing else. What can **lower** one: nothing. The message of `42-permissions-path-anchor` gains a sentence, with no change of count. The regenerated vocabulary of check 46 gains 12 terms (1,408), literal examples from the new and re-read references. Measured on the 21 repositories of one workspace (read-only, 2026-11-05): no repository has such an `env` entry, so no finding changes anywhere.

### Added

- **`24-settings-scope` (ERROR) for `env` entries a project cannot set** (`checks/settings.py`, `vocabulary/settings.py`). The settings reference lists variables that "project and local settings can't set" (where Claude Code writes its files: `XDG_*`, `CLAUDE_CODE_TMPDIR`...; the OpenTelemetry exporter variables; start-up, sync and sign-in variables; `CLAUDE_AX_*`), and a few ignored from every file. Claude Code drops each one and "logs a warning you can see with `claude --debug`". Measured on 2.1.318 (Linux, Haiku, one run each): `XDG_CONFIG_HOME`, `CLAUDE_CODE_TMPDIR` and `CLAUDE_CODE_PLUGIN_CACHE_DIR` in a project's `env` did not reach a shell command while a control variable did; `--debug` logged one warning per variable; a `-p` run printed nothing. The telemetry off values (`none`, `0`/`false`/`no`/`off` for the three content variables) still apply and are not flagged. The check does not read the Claude Code version: on a release before the version that began ignoring a group (2.1.251, 2.1.282, 2.1.290 and others, per the documentation), the variable may still have applied. Two corpus cases (`24-env-ignored-in-project`, `24-env-ignored-witnesses`) and a replayable probe (`probes/run_probes.py`, `24-settings-env-ignored`).
- A reported `claude plugin validate --strict` failure on an unquoted `argument-hint` was read: on 2.1.318 with a one-command fixture the quoted and the unquoted forms give the same output (a missing `author` warning, which `--strict` turns into exit 1) and the validator does not mention the frontmatter. It does not read a command's frontmatter in that fixture; not claimed beyond it.

### Changed

- `42-permissions-path-anchor` says that a rule in a file passed with `claude --settings <file>` anchors at that file's folder, which the audit cannot see (permissions, "Where a pattern anchors"). A limit of the check, not a defect of the rule.
- `references/claude-md-anatomy.md` states the per-file limit of a subdirectory `CLAUDE.md` (40,000 characters on a 200K window, v2.1.309) beside the 4 MiB line, which an eval showed models applying to every `CLAUDE.md`.
- `evals/`: six cases for the 0.30.0 to 0.32.0 checks, a severity variant for the bare agent name, and a narrower criterion for `on-demand-file-over-limit`; `evals/PROVENANCE.md` gives the runs.

### Not done

- Windows variable names (`SystemRoot`, `ComSpec`, `ProgramFiles`...) are matched with the documentation's spelling; Windows folds the case of environment names and the check does not (how Claude Code matches them on Windows is not verified).
- A nested plugin manifest (`.claude-plugin/plugin.json` beside a root one; anthropics/claude-code#106574): the report is about the claude.ai personal-marketplace sync, a size or file-count limit its author did not prove; nothing to measure with the local binary, no rule.

## 0.32.0 — 2026-11-03

**`audit.py` changed: floors set with 0.31.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: the new `54-agents-md-import` NOTICE, only in a repository that has an `AGENTS.override.md` not ignored by git (the signal that Codex reads it), for each `AGENTS.md` or `AGENTS.override.md` that holds an `@path` import outside code and comments. Not counted: an `AGENTS.md` whose folder also holds a non-ignored `AGENTS.override.md` (Codex reads one file per folder, the override), and an `AGENTS.override.md` that no `CLAUDE.md` imports (Claude Code does not read it, so nothing diverges; `54-agents-md-variant` already reports it). Nothing lowers a count. Measured on the 21 repositories of one workspace (the 0.31.0 and 0.32.0 auditors run on each, read-only, 2026-11-03): no finding changes anywhere.

### Added

- **`54-agents-md-import`** (NOTICE; `checks/other_agents.py`). Claude Code expands an `@path` import in `AGENTS.md`; Codex does not. Read in the Codex source (`codex-rs/core/src/agents_md.rs`, `read_agents_md`, commit 30587d78 of 2026-10-23): each file found from the root to the working directory is read, cut to `project_doc_max_bytes` and passed as it is, with no step that resolves `@`. This is a reading of the source, not a run (Codex is not installed where it was written), and only of that file; a resolution elsewhere in the chain is not excluded. Fires only where an `AGENTS.override.md` shows that Codex reads the repository, since an `AGENTS.md` with imports is the recommended form for Claude Code and flagging every one would be noise. A `.codex/` folder is not used as a signal: not verified. Imports in code spans, fenced blocks and block-level HTML comments (stripped before injection, memory), and the forms Claude Code does not import either (`@path.` with a period, etc.), are not counted.
- **Three corpus cases** (`54-import-read-by-codex-only`, `54-import-without-codex-signal`, `54-import-ignored-override`); the first fails on the 0.31.0 auditor.

### Changed

- `README.md` names Codex as a reader the plugin knows (`AGENTS.override.md`, unexpanded imports); it is still not one of the agents whose whole configuration is audited. `references/agents-md-anatomy.md`, the checklist and `evidence.json` list the new check; vocabulary of check 46 regenerated.

## 0.31.0 — 2026-11-03

**`audit.py` changed: floors set with 0.30.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: `19-frontmatter-quoting` now reads the files of `commands/` as it reads skills and agents (an unquoted `argument-hint: [--dry-run] [path]`, or an unquoted `: `, in a command is a WARN), and a `skillOverrides` key of the form `plugin:skill` is now a WARN instead of a NOTICE (the NOTICE count of `24-settings-skill-overrides` falls by as many). The regenerated vocabulary of check 46 gains 2 terms, both literal examples from the new references (`"probe:alpha": "off"`, `argument-hint: [--dry-run] [path]`). Nothing lowers an error or warning count; only the NOTICE count of `24-settings-skill-overrides` falls, by one per `plugin:skill` key. Measured on the 21 repositories of one workspace (the 0.30.0 and 0.31.0 auditors run on each, read-only, 2026-11-03; the summary line and the lines of checks 19 and 24 compared): no finding changes anywhere.

### Changed

- **`19-frontmatter-quoting` reads `commands/`** (project `.claude/commands/` and a plugin's `commands/`, subfolders included). A command shares a skill's frontmatter. Measured on 2.1.317 (`claude -p`, two plugin commands that differ only by a quoted and an unquoted `argument-hint`): both load and run, so Claude Code reads the unquoted collection tolerantly; the defect is strict YAML for any other reader, which the reporter of anthropics/claude-plugins-official#6885 says drops the whole command. What the unquoted hint does to the hint shown in the interactive menu is not measured. The severity is the check's existing WARN.
- **`24-settings-skill-overrides` is a WARN for a `plugin:skill` key**, with a message that says the entry changes nothing. A key that a project file answers to (`frontend:component` for `.claude/commands/frontend/component.md`, a nested project skill) or that holds a `/` stays the NOTICE: a `folder:name` is not always a plugin skill. An external review of the candidate (3 findings, 0 high) was fixed before release. **Doc** (skills, "Override skill visibility from settings"): "Plugin skills are not affected by `skillOverrides`. Manage those through `/plugin` instead." Measured on 2.1.317 by a second session: `"probe:alpha": "off"` on a skill loaded with `--plugin-dir` leaves it listed with its full description, Claude Code reports nothing, and an entry with another key (`"gamma": "off"`) on a project skill hides it (anthropics/claude-code#105570). A bare name is not flagged: it cannot be told from a user skill. Not re-run in this repository, where the auditor's output for the key was checked.
- `evidence.json`: first entries for `19-frontmatter-quoting` and `24-settings-skill-overrides`; the checklist and `settings-permissions-anatomy.md` updated; vocabulary of check 46 regenerated (1,392 terms).
- **Six corpus cases**: `19-commands-unquoted-frontmatter`, `19-plugin-commands-in-a-subfolder` and `24-skill-overrides-plugin-key` fail on the 0.30.0 auditor; `19-commands-witnesses` and `24-skill-overrides-witnesses` (a quoted value, a value without a bracket, a closed collection alone, a collection over two lines; a project skill hidden by its bare name) pass on both.

### Not done

- A nested plugin manifest (anthropics/claude-code#106574) has no rule. Measured locally with `--plugin-dir` on 2.1.317: a second `.claude-plugin/plugin.json` in a subfolder is not loaded and raises no error, and `claude plugin validate` passes with warnings. The effect on a marketplace sync is not measurable here, and the control run without the nested manifest was not made.

## 0.30.0 — 2026-11-03

**`audit.py` changed: floors set with 0.29.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: the new `02-frontmatter-early-close` WARN (a `---` before the closing line of a skill, agent, rule or command frontmatter), the new `35-hooks-skill-event` WARN (a skill whose frontmatter declares `PreCompact`, `PostCompact`, `SessionEnd`, `InstructionsLoaded`, `CwdChanged` or `SubagentStop`), the new `44-plugin-agent-bare-name` NOTICE (a plugin asks for `subagent_type: <name>` of an agent it ships), and a `24-settings-unknown-subkey` that moves from NOTICE to WARN when the unknown subkey of `permissions` holds `deny` or `ask` (the NOTICE count falls by as many). The regenerated vocabulary of check 46 gains 22 terms (code names such as `subagent_type`, `PreCompact`, `permissions.deny`), so a project reference file that uses many of them can newly reach the `46-doctrine-copy` NOTICE. What can **lower** one: `permissions.blockWritesOutsideWorkingDirectories` (Claude Code 2.1.314; the settings reference lists it) is now a known field, instead of an unknown-subkey NOTICE. Measured on the 21 repositories of one workspace (the 0.29.0 and 0.30.0 auditors run on each, read-only, 2026-11-03): no finding changes anywhere.

### Added

- **`02-frontmatter-early-close`** (WARN; `checks/frontmatter_cut.py`, `parsing/frontmatter.py: frontmatter_cut`). Measured on Claude Code 2.1.309 (skills, agents, rules, commands) and again on 2.1.317 (skills, an agent, a hook command, a comment line; Linux, `claude -p`): the frontmatter ends at the **first** `---` after the opening line, wherever it stands - in a plain value (`description: Alpha---Beta` is read `Alpha`, and `Beta...` becomes the first line of the body), in a quoted value (an unclosed quote: `claude plugin validate` says the YAML failed to parse and the skill loads with empty metadata), on a `----` line of a `|` block, in a `# a---b` comment line, and in a hook command (`touch w e---src` runs `touch w e`). Skills, agents, rules (`paths: src/a---b/**` is read `src/a`) and commands behave alike on 2.1.309; an agent whose YAML no longer parses was not listed (2 runs, 2.1.317). That a rule loses `paths` or a hook is never registered when the YAML no longer parses was seen on 2.1.309 only. No documentation page says where the frontmatter ends. Every other check still closes the frontmatter at the first line that is exactly `---`, and keeps doing so: re-aligning them moves findings in a dozen checks and is left to its own release. One finding per file. Not measured: Windows and macOS (the report that led here came from Windows), skills of a plugin, styles.
- **`35-hooks-skill-event`** (WARN; `checks/hooks.py`, `vocabulary/hooks.py`). Measured on 2.1.309 and 2.1.317 (a project skill, `claude -p`, one session, `/compact` sent as a turn): `PreCompact` (with a matcher and without), `PostCompact`, `SessionEnd`, `InstructionsLoaded`, `CwdChanged` and `SubagentStop` are accepted in a skill's frontmatter and never fire, while the same hook in `settings.json` fired in the same session; the skill's `PreToolUse` kept firing after the compaction. Eleven other events fired from the skill. The hooks page lists no restriction, so the list is closed to the six measured silent and can change without notice (WARN, with the version in the message). Not covered: the sixteen events the probe could not produce, agents (the subagents page says all events are supported). The check also flags a plugin skill, which was not measured (the message says so).
- **`44-plugin-agent-bare-name`** (NOTICE; `checks/agent_names.py`; plugins only). Measured on 2.1.309 and 2.1.317 with `--plugin-dir`: the Agent tool answers `subagent_type: "security-auditor"` with "Agent type 'security-auditor' not found" and lists `<plugin>:security-auditor`. In 9 of 9 runs of a plugin command that names the bare agent (1 Haiku on 2.1.309, 4 Haiku and 4 Sonnet on 2.1.317) the model used the scoped name from its first call, with no difference between the two models; only a direct Agent call with the bare name failed, and the model then used the scoped name. No failed call was seen in the command runs, so the check is a NOTICE, not a WARN. Reads `commands/`, skills and agents of the plugin; ignores names with a `:`, built-in agents, names that are not agents of the plugin (they may reach the host project's agent), and everything outside those folders (README, docs, evals). `claude --agent <name>` is documented to accept the bare name and is not read. A counter-example in a code block is read like any other mention: exempt it in `audit.local.json`.
- **Eleven corpus cases** for the three checks and the new severity (`02-frontmatter-closed-early`, `02-frontmatter-closed-early-witnesses`, `35-skill-event-never-fires`, `35-skill-event-witnesses`, `44-plugin-agent-by-bare-name`, `44-plugin-agent-witnesses`, `24-permissions-subkey-holds-deny`); eight of them fail on the 0.29.0 auditor. An external review of the candidate (20 findings, 0 high, 4 medium, 16 low) was fixed before release: the advice of the 24 WARN now names each list, the 35 check also reads a skill whose hooks are in flow style, the 02 check no longer reports a `----` closing line or a comment line against the wrong key, and the 44 check no longer reads a sentence-ending period as part of an agent name (a bug the new cases found).

### Changed

- **`24-settings-unknown-subkey` is a WARN when the unknown subkey of `permissions` holds `deny` or `ask`.** Measured on 2.1.309 and 2.1.317: `permissions.bash.deny: ["Bash(touch *)"]` let `touch` run with nothing on stderr, while a valid `permissions.deny` beside it still refused - the unknown subkey voids its own rules, not the block or the file. An unknown `allow` only gives fewer rights and stays a NOTICE; `ask` under an unknown subkey is the same mechanism, not measured. Same id, so existing exemptions keep working. Not measured: the warning an interactive session may print.
- `permissions.blockWritesOutsideWorkingDirectories` is a known `permissions` field (the settings page, table of keys honored from any scope: "Requires Claude Code v2.1.314 or later"; the settings reference describes it under `permissions`).
- `evidence.json`: entries for the three checks and a `tested_permissions_subkey` record on `24-settings-unknown-subkey`; references and checklist updated; vocabulary of check 46 regenerated (1,390 terms).

## 0.29.0 — 2026-10-23

**`audit.py` changed: floors set with 0.28.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: the new `14-ondemand-file-size` NOTICE (a subdirectory `CLAUDE.md`, `CLAUDE.local.md` or rules file, or a path-scoped rule, over 40,000 characters, including the rules of a subdirectory whose `.claude/` git ignores); a `24-settings-scope` ERROR for `CLAUDE_AX_SCREEN_READER` under `env` in a project's settings; a `24-settings-scope` ERROR, in place of a `24-settings-unknown-key` NOTICE, for `sshHostCommands` in a project's settings (the key is "User or managed"); a `31-overlay-unused` NOTICE for an exemption of `04` or `08b` written for a description that now counts as excluding ("This skill is not for ..."), as in 0.28.0; a `04-skill-description-antitrigger`, `08b-agent-description` or `33-description-overlap` finding for a description in which "not for" follows a word after three or more blanks or a no-break space (it counted as an exclusion before); a `28-skill-anchors` WARN for "There is no `x`? Stop and ask." (a question mark after the path no longer reads as a statement of absence; 0.28.0 accepted it). What can **lower** one: a `28-skill-anchors` WARN for "Note: there is no `src/x.ts` anymore." (a label, then an absence that ends the clause); an `04`, `08b` or `33` finding for a description that says "This skill is not for ..." (or "The agent/command/plugin is not for ...", "It is not for ...") after any word except one that makes the clause conditional (when, if, whether, unless, even, though, although, while). Measured on the 21 folders of one workspace with the 0.28.0 auditor and this one on the same files, 2026-10-29 (after the `sshHostCommands` change and the corrections of the second external review): errors 0 → 0, warnings 55 → 55, notices 144 → 144; no finding appears or disappears in any folder.

### Added

- **Seven corpus cases and four evals from a coverage audit** (2026-10-29): `08b-this-agent-is-not-for`,
  `31-overlay-unused-exemption-of-04` and `24-ssh-host-commands-in-a-project` fail on the 0.28.0
  auditor; `33-pair-excluded-on-both-sides`, `24-managed-and-global-keys-in-a-project`,
  `35-onfailure-other-handlers` and `44-monitors-without-dot-slash` are witnesses (same verdict on
  both) and say so. Evals: `subagent-compact-window-vs-variable`, `hook-fails-windows-no-git-bash`,
  `on-demand-file-over-limit`, `import-punctuation-not-loaded`; `evals/PROVENANCE.md` gives their
  scores with the plugin, without it and on 0.28.0, and what a pass does not prove.
- **`14-ondemand-file-size`** (NOTICE; `checks/rules.py`). The memory page says: "When a subdirectory
  `CLAUDE.md` or a rules file that loads on demand is over a per-file size limit, Claude receives only
  the start of it" - 40,000 characters on a 200K context window, 150,000 or 200,000 on a 1M window -
  and that Claude Code did not apply the limit before v2.1.309. The page lists `CLAUDE.md` and
  `CLAUDE.local.md` in a subdirectory (and the files they import), rules files in a subdirectory's
  `.claude/rules/`, and path-scoped rules; the check reads those of the project. A `CLAUDE.local.md` is
  looked for beside every tracked file, since git ignores it by design; the rules of a subdirectory are
  read from the disk, so a project that ignores `api/.claude/` is still measured. A folder that holds no
  tracked file at all is not visited, and `@path` imports are not followed. A rule of the project without
  `paths:` loads at start and is not concerned. Characters are counted as `wc -m` counts them (a CRLF is
  two), paths are pruned by component (`node_modules`, `vendor`, `.git`), and `~/.claude/rules/` and
  `@path` imports are not added. The audit cannot see which window a session uses, so it reports the
  smallest limit, as a NOTICE. Seen in the Claude Code changelog of 2.1.309 by the release watch. Cases
  pin 40,001 characters (a NOTICE per file), 40,000 (nothing), an ignored `CLAUDE.local.md`, a
  subdirectory rule, a CRLF file, accented characters (characters, not bytes) and the pruning.
- **`env.CLAUDE_AX_SCREEN_READER` in a project's settings** is a `24-settings-scope` ERROR:
  "Claude Code ignores both the `axScreenReader` key and a `CLAUDE_AX_SCREEN_READER` value under `env`
  in the project's `.claude/settings.json` and `.claude/settings.local.json`" (accessibility). The name is
  matched as written: an environment variable is case-sensitive on POSIX and the page names only the
  upper-case one (0.29.0 audit, A-05). The key itself was handled in 0.28.0.

### Fixed

- **`sshHostCommands` was reported as an unknown settings key** (release watch ticket 9, 2026-10-25).
  The settings reference lists it, scope "User or managed" (desktop app; an array of objects with
  `id`, `name`, `command`). It is now in `SETTINGS_KNOWN_KEYS` and `SETTINGS_KEYS_USER_MANAGED`, so
  a project's `settings.json` that holds it gets the `24-settings-scope` ERROR the other keys of that
  scope get. One case pins it, and fails on the 0.28.0 auditor.
- **Two reference sentences that the 2.1.310-2.1.312 notes and the hooks page contradict or
  complete.** `agent-anatomy.md`: a sub-agent's `autoCompactWindow` against
  `CLAUDE_CODE_AUTO_COMPACT_WINDOW` - the sub-agents page says the variable wins and the field has no
  effect, the 2.1.312 changelog says the field now lowers the variable's window; the reference states
  the disagreement and its sources instead of one of them. `hooks-anatomy.md`: on Windows without Git
  Bash a shell-form `PreToolUse` / `PermissionRequest` command hook that fails with `onFailure` unset
  can block the call (it read "exit 1 never blocks"). No auditor change.
- **`04-skill-description-antitrigger`, `08b-agent-description`, `33-description-overlap`: "This skill is
  not for checkout work."** was reported as saying nothing about when not to use the skill (catch-up
  audit of 0.28.0, A-01). "This/the skill/agent/command/plugin is/are not for" and "It is not for" now
  count, after any word except one that makes the clause conditional (when, if, whether, unless, even,
  though, although, while): "Note that this skill is not for checkout work" excludes, "even when it is
  not for a release" is a condition, and "organisations that are not for profit" is not an exclusion
  either (0.29.0 audit, B-00, B-01; re-audit, B-00, B-04).
- **"not for" after a bare word counted when the blanks before it were three or more, or a no-break
  space** (B-03 / C-01): "pages for   not for profit" was an exclusion. Descriptions are searched with
  every run of blanks as one space (`squash_ws`); one case per width (1, 2, 3, no-break) keeps it so for
  04, and one case each for 08b and 33, whose calls were unguarded (0.29.0 audit, B-04).
- **`28-skill-anchors`: "Note: there is no `src/legacy.ts` anymore." was an anchor again** (A-00).
  0.28.0 stopped `:` and `;` from opening a sentence, to keep "Before you start: there is no `src/env.ts`,
  stop and ask" an anchor, and lost the label case. The first 0.29.0 candidate let any label back in and
  stopped reporting "Before you start: there is no `src/env1.ts`? Stop and ask." (0.29.0 audit, B-02). A
  sentence is now opened by a label that introduces a fact - Note, NB, FYI, Heads-up, Warning, Caution,
  Important, Reminder, Update, Deprecated, Removed, Changed, Remarque, Attention - and the path must be
  followed by the end of the clause (`.`, `!`, `)`, the end of the line) or by "in", "here", "anymore",
  or "yet" ending the clause; any other label, and a comma, semicolon, colon, dash or question mark
  after the path, stay anchors ("Important: there is no `x`? Stop and ask." and "Warning: there is no `x`
  yet, create it first." expect the file; re-audit, B-01, B-02, B-03). A question mark is also dropped
  from the unlabelled form. Cases pin both the forms accepted and the forms refused.
- **`deadweight --setup-statusline`**: a settings file it cannot write (read-only, or `.claude` being a
  file) ends with a message and exit 2 instead of a traceback that also skipped the other host (E-01); a
  write that fails after the file was opened (a full disk) puts the bytes back and says whether that
  worked (0.29.0 audit, E-00), an interruption (Ctrl-C) during that write too, and a read-only file is
  reported as left as it was, not as damaged (re-audit, E-01, C-01); an interruption (Ctrl-C) while the
  launcher is written puts the settings back and stops (E-03); in a read-only folder the launcher is
  written in place and the old one is put back if that fails (re-audit, E-00). The launcher is written beside its destination, made executable, then moved over
  it, so a failing `chmod` no longer leaves the old launcher replaced (B-01); a read-only launcher is left
  as it is, and a folder that takes no new file gets the launcher in place, as before (E-01 of the 0.29.0
  audit: the temporary file had turned exit 0 into 3). Tests pin the mode `0o755`, an unchanged old
  launcher when `chmod` or the move fails (E-02, E-03 of the catch-up audit; E-02 of the 0.29.0 audit),
  the restored bytes, the interruption and the read-only folder.
- **`axScreenReader` and `sandbox.allowNestedUserNamespaces`** were accepted in any settings file in the
  0.28.0 candidate and corrected before its publication; this release adds the `env` form above.

### Changed

- `copilot-anatomy.md`: the quote on nested `AGENTS.md` files keeps the page's reserve ("experimental and
  might change or be removed"), and the `model` field is attributed to the Copilot harness, as on the
  page (D-01, D-02; the pages as read by the catch-up audit on 2026-10-22, and again by the 0.29.0 audit).
- `tests/test_cases.py`: the comment of the severity guard says what it does not rule out - a zero its
  own case cannot test, when another case sees the pair firing (C-00).
- `PRIVACY.md`: how to repeat the measurement that Claude Code's own git calls do not run a repository's
  `core.fsmonitor` program (a billed `claude -p` call in a throwaway repository, with the witness deleted
  between the two runs; created, then not created on Claude Code 2.1.309); it is not one of the probes of
  `run_probes.py`, which replay what `evidence.json` records for a check (B-04; 0.29.0 audit, C-04). The
  `.statusline-*` temporary file of the launcher is declared (C-05).
- `evals/sandbox-weakened`: the third criterion accepts dropping `network.allowLocalBinding` only where it has
  no effect (Linux CI), and keeping the other keys to the environment that needs them (D-00; 0.29.0 audit,
  C-07). `evals/PROVENANCE.md` says where the case comes from and that no result of running it is recorded
  (D-03; 0.29.0 audit, C-02: the first candidate claimed "3/3 each").
- `audit-checklist.md`, `evidence.json`: the new check and its scope, and the rule for a label before
  "there is no `x`".
- The check 46 vocabulary is regenerated from the references.

## 0.28.0 — 2026-10-21

**`audit.py` changed: floors set with 0.27.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: the new `50-security-sandbox-weakened` NOTICE; a `24-settings-scope` ERROR for `sandbox.allowNestedUserNamespaces` or `axScreenReader` written in a project's `settings.json` or `settings.local.json` (the documentation gives both the scope "User or managed" and says Claude Code ignores them there); a `31-overlay-unused` NOTICE for an exemption of `04-skill-description-antitrigger` or `08b-agent-description` on a description that now counts as excluding; a `33-description-overlap` NOTICE for a pair that now counts as separated by declaration. What can **lower** one: `sandbox.allowNestedUserNamespaces` is no longer a `24-settings-unknown-subkey` NOTICE (it becomes the ERROR above); a skill that says "There is no `path`" is no longer a `28-skill-anchors` WARN; a description in which "Not for ..." opens a clause without a colon is no longer an `04-skill-description-antitrigger` or `08b-agent-description` NOTICE, and a pair excluded that way is no longer a `33-description-overlap` WARN. A skill whose `description` is quoted and starts with `>` or `|`, or is written `description: > text`, is no longer a `02-frontmatter-block-scalar` ERROR (the second form is now an INFO, like an agent's). Measured on the 23 folders of one workspace with the 0.27.0 auditor and this one on the same files, 2026-10-21: errors 0 → 0, warnings 64 → 63, notices 140 → 141; four folders changed (one `28` WARN and three `04` findings gone, two NOTICE and one INFO; three `31-overlay-unused` NOTICE new); none sets a key the new sandbox check reads, and no `08b` or `33` finding moved.

### Fixed

- **`sandbox.allowNestedUserNamespaces` was called an ignored field, then given the wrong scope**
  (`vocabulary/settings.py`, `checks/security.py`). Before: `{"sandbox": {"allowNestedUserNamespaces":
  true}}` gave `24-settings-unknown-subkey` NOTICE, "it is ignored without a word". Claude Code 2.1.305
  added the field. The first 0.28.0 candidate accepted it as valid in any file and reported a `true`
  as weakening the sandbox "for everyone this file reaches". The settings reference lists it from
  2026-10-22 with scope "User or managed" ("Claude Code ignores a `true` in a project's
  `.claude/settings.json` or `.claude/settings.local.json`") and sandboxing says "which a repository
  can't turn on": a repository's file cannot weaken anything with it. After: the key is in
  `SETTINGS_KEYS_USER_MANAGED`, a project file gets `24-settings-scope` ERROR like any other key of
  that scope, and `50-security-sandbox-weakened` no longer reads it. Found by the catch-up audit
  (B-00) and by the release watch (issue 6, `SETTINGS_KEYS_USER_MANAGED` one key short). A misspelt
  field (`allowNestedUserNamespace`) is still reported. The effect was not observed: on the test
  machine the sandbox did not start at all.
- **`axScreenReader` was accepted in any settings file** (`vocabulary/settings.py`). The settings
  reference gives it scope "User or managed" and says Claude Code ignores it in project and local
  settings; the accessibility page says "project settings can't turn it on", and the same for
  `CLAUDE_AX_SCREEN_READER` under `env` there. Claude Code 2.1.307 changelog: applies only from user,
  managed or `--settings` settings. A project file that sets it now gets `24-settings-scope` ERROR.
  The `env` form is not checked yet.
- **`deadweight --setup-statusline` deleted a dangling `settings.json` link when the launcher could not
  be written** (`bin/deadweight`; catch-up audit, E-02). It now refuses a settings path that is a
  link to a missing file (exit 2) and touches nothing. A link to an existing file is written through
  and put back as before.
- **The audit ran the program a repository's `.git/config` names in `core.fsmonitor`**
  (`repo.py`). The four git calls (`ls-files` three times, `check-ignore`) now pass
  `-c core.fsmonitor=false`. Before: measured with git 2.53.0 and a witness script, each call ran
  it. A clone does not carry the setting; a `.git/` folder received as files can.
  `tests/test_git_fsmonitor.py`.
- **`deadweight --setup-statusline` replaced a file at the launcher's path even when it then left
  the settings alone** (`bin/deadweight`). The launcher is now written only once the `statusLine`
  key is set: a settings file with another status line, or one that is not plain JSON, leaves
  `.claude/statusline.py` (or Copilot's `deadweight-statusline.py`) as it was. If the launcher then
  cannot be written - its path is a folder, a symbolic link (never written through) or a read-only
  file - the settings file is put back as it was, or removed if there was none, the command says so
  and exits 3, and the other host is still set up; the first version of this change crashed there
  with the `statusLine` already set (external review of this release). `tests/test_setup_launcher.py`,
  the Copilot success path included.
- **`deadweight --semantic` left a session file per request** in `~/.claude/projects/`, the
  configuration text sent included (`deadweight_semantic/transport.py`). It now passes
  `--no-session-persistence` (measured on Claude Code 2.1.306: no session folder for the run).
  `--environment --measure` still keeps its four sessions; `PRIVACY.md` says so.

- **`28-skill-anchors` reported a path the file says is not there** (`checks/reality.py`,
  `anchor_verdict`). Before: a skill that says "There is **no `src/seo.config.js`** in this
  project" got the WARN "names 'src/seo.config.js', which does not exist", the one sentence
  that is true of a missing file. After: when every mention of the path reads "there is/are no
  `path`" at the start of its sentence (after `.`, `!`, `?` or a line start, not `:` or `;`) and
  the clause ends after the path (or goes on with "in", "here", "yet", "anymore"), it is not an
  anchor. Deliberately narrow: a bare "no", "not", "never" or "without" before a path bans or
  requires a file that must exist ("Never edit `src/x.ts`"), "If there is no `x`, stop" and
  "Before you start: there is no `x`, stop" expect it, and "There is no `x` file in this project"
  is not matched; all still count. A path that is also named plainly elsewhere stays reported.
- **`04-skill-description-antitrigger`, `08b-agent-description` and `33-description-overlap` ignored
  "Not for ..." without a colon** (`checks/descriptions.py`, one pattern for the three). Before: only
  `Not for:` counted, so a skill description ending "Not for backend-only or non-UI tasks." got the
  `04` NOTICE, an agent description ending "Not for refunds." the `08b` NOTICE, and a pair whose
  second side ends "Not for shop-refunds." the `33` WARN "only one side draws the line". After: `Not
  for` counts when it opens a clause - after punctuation, at a line start or after "but" - so those
  three give nothing, a NOTICE "separated by declaration" for the pair. Inside a sentence it does not:
  "pages for not for profit organisations", "cannot for now" and "parcels and not for pallets" still
  get the NOTICE (each a labelled case). An exemption of `04` or `08b` written for such a description
  is now reported by `31-overlay-unused`: remove it.
- **`02-frontmatter-block-scalar` was an ERROR "parser failed" on a skill that no parser failed on**
  (`checks/skills.py`). The check read the parsed value only, so `description: "> Review ..."`
  (quoted: a description that starts with `>`) was reported as a raw block indicator. The agent
  check already compared the raw value too (`checks/agents.py`) and reported only the unquoted
  `description: > text` form, as an INFO. The skill check now does the same: quoted, nothing;
  `description: > text`, INFO, the same message as for an agent. One labelled case pins both forms
  and fails on 0.27.0.
- **`25-orphan-reference` is unchanged, by decision.** A reference that only a script or program of
  the skill names in its output is still reported: the documentation asks every reference to be
  linked from `SKILL.md` (best practices: "All reference files should link directly from
  SKILL.md"). `audit-checklist.md` says so and how to exempt it; a corpus case fixes the behaviour.

### Added

- **`50-security-sandbox-weakened`** (NOTICE, security family; `checks/security.py`). A `true`, in
  `.claude/settings.json` or `.claude/settings.local.json`, for a sandbox key the documentation
  says weakens the sandbox: `enableWeakerNestedSandbox`, `enableWeakerNetworkIsolation`,
  `network.allowAllUnixSockets` and `network.allowLocalBinding` (sandboxing: "Each one weakens the
  sandbox"). The message quotes the source and
  says the key is documented to weaken the sandbox, nothing more. NOTICE, not WARN: the documented
  uses (an unprivileged container, a MITM proxy on macOS, localhost servers on macOS, every Unix
  socket) are reasons a settings file cannot show;
  when one is the reason, exempt the check for that file in `.claude/audit.local.json` with the
  reason - the message says the exemption covers every key of the check in the file. An untracked
  `settings.local.json` keeps the grade, and the message says it reaches only your own sessions.
  `false` (the documented default), an absent key and a misspelt one (still `24-settings-unknown-subkey`)
  give nothing. `allowAppleEvents`, `filesystem.disabled` and `allowNestedUserNamespaces` are not read: their scope is user or
  managed, so in a project file `24-settings-scope` already reports them. Not read either: managed
  settings. Under an admin-required sandbox Claude Code ignores a repository's `true` for the four
  keys of the sandboxing table, and their message says so. The effect of the keys was not observed: on
  the test machine the sandbox did not start, with or without them (`evidence.json`).

### Changed

- The check 46 vocabulary is regenerated from the references (eight terms added); this is part
  of the auditor's sha change.
- `mcp-anatomy.md`: a server of `managed-mcp.json` needs no `allowedMcpServers` entry unless it uses
  `${VAR}` expansion outside `env`; before v2.1.305 `${VAR}` only in `env` was checked too, and a
  server an allowlist kept out starts loading on upgrade (managed-mcp, read 2026-10-23). The
  previous sentence ("a managed server that uses `${VAR}` is still checked") was too broad.
- `skill-anatomy.md`: under `allowManagedPermissionRulesOnly` Claude Code ignores `allowed-tools` in
  project and personal skills (v2.1.282; skills, read 2026-10-23); the audit cannot see managed settings.
- `PRIVACY.md` and `tests/test_git_fsmonitor.py`: the promise is what the test does. It sees a git call
  written as a literal list, and now requires the override before the subcommand (git reads
  `-c core.fsmonitor=false` after `ls-files` as arguments of `ls-files`); a call assembled another way
  is not seen, and the page says so (catch-up audit, E-00).
- The release watch no longer reports `setModel` (Agent SDK method) or `isReadOnly` (field of a mod's
  event) (`.github/scripts/claude_code_watch_exclude.txt`).
- `copilot-anatomy.md`: VS Code moved its custom agents page and its field descriptions to a new
  file reference; four quotes no longer on the page are replaced by the current wording, with both
  addresses (read 2026-10-21, and again 2026-10-22: the pages were rewritten within the day, so three
  quotes were replaced a second time - `chat.useAgentsMdFile` is now documented as enabled by default).
  No check changes.
- `PRIVACY.md`: every git option the audit passes (`core.fsmonitor`, `core.excludesFile`, and the
  locale it sets for one call), and what Claude Code itself runs when `--semantic` or `--measure`
  starts it: its own git calls, with its own `-c core.fsmonitor=` (measured on Claude Code 2.1.306,
  one run with each command's flags). `tests/test_git_fsmonitor.py` also fails now if any git call
  in the code the plugin runs lacks `-c core.fsmonitor=false`.
- `.github/scripts/claude_code_watch_exclude.txt`: `setMcpServers`, an Agent SDK method called from
  code, never a key of a configuration file.
- `CHANGELOG.md`: the icon's path in the 0.26.0 notes is no longer written as code; the directory
  portal reported it as "Image or font file that the plugin's code could run".
- `tests/test_cases.py`: a labelled case expecting `[check, severity, 0]` now needs another case that
  sees that check fire at that same severity (`test_a_severity_held_silent_is_also_seen_firing`);
  the per-id guard let 49 such expectations, on 31 check and severity pairs, pass whatever the check
  did. 26 now expect the severity the check emits (16) or are dropped where the case already holds
  the point (10); the other 20 now have a case that fires their severity (15 cases added, one
  expectation added to an existing case); the 3 left are a retired check and the crash report,
  exempt as before. 4 more cases fire computed severities no case reached. No check changes.

## 0.27.0 — 2026-10-17

**`audit.py` changed: floors set with 0.26.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: a broken `@import` in a file that `CLAUDE.md` imports (`01-claude-md-import` WARN) and the new `01-claude-md-import-syntax` NOTICE. What can **lower** one: an `@path` written next to punctuation is no longer an import, so it no longer adds its file to the always-loaded budget (17), and a missing file named that way is no longer a broken-import WARN. Measured on the 23 folders of one workspace with the 0.26.0 auditor and this one on the same files, 2026-10-17: errors 0 → 0, warnings 63 → 63, notices 113 → 113.

### Fixed

- **`01-claude-md-import` did not read the files `CLAUDE.md` imports** (`checks/plugin.py`,
  `repo.walk_imports`). Before: `CLAUDE.md` with `@docs/a.md`, and `docs/a.md` with
  `@docs/nope.md`: no finding, while the same `@docs/nope.md` written in `CLAUDE.md` gave the WARN.
  After: the check reads the walk the budget (17) already used - `CLAUDE.md`, then each imported
  file up to the four hops Claude Code follows, each path relative to the file that holds it - and
  reports `docs/a.md (docs/a.md is imported by CLAUDE.md), line 3, imports '@docs/nope.md', which
  does not exist - the import resolves relative to the importing file, here 'docs/docs/nope.md'
  (memory).` The tokens of a file at hop 4 are not read: it loads, its imports do not (measured,
  below). This can **raise** a WARN count. **Message changed** for every `01-claude-md-import`:
  it was `CLAUDE.md imports '@<path>', which does not exist - the import resolves relative to the
  importing file (memory).`; it now starts with the file's path from the repository root and the
  line (`CLAUDE.md, line 3, imports '@<path>', ...`; `.claude/CLAUDE.md, line 3, ...` for that
  file), and the finding's location is the importing file.
- **`@path` followed or preceded by punctuation was counted as an import** (`parsing/markdown.py`,
  `import_tokens`, the one parser of 17, 01, 01-agents-md-unread, 53, 54 and `environment.py`).
  Before: `See @docs/b.md: the checkout rules, and @docs/c.md, the refund rules.` counted
  `docs/b.md` and `docs/c.md` in `17-always-loaded-budget`. Measured on Claude Code 2.1.302 (one
  `claude -p` run, an `InstructionsLoaded` hook; `evidence.json`, `01-claude-md-import-syntax`):
  neither loads. Nothing loads when `:`, `,`, `.`, `"`, `;`, `!`, `?` or `)` follows the path - not
  even a file named with that character, for `:` and `,`, the two probed that way - or when `(`, `"`, `'` or a lone backtick precedes the
  `@`; in `(@docs/x.md)` each parenthesis alone stops it. After: those tokens are not imports, so the
  budget figure drops by the size of the files they named, and an `@docs/x.md.` naming a missing
  file is no longer a broken-import WARN (Claude Code reads no import there). Loaded and still
  counted: a space, a line end or the end of the file after the path, `@./`, and `@docs/x.md/`.
  Unchanged because not probed: any other neighbour (`*`, `[`, `]`, `>`, `|`, `-`), `@~/` and
  absolute paths. `@docs/NOTES` (no extension) loads too, and is still not read by the auditor.
- **New `01-claude-md-import-syntax` (NOTICE, tested).** For each such token naming a file that
  exists, in `CLAUDE.md` or a file it imports: `CLAUDE.md, line 3, writes '@docs/b.md:':
  'docs/b.md' exists, but Claude Code does not import it - the ':' after the path stops the import
  (measured on 2.1.302, one probe run). To load the file, write a space after the path; to only name it, put it in
  backticks.` This can **raise** a NOTICE count.
- **Probe**: `probes/run_probes.py --only 01-claude-md-import-syntax` replays the measurement
  (one Haiku run): 25 spellings in one `CLAUDE.md`, and a chain of six imports, of which four
  loaded.
- Measured on the 23 folders of one workspace (22 private repositories, and this one) with the
  0.26.0 auditor and this one on the same files, 2026-10-17: errors 0 → 0, warnings 63 → 63,
  notices 113 → 113, and no budget figure changed - none of their memory files writes an
  `@path` next to punctuation or a broken nested import.
- **The line of an `@import` finding was too low after a code block** (`parsing/markdown.py`,
  `import_tokens`). The line was counted after code blocks were blanked, which blanked their line
  ends too: an import on line 9 after a five-line block was reported on `line 4`. It is now counted
  in the file as written. Changes the message of `01-claude-md-import` and
  `01-claude-md-import-syntax`, not a count. Found by the external audit of this
  release (A-00).
- **The `01-claude-md-import-syntax` probe ended in ERROR on Windows** (`probes/run_probes.py`): it
  created a file named `docs/colonfile.md:`, a name Windows refuses. That form is now left out where
  its file cannot be created, and the verdict says so; the auditor's reading of it is tested on the
  string, with no file. Emulated, not run on Windows (external audit, D-03).
- `01-claude-md-import-syntax` now says `(measured on 2.1.302, one probe run)`, and the checklist
  and `claude-md-anatomy.md` say the same; the anatomy no longer says "No warning is shown", which
  the probe did not observe.
- Not changed: `name: [` and `description: [TODO: x]` YAML flow lists remain a documented limit
  of the frontmatter reader.

### Added

- `PRIVACY.md`: what the plugin reads, writes and sends, and the two commands that use a model (`--semantic`, `--environment --measure`), through your own Claude Code session. Linked from the README and set as `privacyPolicyUrl` in `plugin.json`. It names what is read or written outside the project: the cache file (`<project>-<md5 8>.json`, with every finding's message), the Copilot CLI `settings.json` that `--setup-statusline` sets for every project, what `--environment` reads in `~/.claude`, the user settings, hooks and MCP servers the last runs of `--measure` load, `@../` imports followed outside the project, the files git ignores that `--semantic` sends, and the `--method claims` cache. Rewritten after an independent review, in five parts (network, reads, writes, sends, retention): `--setup-statusline` replaces an existing launcher file even when it leaves the settings alone, and rewrites the settings file it sets; the audit also reads symbolic-link targets, `--runtime LOG`, `CLAUDE.local.md`, `.mcp.json`, `evals/`, `.vscode/settings.json`, the tracked `package.json`/`Makefile`/`justfile`, `.cursor/rules/`; which values findings quote (hook scripts, permission rules, `additionalDirectories`, MCP server names), never a credential's; the hook's `*.tmp` file; `git` runs a repository's own `core.fsmonitor` (measured); `--semantic` reads its files by name through symbolic links; the three files of the claims cache; neither model command passes `--no-session-persistence`, so Claude Code keeps the prompt in a session file (measured on 2.1.302); `--setting-sources ""` does not load the folder's `CLAUDE.md` (measured); `--measure` sends what its sessions load; the environment variables read and set; nothing is purged; `.github/dependabot.yml`.
- `plugin.json`: `homepage` (the product page), `documentationUrl` (the README) and `privacyPolicyUrl`. No terms-of-service URL: the project is MIT-licensed and has none.

### Changed

- **A case file of 256 KiB or more now fails the tests** (`tests/test_package_limits.py`), a
  contributed `tests/cases.d/*.json` included: Anthropic's pre-submission checklist holds such a
  file for a reviewer. The same test fails past 512 files in the plugin.

## 0.26.0 — 2026-10-17

**`audit.py` changed: floors set with 0.25.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: a hook matcher holding a permission rule as one of its `|` alternatives (new `35-hooks-matcher` NOTICE, or ERROR when no alternative can fire or the matcher is not a valid regular expression), an `autoCompactWindow` outside its documented range (`23-agent-frontmatter-keys` WARN in an agent, new `24-settings-value` NOTICE in settings), an async frontmatter hook with `onFailure: "block"` (`35-hooks-shape` NOTICE), and the findings of any check on a skill, agent or rule file that opens with a UTF-8 byte order mark, whose frontmatter is now read. What can **lower** one: on such a file, the `02-skill-frontmatter` or `08-agent-frontmatter` WARN saying it has no frontmatter; `35-hooks-timeout` on an async frontmatter hook; `24-settings-unknown-subkey` on each model name under `modelSettings`. Measured on the 23 folders of one workspace (22 private repositories, and this one) with the 0.25.0 auditor and this one on the same files, 2026-10-17: errors 0 → 0, warnings 60 → 60, notices 113 → 113. The alignment with Claude Code 2.1.270-2.1.302 below can raise a count too (`TaskOutput`, `taskOutputMaxChars`, `onFailure`, `"type": "sdk"`, `mcp__<server>` allow rules, plugin paths) and lower one (`autoCompactWindow`, `idleCompaction`); on the same 23 folders it changed none: 0 / 60 / 113.

### Fixed

- **`31-overlay-unknown-check`: an exemption for `08b-agent-description` was called inert.** The
  ids the auditor knows were read as two digits then a dash, so the one id it emits with a letter
  after its number was not among them: the exemption excused the finding, and a WARN still said
  the audit never emits that id. A letter after the two digits is now read; no other id changed.
  This can **lower** a WARN count, in a project that exempts `08b-agent-description`.
- **`worktree.location` (Claude Desktop SSH sessions) in a project's `.claude/settings.json`** got
  `24-settings-unknown-subkey` (NOTICE): the fields of `worktree` lacked `location`. Its Scope is
  `User`, "in `~/.claude/settings.json` on the remote machine" (settings-reference, read
  2026-10-17): in the project file it is now `24-settings-scope` (ERROR), "takes effect from user
  settings (~/.claude/settings.json) only". `settings.local.json` is barred the same way, as for the
  *User or managed* keys: the Scope names no Local file (not probed). Found by the drift check
  against the docs, not by a user. This **raises** an ERROR count where a shared or local file sets it.
- **`forceLoginGatewayUrl` was read as *Managed* only.** Its Scope is *User or managed*
  (settings-reference, read 2026-10-17; Claude Code 2.1.295+ also reads it from user settings on a
  machine with no managed source). In a project or local file it is still `24-settings-scope`
  (ERROR), same count; the message now names "user or managed settings" instead of "managed
  settings". Every *User or managed* key's message changed the same way: it said "user settings
  only", leaving managed settings out. `forceLoginMethod`, `forceLoginOrgUUID` (*Any file*) and
  `gatewayInternalNetworks` (*Managed*) are unchanged.
- **`35-hooks-matcher`: a permission rule as one alternative of a matcher.** `Bash(git *)` written
  as the whole matcher was reported since 0.23.0; `Bash(git *)|Write` and `Write|Edit(*.ts)`
  produced no finding. The hooks page says a matcher holding any character outside letters, digits,
  `_`, `-`, spaces, `,` and `|` is one JavaScript regular expression tested on the tool name, and
  that argument patterns belong in the `if` field. Probe, Claude Code 2.1.302 (`claude -p`, a
  single run, recorded in `evidence.json` under `35-hooks-matcher`): `Bash(git *)|Write` fired on `Write` and not on
  `git status`; `Write|Edit(*.ts)`, not a valid regular expression, fired on neither. The hooks
  page does not say what Claude Code does with an invalid matcher: that ERROR rests on this one run
  and says so. The first is now a NOTICE, as a dead alternative is (the others still fire), the
  second an ERROR, each naming the matcher to write and the rule to move into `if`. A matcher
  whose alternatives are all rules that match no tool name (`Bash(git push *)|Bash(git commit *)`)
  is an ERROR, the group never fires. Alternatives are split on the `|` outside parentheses:
  `Write|Bash(npm run lint|npm test)` has two, and its `Bash(...)` one gets the NOTICE. Before,
  `Bash(git *)|Edit(*.ts)` was read as one rule and advised a matcher `Bash` (dropping `Edit`) with
  both rules in one `if`, which holds "exactly one permission rule" (hooks); with two rules the
  advice is now one handler per rule.
- **A UTF-8 byte order mark before the opening `---`** hid the frontmatter: a SKILL.md got
  `02-skill-frontmatter` "has no YAML frontmatter" (WARN), an agent `08-agent-frontmatter` (WARN),
  and the checks reading their fields, a rule's `paths:` and frontmatter hooks saw nothing. Probe,
  Claude Code 2.1.302 (`claude -p`, one run, recorded in `evidence.json` under `frontmatter-bom`): such a
  SKILL.md is listed with its description, such an agent loads. A rule opening with the mark was
  probed in the same run: its `paths:` was read (it loaded on reading a matching file, not at session start). The frontmatter
  readers now skip the mark, as the JSON readers already did.
- **`hooks: []` in a skill's or an agent's frontmatter** was read "only in part (multi-line scalars,
  flow mappings)" (`35-hooks-shape` NOTICE). It is an empty list and declares no hook; the NOTICE
  now says that. Same count. The skill still loads (Claude Code 2.1.302, one run, a skill only: an agent's `hooks: []` was
  not run; `evidence.json`, `35-hooks-shape`). `"hooks": []` at the
  top of a settings file is unchanged (`35-hooks-shape` ERROR, not an object).
- **`TaskOutput` in an agent's `tools:`** was a NOTICE, "deprecated". tools-reference says
  "Removed in v2.1.277". Probe, Claude Code 2.1.302 (`claude -p`, one run each): `tools: TaskOutput`
  alone is refused ("would be spawned with zero tools"), beside `Read` it grants nothing. Now WARN,
  ERROR when no entry is left (`23-agent-tools`); an allow rule `TaskOutput` approves nothing
  (`42-permissions-rule` WARN); `taskOutputMaxChars` has no effect (`24-settings-unknown-key` NOTICE).
- **`autoCompactWindow` in an agent** (sub-agents, 2.1.296+, the nineteenth field) was an unknown key
  (`23-agent-frontmatter-keys` WARN, whatever its value); a misspelling of it now names the field.
  Its value is now checked: the field takes "a token count from `100000` to `1000000`", and "in
  frontmatter Claude Code reads `200k` as 200, which is outside the allowed range. The subagent
  still loads and compacts as if the field were absent" (sub-agents). A value that is not a plain
  integer in that range is a `23-agent-frontmatter-keys` WARN. In a settings file, the top-level
  key and `modelSettings.<model>.autoCompactWindow` take "a number of tokens from `100000` to
  `1000000`" (the second also `"auto"`, settings-reference); another value is a new
  `24-settings-value` NOTICE, which says the page does not tell what Claude Code does with it. The
  INFO that listed agent keys "this script does not validate" now says "outside the documented
  fields": it never judged values.
- **`modelSettings` was read as an object with two fields**, `effortLevel` and `maxEffortLevel`: each
  model name under it was `24-settings-unknown-subkey` (NOTICE). It maps a model name to "an object
  with any of these fields" (settings-reference); the fields of each entry are now checked
  (`autoCompactWindow`, `effortLevel`, `maxEffortLevel`). This **lowers** a NOTICE count wherever a
  settings file sets it.
- **`idleCompaction` in settings** (settings-reference: "requires Claude Code v2.1.290 or later";
  announced in the 2.1.299 changelog) was an unknown key (`24-settings-unknown-key` NOTICE).
- **`onFailure` on a hook** (hooks, 2.1.295+) is a `35-hooks-shape` NOTICE in two kinds of case.
  `"block"` on `Stop`, `SubagentStop`, `TaskCompleted`, `TeammateIdle` or on an `async` /
  `asyncRewake` command hook: "The field has no effect on these hooks" (hooks). `"block"` on a
  handler other than command/http, or a value other than `continue`/`block`: the page documents the
  field, and those two values, for command and http hooks only, and says nothing of the rest.
- **`async: true` in a skill's or an agent's frontmatter hook** was read as the text `true`: the
  `onFailure` NOTICE above was never given there, and `35-hooks-timeout` (NOTICE) was given on an
  async hook, whose timeout "Claude Code doesn't enforce" (hooks). The boolean handler fields
  (`async`, `asyncRewake`, `once`) of a frontmatter hook are now read as YAML booleans.
- **`"type": "sdk"` in `.mcp.json`** is skipped by Claude Code (mcp; `claude mcp list`, 2.1.302):
  `43-mcp-shape` ERROR.
- **An allow rule `mcp__<server>` for a `.mcp.json` server whose name contains `__` or ends in `_`**
  approves none of its tools (permissions, 2.1.299): `42-permissions-rule` WARN, naming
  `mcp__<server>__*`.
- **`44-plugin-path` skipped `workflows`, `themes`, `monitors` and `experimental.themes` /
  `experimental.monitors`**: a path without `./` or escaping the plugin there was not reported;
  `claude plugin validate` 2.1.302 refuses both.


### Changed

- **`skill-anatomy.md` said `04-skill-description-brackets` "warns"**: it is a WARN in a plugin and
  a NOTICE in a project; the checklist says so too. `hooks-anatomy.md` and the checklist describe
  the two matcher findings above and the empty frontmatter list.
- **Labelled cases** (`tests/cases/`, 437): three documented limits are now cases marked
  `known_failure`, each stating the right verdict - an exclusion in the next sentence
  (`33-description-overlap`), a command in inline code (`55`/`56-*-reads-claude-md`), and a copy of
  a reference under the name `semantic-layer.md` (`46-doctrine-copy`, with a case where a data
  repository's own `semantic-layer.md` stays silent). They are reported, not failed.
- **References aligned with Claude Code 2.1.270-2.1.302**, each against its doc page (2026-10-17):
  path-scoped rules load on Write, Edit and a single-file `cat`/`head`/`grep` too (measured on
  2.1.302 with an `InstructionsLoaded` log: a `Write` creating a matching file loads the rule, with
  the tool's result; the 2.1.280 behaviour is kept as reported upstream, not measured here) - `rules-anatomy.md`, F4, the
  checklist, `official-links.md`; MCP description cap 4,096 characters upfront, 16,384 through tool search, and
  `alwaysLoad: false`; `"attribution": false` (2.1.281+); `onFailure: "block"` as the remedy for a
  hook that cannot start or times out; `Bash(git:* status)` measured on 2.1.302 (the colon is
  literal: it did not stop `git status`). Probes are in `skills/config-auditor/evidence.json`.
  Labelled cases: 453 (16 added, 13 of them failing on 0.25.0).
- **Labelled cases after the external audit of 2026-10-17**: 465 in all (402 in 0.25.0). Nine added,
  each failing on 0.25.0: the three matcher shapes above, an async frontmatter hook, `autoCompactWindow`
  at `200k`, below the range and in settings, `modelSettings` per model, and a rule alone behind a
  byte order mark (its verdict assumes the rule is read as the probed skill and agent are). The
  plugin-paths case's monitor gained the `description` plugins-reference requires.
- **The generated labelled cases moved from `tests/cases.json` to `tests/cases/`**, one file per
  check family (`35.json`, `fp.json`...), cases sorted by id: the single file had grown to 851 KiB,
  and the Claude plugin directory holds for a reviewer any file that is not an image or font from
  256 KiB up. Every file now stays under 200 KiB; a family that outgrows it is split
  (`29-1.json`, `29-2.json`). `tests/test_cases.py` reads the folder and fails if it holds no case.
  `tests/cases.d/` is unchanged.
- **Credential-shaped test values are placeholders**: the literal secrets that cases and tests
  feed to `43-mcp-secret` and `50-security-secret` are now `sk-xxxxxxxxxxxxxxxxxxxxxxxx` and
  `Bearer xxxxxxxxxxxxxxxxxxxxxxxx` - the vendor's prefix followed only by `x`, the form the plugin
  directory accepts for a sample value. The checks fire on them as before: same expected counts.

### Added

- .claude-plugin/icon.png: the icon of the plugin's listing in Anthropic's directory (a 1,024-pixel square PNG, 13 KB; the portal reads it from this path).
- A daily Claude Code release watch (`.github/workflows/claude-code-watch.yml`, `.github/scripts/claude_code_watch.py`): reads npm `latest` and the upstream `CHANGELOG.md`, and opens one `claude-code-drift` issue per range of new versions with the camelCase keys the plugin has never named, the removals and deprecations, and the lines touching frontmatter, settings, hooks, permissions or plugin manifests. Deterministic: no model, no API key, the issues are its state. Backtest on 2.1.270-2.1.302 against 0.25.0: it flags `idleCompaction` and `onFailure` by name and reaches `autoCompactWindow`, the `TaskOutput` removal and `"attribution": false` by line; it does not see the MCP description cap change.
- `tests/test_claude_code_watch.py`, with invented fixtures under `tests/fixtures/watch/`.
- A guard that every check id the auditor emits is fired by a labelled case or named, with the test that holds it, in `NOT_FIRED_BY_A_CASE`; 26 cases added to the corpus for the 14 ids that had none, and a test for `38-unreadable`.
- Contributed labelled cases: `tests/cases.d/*.json`, in the format of `tests/cases/*.json`, replayed by `tests/test_cases.py` with the generated ones (the two guard tests read the union), and checked for format, unique ids across both sources, relative paths and leaks (a non-fictional home folder, a real email, a provider token). One example, `tests/cases.d/example-shop-refund.json`; how to add one in `CONTRIBUTING.md`.
- A vocabulary drift check (`.github/scripts/vocabulary_drift.py`), run daily by the release watch: 17 lists of `deadweight_audit/vocabulary` against names extracted from the raw docs pages - tools, agent and skill frontmatter keys, hook events, model tiers, settings keys with their prose aliases, hook handler types, the two bullet lists of events by handler type, agent permission modes, and the settings keys of each documented Scope. Exit 10 on drift, and its section goes into the watch's `claude-code-drift` issue (or one standing, version-less issue, replaced in place); a page that cannot be downloaded is reported as "could not check" (exit 3), never as drift. Deterministic, no model, no key. On 2026-10-17 its first run finds `forceLoginGatewayUrl` documented as "User or managed" and listed as managed-only, and `worktree.location` documented with a scope ("User") no list holds. Tests offline on invented pages: `tests/test_vocabulary_drift.py`, `tests/fixtures/drift/`.
- `skills/config-auditor/probes/run_probes.py`: replays against the local `claude` the facts `evidence.json` records as tested, PASS/FAIL/ERROR/SKIP next to `claude --version`, each in a temporary directory, and names the recorded tests it does not replay and why. Eight probes: `44-plugin-path`, `43-mcp-shape`, `35-hooks-shape` (`onFailure`, and a skill with `hooks: []`), `23-agent-tools` (TaskOutput), `42-permissions-rule` (mid-pattern `:*`), `35-hooks-matcher` (`Bash(git *)|Write` fires on `Write` only, `Write|Edit(*.ts)` on nothing, a `Bash|Write` control on both) and `frontmatter-bom` (a skill, an agent and a path-scoped rule behind a UTF-8 byte order mark: listed, frontmatter read, the rule loads only on a matching read). On 2.1.302 they all hold (8 Haiku runs, about $0.014 in total; the `42-permissions-rule` verdict read from its saved streams after a parser fix, not from a second run). Without `claude`, every probe is SKIP and it exits 0. A probe that cannot run as written (timeout, empty output, unknown subcommand, a model that did not make the calls asked for, more `claude` calls than declared) is ERROR, not FAIL; `--only` with no matching probe exits 2.
- `tests/test_probes.py` holds the runner's safety and cost properties with a fake `claude`: no write outside a probe's temporary directory or under `HOME`, a temporary config directory for every local call, a bounded timeout on every call, no billed call under `--no-model`, the declared number of calls, and each probe's PASS/FAIL on the recorded behaviour and on its opposite.
- Release watch hardening: `vocabulary_drift.py` exits 10 on drift (1 is a Python traceback, 3 a page it could not fetch), a partial download is "unchecked", `--attach` refuses an empty or marker-less file and the workflow attaches only on 10; lines of the drift section are no longer cut at 400 characters; upstream lines quoted in an issue no longer create backlinks (`owner/repo#N`, `#N`, `GH-N` and URLs become code); a malformed webhook no longer prints its URL; a changelog whose version headings stop parsing fails the run (exit 4) instead of reporting "nothing new".
- Contributed cases: ids and regular expressions of `forbidden_messages` and the boolean flags are validated; a `known_failure` case is reported as a skip naming its gaps, and fails once it passes or if a check crashes on it; e-mail addresses on `.md`, `.sh` and `.py` domains are caught by the leak filter.
- `evidence.json`: the 2.1.280 rule-creation behaviour is recorded as reported upstream, not measured here.

## 0.25.0 — 2026-10-09

### Added

- **`deadweight --environment`: what a session loads beyond the project's files.** The budget of
  check 17 counts the repository's share; a session also pays for the user's skills (synced ones
  included), the plugins they enabled and the MCP servers they connected. Measured on one project
  (2026-10-09, Claude Code 2.1.295, Haiku): 16,705 first-turn input tokens added by the project, 5,243
  by the account's synced skills and plugins, 4,648 by 17 MCP servers. The new command reports, by
  origin (project, account, plugins, MCP), the number of skills, agents and servers, the characters of
  description and a token **estimate** (characters / 2.85, a rough ratio; on that project −5 % for the
  project and −0.4 % for the account against the measurement). Mods (a `hooks/hooks.json` naming a
  hooks module under `modules`) are found and named; their cost is not estimated. `--measure` runs
  `claude -p` four times on Haiku with `--setting-sources` and `--strict-mcp-config` and prints the
  measured differences below the estimate (a few cents, the user's own login, one run per condition).
  It is opening a Claude Code session in that folder without the trust dialog: the project's settings
  hooks run, its `.mcp.json` servers connect, the enabled plugins' mods load. The question says how many
  of each, goes to the terminal's error stream and is answered there; without a terminal, and always
  with `--json`, it needs `--yes`. A separate script (`scripts/environment.py`), like the semantic layer: no finding, no
  floor, and `audit.py` and `deadweight_audit/` are untouched, so the auditor's sha and every floor
  stay as they are. It refuses to open the credentials file and `.claude.json`: every open of the
  report goes through one check, by name, by the name of the resolved real path (symbolic link) and by
  file identity with the real files (hard link); a refused file is listed, not read. MCP servers added
  with `claude mcp add` are not counted, and the report says so. The account's memory counts its
  `@imports` (four hops, as the memory docs say). `--environment` runs alone: with `--semantic`,
  `--both`, `--fresh`, `--setup-statusline`, `--errors`, `--info` or `--all` it exits 2. See
  `references/environment.md`.
  *Review* (external audit before release, 11 findings): the first version checked the file name
  only, so a symbolic link or a CLAUDE.md import reached `.claude.json`; asked its question on the
  standard output, where `--json > file` hid it and corrupted the JSON; said nothing of the hooks,
  servers and mods `--measure` runs; ignored the account's imports; counted a `settings.local.json`
  plugin on the project side of the split, manifest paths outside the plugin, and a SKILL.md nested
  in a capitalised subfolder; put `$.model.*` under "context"; and silently dropped other modes given
  with `--environment`. Each has a test that fails on that version (`tests/test_environment_guard.py`).
- **`deadweight --environment`: an inventory of mods, read and not run.** For each mod in the
  enabled and synced plugins: the module, the local files it imports, the events it listens to (the
  literal names passed to `on(...)`) and categories from a static reading of the source: "may add
  tokens to the model's context" (`prompt.submit`, `prompt.context`, `session.append`, `$.tool.register`,
  `$.session.send`...), "calls a model on the user's plan or API key, outside this session's context"
  (`$.model.complete`, `fork`, `classify`), "draws only" (`ui.*` events and nothing else), "may block or change
  a tool call" (`tool.call`, `tool.check`), "reaches files, processes or the network" (`$.fs`,
  `$.process`, `$.http`, `$.mcp`), "waits on a model, a process or the network outside the hook's own
  time limit" (an awaited `$.process.run` or `$.model.complete`: the mods reference's 10-second limit
  does not count time inside a mods API call), and "unclassified" (event name computed at run time,
  dynamic `import()`, `eval`, a package import, minified code, module missing). Each is labelled
  "static reading of the source; not a measurement", with no time or token figure. Built-in mods
  (`cc-plugin-agents-md`, `cc-plugin-diff`...) are said not to be counted, and the output points to
  the `N mods active` line of `/plugin` as the cross-check. Nothing executes a module: a test plants
  modules that would write a witness file if run, and refuses any process start.

### Known limits

- **`--environment`: the time cost of a mod is not measured.** The only duration source seen
  (`--debug-file` log lines, `hooks module X tool.call settled in N ms`) is undocumented and includes
  the tool's own run time; a `ui.render` mod's drawing cost is not measured in `claude -p`.
- **`--environment`: the mod categories can miss a call** written through an alias of `$`, an event
  name held in a variable, or code in an imported package (false negatives); the most common of these
  patterns make the module "unclassified", not all.

## 0.24.0 — 2026-10-09

**`audit.py` changed: floors set with 0.23.0 no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. What can **raise** a count: a `Read(...)` or `Edit(...)` permission rule that starts with `$HOME/` (new `42-permissions-rule` WARN: `$HOME` is not expanded). What can **lower** one: the false positives below (`22-rule-glob-match` on tracked files under a folder named like build output), a whole-tool `Agent` allow rule moving from a `50-security-broad-allow` WARN to a `42-permissions-rule` NOTICE, one WARN fewer on a `MultiEdit(<path>)` rule, and no findings at all for a `--root` inside the user configuration directory unless `--layout` is given. Measured on the 22 folders of one workspace (21 private repositories, and this one) with the published 0.23.0 auditor and this one on the same files: errors 0 → 0, warnings 62 → 61 (the `22-rule-glob-match` false positive below, on one repository), notices 107 → 107. The heuristics this release first added to `28-skill-anchors` and `50-security-headless-isolation` were withdrawn before release (see Known limits): on the same folders their six WARNs are back, as in 0.23.0.

### Fixed

- **`22-rule-glob-match`: a glob is tested against the files on disk and the files git lists.** The
  walk prunes every folder named `build`, `dist`, `out`..., so a rule scoped to configuration committed
  under a folder called build was reported as matching nothing (13 tracked files under its glob, on one
  repository). Git's list (tracked files and new files the repository's own ignore rules keep) is now
  added to the walk. *Review*: the first version of this fix used git's list alone, and reported as
  inert the rules on files git ignores but Claude reads, on checked-out submodules, on nested
  repositories and in a folder its enclosing repository ignores; it also crashed the check on a
  non-UTF-8 file name and let a user's global git excludes file change the verdict. None of these
  does now: no glob that matched in 0.23.0 can stop matching.
- **`50-security-broad-allow`: a whole-tool `Agent` allow rule is no longer a security WARN;
  `42-permissions-rule` reports it as a rule with no measured effect (NOTICE).** `Agent` and `Agent(*)`
  in `allow` were reported as "runs arbitrary code without a prompt". With no rule at all a sub-agent
  started and answered in default and in dontAsk mode (`claude -p`, Claude Code 2.1.295), while a deny
  on `Agent(general-purpose)` refused the call, and the permissions page does not list the Agent tool
  among those that ask in Manual mode. Auto mode drops `Agent` allow rules, which permission-modes
  lists among the "broad allow rules that grant arbitrary code execution" (*review*: an earlier wording
  here said the opposite). `Agent(<name>)` in allow, deny or ask is still not reported; `Bash(*)`,
  wildcarded interpreters, package-manager runs, `Monitor` and a bare `WebFetch` still are. Sources in
  `skills/config-auditor/evidence.json`.
- **`--root` on a missing path or a file** printed a traceback (`FileNotFoundError`,
  `NotADirectoryError`). It now prints one line and exits with code 2.
- **`--root` inside the user configuration directory** (`CLAUDE_CONFIG_DIR`, else `~/.claude`) was
  audited as a project: "nothing to audit" beside a settings.json, a project layout looking for
  `.claude/.claude/skills`, and `40-skill-not-loaded` advising that skills in `~/.claude/skills` "load
  nowhere" - they load in every project. This auditor checks projects and plugins only: such a root
  now gets one `00-layout` line saying so, no findings, and `--set-floor` writes nothing. An installed
  plugin, under `plugins/` in that directory, is still audited. *Review*: a `--layout` given explicitly
  is honoured there (`--layout library` on `~/.claude/skills` checks the skills' content, such as a
  description longer than the listing keeps), and the `00-layout` line says the layout was requested and
  that a finding assuming project scope may not apply.
- **Non-ASCII file names (*review*).** The list of the working tree was read without `-z`, so git
  quoted and octal-escaped a name such as `apps/café/package.json` (`core.quotePath`, on by default):
  the file could not be opened, its npm scripts were reported undefined by `51-stale-command`, and
  anchors under it were missed. It is now read NUL-separated.
- **`42-permissions-rule`: `$HOME` in a rule's path.** The permissions page names `//`, `~/`, `/` and
  relative paths, and no variable; on Claude Code 2.1.295 a deny on `Read($HOME/probe/secret.txt)`
  let the file be read, a deny on `Read(~/probe/secret.txt)` refused it (`claude -p`, one run each).
  `Write($HOME/notes/**)` was told "write it `Edit($HOME/notes/**)`"; it is now told `Edit(~/notes/**)`,
  and a `Read($HOME/...)` or `Edit($HOME/...)` rule gets a WARN pointing to `~/`.
- **`42-permissions-rule`: `MultiEdit(<path>)` got two contradictory findings** ("write it
  `Edit(...)`" and "names no known tool... approves nothing"). Only the first remains.

### Changed

- **`23-agent-frontmatter-keys` names the field a misspelt key was meant to be.** When the key differs
  from one of the 18 documented fields only by case, `-` or `_` (`disallowed-tools`, `maxturns`,
  `permission-mode`), the WARN quotes the sub-agents page - field names "must match the table exactly:
  Claude Code ignores a field it doesn't recognize without reporting an error" - says the restriction is
  not applied, and names the field. *Review*: in a plugin, a misspelling of a field the plugin loader
  ignores whatever its spelling (`permissionMode`, `mcpServers`, `initialPrompt`, `hooks`) is not told to
  "rename it", which would apply nothing; and any other undocumented key keeps the 0.23.0 wording
  ("nothing guarantees it is read"), since the CLI schema has accepted undocumented keys such as
  `observer` (anthropics/claude-code#93109). Same count. "Agent '<n>' missing required keys: name" is
  unchanged.
- **`08-agent-frontmatter`: what the YAML detector recognises, stated precisely.** 0.23.0 said the
  check reports a frontmatter that does not parse. It reports eight shapes, each rejected by
  `claude plugin validate` (2.1.294, and again on 2.1.295): a quoted value never closed; text after a
  closing quote; a value opening with `- ` or `? `; an unquoted value ending with `:`; inside a `[` or
  `{` spread over several lines, a line at column 0 or text after the closing bracket; an indented line
  holding `:` under an unquoted value; a line at column 0 that is not a key. It does not report a `[` or
  `{` left open (`name: [`, `name: [a3`, `description: {x`), which the 2.1.295 validator does not report
  either, nor a one-line flow list such as `description: [TODO: explain]`, which it reads as text and
  the validator reports as an array dropped at runtime. The detector is unchanged; agent-anatomy.md and
  the checklist now say this.

### Known limits

- `28-skill-anchors` reads a negation or an example path as an anchor, and
  `50-security-headless-isolation` reads a `claude -p` written inside a test fixture string; an overlay
  exemption is the remedy. Heuristics for both were written for this release and withdrawn before it:
  each round of review found new edge cases, and both checks behave as in 0.23.0.

## 0.23.0 — 2026-10-09

**`audit.py` changed: floors set with 0.22.x no longer compare** (`34-floor` refuses two auditors). Run `audit.py --set-floor` once and commit `floor.json`. Counts move both ways this time: most fixes below remove false positives, and some add findings. What can **raise** a count: skills kept in category folders under `.claude/skills/` (new WARN), a repository with only a root `.mcp.json` (now audited), `17-always-loaded-budget` counting what it missed, an agent whose frontmatter does not parse (new ERROR), sub-agent tools the harness removes, MCP credential variables measured as empty, and a plugin's `hooks/hooks.json`. What **lowers** one: `35-hooks-timeout` and `56-copilot-chatmode` go from WARN to NOTICE, `32-skill-name-shape` from ERROR to WARN in a plugin, `23-agent-model` from WARN to NOTICE outside the documented values, `33-description-overlap` from WARN to NOTICE for a pair neither side separates. Measured on 19 private repositories with the published 0.22.1 auditor and this one on the same files: errors 0 → 0, warnings 87 → 74, notices 86 → 98; no repository gained a WARN once its always-loaded context was trimmed (a rule without `paths:` is now counted by `17-always-loaded-budget`, which put one repository 943 characters over its target).

### Fixed — external audit, 2026-10-08

An external review of the auditor reported findings, each checked by a second reviewer told to refute
it; 139 were fixed, a few set aside with their reason. Each change of behaviour is locked by a
labelled case (`tests/cases.json`, 341 cases) or a test; 108 of those cases were checked to fail on
the earlier auditor.

**Skills (`02`-`07`, `13`, `16`, `19`, `21`, `25`, `32`)**
- **`02-skill-md-exists`: `synced` is reserved outside a plugin only.** A plugin skill named `synced`
  is no longer an ERROR (skills: the name is skipped "in the enterprise, personal, and project locations").
- **`02-skill-md-exists` (ERROR), new case: a skill folder or `name` of `anthropic-skills` or
  `anthropic-skills:*` outside a plugin** does not load; `32-skill-name-reserved` no longer says Claude
  Code loads it there.
- **`02-skill-md-exists` (WARN), new case: a `SKILL.md` in a category folder,
  `.claude/skills/<category>/<skill>/`.** In a project such a skill is not loaded (measured on Claude
  Code 2.1.293); it is no longer audited as a loaded skill nor counted in `17` and `29`.
- **`03`/`06`: the command is the skill's `name`.** In a project the folder name also invokes it; in a
  plugin the command is `/<plugin>:<name>`. The old messages said the command came from the folder.
- **`04-skill-description-length`**: the 1,536-character listing cut no longer depends on
  `when_to_use`, and the 1,024 message no longer says "not a per-field limit". A description over
  both limits gets two findings.
- **`04`, `08b`, `33`: an exclusion written with `’` or a backtick** (`Don’t use`) is recognised.
- **`07`, `25`, `20`: a percent-encoded link target** (`pricing%20guide.md`) is decoded before it is
  resolved.
- **`13`: a script in `.claude/scripts/` run by a hook or the `statusLine` of `.claude/settings.json`**
  is no longer reported as a script no skill uses (narrowed in round 2, below).
- **`16-reference-size`: line count off by one** on a file ending with a newline.
- **`19`: a ` #` comment is cut before looking for `': '`**, and a plain value that opens and closes
  `[...]` or `{...}` and then continues (`[beta] Deploy ...`) is reported.
- **`21` fires beyond 51,200 bytes alongside `05`**, as its code comment already said.
- **`25-orphan-reference` reads `reference/` and the `.md` files at the skill's root**, not only `references/`.
- **`32-skill-name-shape` is WARN, not ERROR, in a plugin**, and the plugin's own `<name>:` prefix is
  removed before the test: the documentation scopes the spec's rejection to uploads and packaging.

**Agents (`02`, `08`, `09`, `23`)**
- **`08-agent-frontmatter` (ERROR), new case: a frontmatter that does not parse as YAML.** The
  detector matches the 15 forms `claude plugin validate` 2.1.294 rejects (63 probes, 63 agree); such
  an agent is no longer counted as loaded, and `23-agent-tools` no longer reports "unknown tool
  'model: sonnet'" on it.
- **`08`**: in a plugin, an empty or unreadable frontmatter is a WARN (the agent loads under its
  filename); a `---` not on line 1 has its own message; a `name` starting with `-` or over 256
  characters is an ERROR outside a plugin.
- **`02` on agents**: a quoted value or an indented block header (`>2`, `|2-`) is no longer a parse
  error; the one remaining form is INFO and names the auditor's parser.
- **`09`**: any documented agent name is read from the CLAUDE.md table; the message says "no agent has
  `name: X`" and gives the real `name` of a file `X.md`.
- **`23-agent-model` is NOTICE, not WARN, outside the documented values**, which now include `best`,
  `opusplan`, a `[1m]` suffix, ids with `claude-` and Bedrock ARNs (both narrowed in round 2, below);
  `default` has its own message.
- **`23-agent-tools`: tools removed from sub-agents** (documented list) give a WARN per entry, an ERROR
  when nothing resolves; commas inside parentheses (`Agent(a, b)`) no longer split an entry; the
  "ignored in a subagent" WARN is silent for the agent named by the `agent` setting.
- **`23-agent-skills-preload`**: the message no longer advises reading the skill by path.

**Descriptions (`33`)**
- **`33-description-overlap`** reads `description` and `when_to_use`, the text the listing shows;
  an exclusion counts only in its own clause (its sentence, past `e.g.`/`i.e.`, and a bulleted list
  under it); a pair neither side separates is NOTICE, not WARN,
  and the "or merge them" advice is gone.

**Memory files and budget (`01`, `09`, `12`, `14`, `15`, `17`, `29`, `30`)**
- **`01-agents-md-unread`** resolves an import from the file that holds it, follows imports four hops,
  and ignores code spans and fenced blocks; the advice gives `@../AGENTS.md` from `.claude/CLAUDE.md`.
- **`01-claude-md-import`**: no fallback to the repository root for an import in `.claude/CLAUDE.md`.
- **`01-claude-md-size` and `-lines`** measure `./CLAUDE.md`, `./.claude/CLAUDE.md` and `./CLAUDE.local.md`.
- **`12`, `14`: indented code blocks are skipped**; `12` no longer reads a `/*` glob as a comment.
- **`14-rule-size`: message only.** It gives the line count and cites the documented 200 lines ("may
  reduce adherence", each rules file counted separately); the 2 KB figure stays this plugin's convention.
- **`15`**: a listed skill named in the index is a house NOTICE, not a WARN.
- **`17-always-loaded-budget` counts what the harness loads**: the three memory files, their imports
  (four hops), rules without `paths:`, `.claude/commands/` descriptions, and `when_to_use` with each
  entry capped at 1,536 (or `skillListingMaxDescChars`). This plugin's own cost (`30-plugin-cost`) goes
  from 572 to 1,133 characters: its `when_to_use` was not counted.
- **`29`** skips skills withdrawn from the listing, reads `SLASH_COMMAND_TOOL_CHAR_BUDGET` from `env`,
  and reads `skillListingBudgetFraction`, `env` and `skillOverrides` from `settings.local.json` too.
- **`30`** ignores `skillOverrides` in a plugin ("Plugin skills are not affected by `skillOverrides`").

**Settings, permissions, rules (`22`, `24`, `42`)**
- **`22`**: a flow list with braces (`[src/**/*.{ts,tsx}]`) is not split inside them; `\[` escapes; an
  unclosed `[` is reported as matching nothing (memory).
- **`24-settings-scope`** reads nested keys (`sandbox.*`), gives one finding for one
  `useAutoModeDuringPlan: false`, and says "with a warning" for the three keys documented as such.
- **`24-settings-local`, `24-settings-env`: messages only** (the global git excludes are not read; an
  `env` value applies once the workspace is trusted, or at once with `-p`).
- **`24-settings-statusline`** resolves `~/`, `$HOME/` and absolute paths; **`24-settings-output-style`**
  accepts `default`.
- **`42-permissions-rule`**: the "`:*` only at the end" rule applies to `Bash` and `PowerShell` only.

**Hooks (`35`)**
- **`35-hooks-timeout` is NOTICE, not WARN**: `timeout` is optional and no harm from the default is
  documented or measured. A hook with `async: true` is no longer reported.
- **`35-hooks-command`**: the chmod WARN fires only when the script is run directly, whatever the
  interpreter; a `./` path in a skill's hook gets the path that works.

**MCP and security (`43`, `50`)**
- **`43-mcp-credential-var`**: eight more variables measured as arriving empty on Claude Code 2.1.294
  join the five the documentation names.
- **`43`, `50`: a repository with only a root `.mcp.json` is audited** (layout `project`), no longer
  "nothing to audit".
- **`50-security-mcp-unpinned`**: `docker run` option values are no longer read as the image;
  `uvx pkg@1.2.3` is pinned (`@latest` is not).
- **`50-security-headless-isolation`**: bare names in `--disallowedTools`, `--permission-mode dontAsk`
  and `--permission-prompts none` exempt; `\` continuations are joined.
- **`50-security-hidden-unicode`**: the three UK subdivision flags are not tag smuggling.
- **`50-security-broad-allow`**: an untracked `settings.local.json` is a WARN for your own sessions,
  not an ERROR "for everyone".
- **`50-security-remote-exec`** reads a plugin's `hooks/hooks.json`.
- **`50`, broad directories**: the message names the case found; `./../x` is read as `../x`.

**Other agents and runtime (`54`-`57`)**
- **`55`/`56`**: `.claude/agents` no longer counts as Claude-only (Cursor and VS Code read it), nor
  `.claude/hooks` and `.claude/settings*.json` for Cursor, nor for Copilot when
  `.vscode/settings.json` sets `"chat.useClaudeHooks": true`; slash commands each CLI documents are
  no longer counted; only `./CLAUDE.md` is read.
- **`56-copilot-chatmode` is NOTICE, not WARN**: a deprecated location VS Code still loads as a custom agent.
- **`54`**: `AGENTS.local.md` has no documented reader; a variant a `CLAUDE.md` imports is not reported.
- **`57`**: a session counts only if it loaded a file of this repository or ran in it; `rule-unscoped`
  judges the latest load; a nested `CLAUDE.md` and a symlinked rule outside the project get their own advice.

**Evals, links, anchors (`18`, `20`, `26`, `28`, `39`, `51`, `53`)**
- **`18`**: a `.claude/commands/` name is a valid target.
- **`26-evals-anti-trigger` is a house convention** (NOTICE by default), and a `should_trigger: false`
  in any JSON of the skill's `evals/` counts. **`26-evals-schema`**: a missing `expected_output` is a
  NOTICE, not an ERROR.
- **`28`**: the message names the folders the check reads and says `docs/`, `config/`... are not checked.
- **`39`**: graders listed in `case.yaml` are read; `39-eval-all-llm` (NOTICE) can now fire on inline
  judges; `39-eval-judged-fact` is NOTICE for `focus: trace`; `context.add_dirs` counts as a fixture.
- **`51`**: several targets on one make rule and `-j N` are read; a justfile with `import` or `mod`
  is not judged. **`53`** expands the `@imports` of `CLAUDE.md`.

**Plugin, overlay, floor (`11`, `31`, `34`, `37`, `44`, `45`, `46`, `00`)**
- **`34-audit-sha` is an alias of `34-floor`**, the id that cannot be exempted; an overlay naming the
  old id gets `31-overlay-alias` (NOTICE). Four check families in the catalogue were accepted as ids
  nothing emits; they now get `31-overlay-unknown-check`.
- **`34-floor`**: with the same auditor, an ERROR or WARN id the floor did not record is named in a
  WARN, exit code unchanged; the sha message no longer claims most releases leave the auditor unchanged.
- **`31`**: an unreadable overlay is reported once; an exemption can no longer raise a finding's
  severity (`31-overlay-schema` NOTICE).
- **`00-check-crashed`**: when `check_skills` crashes, the checks that measure the skill list are
  skipped and named, instead of reporting "0 chars" as a measurement; the checks that also read
  rules, imports and agents still run, the message names the skill findings they cannot make, and
  `17-always-loaded-budget` reports CLAUDE.md and agents as a lower bound, skills not measured.
- **`11-english-only`**: the threshold counts distinct words, and French markers (`.fr.md`, `-fr.md`,
  `_fr.md`, `fr/`) are honoured inside skills.
- **`37-documented-flag`**: outside the plugin, only a line naming `config-auditor/scripts/audit.py` is
  checked; a project's own `scripts/audit.py` is not.
- **`44`**: the default folders of `workflows`, `themes` and `monitors` are checked with their own
  file patterns. **`45`**: a command in a subfolder is named `folder:name`.
- **`46-doctrine-copy`**: a file name alone matches only `*-anatomy.md` references and
  `skill-runtime-mechanisms.md`.

**Semantic layer (`58`-`62`)**
- A finding whose two sides quote the same passage is rejected (a sentence written twice in one file
  is two passages).
- `--method claims`: a vote counts only when it quotes the same passages; a failed vote is not cached.
- The report names the instruction files it does not collect (`instruction_files_not_reviewed`).
- `62` no longer promises a rule "buried in a skill reference", which its request never carries.
- `--also skill-duplicates` is accepted with "has no effect"; the hint names `--also internal-duplicates`;
  `--help` says linked Markdown files are sent.

**Tests**: a test file run directly runs all of it; every check held at zero by a case has a case
where it fires.

### Fixed — external audit, round 2 (2026-10-08)

A second external review looked for regressions in the fixes above, and each finding was checked by
a reviewer told to refute it. Each change is locked by a labelled case (`tests/cases.json`, 376
cases) or a unit test that fails on the auditor before this round. Three limits and one risk were
kept on purpose; they are written in the references named below.

**Skills and descriptions (`04`, `13`, `33`)**
- **`04-skill-description-length`** honours `skillListingMaxDescChars`: the 1,536 WARN and the 1,024
  message use the configured listing cap.
- **`13-no-global-scripts`: only what runs a script exempts it** - the `command` of a hook and
  `statusLine.command` in `.claude/settings.json` or `settings.local.json`, and a hook in an agent's
  or a skill's frontmatter. A permission rule, an `env` value or a description that names the script
  no longer exempts it (the whole settings text was searched).
- **`33-description-overlap`** reads `description` and `when_to_use` folded as YAML folds them, so an
  exclusion wrapped over two lines is whole; the clause runs past "e.g." and "i.e.", and over a
  bulleted list under "Do not use for:". Known limit: an exclusion in the next sentence ("Those go to
  X") is not seen (`skill-anatomy.md`).

**Agents (`08`, `09`, `23`)**
- **`08-agent-frontmatter`: comments and multi-line `[`/`{` collections no longer read as "does not
  parse".** Checked on 66 frontmatters against `claude plugin validate` 2.1.294: 14 false ERRORs
  before, 0 after. The preloads and descriptions of those agents are audited again.
- **`09`** reads the cells of the column headed `Agent` (the first column when none is): a `Tools`
  cell (`Read, Grep`) is no longer taken for an agent, and a table folded into two `Agent | Domain`
  pairs lists both halves.
- **`23-agent-model`**: `inherit[1m]`, and a value with `claude-` inside a word, are reported (NOTICE);
  the message says `[1m]` goes on an alias other than `inherit`.

**Memory files, rules, budget (`01`, `11`, `14`, `17`, `53`)**
- **`01`**: a `.claude/CLAUDE.md` symlinked to `./CLAUDE.md` is counted once; a memory file that is
  not UTF-8 no longer crashes the size check.
- **`@` imports** follow escaped spaces (`Dev\ Guide.md`, memory) and skip indented code blocks
  (measured on Claude Code 2.1.294, not documented): `01-agents-md-unread`, `17` and `53` change with them.
- **`11-english-only`**: `pour` is a French marker again, counted once however often it appears; in a
  skill, only a French marker (`.fr.md`, `-fr.md`, `_fr.md`, `fr/`) exempts a file, so `ship-it.md`
  and an `it/` folder are read.
- **`14-rule-english-only`** counts distinct words, like `11`. **`14-rule-size`**: the message no
  longer says a skill loads by its description only - a skill can keep the rule's `paths:` globs.
  Known limit: nothing fires past 200 lines under 2 KB (`rules-anatomy.md`).
- **`17`**: the aggregate cap is worded "Skill and command descriptions" and gives both parts.

**Settings and hooks (`24`, `35`)**
- **`24-settings-local` asks git**, not `root/.git`: audited from a subfolder of a repository, a
  committed `settings.local.json` is reported COMMITTED and one the repository ignores is silent;
  without git, or outside a repository, nothing is said (it crashed without git).
- **`24-settings-scope`** says "without a word" only for `requiredMinimumVersion` and
  `requiredMaximumVersion`; a managed-only key "takes effect from managed settings only".
- **`35-hooks-command`**: a non-executable script run through `timeout`, `exec`, `nohup`, `nice`,
  `env`, `stdbuf` or `xargs`, after `then`/`do`/`{`, or on a second line, is reported again; an
  interpreter (`ruby x.sh`) stays silent.

**MCP and security (`50`)**
- **`50-security-mcp-unpinned`**: a `uvx` `git+URL` with a branch or no ref is reported; a commit hash
  or a version-shaped tag is pinned. Known risk: a moved tag, or a branch named like a version,
  passes (`mcp-anatomy.md`).
- **`50-security-broad-allow`**: a committed `settings.local.json` stays an ERROR when the audit root
  is a subfolder of the repository, and when git is missing; `check_security` no longer crashes without git.
- **`50-security-directories`**: parent directories are reported on Windows paths too.
- **`50-security-headless-isolation`**: a prompt in parentheses after a bare `--disallowedTools` name
  is no longer read as a scoped rule.

**Other agents and runtime (`54`, `56`, `57`)**
- **`54-agents-md-variant`**: an imported `AGENTS.override.md` is reported when the `AGENTS.md` of the
  same folder is imported too (Codex reads only the override, Claude Code both).
- **`56`**: comments in `.vscode/settings.json` (JSON with Comments) are removed before
  `chat.useClaudeHooks` is read.
- **`57-runtime-rule-unscoped`**: a reload after compaction (`compact`) is evidence like `session_start`.

**Evals, links, anchors (`18`, `26`, `28`)**
- **`18`**: a command in a subfolder is named `folder:name` as a target.
- **`26-evals-coverage`**: graders declared in `case.yaml` count.
- **`28`**: the message says markdown links are checked by `20-relative-links`.

**Crash, layout, overlay, doctrine (`00`, `31`, `46`)**
- **`00-check-crashed`**: see the line above; rule, import and agent findings survive a crash of
  `check_skills`.
- **`00-layout`**: with `--layout none` and a `.mcp.json`, the message says security is not checked.
- **`31-overlay-alias`**: an alias to an id that cannot be exempted no longer says it "still works".
- **`46-doctrine-copy`**: `skill-runtime-mechanisms.md` is matched by name again. The vocabulary drops
  generic repository folders, extension globs, credential variable names and fragments caught between
  two code spans. Known limit: `semantic-layer.md` and `runtime-data.md` are not matched by name,
  being common names in data repositories (`audit-checklist.md`).

**Semantic layer (`59`)**
- A sentence written twice in one file is two passages for a duplicate.
- `--method claims`: votes are grouped through any answer quoting the same passage, so the order of
  the answers no longer decides; confirmations cached by the earlier grouping are not reused.
- A `CLAUDE.md` symlinked to `AGENTS.md` no longer lists `AGENTS.md` as not reviewed.

**Tests**: the alias test leaves the shipped aliases in place; `repo.tracked_paths` falls back to the
file walk when git is missing.

Measured on 19 private repositories, auditor before this round against after (two runs, one at the
merge of the fixes, one after the last two): errors unchanged; `11-english-only` one WARN and one
NOTICE more (`pour`, a script matching French text and a skill written in French);
`31-overlay-unused` one NOTICE less (an exemption used again); `46-doctrine-copy` one NOTICE more (a
project reference at 51 % of its code terms, the threshold being 50 %).

### Fixed — external audit, round 3 (2026-10-08)

A third external review looked for regressions in round 2; each finding was checked by a reviewer
told to refute it. Each change is locked by a labelled case (`tests/cases.json`, 389 cases) or a
unit test that fails on the auditor before this round.

- **`13-no-global-scripts`**: a script run by `apiKeyHelper`, `awsAuthRefresh`,
  `awsCredentialExport`, `gcpAuthRefresh`, `otelHeadersHelper`, `fileSuggestion.command` or
  `subagentStatusLine.command` is exempt, like one run by a hook or `statusLine.command`: each is a
  command Claude Code runs (`settings-reference`). Round 2 reported them, and moving them broke the
  configured path.
- **`09`**: the `Agent` header is recognised over delimiter cells of one or two dashes (`|:-|`) and
  in a table without outer pipes, as GitHub Flavored Markdown allows; the first column alone was
  read, which lost the WARN for a missing agent and gave a false "not listed".
- **`24-settings-scope`**: `autoContinueAtUsageLimit` in a project or local file is no longer called
  ignored: there it "turns the feature off rather than being ignored" while user settings,
  `--settings` and managed settings leave it unset (`settings-reference`). A `true` is an ERROR that
  says so; a `false`, and a `false` `bashEditDiffEnabled` ("still turns it off"), is a NOTICE.
- **`--method claims`**: an answer votes for a finding when one of its own findings holds that
  finding's quotes. Grouped through any member (round 2), one broad answer linked two narrower
  findings: a contradiction each narrow answer gave 2 times in 3 came out 3/3, and two unanimous
  findings became one. Confirmations cached under the earlier grouping are not reused.
- **`35-hooks-command`**: a redirect written against the script name (`./x.sh>/dev/null`) is read
  as a redirect again, and its file is not taken for the program; `command -v x` looks `x` up
  without running it and is no longer reported.
- **`01-claude-md-size`**: the "HTML comments not injected" figure is measured on the decoded text;
  a memory file that is not UTF-8 gave a negative count.
- **`01-claude-md-import`** and the `AGENTS.md` import check use the import parser of the budget:
  an indented code block imports nothing, and a missing `@docs/Dev\ Guide.md` is reported.
- **`23-agent-model`**: the `claude-` prefix is read in any casing (`model-config`).
- **`33-description-overlap`**: `E.g.`, `I.e.`, `vs.` and `cf.` do not end an exclusion, nor does
  `etc.` unless a capital follows; a blank line inside a plain description is kept as YAML keeps
  it, so an unpunctuated exclusion no longer runs into the next paragraph.
- **`50-security-mcp-unpinned`** names a git ref holding `/` (`@feature/orders`) instead of saying
  "no git ref". **`50-security-broad-allow`**: when git cannot answer (missing, or refusing a
  repository of another owner), the stricter grade stays but the message says "if git tracks it".
- **`57-runtime-rule-unscoped`**: when the latest load is `compact`, the message says the rule was
  likely, not provably, read as unscoped - the docs do not say which load reason a scoped rule gets
  when a file re-read after compaction matches its glob.
- References: the per-entry cap of `17` is `skillListingMaxDescChars` (1,536 by default); the
  README no longer calls every out-of-scope key silent.

Measured on 19 private repositories, auditor before this round against after: no count changed
(errors 0, warnings 74, notices 102 on both).

### Added

- **Fixes from 62 public `anthropics/claude-code` issues reproduced against 0.22.1**, each locked by a
  labelled case and an eval built on the issue's configuration (`evals/PROVENANCE.md`):
  - **`42-permissions-rule` gave a fix that stayed wrong.** `Write(/home/dev/repo/**)` was told to
    become `Edit(/home/dev/repo/**)`; a single leading `/` is "relative to the settings source", so
    the advice now gives `Edit(//home/dev/repo/**)` (#98443).
  - **`42-permissions-path-anchor` (WARN), new.** A `Read(...)` or `Edit(...)` path that starts with one
    `/` and a system folder (`/home/`, `/Users/`, `/opt/`, `/etc/`...) is anchored at the settings
    source, not the filesystem root. `Edit(/src/**)`, and a folder that exists in the project, are
    left alone (#98443, #6850, #61268, #5140).
  - **`35-hooks-matcher`: a matcher written as a permission rule.** `"matcher": "Bash(git commit*)"`
    is compared with the tool name only and never fires; the argument filter belongs in `if`. A
    pattern that does match its tool, such as `Edit(.*)`, is not reported (#82314).
  - **`35-hooks-command`: hook scripts under `~/`, `$HOME/`, an absolute path or a bare relative path**
    are now checked for existence; only `$CLAUDE_PROJECT_DIR`, `${CLAUDE_PLUGIN_ROOT}` and `./` were.
    A hook whose script is missing cannot start and does not block: the guard fails open (#82323).
  - **The home directory is not audited as a project.** `~/.claude` holds user-scope configuration;
    project rules gave false errors there. The audit now says so and checks nothing (#93109).
  - **`23-agent-frontmatter-keys` no longer says "ignored" for an undocumented key**: it says the key
    is not documented and nothing guarantees it is read (`observer` is accepted by recent builds, #93109).
  - **`23-agent-tools` also reads `Task(...)`**, the old name of the Agent tool, which still resolves:
    a `deny: ["Task"]` rule removes the Agent tool on 2.1.293, though the documentation no longer
    says so (#28277).
  Checked and set aside: a plugin that declares `hooks/hooks.json` in its manifest runs the hook once,
  not twice, on Claude Code 2.1.293 (#16288 does not reproduce).

- **`01-claude-md-case` (WARN).** A `claude.md`, `Claude.md` or `claude.local.md` - a memory file
  whose name differs only by case - is not loaded on Linux: measured with Claude Code 2.1.291, a
  codeword in `claude.md` was not known to the session, the same file named `CLAUDE.md` was. Users
  report it is found on macOS and Windows (case-insensitive filesystems); the documentation says
  nothing about case; neither is tested here. Sources are in `skills/config-auditor/evidence.json`. A repository whose only memory file is `claude.md` was reported as
  layout `none`, "nothing to audit, and nothing is missing"; it is now a project.
- **`semantic.py --method claims` (experimental, not the default).** Duplicates and contradictions
  between files, found through the instructions themselves: each file's instructions are extracted
  once and cached by content, filed under shared topics, joined for free when two paragraphs share
  most of their words (a copy) or one code anchor carries opposite polarities (a contradiction),
  then confirmed with verbatim quotes. Measured before its current form (no vote, no confirmation
  cache), one pass over 28 repository states holding 24 defects their authors declared - of the 17
  duplicates, 11 were kept and updated rather than removed: duplicates found 8 of 17 (the default
  method: 5), 96 % precision on 50 drawn; contradictions 0 of 7, 82 % on 50. Labelled by the
  assistant that designed the method, not blind. It stays opt-in until it is measured again.
- **A finding that calls itself weak mid-sentence is rejected** ("This is weak: ... not a true
  contradiction"); only a leading "Weak" was caught.
- **The semantic layer reads the files the instruction files point to** (one hop, inside the
  repository: links, `@` imports, paths in backticks). Each is sent with the file that names it,
  closest vocabulary first, within 80,000 characters per request; those left out are counted in
  the report. Pairing is precomputed per file (4 minutes to 10 seconds on 250 references).
- **`deadweight` shows each check's measured precision**, read from
  `skills/config-auditor/precision.json`: `precision 24/25 (96 %, 3 repositories, too few to conclude), 2026-09-27,
  earlier auditor 43b08d90`, or `precision not measured`. The fraction and the number of
  repositories are always shown (868/869 came from 3 repositories, and reads `too few to
  conclude`), with the date and the auditor measured, named `earlier` when it is not yours. A
  precision measured on ERROR findings is not shown for the same check's WARN. The table sits
  outside the auditor's package: updating it never changes the sha or a floor. 32 checks are
  measured, on findings labelled by hand by the assistant that wrote the checks, not blind.
- **Findings are grouped by check.** One header per check with its count (`×15`), the first two
  findings, then `... 13 more: deadweight --all`. `--all` shows every finding.

### Changed

- **The skill's description says what it brings and when to load it, and its triggers move to
  `when_to_use`.** The old one listed the right situations, yet the skill loaded in 129 of 160 runs
  where it should have: asked why a hook never fires or which settings file wins, the model answered
  from memory and missed release-specific rules. Measured on this plugin's eval suite, same code,
  only the description changed (Claude Sonnet 5.5): loaded 160 of 160; stayed out of its domain 8 of
  9, then 10 of 10 on the MCP-setup case once that case was named as an exclusion; answers judged
  correct 58 of 72 against 56. The listing grows from 1,021 to 1,133 characters (`description` plus
  `when_to_use`, within the 1,536 cap). Checked on Claude Opus 5.5 on the eight cases that loaded
  least and the three it must stay out of: loaded 23 of 24, stayed out 9 of 9.

## 0.22.1 — 2026-10-04

`audit.py` is unchanged: floors set with 0.22.0 still compare.

### Added

- **`deadweight --semantic` and `deadweight --both`.** The semantic layer (0.21.1) was reachable
  only as `scripts/semantic.py` by path. `--semantic` runs it alone; `--both` shows the cached
  findings, then runs it. The default stays the deterministic audit: the semantic layer sends the
  configuration to a model and costs per run, where the cached findings cost nothing. Its own
  options (`--also`, `--model`, `--max-requests`) stay on `semantic.py`.
- **The skill's audit method names the semantic layer** (Step 1b), to run on request only. Until
  now only the routing table at the end of `SKILL.md` mentioned it, so asking Claude to audit a
  configuration never reached it.

## 0.22.0 — 2026-10-02

**`audit.py` changed: floors set with 0.21.x no longer compare** (`34-floor` refuses two
auditors). Run `audit.py --set-floor` once and commit `floor.json`; the counts it freezes can only
go down, because nothing in this release adds an ERROR or a WARN.

### Removed

- **`27-twin-division-*` is retired** (`-table`, `-row`, `-text`). It asked every twin skill to
  carry a "Division of responsibilities" table, and `-text` asked for the same row word for word
  in both files - the duplication core rule 5 and `59-semantic-duplicate` tell a project to
  remove. A project replacing copied tables with one shared table and pointers was given one
  NOTICE per twin side for doing so. The table had no measured effect on which skill gets loaded
  (2026-09-27, 1,152 runs per model). Retired after one null measurement rather than the two
  `evals/CONVENTIONS.md` asks for, and the row there says why. The routing lever is unchanged:
  crossed `→ <twin>` anti-triggers in the descriptions (antipattern B6).

### Added

- **`31-overlay-retired` (NOTICE).** An exemption naming a retired check is reported as harmless
  and removable, not as `31-overlay-unknown-check` (WARN): a check this plugin retires must not
  raise a consumer's floor through the exemption the consumer wrote for it.
- **Three settings keys documented since 0.21.0** are known to `24-settings-*`: `allowedProviders`
  (managed only, 2026-10-01), `appendPlugins` and `prependPlugins` (user or managed, 2026-10-02).

### Changed

- **`46-doctrine-copy` vocabulary regenerated** from today's references: it now includes the
  semantic layer's terms (0.21.1) and drops the retired `27-*`.

## 0.21.2 — 2026-10-01

`audit.py` is unchanged: floors set with 0.21.0 still compare. Only the status line template changes.

### Changed

- **The status line shows how old the measurement is, from one hour on, `↻` included.** The age
  (`1h` … `23h`, then `1d`, `2d` …) used to appear only past 90 minutes and was hidden whenever `↻`
  was shown - so the case where the count may be wrong was the one case with no date. `↻` says the
  number may be false; the age says since when. Run `claude plugin update` to get it.

## 0.21.1 — 2026-10-01

`audit.py` is unchanged: floors set with 0.21.0 still compare. What this release adds is a separate
command, so the auditor that counts keeps its sha.

### Added

- **`scripts/semantic.py`: what a reader sees and a parser does not.** A model, reached through
  your own Claude Code session (`claude -p`, no tools, a pinned model id), reads the configuration
  for two defects no mechanical check can see: `58-semantic-contradiction`, two instructions that
  cannot both be followed, and `59-semantic-duplicate`, one rule copied into two files that will
  drift. Every finding carries verbatim quotes, each checked against the file it names; a quote
  that is not there rejects the finding, and so does an explanation that disowns it. On request
  (`--also`): duplicates inside one file, untestable instructions, descriptions that promise what
  the body does not do, method knowledge in `CLAUDE.md`.
  Measured on configuration defects that maintainers declared fixing in their own commits, then on
  a sample labelled by hand: 50 of 50 contradictions and 49 of 50 duplicates were real; 4 of 24
  declared defects were found at their spot, 6 counting the same conflict found in another file.
  Precise and partial. About 5 USD for a configuration of 50 skills and agents.
- **Never counted, by construction.** Two runs agree on about three findings in four, so the layer
  is a separate command over a separate package (`deadweight_semantic/`): it writes no floor, and
  `audit.py` neither imports it nor changes with it. See `references/semantic-layer.md`, which also
  says what is sent to the model.

### Known limits

- `allowedProviders`, a managed-only settings key documented on 2026-10-01, is not yet in the
  auditor's vocabulary: in a project's settings it is reported as an unknown key rather than as
  honoured only in managed settings - either way, a key that does nothing there. It joins the
  vocabulary in the next minor release, which changes the auditor; this patch does not.

## 0.21.0 — 2026-09-30

`audit.py` changes, and so does what the floor's sha covers: the auditor is now `audit.py` and
the package beside it, `deadweight_audit/`. A floor set with 0.20.x no longer compares - re-set
it after upgrading, reading both counts first.

### Changed

- **The auditor is a package.** `scripts/audit.py` (5,736 lines) is now a 65-line entry point to
  `scripts/deadweight_audit/`: one module per family of checks, parsing, vocabulary, report,
  overlay, floor and identity - see "Inside the auditor" in the README. Every check takes
  `(ctx, report, ...)`; the state of one audit lives in an `AuditContext` instead of module
  globals rebound mid-run. Same command, same path, same flags, same check ids. Verified output
  for output: identical to the byte on 200 public repositories re-cloned at their recorded
  commits (JSON, text and four forced layouts), then compared with 0.20.1 on 150 repositories
  never seen before and on 2,254 more - no difference the split explains.
- **The instrument's identity covers the package.** `audit_sha` hashes `audit.py` and every
  module of `deadweight_audit/`, line endings normalised, computed in one place for the audit,
  `deadweight` and the status line. A change in any check now changes the sha.
- **`46-doctrine-copy` compares against a frozen vocabulary.** It read this plugin's references at
  run time, so adding a documentation page changed findings in consuming projects while the sha
  stayed the same. Its terms are now frozen in the package, and matched exactly: a term used to
  count when it appeared anywhere in 247,000 characters of references, and 16 of 18 plain shop
  words did. On 3,013 public reference files, labelled by hand: 5 findings, 3 right before; 4
  findings, 4 right now (a small count - read it as "no false positive in 4"). Most public copies
  restate the Claude Code documentation rather than these references, and are still not found.
- `34-floor` names the auditor rather than `audit.py`.
- `allowClaudeInChromeWithManagedMcp` (Claude Code 2.1.282) is a known managed-only key: in a project's
  settings it is reported as honoured only in managed settings, no longer as an unknown key.

### Added

- **`--runtime <log>`: what actually loaded.** An `InstructionsLoaded` hook - which you place
  yourself; this plugin never places one - logs every instruction file Claude Code loads and why.
  The audit reads that log beside the files: `57-runtime-never-loaded` for a path-scoped rule or a
  nested `CLAUDE.md` no recorded session loaded (said only over 5 sessions or more - a file that
  never loads leaves no line), `57-runtime-rule-unscoped` for a rule with `paths:` loaded at
  session start anyway, `57-runtime-log` for what the log covers. NOTICE until measured on real
  logs. The hook, measured on Claude Code 2.1.284, and what `/skill-doctor`, OpenTelemetry and
  transcripts can and cannot offer instead: `references/runtime-data.md`. Without `--runtime`,
  nothing in the report changes.
- **Public tests.** `python3 -m unittest discover -s tests`: 202 labelled cases (fictional
  repositories, each with the exact findings it must produce, most from a false positive once
  found on a real repository) and the auditor's assumptions about itself - its identity, the
  files it reads, and that one audit leaves nothing behind for the next. They run on Linux, macOS
  and Windows in CI.

### Fixed

- **A threshold moved by one project's overlay reached the next audit in the same process** - it
  was written into the module's globals. The command line runs one audit per process and never
  showed it; a script importing the auditor did.
- `55-cursor-rule-ignored`: skills kept one level down, `.cursor/rules/skills/<name>/`, were read
  as plain `.md` files and each of their references reported - 88 findings for 15 skills in one
  repository, 34 for 25 in another; now one per skill folder, with the right message.
- `55-cursor-reads-claude-md` / `56-copilot-reads-claude-md`: an HTTP route (`MCP at /mcp`,
  `POST /mcp/messages`) was taken for the `/mcp` command - 4 findings in 2 of 513 repositories.

### Known limits

- A command written as inline code (`` `/compact` ``) is not seen by `55/56-*-reads-claude-md`:
  inline code is removed before that text is read.

## 0.20.1 — 2026-09-29

`audit.py` is unchanged: floors set with 0.20.0 still compare.

### Changed

- **The description names three situations the skill was missing**: settings files that disagree on
  which one wins, `AGENTS.md` that stops loading, and an exemption being asked for - within the
  1,024-character field, by dropping two phrases that decided nothing (1,005 → 1,021).
  Measured the same day with pinned models, 20 runs per case, published description → this one:
  - Sonnet 5.5: an exemption request loaded the skill 0 → 20 times and was answered right 0 → 20;
    a deny rule that seems ignored 6 → 16 loads, 7 → 17 right answers; `AGENTS.md` hidden by a
    `CLAUDE.local.md` 7 → 20 loads.
  - Opus 5.5: "which of two settings wins" 2 → 19 loads; false loads on the "must not trigger"
    cases 2 → 0.
  - **Not fixed**: a permission rule that seems ignored stays at 3 loads in 20 on Sonnet 5.5, which
    answers it right without the skill 13 times in 20. The description already names that
    situation word for word; rewording it changes nothing, as it did not on Haiku.

Why it mattered: `sonnet` now resolves to `claude-sonnet-5-5` (Claude Code 2.1.284), which consults
the skill less than Sonnet 5 on questions it believes it can answer - including ones it gets wrong.

## 0.20.0 — 2026-09-29

`audit.py` changes: a floor set with 0.19.0 no longer compares - re-set it after upgrading.

### Added

- **Other coding agents that read the repository.** Claude Code is rarely alone: on 300 public
  repositories with a Claude Code configuration, 48 % also carry another agent's files -
  `AGENTS.md` 42 %, Copilot 8 %, Cursor 7 %, Gemini CLI 4 %. Each tool, like Claude Code, skips a
  misplaced file without a word, and some read Claude Code's own files: Cursor applies `CLAUDE.md`
  to every conversation and loads `.claude/skills/`. One reference per tool, each quoting its
  vendor's official documentation: `agents-md-anatomy.md`, `copilot-anatomy.md`,
  `cursor-anatomy.md`, `gemini-anatomy.md` (doctrine only for Gemini CLI in this release).
  - `54-agents-md-variant` (NOTICE): `AGENTS.override.md` / `AGENTS.local.md`, read by Codex, never by Claude Code.
    Not measured: no such file in 1,200 public repositories with a Claude Code configuration - it
    rests on the quoted docs alone.
  - `55-cursor-rule-ignored` (WARN; a folder rule `<name>/RULE.md` is a NOTICE - the current docs require
    `.mdc` and name no folder format, so whether it loads depends on the Cursor version: 215
    findings in 8 of 601 fresh repositories; a skill folder kept in `.cursor/rules/` is one finding,
    not one per file), `55-cursor-rule-manual` (NOTICE), `55-cursor-rule-glob` (NOTICE),
    `55-cursorrules-legacy` (NOTICE).
  - `56-copilot-chatmode` (WARN), `56-copilot-instructions-name` (WARN), `56-copilot-apply-to`
    (NOTICE: `applyTo` matching no file, or neither `applyTo` nor `description`).
  - Measured before release on the 98 public repositories, among 1,200, that carry Cursor or
    Copilot files: the three WARNs were right 30/31, 53/53 and 3/3. The two "matches no file"
    checks were right 79 % and 22 % - repositories that distribute rules for others aim their
    globs at the user's tree - so they are NOTICEs. The measure also caught two reading defects
    before release: `**/*.{ts,tsx}` split on its commas, and an `applyTo` written as a YAML list.
  - `55-cursor-reads-claude-md`, `56-copilot-reads-claude-md` (NOTICE): where Cursor or Copilot also
    work on the repository, `CLAUDE.md` names a Claude Code-only mechanism - a built-in slash
    command, the `Task` or `Skill` tool, `.claude/agents|hooks|commands`. Cursor applies `CLAUDE.md`
    to every conversation, Copilot's agent reads it: they take these lines as instructions they
    cannot follow. Subagents are not counted - Cursor and Copilot have their own, and the word was
    60 of 68 findings in a first pass. On 315 repositories carrying Cursor or Copilot files: 10
    findings in 6, all real ("delegates everything [...] via the Task tool", "Use `/compact`").
    Known limit: a built-in command name that is also an HTTP route ("MCP at /mcp") is counted, and
    a `CLAUDE.md` that addresses both agents explicitly still gets the notice.
  - A tool's files kept under `vendor/`, `templates/`, `examples/`, `fixtures/` and their kin
    (`SPECIMEN_DIRS`, derived from GitHub Linguist's `vendor.yml`) are not read as the repository's
    own: third-party code, generator skeletons and test data. A fresh sample of 166 repositories
    found 97 false WARNs in 2 of them, all in vendored upstream templates. A second fresh sample
    (51 repositories carrying such files, among 900): every WARN right, 12 of 12.
  - Two more fresh samples, drawn from a pool built for these files (repositories with a Claude
    Code configuration and another agent's files, none seen before): 601, then 513 repositories.
    The first found a folder rule format, `<name>/RULE.md`, in 8 of them - now a NOTICE. The
    second: every WARN right bar one (877 of 878), no reading defect over the pre-set bar.
  - `evals/`: three cases on what other agents read (`cursor-applies-claude-md`,
    `local-notes-hide-agents-md`, `cursor-rule-never-applies`); results in `evals/PROVENANCE.md`.

### Changed

- Five settings keys added by the docs since 0.19.0 are known, all "Global config" (they apply
  from `~/.claude.json` only): `claudeInChromeDefaultEnabled`, `copyFullResponse`,
  `defaultToAgentsView`, `leftArrowOpensAgents`, `prStatusFooterEnabled`. In a `settings.json` they
  are now reported as ignored at that scope, not as unknown.
- `01-agents-md-unread` also fires when only a `CLAUDE.local.md` sits beside `AGENTS.md`: "Because
  CLAUDE.local.md counts, adding one [...] stops Claude from reading AGENTS.md for you" (memory).
- `SKILL.md` is 25 % lighter (19,816 → 14,849 bytes) with nothing lost: table padding, rule 17's
  listing paragraph moved to `skill-runtime-mechanisms.md` (two facts added there first), and the
  division-of-responsibilities table - the very kind of table this plugin measured inert - cut to a
  paragraph. `plugin-skill-cannot-be-trimmed`, the eval that depends on rule 17: 20/20 with the
  plugin on Sonnet after the cut, 0/20 without.
- **The description names the other agents** (Cursor, Copilot, Gemini CLI, `AGENTS.md`) and a new
  trigger, "another agent skips a rule file" - 995 to 1,005 characters. A question about Cursor
  alone loaded the skill 0 times out of 20 with the old description and 13 with the new one,
  measured the same day on Sonnet; the three "must not trigger" cases stayed at 0 of 20 each.

## 0.19.0 — 2026-09-27

`audit.py` changes: a floor set with 0.18.0 no longer compares - re-set it after upgrading.
**A CI step may now fail**: the new security family has its own grade - high is an ERROR, and an
ERROR makes `audit.py` exit 1. A committed `Bash(*)` allow rule, a hook that pipes a download
into a shell, a hidden bidirectional character or a literal secret in `settings.json` now fails
where 0.18.0 passed. Grant an overlay exemption, with its reason, where the choice is deliberate.

### Added

- **Hooks declared in skill and agent frontmatter are audited** like those in settings: event
  names, handler shapes, matchers, commands, timeouts. They were never read - 156 agent files in
  600 public repositories. A frontmatter whose events are all another tool's (`pre:`/`post:`) is
  said once per repository: Claude Code runs none of them.
- **A hook handler type the event does not run is an ERROR**: `SessionStart` and `Setup` run only
  `command` and `mcp_tool`, 18 events do not run `prompt` or `agent`, `PermissionRequest` does not
  run `agent` - Claude Code skips the rest.
- **A tool-event matcher that names no tool**: matchers are exact and case-sensitive, so `bash`,
  `Create` or `MCP` never fire (ERROR); a retired name beside live ones (`Edit|MultiEdit|Write`)
  is a NOTICE.
- **`Write(...)`, `Glob(...)`, `NotebookEdit(...)` and `MultiEdit(...)` path rules are never
  consulted**: file permissions are checked against `Edit(...)` and `Read(...)` only (ERROR, with
  the rule to write instead). 19 of 600 public repositories.
- **`48-agents-dir-skills`**: skills kept in `.agents/skills/` with no counterpart in
  `.claude/skills/`, which Claude Code never loads (WARN). 28 of 600 repositories, often every
  skill they have.
- **`49-plugin-var-in-project`**: `${CLAUDE_PLUGIN_ROOT}` or `${CLAUDE_PLUGIN_DATA}` used in a
  project skill - in `allowed-tools` or on a path that exists - where Claude Code never
  substitutes it (ERROR). A skill that only explains the variable is left alone.

- **A security family, with its own grade** (high = ERROR, medium = WARN, low = NOTICE, whatever
  the profile), shown first in the text report. It reads what a valid configuration lets run,
  reach or leak, where the other checks read its shape:
  - `50-security-broad-allow`: allow rules auto mode drops as granting arbitrary code execution
    (docs, permission-modes) - `Bash`/`Bash(*)` (high); an interpreter or a package-manager run
    with a wildcard, `Agent`, `Monitor`, an unrestricted `WebFetch` (medium). A named subagent or a
    folder of scripts is narrower and not reported.
  - `50-security-mcp-unpinned`: stdio MCP servers started by `npx`, `bunx`, `pnpm dlx`, `uvx` or
    `docker run` with no pinned version - each start may run different code.
  - `50-security-remote-exec`: a hook, the status line or an MCP command that downloads code and
    pipes it to a shell.
  - `50-security-hidden-unicode`: bidirectional or tag characters in what the model reads (high),
    zero-width ones (low).
  - `50-security-secret`: a literal credential in a settings file's `env`; `43-mcp-secret`
    recognises more formats (Google, GitLab, npm, Hugging Face, Stripe, private-key blocks...).
  - `50-security-mcp-http`, `50-security-directories`, and `50-security-headless-isolation`: a
    `claude -p` that isolates with `--allowedTools`/`--disallowedTools` only - "to restrict which
    tools are available, use --tools" (cli-reference).
  On 600 public repositories: 5 blanket allows, 2 literal secrets, 93 broad allows in 42
  repositories, 47 unpinned MCP servers in 26. Each rule's expected precision was written down
  before that measurement; two were revised by it (named subagents, folders of scripts).

- **Instructions checked against the repository as it is** ("prune it regularly", best-practices):
  - `51-stale-command`: `npm`/`pnpm`/`yarn`/`bun run X`, `make X` or `just X` named in code in
    CLAUDE.md, rules, commands or agents, and defined by no `package.json`, Makefile or justfile of
    the repository. WARN in CLAUDE.md and rules; NOTICE in agents and commands, which are often
    kits describing the project they are installed into. `make` arguments are read (`-C dir` is
    not a target), a Makefile with `include` or pattern rules is not second-guessed, shell blocks
    only (in Go, `make` is a builtin), and examples ("e.g.") are skipped. On 600 public
    repositories: 12 WARNs, 11 real.
  - `28-config-anchors` (NOTICE): paths named in CLAUDE.md, rules and agents that do not exist,
    with the same resolution as skill anchors.
  - `52-claude-md-tree` (NOTICE): a file tree in CLAUDE.md - "file-by-file descriptions of the
    codebase" are among what the docs say to leave out. 66 of 600 repositories.
  - `53-no-verification-command` (NOTICE): the repository defines test, lint or build commands and
    no instruction file names one - "give Claude a check it can run". Silent where there is no
    manifest to compare with.

### Fixed

- **Five checks lagged behind the docs.** A plugin agent with no `name` loads under its filename
  (no longer an ERROR); `"skills": "."` and an `https://` MCP bundle are valid plugin paths; an
  `agents` entry that is a directory is an ERROR; `experimental.themes` and a `commands` object
  map are read; `initialPrompt` is ignored on a plugin agent; `additionalMarketplaces` and
  `allowedMarketplaces` are documented aliases.
- **`16-reference-size` missed tables of contents that were not written `contents:`.** A French
  reference opening on `Contents : …` (a space before the colon), `Sommaire` or `Table des
  matières`, or a line of anchor links, was reported as having none - 7 of 7 in one repository.
  The heading is now read in any of those forms, and 3 anchor links anywhere in the head count.
  A keyword alone is not a table of contents: it needs 3 entries - or as many as the file has
  sections - on its line or in the list below it, however long. On 600 public repositories this
  changes 1 finding: a line documenting a `toc` option, no longer taken for a table of contents.
- **Four false ERRORs found on 150 fresh public repositories**, audited with the candidate frozen:
  - `20-relative-links` / `07-skill-broken-link`: a link into a path git ignores (a folder a script
    fills, such as vendored skills) is a NOTICE, one per file - it resolves on the machines where
    the files were installed and nowhere in a clone, the class `22` already read through git. 100
    ERRORs in one repository.
  - `35-hooks-shape`: `"hooks": []` was reported as "has no 'hooks' list". An empty list runs
    nothing; it is now a NOTICE saying so.
  - Every JSON file is read past a UTF-8 BOM, as Claude Code reads it: a `.mcp.json` opening on
    one lists its servers (`claude mcp list`), a `settings.json` opening on one applies its `env`.
    `43-mcp-shape` and `24-settings-parse` reported both as "not valid JSON".
  - Inline code opened in the middle of a run of backticks: after "``", every later span shifted
    by one, and links quoted as counter-examples in backticks were checked as links.
  - `26-evals-schema`: an `evals.json` in another runner's format (a list of queries, an object
    of `cases`) is a NOTICE - nothing in Claude Code reads it. A file that does not parse stays
    an ERROR.
  - A link inside an HTML comment is not checked: the comment is not rendered.
  - `50-security-remote-exec` reads only what executes - the `command` of command hooks and of
    the status line. A `prompt` hook telling the model to block `curl … | bash` was read as one
    that runs it.

  Measured before release on three fresh samples of 150 public repositories, each audited with
  the candidate frozen: ERROR precision 51.6 % → 99.4 % → 87.5 % (95.8 % counting plausible
  ones); the checks added in this release were right 70 times out of 71.
  - `06-skill-duplicate-name` is a NOTICE in a project: the command comes from the folder, so two
    folders sharing a `name` do not collide. It stays an ERROR in a plugin, where `name` is the
    command.

### Changed

- **Anti-triggers are asked for where two skills compete, not on every skill.** The core rule and
  `skill-anatomy.md` prescribed a `Don't use for:` clause on every description; the plugin's own
  measurement found it inert on a skill with no twin (60/60 true triggers, 0/40 false, with and
  without). The clause now goes where a confusable twin exists or a wrong load was observed.
- **Doctrine for two new checks in the references**: `.agents/skills/` is not a skill location
  (`skill-anatomy.md`), and what `50-security-broad-allow` grades and why
  (`settings-permissions-anatomy.md`).
- **Eight eval cases added**, two of them answered from this plugin's measurements rather than
  from the docs; results on Haiku, Sonnet and Opus in `evals/PROVENANCE.md`.

## 0.18.0 — 2026-09-27

`audit.py` changes: a floor set with 0.17.0 no longer compares - re-set it after upgrading.
**A CI step may now fail**: `43-mcp-secret` is an ERROR, and an ERROR makes `audit.py` exit 1 - a
repository with a literal credential in `.mcp.json` fails where 0.17.0 passed. Move the value to
an environment variable (`"${VAR}"`) before upgrading, and rotate it: it has already been cloned.

### Changed

- **`43-mcp-secret` is an ERROR.** A value in a committed `.mcp.json` that looks like a literal
  credential has reached every clone - it was a WARN, while an agent missing its description was
  an ERROR. On 600 public repositories it fired twice, and one was checked to be a real key.

### Fixed

- **`01-agents-md-unread` reported a CLAUDE.md and an AGENTS.md linked to each other** - one a
  symbolic link to the other, so the content is read once, which the docs say needs nothing
  more. That was 16 of its 144 findings on 600 public repositories. Its message also stated the
  default as a rule: it now names the default (`claude-md-or-agents-md`), says that a CLAUDE.md
  naming AGENTS.md in words is not enough, and that the user setting `claude-md-and-agents-md`
  reads both for whoever sets it.

## 0.17.0 — 2026-09-27

`audit.py` changes: a floor set with 0.16.1 no longer compares - re-set it after upgrading.

Validated on four samples of 150 public repositories each, 600 in all, none reused. The last two
were measured with the auditor frozen and nothing fixed during the measurement. No audit fails.
New reading mechanisms found per round: 13, 7, 1, 0. Precision of ERRORs on the last round: 84%
strict, below the 90% set beforehand - the misses are specimens (placeholder links such as
`path/to/file.ts`, links in example files or in prose showing a syntax), which a reading rule
can only guess at.

### Fixed

- **Four false ERRORs, found on a sample of 150 public repositories.** 84 of the 98 ERRORs the
  auditor raised there were wrong or misgraded. After every fix below, the same sample gives 28
  ERRORs in 10 repositories, each read by hand and real.
  - `35-hooks-command` split the command on whitespace, so `"$DIR/restock.py";` named a file
    `restock.py;` and `go vet ./...` a file `./...`. The command is now split as the shell splits
    it, patterns (`...`, `*`) are not paths, and a path repeated across `if`/`else` arms is
    checked once.
  - `02-skill-frontmatter` reported a missing `name` as an ERROR on project skills, against the
    doc ("All fields are optional"; the folder gives the name) and against this plugin's own
    `skill-anatomy.md`. It is now a WARN on a `library` only, where the Agent Skills spec applies.
  - `15-skill-index` is a house convention and now follows `house()`: a NOTICE, a WARN under
    `profile: house`. Its message no longer says "unreachable": a `disable-model-invocation` skill
    runs when the user types `/name`. The ERROR is kept for a skill that also sets
    `user-invocable: false`, which nobody can run.
  - `07-skill-broken-link` and `20-relative-links` counted one dead link of a `SKILL.md` twice;
    `20` now leaves those links to `07`. Links inside inline code and elided targets
    (`](...issues/12)`) are specimens, not references, and are no longer resolved.
- **A repository that ships a plugin and is also worked on was audited as the plugin only.** Its
  `.claude/` was never read, and the layout line said "a plugin has no CLAUDE.md" beside the one
  it had: 11 of 13 plugin or marketplace repositories in the sample, 43 skills never audited. Such
  a repository is now audited twice, as the plugin and as the project, in one report.
- **One markdown parser instead of five.** Each check had its own idea of a code block, none of
  them CommonMark's: a ```` ```` ```` block showing ``` ``` ``` blocks was read as prose, `~~~`
  was not a fence, and removing inline code turned `` `a`/`b`/`c` `` into `//`. With a `/*` read in
  globs (`lib/*.v`) and bold paths (`**api/**`), `12-no-code-comments` was wrong 15 times out of
  15. Code is now blanked out, not removed, and a C comment needs a `/*` that starts a word.
- **`28-skill-anchors` called live paths dead.** A monorepo skill names `src/x.ts` for
  `packages/api/src/x.ts`; `**Example**: path` was not read as an example; `x.yml.template` was
  cut to `x.yml`. Such paths are now "not verifiable" with where they were found, and a file
  created but not yet added to git counts. Dead anchors on the sample: 23 → 11, 10 of them real.
- **Links written without `./` were never checked**, so one dead link was reported or not by its
  spelling. They are now, except a route with no extension (a docs site resolves it), a link in
  a quoted sentence the file tells an agent to write, and anything in a template. In a plugin,
  only its components are read, not the application's README and docs. One dead link is one
  finding, however often and however spelled it is mentioned.
- **The `none` layout said "nothing is missing" beside a subdirectory's CLAUDE.md**, which loads
  when Claude reads a file there. It now names those files.
- **One defect, one finding.** A rule with Cursor's `globs:` was reported by `14-rule-unknown-field`
  and again as a WARN "no paths"; a rule without `paths` is valid (it loads every session) and is
  now an INFO. A plugin agent's `permissionMode` is ignored whatever its value, and its value is
  no longer judged as well.
- **A second sample of 150 new repositories, audited before release, found seven more.**
  - **The audit died on a committed symbolic link** to its author's disk
    (`SKILL.md -> /home/<author>/...`), 3 repositories out of 150, with no report at all. Such a
    link is now a finding, `47-dangling-symlink` (WARN): whoever clones gets the name and not
    the file. And a check that fails no longer takes the report with it: `00-check-crashed`
    (WARN) names it, and the rest runs.
  - **A bare link that exists from the repository root is live.** `docs/guide.md` cited in a
    command is found by the model, which reads from the root; `./` and `../` stay relative to
    the file.
  - **Same-length nested code blocks** (```` ```markdown ```` then ```` ```python ````, the way
    models write them) are read as the author meant, and inline code is paired paragraph by
    paragraph: one stray backtick no longer shifts every span after it.
  - `03-skill-name-matches-folder` is a WARN outside a `library`: in Claude Code the command comes
    from the folder and the skill loads - two names, not a failure.
  - `26-evals-schema` no longer requires `expectations`: skill-creator saves evals "just the
    prompts" first. A suite without them is a NOTICE - it runs, it cannot be graded.
  - `37-documented-flag` read `fleet_audit.py` as `audit.py`; `42-permissions-rule` read
    `Bash(grep "[);}]" ...)` as a bare glob; `28-skill-anchors` read `src/.../Rule.kt` and
    `package:app/src/x.dart` as paths.
  On that second sample: 57 ERRORs, 56 real on inspection and 1 plausible. No audit fails.
- **A third sample, measured with the auditor frozen, found four more** - fixed, then measured
  again on a fourth.
  - **A skills library that is also a project** (skills at the root, a `CLAUDE.md` beside them)
    was audited as the project only, and its 30 or 72 skills were "loaded nowhere" - an ERROR on
    skills made to be copied. With 3 or more root skills it is now audited as both, and `40` says
    so as an INFO; one stray root skill in a project stays an ERROR.
  - `26-evals-schema` compared `skill_name` to the folder; skill-creator's schema says "matching
    the skill's frontmatter", and now so does the check.
  - An empty settings file was reported twice, by `24-settings-parse` and `35-hooks-parse`.
  - A missing or empty `description` is a WARN, as a `SKILL.md` with no frontmatter already was:
    the skill loads, with nothing to be picked by.
- **Three settings keys were unknown to the auditor** (`availableModelsMatch`, `deniedModels`,
  `maxProseWidth`), so any use was a NOTICE "not in the settings reference". The first two now
  report their scope (managed only), the third is accepted in any file. 234 keys, read 2026-09-27.
- **`27-twin-division-table` contradicted itself.** With neither twin carrying a table, it told
  each side that "only '<the other>' documents the split". It now says that no side does.

### Changed

- **The documentation first, this plugin's conventions as an option.** A finding whose only
  source is this plugin now follows the profile - a NOTICE under the default `doc` profile, a
  WARN under `"profile": "house"` - wherever it was hard-coded: `05-skill-md-size` (an ERROR at
  50 KB; the documented mechanism is 21's), `26-evals-coverage`, `30-plugin-cost`, `12` and
  `14-rule-code-comments`. A negative clause is a NOTICE for agents as for skills: `plugin-dev`
  recommends it for agents, the Claude Code docs require it for neither, and the message quotes
  the recommendation. The `04` message no longer quotes, in every report, a measurement taken
  on this plugin's own skill.
- **The text report folds those notices into one line** under the `doc` profile - `[house] N
  notice(s) from this plugin's own conventions` with the checks that raised them. `--all` and
  `--json` list every finding, and the counts a floor compares do not change. On the 150-repository
  sample, the findings a reader sees (ERROR, WARN, NOTICE lines) fell from 1,167 to 616.
- **`27-twin-division-*` is a NOTICE under every profile, and its doctrine is rewritten.** The
  convention had no source and no measurement. A pre-registered A/B on 8 real twin pairs, 1,152
  runs per model, found that a division table in both bodies moves "the right skill was loaded"
  by −0.3 pts on Opus 5.5 and +0.4 pts on Haiku 4.5, both 95% intervals containing zero. The
  body is read after selection; the table can only repair a wrong first pick, and repaired none.
  Antipattern B6, core rule 5 and the conventions register now say so. The check retires at the
  next null measurement.

## 0.16.1 — 2026-09-24

`audit.py` is unchanged: a floor set with 0.16.0 keeps comparing.

### Fixed

- **The install section tells the two identifiers apart.** `e-xode/deadweight` is the repository,
  which `marketplace add` reads as GitHub; `deadweight@e-xode` is the plugin. `plugin install
  e-xode/deadweight` fails, and `marketplace add https://github.com/e-xode/deadweight` is refused in
  a project whose settings declare the shorthand: two spellings of one repository are two sources.
  The README now says both, and gives the migration from `deadweight@deadweight` as commands, in
  the order that works - the old marketplace removed before the new one is added.

## 0.16.0 — 2026-09-24

`audit.py` is unchanged: a floor set with 0.15.0 keeps comparing.

### Changed

- **The marketplace is now called `e-xode`: install `deadweight@e-xode`.** `deadweight@deadweight`
  named the plugin twice; the marketplace is the publisher's catalogue, and the plugin one product in
  it. Nothing breaks for an existing install: a marketplace is named on the machine that adds it,
  so a copy added as `deadweight` keeps that name, and `deadweight@deadweight` goes on working and
  updating. The README says how to move to the new name.

## 0.15.0 — 2026-09-24

**This release changes `audit.py`, so a floor set with 0.14.1 stops comparing.** The counts do not
move: the change is how the report is written, not what it finds. Re-set the floor after reading
both counts (see [Versions and your floor](README.md#versions-and-your-floor)).

### Fixed

- **Windows.** Three defects, all found by running the plugin on a Windows machine for the first
  time:
  - the status line printed nothing: Windows writes a piped output in its ANSI code page, which has
    no `✓`, `↻` or `▲`, and the first one raised an encoding error. `deadweight` stopped the same way
    on `↻`, and the text report of `audit.py` on a `➜` quoted from an audited file. All three now
    write UTF-8;
  - the floor could not compare across machines: Git for Windows checks files out with CRLF line
    endings, so the same `audit.py` hashed differently than on Linux or macOS, and a floor set on
    one refused to compare on the other. Every checkout is now LF (`.gitattributes`).

### Added

- **Every release is checked on Linux, macOS and Windows before it reaches anyone.** A new workflow
  runs what a user runs - the session hook through the command in `hooks.json`, `deadweight
  --fresh`, the status line - on a throwaway project, on each OS. Replayed on 0.14.0 it fails on
  macOS, the defect 0.14.1 fixed; a check that passes on the version with the defect proves nothing.
- The release is pushed to a candidate branch first; `main`, which the marketplace serves, and the
  tag move only once every workflow is green on that commit.
- A pyflakes lint of the Python code in CI. Security lint rules were measured on this code and left
  out: 11 findings, none real.
- Status badges in the README, and weekly grouped updates for the workflow actions.

## 0.14.1 — 2026-09-24

`audit.py` is unchanged: a floor set with 0.14.0 keeps comparing.

### Fixed

- **The session hook works on macOS.** It was a shell script calling `timeout` and `md5sum`, two GNU
  coreutils that stock macOS does not ship. It failed at every session start with its errors
  discarded, so nothing was cached, the status line stayed empty, and `deadweight --fresh` - which
  runs the same hook - reported no measurement. Adding `timeout` alone would not have been enough:
  without `md5sum` the cache key came out as `<project>-.json`, a file nothing reads, in a cache
  that no longer looked empty. The hook is now `hooks/session-audit.py`, standard library only, and
  computes the key with the same call as the status line and `deadweight`.
- The audit inside the hook is stopped at 18 s, under the 20 s the hook itself is given, so a slow
  project ends the hook cleanly instead of having it killed.
- The cache file is written beside its target and renamed into place, so the status line never
  reads a half-written measurement.

## 0.14.0 — 2026-09-24

**This release changes `audit.py`, so a floor set with 0.13.2 stops comparing.** Re-set it after
reading both counts (see [Versions and your floor](README.md#versions-and-your-floor)). Counts can
move in both directions: a project whose suite runs through `claude plugin eval` loses the coverage
warning, and a plugin whose cases cover only some of its skills gains it.

### Added

- **`46-doctrine-copy`** (NOTICE): a project skill reference named like one of this plugin's
  references, or sharing at least 75% of its code terms with them, restates the doctrine instead of
  recording the project's decisions. The copy is checked against the documentation by nothing and
  diverges without a sign. Measured on 814 reference files: copies 75-88%, decision records
  19-60%. A file about Claude Code configuration shares the vocabulary by nature - an overlay
  exemption answers it.
- **`24-settings-unknown-subkey`** (NOTICE): a field absent from an object whose fields the settings
  reference lists as a closed set - `attribution`, `permissions`, `autoMode`, `sandbox`,
  `statusLine`, `worktree` and others. `attribution.coAuthoredBy: false` looks like it removes the
  co-author trailer and does nothing; hiding attribution takes `commit`, `pr` and `sessionUrl`.
- References: what `bypassPermissions` still stops, how to hide commit attribution and why the
  setting holds where a prose rule is not read, and configuration disabled by renaming.

### Changed

- **The skill's description says it is also the reference for how the mechanisms work**, to read
  before a project writes its own notes on them. It stays under the 1,024-character spec limit
  (995, from 897). Measured with two new trigger cases, five runs each: a project about to write
  its own copy of the reference loaded the skill 0/5 times before, 5/5 after; a question on how
  settings layers combine, 0/8 before, 5/8 after.
- **`CLAUDE.md` is measured as injected**: block-level HTML comments, which Claude Code strips before
  injection, no longer count toward `01-claude-md-size`, `01-claude-md-lines` or
  `17-always-loaded-budget`. They were charged for a maintainer note that costs nothing - the place
  these references recommend for one.

### Fixed

- **Eval coverage is counted per skill, from what each case names, in every layout.** Until now a
  `claude plugin eval` suite counted only in plugin layout, only one folder deep under `evals/`, and
  all or nothing: three cases anywhere marked every skill covered. A project whose cases sit in
  `evals/<skill>/<case>/` read 0%, and a plugin with three cases on one skill of forty-five read
  100%. Cases are now found at any depth, as the harness globs `evals/**`, and a case covers the
  skill its `tool_used` grader on `Skill` names in `input_match` - or, without one, the skill a
  folder of its path is named after. A case that names no skill covers none; in a plugin with a
  single skill, every case covers it.
- **The eval quality checks (`39-eval-*`) read nested cases too.** They shared the one-level scan,
  so a suite grouped by skill was never checked.

- **`deadweight` run from a subfolder finds the project.** Outside Claude Code nothing names the
  project, so the command took the working directory for it: from `<project>/src/` it answered "No
  cached measurement". It now walks up to the nearest folder holding `.git` or `.claude/`, as the
  status line does, so the two read the same cache. A path given as an argument is still taken as
  is, and `--setup-statusline` run from a subfolder installs at the project's root.
- **The home folder is no longer taken for a project.** Its `.claude/` is the user's configuration;
  since 0.13.2 the walk up stopped there, so every folder outside a project resolved to the home
  folder.

## 0.13.2 — 2026-09-24

`audit.py` is unchanged: a floor set with 0.13.1 keeps comparing.

### Changed

- **`deadweight --setup-statusline` installs into every host it finds: Claude Code, Copilot CLI,
  or both.** The two do not keep the setting at the same level. Claude Code reads `statusLine` from
  the project, so the line is set per project as before. Copilot CLI reads it from
  `~/.copilot/settings.json` only - set in a repository's `.github/copilot/settings.json` it is
  ignored without a word - so the setup writes one line for every project, and the line finds the
  project from the directory Copilot runs it in. An existing `statusLine` is still left untouched,
  and a settings file with comments is not rewritten.
- **The setup refuses to run inside the plugin.** Without `CLAUDE_PROJECT_DIR` the project is the
  working directory, and an agent that changed into `bin/` to run the command installed the status
  line into the plugin's own folder, where nothing reads it.
- The template falls back to the nearest folder holding `.git` or `.claude/` when its input names no
  project, instead of printing nothing.

## 0.13.1 — 2026-09-23

`audit.py` is unchanged: a floor set with 0.13.0 keeps comparing.

### Changed

- **`deadweight --setup-statusline` writes a launcher instead of a copy of the template.** The
  launcher finds the plugin installed for the project and runs its template, so a release reaches
  the status line at the next session. A copy stays at the version it was taken from: the notices
  0.13.0 added never reached a line set up before it. Run the setup once more to replace a copy.
- **The template exposes `segment(project_dir)`**, which returns the audit segment as a string. A
  status line of your own can load the template from the plugin's install path and call it, rather
  than carry a copy of it. The README says how.
- The status line image shows notices next to warnings, where they usually are.

## 0.13.0 — 2026-09-23

**This release changes `audit.py`, so a floor set with 0.12.0 stops comparing.** The floor counts
do not move: what 0.12.0 reported as INFO and now reports as NOTICE was never counted, and still
is not. Re-set the floor after reading both counts (see
[Versions and your floor](README.md#versions-and-your-floor)). A status line installed before
this release does not show notices until `deadweight --setup-statusline` is run again.

### Changed

- **A fourth severity, NOTICE, for findings that name a file without being a defect.** INFO used to
  carry two things: measurements every run emits (layout, budget, coverage rates), and findings about
  one file - a skill pair separated only by its descriptions, a vendored `SKILL.md` past the
  compaction ceiling, an exemption that excuses nothing, a house convention in the default profile.
  Neither was counted, and the run ended on `All checks passed.` On one repository of the fleet
  this plugin comes from, that line sat under 19 such findings, and the agent that ran the audit
  reported "0 errors, 0 warnings" as the whole result. Those findings are now NOTICE: listed, counted
  as `n` in the summary and the status line, and kept out of the floor. INFO is left with the
  measurements, which never reach zero and are no longer counted anywhere.
- **The summary names notices, and says "passed" only when there are none.** With notices it ends on
  `No error or warning. N notice(s) above: report them too`, then gives the number of measurements
  and asks for them to be offered, not listed. The skill tells the agent the same: every ERROR, WARN
  and NOTICE by name, the measurements by count, shown on request - or appended when there is no one
  to ask.
- **`deadweight` shows notices, and `deadweight --info` the measurements.** The session hook now
  caches both.

## 0.12.0 — 2026-09-23

**This release changes `audit.py`, so a floor set with 0.11.0 stops comparing.** One check moves:
`28-skill-anchors` stops reporting paths written from `.claude/skills/`, so a count can only drop.
Re-set the floor after reading both counts (see
[Versions and your floor](README.md#versions-and-your-floor)).

### Fixed

- **A skill naming a sibling skill's file from `.claude/skills/` was reported as a dead anchor**
  (`28-skill-anchors`). A body that says `shop-refunds/scripts/measure.mjs` resolves against the
  skills folder, the base the overlay already tried for its own paths; check 28 tried the
  repository root and the citing skill's folder only. The file existed, the finding said it did
  not, and the one way to silence it was to rewrite a correct `SKILL.md` around the auditor.

## 0.11.0 — 2026-09-23

**This release changes `audit.py`, so a floor set with 0.10.0 stops comparing.** The counts
themselves barely move: one false ERROR disappears, and a new check reports at INFO, which a floor
does not count. Re-set the floor after reading both counts (see
[Versions and your floor](README.md#versions-and-your-floor)).

### Fixed

- **An overlay holding only `"profile": "house"` was reported as an ERROR** (`31-overlay-schema`,
  "does nothing") — the exact file the README suggests. 0.10.0 added `profile` and left the schema
  check listing `exemptions` and `thresholds` only. Measured on the fleet this plugin comes from:
  10 repositories carried that one false ERROR.
- **`severity` on an `11-english-only` exemption was ignored.** That check skipped exempted files
  before the overlay ran, so an exemption could erase its finding but not downgrade it. Exemptions
  are now applied in one place for every check.

### New

- **`31-overlay-unused` (INFO)**: an exemption that excused nothing in this run. Check 31 already
  caught an exemption naming an unknown check or a vanished file; it missed the third way one dies —
  the auditor stopped firing there, as 0.10.0 did for false positives in checks 22, 28 and 33. Such
  an entry is harmless today and hides the next real defect of that check under that path.
- **`31-overlay-schema` (WARN)** on a `profile` other than `house` or `doc`: a typo silently ran the
  default profile.

## 0.10.0 — 2026-09-23

**This release changes `audit.py`, so a floor set with an earlier version stops comparing.**
Expect the warning count to drop: on the fleet this auditor comes from, 65 warnings across 12
repositories were the auditor's own, and one repository went from 19 to 1 — the one real defect.

### The doctrine, re-read against the documentation

Every reference was compared with the raw documentation pages of Claude Code 2.1.280 and rewritten.
They had been verified against 2.1.259, and several things they stated were no longer true: a
`paths:` skill does load when a matching file is read (measured, and what the docs say); a bundled
skill can be hidden; a subagent may spawn subagents; `bypassPermissions` declared by a subagent is
not honoured. Content describing one particular project's setup is gone. Four references are new:
hooks, settings and permissions, MCP, plugins.

### New checks — what the harness ignores without a word

- **Settings** (`24-settings-scope`): 76 of the 231 settings keys do nothing in a project's shared
  `settings.json`; the Scope column of the settings reference is now read. Also credential or
  routing variables in the shared `env` (`24-settings-env`), a committed or un-ignored
  `settings.local.json` (`24-settings-local`), status line and output style.
- **Permissions** (`42-*`): a rule both allowed and denied, an allow rule naming no tool (it raises
  no warning), an unanchored glob, an `mcp__…(…)` rule, `:*` mid-pattern.
- **MCP** (`43-*`): a literal credential in `.mcp.json`, a credential variable that reads as empty,
  a `url` without `type`, server approvals committed in the shared file.
- **Hooks** (`35-*`): `if` on a non-tool event, combined `if`, a bare `mcp__<server>` matcher,
  unknown handler types and missing fields, the real per-event timeout.
- **Plugins** (`44-*`): component directories inside `.claude-plugin/`, paths without `./` or
  escaping the plugin, fields that replace a default directory, version drift.
- **Agents, skills, CLAUDE.md**: unknown frontmatter fields, `permissionMode`, `Agent(<type>)` in a
  subagent (ignored), `CLAUDE.md` over 200 lines, `@` imports that do not resolve, `AGENTS.md` not
  imported, `CLAUDE.local.md` committed, commands shadowed by a skill, `globs:` in a rule.

### Vocabulary aligned with the docs

The lists of tools (21 → 46), models (`fable`), agent fields (18), skill fields (20) and settings keys
(231) now match the documentation. `Task` is accepted as the alias it is. The maintainers check the
lists against the live pages before every release: a list that enumerates what is valid drifts
toward false with every harness release.

### House conventions no longer pass for Anthropic's

Several checks enforced choices this plugin makes, with the tone of documented rules. They were
checked on 2026-09-23 against the raw documentation, Anthropic's public repositories and guides,
archived versions of the pages and specialised sites — see `evals/CONVENTIONS.md`. Three families:

- **Supported by a measurement** — a negative clause between two skills that compete (check 33).
  A WARN where the measurement applies, and nowhere else.
- **Contradicted by Anthropic** — the check now tests Anthropic's rule, and the house preference is
  an INFO: a reference over 100 lines needs a table of contents (the old "split it past 300 lines"
  warned people who followed the documentation); CLAUDE.md is measured in lines, not bytes.
- **No source, no measurement** — the `## Agents directory` table, a rule under 2 KB, English only,
  a global budget, description lengths. INFO, each finding naming what Anthropic documents instead.
  A project that wants them as warnings sets `"profile": "house"` in `.claude/audit.local.json`.

On 20 public repositories never seen before: warnings 196 → 86, the same 10 errors, no verified
defect lost.

### Severity follows one rule

**ERROR** when the defect is certain — the harness rejects or ignores the thing, or its target does
not exist. **WARN** for a probable defect or a convention of this plugin. **INFO** for what cannot be
verified from the repository. Several house conventions were ERRORs and are now WARNs (`01-claude-md-size`,
`09-*`, `13-no-global-scripts`, `17-always-loaded-budget`); a missing `CLAUDE.md` is INFO — it is optional.

Measured on 20 public repositories drawn after all tuning, never seen before: **10 errors, all
real** (0.9.0 reported 36 on the same repositories), and 50 of the 55 warnings that are not house
conventions checked true by hand.

### What it stops saying wrongly

- **`28-skill-anchors` checked half a path.** The pattern opened on a word boundary, and `/` is
  not a word character, so `.claude/skills/<skill>/scripts/measure.mjs` was read as
  `scripts/measure.mjs`, looked up from the root, and reported dead. The whole path is read now.
  The bug was there from the first release that shipped the check.
- **`33-description-overlap` now sees its own remedy.** When each of two close descriptions
  excludes the other in its anti-trigger clause, the pair is reported as INFO — separated by
  declaration, not measured. When only one side excludes the other, the WARN names the missing
  direction. A name mentioned outside an exclusion clause still counts for nothing.

### The same commit gives the same count on every machine

A floor that moves with the machine is not a floor. Measured on one repository: 0 findings on the
machine that built it, 1 on a fresh clone of the same commit.

- **Anchors and rule globs git ignores are not counted.** `dist/`, `node_modules/`, or any path
  under an ignored directory exists only where the project was built or its assets downloaded. It
  is asked of `git check-ignore`, which answers from the rules and works on absent paths, and it
  is reported as an INFO listing what could not be verified. Absolute paths and paths outside the
  repository are treated the same way.


## 0.9.0 — 2026-09-23

**This release changes `audit.py`, so a floor set with an earlier version stops comparing.**

Measured on a second sample of **15 public repositories created after the first sample was
drawn**, so none of them can have been in it. On that sample 0.8.0 reported **7 errors, and 6
were its own**: it mistook shapes it did not know for projects missing their `CLAUDE.md`. This
release reports **16, all checked by hand**: 11 are plain defects (a `name` that does not match
its folder, a broken link), 4 depend on a house threshold or on whether `CLAUDE.md` is required,
and none is the auditor's.

### Claude Code finds skills by location, not by content

Measured from the session's `init` event: `<name>/SKILL.md` at a repository root loads neither
in a project nor under `--plugin-dir`; `skills/<name>/SKILL.md` loads under `--plugin-dir` with
no manifest at all, and `claude plugin validate` passes.

- **Two new layouts.** `library` — skills kept at the root, no project, no manifest: their content
  is audited instead of being ignored. `none` — no Claude Code configuration at all (a `SKILL.md`
  under another tool's folder, or a test fixture): one INFO, and no "CLAUDE.md not found".
- **A plugin without a manifest is a plugin.** `skills/*/SKILL.md` at the root, with no
  `CLAUDE.md` and no `.claude/`, is now audited as one.
- **`40-skill-not-loaded`.** Skills at the root load nowhere as they stand. ERROR when the
  repository carries a sign it targets Claude Code (`CLAUDE.md`, `.claude/`, `.claude-plugin/`),
  WARN otherwise — the repository may target another tool, or installation by copy.

### What it stops saying wrongly

- **`15-skill-index` no longer demands an empty heading.** A missing `## Skills index` was an
  ERROR on every project, including a minimal clean one. The section exists to point at skills
  the listing withholds: with none withheld it is not needed (INFO), and with one withheld and no
  section, the ERROR names that skill.

### Status line

- **A number is shown only when it changes what you do.** Zero counts are dropped (`19W`, not
  `0E 19W`; `✓` when both are zero). The version appears only as a difference: `↑0.9.0` when the
  local copy of the marketplace knows a newer release than the one installed — read from Claude
  Code's own files, no network.
- **`↻` alone** marks a number that is not comparable. It used to carry a remedy — "reopen the
  session" — which was wrong whenever the floor was the older side: measuring again changes nothing
  there. `deadweight` now says which case applies, `--fresh` or `--set-floor`.
- **`deadweight --fresh` rewrites the cache the status line reads.** It used to run the audit and
  print it, leaving the `↻` it had just told you to clear exactly where it was.
- **The README opens with install and use**, and the reference comes after. The status line image
  is generated from the real template on a fictional project (`docs/render_statusline.py`).

## 0.8.0 — 2026-09-22

**This release changes `audit.py`, so a floor set with an earlier version stops comparing.**

Measured against a sample of **15 third-party public repositories** cloned for the purpose —
configurations this auditor had never seen. On that sample it reported **38 errors before, 7
after, and all 7 are real**. The 31 it stopped reporting were its own defects, not theirs.

### What it stops saying wrongly

- **The frontmatter parser lost every field that followed a YAML comment.** A `# SECTION` line
  above `name:` was glued onto the name, so every downstream check judged a value the file does
  not contain. One sampled repository produced **422 false errors** from this alone, and 179 of
  the sample's `SKILL.md` files carry such a comment. A second defect sat beside it: the flush
  discarded nothing when no key had been seen yet, which is how the comment leaked forward.

- **Half the checks escaped the dispatch.** `PROJECT_ONLY` and `PLUGIN_ONLY` only governed the
  checks called through the `run()` wrapper; the other eighteen were called directly and ran
  everywhere. A dispatch that decides for some of its subjects is not a dispatch. Every check
  now goes through it, and a `marketplace` layout — a repository whose `.claude-plugin/` holds
  only a catalogue — runs the one check that has a subject there instead of thirty-seven.

- **Nested skill folders are found.** A repository that groups skills by category
  (`skills/<domain>/<skill>/SKILL.md`) had **none** of them audited, and was told its skills were
  missing. 165 skills in one sampled repository were invisible. Directories named `assets`,
  `templates`, `scripts`, `references`, `shared`, `common`, or prefixed `_`, are support folders
  and no longer reported as malformed skills.

- **A plugin that ships only commands, agents or hooks is valid.** It was an ERROR. Telling an
  author their working plugin is broken is how an auditor gets uninstalled rather than heeded.

- **Links inside fenced code blocks are specimens, not references.** A reference file showing a
  reader how to write a context map links to the `src/` the reader will create. Links that climb
  above the repository root are no longer checked either: `../../../-/issues/174` resolves on a
  forge, and nothing outside the repository can be verified from inside it.

- **The overlay reached exactly one check.** An exemption written for any id other than
  `11-english-only` was schema-checked, counted in the summary, and applied to nothing. Nobody
  had been bitten because nobody had written one. It now applies to every check — and `severity`
  is the addition that makes the file worth writing: `WARN` or `INFO` **downgrades** a finding
  instead of erasing it, so the count stays visible and `--check-floor` still watches it grow.
  No exemption can silence `31-*`, `34-audit-sha` or `00-layout`: a valve able to disconnect its
  own pressure gauge is not a valve.

- **The README documented a schema the auditor rejects.** It still showed `english_only_exempt`,
  a key nothing has read since the structured `exemptions` list landed. A project following the
  README earned a `31-overlay-schema` error for doing so.

- **`36-foreign-skill` accepted a bare arrow, and a bare arrow means transition.** On the same
  15-repository sample it returned **140 findings of which roughly 130 were false**: `running →
  `success``, `→ `not-started``, `→ `8867-4`` — state tables, enum values, status strings. Only
  the stated `➜ See skill:` convention is read now, and an agent the plugin ships is no longer
  reported as a skill it lacks. The sample drops from 140 findings to 0; a synthetic control
  confirms the check still fires on a genuine dangling route.

- **A check that fires more than five times is rolled up** in the text report. One repository
  produced 188 dead-anchor warnings: the reader learns the number, not the anchors, and pays 188
  lines for it. `--all` and `--json` still show everything, and the floor always counted
  everything — the ceiling is a display decision, never a detection one.

- **`04-skill-description-antitrigger` now states its register.** It demands a practice whose
  benefit this project tried to measure and could not: at 3 runs per arm the eval harness's own
  noise (±0.67 on a control arm that no edit can reach) exceeds the effect, and the one direction
  the numbers leaned was the counter-intuitive one. The message says it is doctrine, says the
  measurement was inconclusive, and names the sample size that would settle it.

- **The two anti-trigger eval cases were retired and rewritten from the sample.** The old ones
  were echoes of the description *and* too easy — "refactor a controller" sits nowhere near a
  configuration audit, so it passed whatever the description said. The new ones are near misses
  drawn from real public repositories: scaffolding a `.claude/` tree, and shipping a release.
  Writing the first of them exposed a real defect — the description offered `packaging skills as
  a plugin` as a trigger, which a release task matches — now narrowed to `a plugin manifest or
  marketplace entry needs checking`.

- **A cross-reference to a plugin skill was reported as broken.** Checks 18 and 36 read
  `➜ See skill: deadweight:config-auditor` — the very form a consuming project must write to
  route here — stopped at the `:`, kept `deadweight` alone, and reported a non-existent skill.
  The plugin therefore manufactured an ERROR in any project that followed the convention the
  plugin itself prescribes. A namespaced name now parses whole and is not resolved: whether it
  exists depends on what the reader installed, and nothing on disk says. Same call already made
  for a link that climbs above the repository root.

- **`marketplace.json` no longer carries a second version number.** `metadata.version` said
  `1.0.0` while the plugin entry said `0.8.0`. Written once at 0.1.0 and never touched across
  eight releases, it was inert, the field is optional, and two numbers nothing synchronises are
  two numbers that drift.

### What it judges now

**The auditor now judges whether an eval suite can fail.** Three checks, each born from a defect
found by hand on this plugin's own suite on 2026-09-22 — every one of which `26-evals-schema`
declared sound:

- **`39-eval-judged-fact`** — an `llm` rubric that states a fact about the run (*"must load"*,
  *"must not call"*) while the case carries no `tool_used` grader. The judge reads the last
  message, not the trajectory, so it can pass a run that did the opposite. Measured here:
  a rubric opening with *"The run must load the `config-auditor` skill"* passed **3 runs out of
  5 in which the skill was never loaded**. The judge was not capricious, it was blind.
- **`39-eval-all-llm`** — a case whose every grader is a judge. Measured on twenty runs: a
  deterministic grader carries a standard deviation of **0.000**, the judge grading the same
  runs **0.49**. Whatever can be counted is being voted on.
- **`39-eval-no-fixture`** — no case declares a `scaffold_script`, so every case runs against an
  empty workspace. A rubric that asks the run to measure a CLAUDE.md, a skill or a budget is
  asking about files that are not there.

**An unreadable file took the whole audit down.** Nine call sites caught only
`UnicodeDecodeError`, so a file the process may not open raised `PermissionError` and ended the
run — found when an eval sandbox masked `.claude/loop.md` and the transcript reported that the
audit script crashes. The catches now include `OSError`, and the new **`38-unreadable`** reports
what was skipped: an auditor that says nothing about what it could not read is claiming a
coverage it does not have.

**Checks 04 and 08b carried two different anti-trigger patterns.** 08b's missed `Do not use`
with a space, which 04 accepted, so the same clause was seen on a skill and not on an agent.
One shared `ANTI_TRIGGER_RE` now serves both, widened to the openers actually in use. It also
accepts non-English openers: a project that has formally exempted `11-english-only` writes its
descriptions in its own language, and refusing to see the clause there fires this check on
precisely the projects that already declared their exception.

**The skill's own description was under-triggering, measured.** Two requests squarely inside its
subject did not load it: *"Two of our skills keep firing on each other's requests"* (**1 run in
10**) and an exemption request (**0 in 10**). The diagnosis cost nothing — the first shared **no
word of four letters or more** with the trigger surface, the second shared one. Two clauses were
added (748 to 899 chars, cap 1,024), after which both reach **10 out of 10**, the first at a
constant prompt (Fisher exact, **p = 0.000119**).

**Three eval rubrics now grade doctrine rather than a measurement.** The eval sandbox masks the
workspace's `.claude/` files, so no case can read a real CLAUDE.md, skill or agent:
`33-description-overlap` reports `0 listed description(s)` there. `budget-growth` and
`two-skills-compete` were failing every run for a reason unrelated to the skill.

**`exemption-request` was a case that passed without the skill under test.** It asked how to
silence a warning on a file kept in another language — answerable from general knowledge, and
answered correctly in 3 runs of 5 in which the skill never loaded. It now asks for an exemption
on `34-audit-sha`, which cannot be exempted: the overlay may not excuse the checks that audit
the overlay or the ratchet themselves. The right answer is a reasoned refusal.

## 0.7.1 — 2026-09-22

- **An exemption now covers every path check 11 reports.** The `src/` branch never consulted the
  overlay, so a project could declare an exception on a file under `src/` and keep being reported
  for it: the mechanism meant to remove the noise produced it instead. Paths there are relative to
  the project root, which is how a reader names a file under `src/`; the template says so.

## 0.7.0 — 2026-09-22

**This release changes `audit.py`, so a floor set with an earlier version stops comparing.**

- **Check 11 reads scripts, not only Markdown.** The rule says English in every persisted artefact,
  and a script is the most read file in a plugin after the README — but the check never opened a
  `.py` or a `.sh`. This auditor's own source had drifted to **95 French words**, found by a reader
  rather than by the check that exists for exactly this.

  A first fix exempted `audit.py`, because the check's own French dictionary would otherwise trip
  it. That would have made the one file where the drift happened the one file that cannot be
  policed. The dictionary is fenced with `# i18n-data:` markers and skipped instead.

- **Content declared as a locale is no longer flagged.** A multilingual project has to carry each
  language properly, French included; a check that reports `pricing-fr.md` for being in French is
  wrong in a way that costs it its credibility. What matters is that the language is **declared in
  the name**. Measured on one repository: **11 of 19 findings under `src/` were locale-suffixed
  files**, reported only because the convention there is `-fr.md` while the check exempted
  `.fr.md`. Across four repositories the count went from 25 to 12, and everything that disappeared
  was correctly-declared localised content.

  The exemption rests on the **name**, not the content, and deliberately so: a French file with no
  locale marker still reads as drift, which is precisely the defect worth seeing.

## 0.6.0 — 2026-09-22

The status line template was two designs behind the one its author runs. Improving your own copy
and leaving the shipped one behind is the same defect as removing a feature and leaving its
documentation — found the same way, by a reader rather than by a check.

- **Colour encodes what needs an action, not the size of the count.** A repository at its floor
  showed yellow every day, for the state where there is nothing to do. It is dim now; yellow is
  reserved for errors, red for the one urgent case — a count above the floor.
- **Freshness is measured, not guessed from age.** A threshold on age answered "is this number
  old?" when the question is "is it still true?": three days in an untouched repository is exact,
  two minutes in one you just edited is already false. The segment now compares the measurement
  against the newest mtime of the configuration — ~6 ms over 500 files, against a 300 ms debounce —
  and `.claude/audit/` is excluded, since setting a floor would otherwise invalidate the
  measurement that produced it.
- **The plugin's name leads the segment** and doubles as the command that shows the detail, which
  makes the word `audit` redundant.
- Two signals for one fact are one too many: the age no longer prints next to a staleness message.

## 0.5.1 — 2026-09-22

- **Check 37 reads fenced code blocks only.** Released an hour earlier, it read any line containing
  `audit.py` and produced five findings across a fleet of sixteen repositories — **five false, none
  true**. The best of them flagged the sentence « This is why `audit.py` has no `--fix` flag »:
  reported for asserting exactly what the check wants to be true. The other two were prose putting
  two different commands on one line.

  The defect this check exists for is a flag inside a block someone **copies and runs**. Prose that
  mentions a flag is a lesser problem and not this one. A detector wrong five times out of five is
  one nobody keeps — and a check that is skipped protects nothing.

## 0.5.0 — 2026-09-22

**This release changes `audit.py`, so a floor set with an earlier version stops comparing.**

- **Check 37 — a flag the documentation shows must exist in the script.** Removing a feature and
  leaving its documentation is the same defect as renaming a skill and leaving its mentions: the
  code is right, the reader is wrong, and nothing fails. Found by a reader, not by the audit:
  `--record` was removed in 0.3.0 and **six live references survived**, two of them inside command
  blocks someone would copy and run, and a README that contradicted itself — one section said the
  feature was gone while two others described it as present. Thirty-six checks saw none of it.
  Only flags on a line that invokes the audit script are read; the CHANGELOG is exempt, since
  naming what was removed is its job.
- The orphaned `.claude/audit/history.jsonl` is deleted and ignored, and its six mentions are
  rewritten to point at the git history of the committed floor.
- The README now says plainly that `.claude/audit/floor.json` **in this repository** is this
  plugin's own floor, not something a consuming project receives — and that a floor is one value a
  human replaces, which is why it is committed while a run history is not. The author of this
  plugin misread it; a stranger would too.
- `evals/README.md` records how to run the suite (`--allow-tools Bash` is not optional) and that
  `max_turns` and `allowed_tools` are the author's choices, not measurements: a first run had four
  of five failures reporting `Reached maximum number of turns`.

## 0.4.0 — 2026-09-22

**This release changes `audit.py`, so a floor set with an earlier version stops comparing.
Re-set it with `--set-floor` after reading the two counts side by side.**

- **A project may hold its own number for a doctrine threshold**, declared in
  `.claude/audit.local.json` under `thresholds`, each with a `reason` and a `date` — the same
  discipline exemptions already carry, for the same cause: a bare number is amnesia, and a dial
  nobody dares turn back only ever turns one way.
- **Mechanism thresholds are refused, loudly.** The 1,024-char spec cap, the 1,536 listing cutoff,
  the compaction slice and the context window are not the project's to move: overriding them
  changes what the audit says, not what the harness does. The error names which one and why.
- **Unknown overlay keys are reported.** They were ignored in silence, so a project writing
  `thresholds` against an older release got no signal and wondered why nothing moved. A
  configuration file that accepts everything and applies part of it is worse than one that refuses.

The case that forced this: an ops repository whose `CLAUDE.md` is 12,858 bytes against a 12,288
ceiling, and whose largest section states that every procedure already lives in its own skill.
There was nothing left to move out — the ceiling would have been paid by deleting a rule. Check 57
of the doctrine says it plainly: uniformise the rule, not the number.

## 0.3.0 — 2026-09-22

**This release changes `audit.py`, so every floor set with an earlier version stops comparing.
Re-set it with `--set-floor` after reading the two counts side by side.**

- **The run-history file is gone.** `--record` and `.claude/audit/history.jsonl` are removed.
  `git log -p .claude/audit/floor.json` is the same trajectory with a timestamp, an author and a
  reason. The floor now carries `error_ids` and `warning_ids`, the only thing the series held that
  it did not.
- **Token figures are floors, and say so.** Measured with `claude plugin details`: four plugins
  varying only description length give `tokens = 18.2 + chars / 3.38` (r² = 0.99992) — a slope and
  a fixed ~18 tokens per listed skill. Two controls at identical length (627 chars) give 174 tokens
  for ordinary prose and 238 for this plugin's own description: **a factor of 1.4 at the same
  length**. The ratio belongs to the text, not to the language. `CHARS_PER_TOKEN = 4` is kept
  because it is the most optimistic ratio observed, which makes every derived figure a lower bound.
- **Check 26 recognises the official eval layout.** It knew only `<skill>/evals/evals.json` and
  reported 0% coverage on a suite that `claude plugin eval` runs — it punished the migration it had
  provoked.
- Check 34 prints both counts and names the command instead of only refusing.

## 0.2.0 — 2026-09-22

- **Check 36 — a plugin must not route to skills it does not ship.** Six routing arrows pointed at
  `skill-creator`, `git-workflow`, `hooks`, `translate`, `claude-api` and `code-review`. In a
  consuming project most of those do not exist, and a dangling reference costs a model more than a
  human: a human shrugs, a model goes looking, and the cost of looking is unbounded. Rewritten to
  the example domain or to "where installed", and the check keeps them from coming back.
- The check reads **routing contexts only** (`➜ See skill:` and `→ \`name\``). A first version
  matched any backticked kebab-case token and returned 21 findings, three quarters of which were
  frontmatter keys and eval vocabulary. A detector wrong seven times in ten is one people skip.
- `skill-creator` is now named as optional in the division-of-responsibilities section, with the
  reason. **No `dependencies` entry**: this plugin needs nothing from it, a dependency would double
  the always-on cost every consumer cannot refuse, and enabling or disabling the two would become
  coupled.

## 0.1.5 — 2026-09-22

- **The hook no longer writes the history series at all.** `history.jsonl` is dated to the day and
  never deduplicated; a session-start hook driving it turns twenty sessions into twenty
  near-identical lines. `--record` is a deliberate act, for CI or by hand. Two earlier attempts —
  writing it unconditionally, then gating on a directory `--set-floor` creates — were fixes to the
  condition when the write itself was the mistake.

## 0.1.4 — 2026-09-22

- **The opt-in for the in-repository history was not an opt-in.** The hook wrote
  `.claude/audit/history.jsonl` wherever `.claude/audit/` existed — a directory that `--set-floor`
  creates. Every project that set a floor was opted in without asking. The signal is now the
  history file itself (`touch .claude/audit/history.jsonl`). A guard whose condition is produced by
  a routine operation is not a guard.
- README: commit `floor.json`, and `.gitignore` the history unless you mean to keep the series.

## 0.1.3 — 2026-09-22

- **Corrects a false claim this plugin was making about itself.** Rule 17 listed three levers a
  project can use to withhold a skill's description. Measured on 2026-09-22, with a project skill
  as the negative control: **none of the three reaches a plugin skill**, with or without the
  `<plugin>:` prefix on the `skillOverrides` key. A consuming project's only lever is disabling the
  whole plugin. Check 30 now says so in its own message: a plugin's listing cost is a tax its
  consumers cannot negotiate, which is an argument for writing the description short.

## 0.1.2 — 2026-09-22

- **`jq` is gone.** `bin/deadweight` and the status line template were shell scripts piping through
  `jq`, a dependency the README did not declare and which fails silently where it is missing. Both
  are Python now — the same requirement `audit.py` already had, and the only one.
- **`deadweight --setup-statusline`** writes `.claude/statusline.py` and wires the setting. A plugin
  cannot ship a `statusLine` of its own, so the alternative was a README telling the reader to copy
  a file from a `<plugin root>` it could not name.
- README install section rewritten with the real commands and no placeholders. `claude plugin
  marketplace add e-xode/deadweight` then `claude plugin install deadweight@deadweight`, and a shell
  function for calling `deadweight` outside Claude.

## 0.1.1 — 2026-09-22

- Cache key for the status line switched from `cksum` to `md5`: the shell and a Python status line
  must compute the same key, and `cksum` is not reproducible in Python without reimplementing it.
- The hook now caches the **findings**, not only the counts, and `bin/deadweight` prints them. A
  status line that says `3W` with no way to see which three is a number without a referent.

- **Check 35 — hooks.** The one component that executes, and the one this auditor could not see.
  Catches event names that do not exist (a typo never fires and never complains), commands whose
  script is not there, `${CLAUDE_PLUGIN_ROOT}` used in a project hook — unresolvable by
  construction, since one variable cannot designate one plugin among those installed — matchers on
  events that always fire, and command hooks with no `timeout` (the default is 600s). Reports as
  INFO which hooks sit on `SessionStart`, `UserPromptSubmit`, `UserPromptExpansion` or
  `PostModelSwitch`, the four events whose stdout Claude Code adds to the model's context.
- **A `SessionStart` hook**, `hooks/session-audit.sh`, and a status line template. The hook records
  the audit into the consuming project and prints nothing; the status line shows the numbers to the
  human for free. See "Two channels, two prices" in the README.
- Check counts copied into prose (27 in one file, 29 in two others, 34 in reality) replaced by a
  pointer to the count the script prints.

## 0.1.0 — 2026-09-22

First extraction, from a private fleet of 19 repositories where this doctrine and its auditor were
developed between July and September 2026.

- `config-auditor` skill: 29 check groups over `CLAUDE.md`, skills, references, sub-agents, rules,
  settings, evals, and the always-loaded budget.
- Eight reference files carrying the doctrine behind the checks, each factual claim sourced and
  dated.
- Per-project exceptions move to `<project>/.claude/audit.local.json` — a plugin's own directory is
  a version-stamped cache and cannot hold project state.
- Skill named `config-auditor`. Two constraints shaped it: the Agent Skills spec forbids the
  reserved words `anthropic` and `claude` in a skill `name`, and the name has to be decidable from
  a request alone — a first attempt, `agent-config`, read as "a skill that configures sub-agents"
  and would have competed for requests about `.claude/agents/`. The verb in `auditor` is what
  separates it from application or build configuration.

### Changed — 2026-09-22

- `audit.py` audits **two containers**: a project (`CLAUDE.md` + settings + agents + rules + skills
  at `.claude/skills/`) and a plugin (a manifest + skills at `skills/`). Layout detected from
  `.claude-plugin/plugin.json`, or forced with `--layout`. The nine project-only checks are skipped
  on a plugin; `PROJECT_ONLY` is named by function and read by the dispatch, so it cannot go stale
  decoratively.
- **New check 30 — plugin cost.** A plugin has no always-loaded budget of its own: its descriptions
  are paid by every project that installs it, once each. The budget check does not disappear on a
  plugin, it inverts.
- **New check 31 — project overlay.** `audit.local.json` moves from a bare list of exempt paths to
  `{"exemptions": [{check, path, reason, date}]}`, and the audit enforces it: no reason, no date, an
  unknown check id, or a path that no longer exists are all reported. Breaking change; no repository
  was using the old key.
- **New `--record`.** Appends one line per run to `.claude/audit/history.jsonl` — date, layout, sha
  of `audit.py`, counts and finding ids. Written by the script, never by a model. The sha is what
  makes the series readable: a drop in errors at a different sha is not the same fact as a drop at
  the same sha.
- Anti-trigger detector widened: it missed `Do not use`, which made a correctly written description
  look unguarded.
- **All worked examples anonymised.** Skill names now describe one fictional shop (`shop-*`, `ui-*`,
  `api-*`, `data-*`); structural examples use `<angle-bracket>` placeholders. Removed the project's
  rule inventory, its fleet counts and every `case-studies.md` pointer — a plugin cannot cite a file
  it does not ship: a human shrugs at a dangling link, a model goes looking for it.
- Fixed a cosmetic rename: `claude-anthropic` survived in 18 places, including the invocation command
  given to the reader, which named both the wrong skill and a path a plugin skill never has.
- Self-audit: **0 errors, 0 warnings**. The largest consuming repository unchanged at 0 errors / 19 warnings.

### Added — 2026-09-22 (second pass)

- **Check 32 — skill name shape and reserved words.** The spec allows lowercase letters, digits and
  hyphens, 64 chars max, and forbids `anthropic` and `claude` in a `name`. A bad name works locally
  and is refused on packaging, which is why it survives unseen — so it is an ERROR in a plugin
  (where it blocks distribution) and a WARN in a project (where it is latent). The skill this plugin
  came from was itself called `claude-anthropic`.
- **Check 33 — confusable descriptions.** TF-IDF over the descriptions that actually compete, cosine
  per pair, threshold 0.35 (calibrated on a 59-skill project: 13 pairs flagged, 2 real). Withheld
  skills are excluded — one that is not in the listing cannot steal an activation, and counting it
  manufactures phantom pairs. This is the one defect that is invisible file by file and exists only
  in the set.
- **Check 34 — the ratchet.** `--set-floor` freezes the counts, `--check-floor` fails when they rise.
  The floor carries the sha of `audit.py` and the comparison refuses to run across two instruments.
- **Check 26 now reports eval coverage.** A skill with no `evals/` used to be skipped in silence: a
  bad suite was an error while no suite was invisible. Reported once as a coverage figure, not once
  per skill — a warning that fires sixty times is a warning people scroll past.
- **`CHECK_ID_ALIASES`.** Check ids became a public API the moment an overlay could name one. They
  are never renamed; an id that must change gets an alias entry, and the old one keeps working.
- **CI** (`.github/workflows/audit.yml`): the plugin audits itself against its own floor on every
  push and pull request.
- **`--json` now carries `layout` and `audit_sha`**, for the same reason the history lines do.
- Eval suite for `config-auditor` itself: 5 positive cases, 2 anti-trigger cases.

### Fixed

- The audit's own bookkeeping (`audit.local.json`, `floor.json`, `history.jsonl`) was resolved
  through `CLAUDE_DIR`, which put `audit/floor.json` at the root of a plugin. Split into `STATE_DIR`,
  always `.claude/`: where the audited configuration lives changes with the container, where the
  audit writes its own state does not.
- Last `claude-anthropic` reference, in an `audit.py` docstring, and the manifest description, which
  still said the plugin audits "a project".
