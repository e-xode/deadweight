"""Hooks, in settings and in skill or agent frontmatter."""
from __future__ import annotations

import json
import os
import re
import shlex
from pathlib import Path

from ..context import AuditContext
from ..parsing.frontmatter import HOOKS_KEY_QUOTED, frontmatter_hooks
from ..parsing.shapes import json_trouble, load_json, read_lenient
from ..repo import config_walk, dir_glob, readable_files
from ..report import Report
from ..vocabulary.hooks import (
    CONTEXT_INJECTING_HOOK_EVENTS,
    HOOK_DEFAULT_TIMEOUT,
    HOOK_EVENT_TIMEOUT,
    HOOK_EVENT_TYPES,
    HOOK_PLUGIN_ROOT_VARS,
    HOOK_PROJECT_DIR_VARS,
    HOOK_TOOL_EVENTS,
    HOOK_ONFAILURE_NO_EFFECT_EVENTS,
    HOOK_ONFAILURE_VALUES,
    HOOK_TYPE_FIELDS,
    KNOWN_HOOK_EVENTS,
    MATCHERLESS_HOOK_EVENTS,
    SKILL_FRONTMATTER_IGNORED_EVENTS,
)
from ..vocabulary.tools import KNOWN_TOOLS, HOOK_ONLY_TOOLS, TOOL_ALIASES


def _hook_declarations(ctx: AuditContext) -> list[tuple[Path, object]]:
    """Where hooks are declared, which depends on the container.

    A project declares them among its settings; a plugin ships `hooks/hooks.json`
    at its root. Same schema, two homes - the same split as skills, and the same
    reason the layout has to be detected before anything is read.
    """
    root = ctx.root
    rels = ([Path("hooks") / "hooks.json"] if ctx.layout == "plugin"
            else [Path(ctx.claude_dir) / "settings.json",
                  Path(ctx.claude_dir) / "settings.local.json"])
    return [(root / rel, rel) for rel in rels if os.path.isfile(root / rel)]


def hook_paths(command: str) -> list[str]:
    """Tokens of a hook command that name a file this script can resolve.

    Every token is examined, not just the first: `python3 "$X/audit.py" --root .`
    runs a script the first token does not name. Tokens that cannot be resolved
    WITHOUT GUESSING are returned to nobody - a bare binary on PATH, a flag, an
    inline jq filter. A check that guessed here would report `npm run lint` as a
    dead path, and a check that cries wolf is how people learn to skip the whole
    report.
    """
    # Split as the shell does: `"$X/post.py";` is the path `$X/post.py` then a `;`,
    # not a file named `post.py;`. Whitespace splitting reported a live script
    # dead on a sampled public repository (2026-09-27), once per `if`/`elif` arm.
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = [t.replace('"', "").replace("'", "") for t in command.split()]
    out: list[str] = []
    for clean in tokens:
        if "/" not in clean or clean in out:
            continue
        # `curl -s https://hooks.shop.example/ping.py`: an address, whatever it ends with. It
        # was resolved from the project root and reported as a script that does not exist.
        if "://" in clean:
            continue
        # `go vet ./...`, `src/**/*.ts`: a pattern the tool expands, not a file.
        if "..." in clean or any(c in clean for c in "*?["):
            continue
        if clean.startswith(HOOK_PLUGIN_ROOT_VARS + HOOK_PROJECT_DIR_VARS + ("./",) + HOME_PREFIXES):
            out.append(clean)
        # An absolute path, or a bare relative one, is a script only when it looks like one:
        # `/dev/null`, `src/app` or a jq path are arguments, not files to run. Unchecked before
        # 2026-10-08 (anthropics/claude-code#82323 asks for exactly this check).
        elif SCRIPT_RE.search(clean) and not clean.startswith(("-", "$", "{")):
            out.append(clean)
    return out


HOME_PREFIXES = ("~/", "$HOME/", "${HOME}/")


def resolve_hook_path(token: str, root: Path, variables: tuple[str, ...]) -> Path | None:
    """Where a token of hook_paths() points on this machine, or None when nothing here can say.

    `variables` are the ones Claude Code sets to the root (`$CLAUDE_PROJECT_DIR`, and
    `${CLAUDE_PLUGIN_ROOT}` in a plugin); `~/` and `$HOME/` are the home directory. Any other
    expansion the shell performs - `$PKG_DIR`, `${SESSION}`, `$(...)`, a backtick - has its
    value at run time only: `"$CLAUDE_PROJECT_DIR/$PKG_DIR"` was read as a folder literally
    named `$PKG_DIR`, and a hook that works was an ERROR. Such a path is not resolved.
    """
    rest = token
    for var in variables:
        rest = rest.replace(var, "")
    for pre in HOME_PREFIXES:
        if rest.startswith(pre):
            rest = rest[len(pre):]
    if "$" in rest or "`" in rest:
        return None
    resolved = token
    for var in variables:
        resolved = resolved.replace(var, str(root))
    for pre in HOME_PREFIXES:
        if resolved.startswith(pre):
            resolved = str(Path.home() / resolved[len(pre):])
    # removeprefix, not lstrip: lstrip strips a SET of characters, so "./.claude/x" lost its
    # dot-directory and a live script was reported dead. Caught by the negative control,
    # never by reading the line.
    resolved = resolved[2:] if resolved.startswith("./") else resolved
    return Path(resolved) if resolved.startswith("/") else root / resolved


# Words after which the next word is still the program the shell executes: keywords that
# open a command list, and wrappers that exec their argument (the execute bit is checked
# either way: `timeout 10 x.sh`, `exec x.sh`, `{ x.sh; }` fail with 126 when it is missing,
# measured under sh -c, audit 3 g6-00).
_SHELL_RESET_WORDS = {"if", "then", "else", "elif", "do", "while", "until", "{", "!", "time"}
_EXEC_WRAPPERS = {"exec", "command", "nohup", "nice", "env", "timeout", "stdbuf", "xargs"}


def _runs_directly(hook: dict, token: str) -> bool:
    """True when `token` is the program a hook executes, not an argument to one.

    Shell form goes to `sh -c` (hooks): `ruby x.rb` and `uv run x.py` hand the file to an
    interpreter, which needs no execute bit. Only the first word of a simple command - at
    the start, after `;`, `&&`, `||`, `|`, `(`, a newline or a keyword such as `then` or
    `{` - is executed itself, and a wrapper such as `timeout 10` or `exec` passes the word
    after its options on to be executed. Exec form runs `command`. A fixed list of
    interpreter names missed ruby, perl, uv, deno, bun, pwsh (audit 2026-10-08), and a
    substring test on it could hide a direct run.
    """
    command = str(hook.get("command", ""))
    if isinstance(hook.get("args"), list):
        return command == token
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()<>\n")
        lexer.whitespace = " \t\r"
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return True                       # unparsable: keep the old, cautious verdict
    first = True
    wrapped = False                       # after a wrapper: skip its options and numbers
    target = False                        # the word after a redirect is a file, not the program
    lookup = False                        # `command -v x` looks x up, it does not run it
    prev = ""                             # the wrapper the options belong to
    for tok in tokens:
        # `./x.sh>/dev/null` is `./x.sh` then a redirect (external audit 4, ag-00): `<` and
        # `>` split words, and neither they nor their file start a new command.
        if tok and set(tok) <= set("<>&") and set(tok) & set("<>"):
            target = True
            continue
        if target:
            target = False
            continue
        if tok and set(tok) <= set(";&|()\n"):
            first, wrapped, lookup = True, False, False
            continue
        if lookup:
            continue
        if first and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tok):
            continue                      # `VAR=1 ./x.sh`: an assignment, not the program
        if first and tok in _SHELL_RESET_WORDS:
            continue
        if first and tok in _EXEC_WRAPPERS:
            wrapped, prev = True, tok
            continue
        if first and wrapped and tok in ("-v", "-V") and prev == "command":
            lookup = True                 # external audit 4, ag-01
            continue
        if first and wrapped and re.match(r"^(-.*|\d+(\.\d+)?[smhd]?)$", tok):
            continue                      # `timeout -k 5 10`, `nice -n 10`
        if first and tok == token:
            return True
        first = wrapped = False
    return False


# "Exit code 2 behavior per event" (hooks, read 2026-12-30), the rows that say Yes.
_EXIT_2_BLOCKS = frozenset({
    "PreToolUse", "UserPromptSubmit", "UserPromptExpansion", "PreSkillShellCommand", "Stop",
    "SubagentStop", "TeammateIdle", "TaskCreated", "TaskCompleted", "ConfigChange", "PostToolBatch",
    "PreCompact", "PreModelSwitch", "Elicitation", "ElicitationResult", "WorktreeCreate",
    "WorktreeRemove",
})
_SHELL_RE = re.compile(r"(?:ba|z|da|k)?sh")
_INTERPRETER_RE = re.compile(r"(?:ba|z|da|k)?sh|python(?:3(?:\.\d+)?)?|node|ruby|perl")


_OPERATOR_RE = re.compile(r"&&|\|\||\|&|;;|[;&|()\n]")
_ALWAYS_ZERO = (["true"], [":"], ["exit", "0"])
_CLOSERS = (["fi"], ["}"], ["esac"])
_CONDITIONS = {"if", "elif", "while", "until", "!"}
_FILE_TESTS = {"-e", "-f", "-d", "-x", "-r", "-w", "-s", "-L", "-h", "-nt", "-ot"}
_LOCATION_RE = re.compile(r"PWD|pwd|PROJECT_DIR|toplevel")
# A quoted string or an escape, which is kept; or a comment, which stops before its newline.
_COMMENT_RE = re.compile(r"""('[^']*'|"(?:\\.|[^"\\])*"|\\.)|(?<![^\s;&|()<>])#[^\n]*""", re.S)


def _simple_commands(hook: dict) -> list[tuple[list[str], str]]:
    """The simple commands of a handler, each with the operator that follows it ("" at the end).

    [] when the command cannot be read without guessing (a quote left open, a heredoc).
    """
    command = str(hook.get("command", ""))
    if isinstance(hook.get("args"), list):
        return [([command] + [str(a) for a in hook["args"]], "")]
    if "<<" in command:
        return []                         # the lines of a heredoc are text, not commands
    try:
        lexer = shlex.shlex(_COMMENT_RE.sub(r"\1", command), posix=True, punctuation_chars=";&|()<>\n")
        lexer.commenters = ""             # shlex would drop the newline too, and cut `a#b`
        lexer.whitespace = " \t\r"
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return []
    out: list[tuple[list[str], str]] = []
    words: list[str] = []
    target = False                        # the word after a redirect is a file, not a word
    for tok in tokens:
        if tok and set(tok) <= set("<>&") and set(tok) & set("<>"):
            target = True
        elif target:
            target = False
        elif tok and set(tok) <= set(";&|()\n"):
            for op in _OPERATOR_RE.findall(tok):
                out.append((words, op))
                words = []
        else:
            words.append(tok)
    out.append((words, ""))
    return out


def _program_at(words: list[str]) -> int:
    """Index of the program a simple command runs, after keywords, assignments and wrappers."""
    i, wrapped = 0, False
    while i < len(words):
        w = words[i]
        if w in _EXEC_WRAPPERS or w in ("/usr/bin/env", "/bin/env"):
            wrapped = True
        elif not (w in _SHELL_RESET_WORDS or re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w)
                  or (wrapped and re.match(r"^(-.*|\d+(\.\d+)?[smhd]?)$", w))):
            break
        i += 1
    return i


def _exit_code_fate(commands: list[tuple[list[str], str]], k: int) -> str:
    """What becomes of the exit code of command `k`: "kept", "blocks" (a failure becomes exit 2),
    "hidden" (the hook then exits 0), or "unknown".

    Only the shapes read with certainty are answered: nothing but `&&` after the command, `exit $?`,
    `|| exit 2`, `|| true` or `; exit 0` right after it. Anything else is "unknown".
    """
    words, op = commands[k]
    before = set(words[:_program_at(words)])
    if before & _CONDITIONS or "xargs" in before:
        return "unknown"
    after = commands[k + 1:]
    if op == "||" and after[0][0] in _ALWAYS_ZERO:
        return "hidden"
    if any(w[:1] in (["set"], ["trap"]) for w, _ in commands):
        return "unknown"                  # `set -e` ends the hook before what follows
    if op in (";", "\n") and after[0][0] in _ALWAYS_ZERO and not any(w for w, _ in after[1:]):
        return "hidden"
    rest = [c for c in after if c[0] or c[1] not in (";", "\n")]    # blank lines say nothing
    if rest and rest[0][1] in ("", ";", "\n"):                     # not an `exit` in a subshell or a pipe
        if op == "||" and rest[0][0] == ["exit", "2"]:
            return "blocks"
        if op in ("||", ";", "\n") and rest[0][0] == ["exit", "$?"]:
            return "kept"
    while op == "&&" and after:
        op, after = after[0][1], after[1:]
    if op in ("", ";", "\n", ";;", ")") and all(
            (not w or w in _CLOSERS) and o in ("", ";", "\n", ";;", ")") for w, o in after):
        return "kept"
    return "unknown"


def _is_relative(path: str) -> bool:
    return "/" in path and not path.startswith(("/", "~", "-", "../")) and not any(c in path for c in "$`*?[]{}")


def _relative_scripts(hook: dict, root: Path) -> list[tuple[str, str, str]]:
    """(script, interpreter, fate) for each script that exists and is run by a relative path.

    Only what is executed: the program itself, or the first argument of a known interpreter; the
    interpreter is named when its own path is relative too (`.venv/bin/python`), else "". `fate` is
    `_exit_code_fate`. After a `cd` in the same shell, or a test on a file or on the current folder,
    the command has settled the question: nothing is said of what follows. PowerShell is not read.
    """
    if hook.get("shell") == "powershell":
        return []
    out: list[tuple[str, str, str]] = []
    commands = _simple_commands(hook)
    moved = [False]                       # one entry per open parenthesis: `(cd web && x); y`
    substituted = [False]                 # inside `$( )`, the exit code is not the command's
    for k, (words, op) in enumerate(commands):
        i = _program_at(words)
        program = words[i] if i < len(words) else ""
        if program in ("cd", "pushd"):
            moved[-1] = True
        elif program in ("[", "[[", "test", "case") or words[-1:] == ["]]"]:
            if program != "case" and _FILE_TESTS & set(words) or any(_LOCATION_RE.search(w) for w in words):
                return out
        elif program and not moved[-1]:
            found = _script_of(words, i, root)
            if found and found[0] not in [s for s, _, _ in out]:
                out.append((*found, "unknown" if any(substituted) else _exit_code_fate(commands, k)))
        if op == "(":
            moved.append(moved[-1])
            substituted.append(bool(words) and words[-1].endswith("$"))
        elif op == ")" and len(moved) > 1:
            moved.pop()
            substituted.pop()
    return out


def _script_of(words: list[str], i: int, root: Path) -> tuple[str, str] | None:
    """(script, relative interpreter or "") of the simple command whose program is `words[i]`."""
    before = words[:i]
    if "command" in before and {"-v", "-V"} & set(before):
        return None                       # `command -v x` looks x up, it does not run it
    if any(w.startswith("--chdir") for w in before):
        return None                       # `env --chdir=<folder>` moves first
    script = program = words[i]
    name = program.rsplit("/", 1)[-1]
    interpreter = ""
    if _INTERPRETER_RE.fullmatch(name):
        inline = r"-|-s|-[A-Za-z]*c" if _SHELL_RE.fullmatch(name) else r"-|-[A-Za-z]*[cemp]|--(eval|print).*"
        script = ""
        interpreter = program if _is_relative(program) else ""
        for w in words[i + 1:]:
            if re.fullmatch(inline, w):
                break                     # the code is in the command, or comes on stdin
            if not w.startswith("-"):
                script = w
                break
    if _is_relative(script) and os.path.isfile(root / script):
        return script, interpreter
    return None


def _check_relative_scripts(ctx: AuditContext, report: Report, hook: dict, event: str, spot: str,
                            rel: str, path: Path) -> None:
    """A script that is there, called by a path that stops leading to it.

    "Handlers run in the current directory", and "`cwd` follows Claude: [...] the new directory
    after Claude runs `cd`" (hooks, read 2026-12-30); the placeholders exist to reach a script
    "regardless of the working directory". Reported in anthropics/claude-code#119490: after a
    `cd` inside the project, `sh .claude/hooks/x.sh` exited 2 and blocked every prompt. Measured
    2026-12-30, Linux: on a missing script `sh` (dash) and `python3` exit 2, `bash` 127, `node` 1.
    A script that does not exist at all is `35-hooks-command`'s.
    """
    plugin, markdown = ctx.layout == "plugin", path.suffix == ".md"
    if plugin and markdown and path.name != "SKILL.md":
        return                            # hooks in a plugin's agent are ignored: 23-agent-frontmatter-keys
    exec_form = isinstance(hook.get("args"), list)
    folder = "${CLAUDE_PLUGIN_ROOT}" if plugin else "${CLAUDE_PROJECT_DIR}" if exec_form or markdown \
        else "$CLAUDE_PROJECT_DIR"
    background = hook.get("async") is True or hook.get("asyncRewake") is True
    for script, interpreter, fate in _relative_scripts(hook, ctx.root):
        fixes = []
        for p in (interpreter, script):
            clean = p[2:] if p.startswith("./") else p
            if clean:
                fixes.append((f'"{folder}/{clean}"' if markdown else f"{folder}/{clean}") if exec_form
                             else f'"{folder}"/{clean}')
        fix = " and ".join(fixes)
        if markdown and not exec_form:
            fix += ", with the whole command between single quotes in the YAML"
            line = str(hook.get("command", ""))
            olds = [p for p in (interpreter, script) if p]
            if "'" in line:
                fix += ", each `'` in it doubled"
            # No line for a path already between quotes: the new quotes would undo the old ones.
            if "'" not in line and "\n" not in line and all(
                    line.count(p) == 1 and f'"{p}' not in line and f'{p}"' not in line for p in olds):
                for p, new in zip(olds, fixes):
                    line = line.replace(p, new)
                fix += f": command: '{line}'"
        what = f"'{script}' with '{interpreter}', both by a relative path," if interpreter \
            else f"'{script}' by a relative path,"
        if plugin:
            report.add("35-hooks-relative-path", "WARN",
                       f"{spot} in '{rel}' runs {what} which is read from the session's current directory and "
                       "not from the plugin: once the plugin is installed, the script is not found. "
                       f"Write {fix} (hooks).", str(path))
            continue
        effect = ""
        if fate == "hidden":
            effect = "The command then hides the failure. "
        elif fate in ("kept", "blocks") and not background:
            if event in ("WorktreeCreate", "WorktreeRemove"):
                effect = f"On '{event}', any exit code other than 0 counts as a failure, not only 2. "
            elif fate == "kept" and hook.get("onFailure") == "block" and event not in HOOK_ONFAILURE_NO_EFFECT_EVENTS \
                    and (event in _EXIT_2_BLOCKS or event == "PermissionRequest"):
                effect = f"With onFailure: \"block\", that failure blocks on '{event}'. "
            elif event in _EXIT_2_BLOCKS and fate == "blocks":
                effect = f"On '{event}', the `exit 2` that follows then blocks. "
            elif event in _EXIT_2_BLOCKS:
                effect = (f"On '{event}', exit code 2 then blocks (`python3`, and `sh` where it is dash), and any "
                          "other lets everything through (`bash`, `node`, a program that is not found). ")
        report.add("35-hooks-relative-path", "WARN" if effect and fate != "hidden" else "NOTICE",
                   f"{spot} in '{rel}' runs {what} which is read from the current directory: that directory "
                   f"follows Claude's `cd`, and from a subfolder the script is not found. {effect}"
                   f"Write {fix} (hooks).", str(path))


def _dot_slash_hint(ctx: AuditContext, root: Path, decl: Path, token: str) -> str:
    """Why a `./` hook path is missing, and the path that works.

    hooks: "Handlers run in the current directory", which "follows Claude": a `./` path
    in a skill's or agent's frontmatter is NOT read from that file's folder.
    """
    hint = (". A `./` path is read from the current directory, which follows Claude's `cd`, "
            "not from the folder of the file that declares the hook (hooks)")
    beside = decl.parent / token[2:]
    if decl.suffix == ".md" and os.path.exists(beside) and ctx.layout != "plugin":
        hint += (f"; the script exists at '{beside.relative_to(root)}': write "
                 f"\"$CLAUDE_PROJECT_DIR\"/{beside.relative_to(root)}")
    return hint
SCRIPT_RE = re.compile(r"\.(sh|bash|zsh|py|js|mjs|cjs|ts|rb|pl|ps1)$")


def _top_level_alternatives(matcher: str) -> list[str]:
    """The alternatives of a matcher, split on the `|` that sit outside parentheses.

    `Write|Bash(npm run lint|npm test)` is two alternatives, not three: split on every `|`,
    its `Bash(...)` part was never seen as a permission rule (external audit 2026-10-17, A-01).
    A backslash escapes the next character, as in a regular expression.
    """
    out: list[str] = []
    cur: list[str] = []
    depth, esc = 0, False
    for ch in matcher:
        if esc:
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(depth - 1, 0)
        elif ch == "|" and depth == 0:
            out.append("".join(cur).strip())
            cur = []
            continue
        cur.append(ch)
    out.append("".join(cur).strip())
    return out


# YAML 1.2 core booleans. Hook frontmatter is read as text, so `async: true` arrives as the
# string 'true': tested with `is True`, the onFailure NOTICE never fired on a frontmatter hook,
# and 35-hooks-timeout fired on an async one (external audit 2026-10-17, A-02).
_YAML_BOOLEANS = {"true": True, "True": True, "TRUE": True,
                  "false": False, "False": False, "FALSE": False}
_HOOK_FLAGS = ("async", "asyncRewake", "once")


def _frontmatter_flags(hooks):
    """`hooks` read from a frontmatter, with its boolean handler fields made booleans."""
    if not isinstance(hooks, dict):
        return hooks
    for entries in hooks.values():
        for entry in entries if isinstance(entries, list) else []:
            inner = entry.get("hooks") if isinstance(entry, dict) else None
            for hook in inner if isinstance(inner, list) else []:
                if not isinstance(hook, dict):
                    continue
                for flag in _HOOK_FLAGS:
                    if isinstance(hook.get(flag), str) and hook[flag] in _YAML_BOOLEANS:
                        hook[flag] = _YAML_BOOLEANS[hook[flag]]
    return hooks


# The one hook `deadweight --setup-statusline` writes into a project's settings (scripts/deadweight, HOOK_COMMAND;
# a test keeps the two strings equal). It prints nothing, so the notice below, which says that what a hook on
# SessionStart prints is paid in tokens, would be false about the project's own status line (external audit of
# 0.34.0, second pass, B-01). Only this exact command on SessionStart is exempt: any other handler beside it,
# or the same command on another event, is still reported. The test is on the command STRING only: it does not
# check that `.claude/statusline.py` is the launcher the setup writes (third review of 0.34.0, C-01).
SETUP_STATUSLINE_HOOK = 'python3 "$CLAUDE_PROJECT_DIR"/.claude/statusline.py --measure'


def _only_the_setup_hook(entries) -> bool:
    handlers = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("hooks"), list):
            return False
        handlers.extend(entry["hooks"])
    return bool(handlers) and all(
        isinstance(h, dict) and h.get("type", "command") == "command"
        and h.get("command") == SETUP_STATUSLINE_HOOK for h in handlers)


def check_hooks(ctx: AuditContext, report: Report) -> None:
    """Hooks: the only configuration that executes, and the last one audited.

    A hook is the highest-consequence object in a Claude Code configuration - it
    runs code on an event, before anyone reads anything - and it was the one
    component this auditor could not see at all until 2026-09-22. Every other
    check here asks whether some text will be read; this one asks whether some
    code will run, against what, and at what price.

    Four failures it catches, none of which announces itself at runtime:
      - an event name that does not exist: it never fires, and never complains;
      - a command whose script is not there: a dead anchor that executes;
      - `${CLAUDE_PLUGIN_ROOT}` in a PROJECT hook: unresolvable by construction,
        since one variable cannot designate one plugin among the N installed;
      - no explicit timeout: the default is ten minutes of a hung session.
    """
    for path, rel in _hook_declarations(ctx):
        try:
            data = load_json(path)
        except ValueError as exc:
            # A settings file that does not parse is 24-settings-parse's to report: said
            # here too, one empty file was two ERRORs (third public sample, 2026-09-27).
            if path.name == "hooks.json":
                report.add("35-hooks-parse", "ERROR", json_trouble(rel, exc), str(path))
            continue
        _audit_hooks(ctx, report, data.get("hooks") if isinstance(data, dict) else None, rel, path)


_SKILL_EVENT_TEXT = (
    "'{ev}' in the frontmatter hooks of '{rel}' is accepted and never fires: measured on a project "
    "skill, Claude Code 2.1.309 and 2.1.317, where the same hook in settings.json fired in the same "
    "session (the docs list no skill events; a plugin skill was not measured). Move it to "
    ".claude/settings.json or to the plugin's hooks/hooks.json.")


def check_frontmatter_hooks(ctx: AuditContext, report: Report) -> None:
    """Hooks declared in a skill's or an agent's frontmatter: the same checks as settings hooks."""
    root = ctx.root
    partial: list[Path] = []
    foreign: list[Path] = []
    sources = [(p, "skill") for p in readable_files(dir_glob(root / ctx.skills_dir, "*/SKILL.md"))] + \
              [(p, "agent") for p in readable_files(config_walk((root / ctx.agents_dir), "*.md"))]
    for p, kind_ in sources:
        try:
            text = read_lenient(p, "utf-8-sig")
        except (OSError, UnicodeDecodeError):
            continue
        # A quoted key is the key: `"hooks":` read as `hooks:` (frontmatter.TOP_LEVEL_KEY).
        text = "\n".join(HOOKS_KEY_QUOTED.sub("hooks", l, count=1) for l in text.split("\n"))
        if not re.search(r"^hooks:", text.split("\n---", 2)[0] if text.startswith("---") else "", re.M):
            continue
        hooks = frontmatter_hooks(text)
        fm_block = text.split("\n---", 2)[0]
        keys = re.findall(r"^  ([A-Za-z]+):", fm_block.split("\nhooks:", 1)[-1], re.M) \
            if "\nhooks:" in fm_block else []
        if keys and all(c[0].islower() and c not in KNOWN_HOOK_EVENTS for c in keys):
            # `pre:` / `post:`: another orchestrator's hook format in an agent Claude Code
            # also loads. None of it runs here - one cause, said once per repository, not
            # 218 ERRORs across 2 repositories (600 public repositories, 2026-09-27).
            foreign.append(p)
            continue
        if hooks is None:
            # Out of the block subset (`pre: |`, flow mappings): the event names are still
            # readable at the first level - and an unknown one never fires, however written.
            partial.append(p)
            fm_block = text.split("\n---", 2)[0]
            block = re.split(r"^hooks:\s*$", fm_block, maxsplit=1, flags=re.M)
            if len(block) == 2:
                lines = [l for l in block[1].splitlines() if l.strip()]
                ind = min((len(l) - len(l.lstrip()) for l in lines if l.startswith(" ")), default=0)
                for l in lines:
                    if not l.startswith(" "):
                        break
                    mm = re.match(r"^ {%d}([A-Za-z]+):" % ind, l)
                    if mm and kind_ == "skill" and mm.group(1) in SKILL_FRONTMATTER_IGNORED_EVENTS:
                        report.add("35-hooks-skill-event", "WARN", _SKILL_EVENT_TEXT.format(
                            ev=mm.group(1), rel=p.relative_to(root)), str(p))
                    if mm and mm.group(1) not in KNOWN_HOOK_EVENTS:
                        report.add("35-hooks-event", "ERROR",
                                   f"'{mm.group(1)}' in the frontmatter hooks of '{p.relative_to(root)}' "
                                   "is not a hook event: it never fires (hooks).", str(p))
            continue
        if hooks == []:
            # `hooks: []` is a list, and an empty one declares nothing - as `"hooks": []` in a
            # matcher group runs nothing. It was read "only in part (multi-line scalars, flow
            # mappings)" until 0.26.0. The skill still loads: measured once, Claude Code 2.1.302
            # (`claude -p`, 2026-10-17; evidence.json, `35-hooks-shape`, `tested_skill_hooks_empty`: a skill only).
            report.add("35-hooks-shape", "NOTICE",
                       f"'hooks' in the frontmatter of '{p.relative_to(root)}' is an empty list: "
                       "it declares no hook.", str(p))
            continue
        if kind_ == "agent" and isinstance(hooks, dict) and "Stop" in hooks:
            # "Claude Code converts a Stop hook here to SubagentStop" (hooks).
            hooks = {("SubagentStop" if e == "Stop" else e): v for e, v in hooks.items()}
        if kind_ == "skill" and isinstance(hooks, dict):
            for ev in sorted(set(hooks) & SKILL_FRONTMATTER_IGNORED_EVENTS):
                report.add("35-hooks-skill-event", "WARN",
                           _SKILL_EVENT_TEXT.format(ev=ev, rel=p.relative_to(root)), str(p))
        _audit_hooks(ctx, report, _frontmatter_flags(hooks), str(p.relative_to(root)), p)
    if foreign:
        shown = ", ".join(str(x.relative_to(root)) for x in foreign[:3])
        report.add("35-hooks-event", "WARN",
                   f"{len(foreign)} file(s) declare frontmatter hooks whose events are all "
                   "unknown to Claude Code (lowercase keys such as pre/post: another tool's format). "
                   f"Claude Code runs none of them ({shown}{'...' if len(foreign) > 3 else ''}).",
                   str(root), {p: "declares frontmatter hooks whose events are all unknown to Claude Code"
                               for p in foreign})
    if partial:
        shown = ", ".join(str(x.relative_to(root)) for x in partial[:3])
        report.add("35-hooks-shape", "NOTICE",
                   f"{len(partial)} file(s) declare frontmatter hooks in a form this script reads "
                   f"only in part (multi-line scalars, flow mappings): event names checked, the "
                   f"rest not ({shown}{'...' if len(partial) > 3 else ''}).", str(root))


def _check_on_failure(report: Report, hook: dict, kind: str, event: str, spot: str, rel: str,
                      path: Path) -> None:
    """`onFailure` where the hooks page says it does nothing, or with an undocumented value.

    NOTICE: the hook still runs; only the promise "a failure blocks the action" is empty.
    """
    value = hook.get("onFailure")
    if value not in HOOK_ONFAILURE_VALUES:
        report.add("35-hooks-shape", "NOTICE",
                   f"{spot} in '{rel}' sets onFailure to {json.dumps(value)}: the documented "
                   "values are \"continue\" (the default) and \"block\" (hooks, 2.1.295+).",
                   str(path))
        return
    if value != "block":
        return
    # "set `"onFailure": "block"` on a `command`, `http`, or `mcp_tool` hook [...] On `mcp_tool`
    # hooks, `onFailure` requires v2.1.328 or later" (hooks, read 2026-11-22).
    if kind not in ("command", "http", "mcp_tool"):
        report.add("35-hooks-shape", "NOTICE",
                   f"{spot} in '{rel}' sets onFailure: \"block\" on a '{kind}' hook: the hooks "
                   "page documents the field for command, http and mcp_tool hooks only, so nothing "
                   "says a failure of this one blocks the action (hooks).", str(path))
        return
    if event in HOOK_ONFAILURE_NO_EFFECT_EVENTS:
        why = (f"it has no effect on '{event}', where exit code 2 sends Claude back to work and "
               "Claude cannot repair a hook that will not run")
    elif kind == "command" and (hook.get("async") is True or hook.get("asyncRewake") is True):
        why = "it has no effect on a background command hook (`async` or `asyncRewake`)"
    else:
        return
    report.add("35-hooks-shape", "NOTICE",
               f"{spot} in '{rel}' sets onFailure: \"block\", but {why}: a failure of this "
               "hook does not block anything (hooks, Block the action when a hook fails).",
               str(path))


def _audit_hooks(ctx: AuditContext, report: Report, hooks, rel: str, path: Path, in_agent: bool = False) -> None:
    """Every check on one hooks object, wherever it was declared.

    Settings files, a plugin's hooks/hooks.json, `plugin.json` `hooks`, and the
    frontmatter of skills and agents share one format (hooks). Until 2026-09-27 only
    the first two were read: 156 agent files with frontmatter hooks in a sample of
    600 public repositories were never checked.
    """
    root = ctx.root
    if hooks is None:
        return
    if not isinstance(hooks, dict):
        report.add("35-hooks-shape", "ERROR",
                   f"'hooks' in '{rel}' is not an object of event -> entries.", str(path))
        return

    injecting = []
    for event in sorted(hooks):
        if event not in KNOWN_HOOK_EVENTS:
            report.add("35-hooks-event", "ERROR",
                       f"'{event}' is not a hook event: it never fires. An interactive session "
                       "warns once at startup; `claude -p` and CI say nothing. Known events: "
                       f"{len(KNOWN_HOOK_EVENTS)} (hooks).", str(path))
            continue
        entries = hooks[event]
        if not isinstance(entries, list):
            report.add("35-hooks-shape", "ERROR",
                       f"'{event}' in '{rel}' must hold a list of matcher groups.", str(path))
            continue
        for i, entry in enumerate(entries):
            where = f"{event}[{i}]"
            if not isinstance(entry, dict):
                report.add("35-hooks-shape", "ERROR",
                           f"{where} in '{rel}' is not an object.", str(path))
                continue
            m = entry.get("matcher")
            if (isinstance(m, str) and re.fullmatch(r"mcp__[A-Za-z0-9_-]+", m)
                    and "__" not in m[5:]):
                report.add("35-hooks-matcher", "ERROR",
                           f"{where} matches '{m}', a bare MCP server prefix: it is compared "
                           f"as an exact string and matches no tool. Use '{m}__.*' (hooks).",
                           str(path))
            # A matcher written as a permission rule, `Bash(git commit*)` (anthropics/claude-code
            # #82314): it holds parentheses, so it is a regular expression tested against the
            # TOOL NAME only (hooks, "Matchers"), and `Bash(git commit*)` matches no tool name.
            # The argument filter belongs in the handler's `if` field. Judged by running the
            # pattern on the tool it names: `Edit(.*)` does match `Edit` and is left alone.
            alts = _top_level_alternatives(m) if isinstance(m, str) else []
            # A single alternative only: `Bash(git *)|Edit(*.ts)` also starts with `Tool(` and
            # ends with `)`, and read whole it got this branch's advice - a matcher 'Bash' and
            # an `if` holding two rules, which `if` does not support (external audit
            # 2026-10-17, A-01).
            pr = (re.fullmatch(r"\s*([A-Za-z_]+)\((.*)\)\s*", m)
                  if isinstance(m, str) and len(alts) == 1 else None)
            if (event in HOOK_TOOL_EVENTS and pr
                    and (pr.group(1) in KNOWN_TOOLS or pr.group(1) in TOOL_ALIASES)):
                try:
                    fires = re.search(m, pr.group(1)) is not None
                except re.error:
                    fires = False
                if not fires:
                    report.add("35-hooks-matcher", "ERROR",
                               f"{where} in '{rel}' has matcher '{m}', written as a permission rule. "
                               "A matcher is compared with the tool name only, so this group never "
                               f"fires on '{event}'. Write the matcher '{pr.group(1)}' and put "
                               f"'{m.strip()}' in the handler's `if` field (hooks).", str(path))
            # The same rule as ONE alternative of a matcher, `Bash(git *)|Write` or
            # `Write|Edit(*.ts)`: the whole matcher is still one regular expression on the tool
            # name (hooks). Probe, Claude Code 2.1.302 (2026-10-17, `claude -p`, one run, not yet
            # in evidence.json): `Bash(git *)|Write` fired on Write and not on `git status`;
            # `Write|Edit(*.ts)`, not a valid regular expression, fired on neither. The hooks
            # page does not say what an invalid matcher does: that ERROR rests on the one run.
            alts = alts if len(alts) > 1 else []
            rules = [a for a in alts if re.fullmatch(r"[A-Za-z_]+\(.*\)", a)
                     and (a.split("(")[0] in KNOWN_TOOLS or a.split("(")[0] in TOOL_ALIASES)]
            if event in HOOK_TOOL_EVENTS and rules:
                names = "|".join(dict.fromkeys(a.split("(")[0] if a in rules else a for a in alts))
                try:
                    dead = [a for a in rules if re.search(m, a.split("(")[0]) is None]
                    valid = True
                except re.error:
                    dead, valid = rules, False
                shown = ", ".join(repr(a) for a in dead)
                # `if` "holds exactly one permission rule" (hooks): two rules, two handlers.
                put = (f"put {shown} in a handler's `if` field" if len(dead) == 1 else
                       f"put each of {shown} in the `if` field of a handler of its own")
                if not valid:
                    report.add("35-hooks-matcher", "ERROR",
                               f"{where} in '{rel}' has matcher '{m}', which holds the permission rule "
                               f"{shown} and is not a valid regular expression. The hooks page does not "
                               "say what Claude Code does with one; measured once, on Claude Code "
                               "2.1.302, such a group fired on none of its tools. Write the matcher "
                               f"'{names}' and {put} (hooks).", str(path))
                elif len(dead) == len(alts):
                    report.add("35-hooks-matcher", "ERROR",
                               f"{where} in '{rel}' has matcher '{m}': every alternative is written as a "
                               "permission rule, and a matcher is compared with the tool name only, so "
                               f"this group never fires on '{event}'. Write the matcher '{names}' and "
                               f"{put} (hooks).", str(path))
                elif dead:
                    report.add("35-hooks-matcher", "NOTICE",
                               f"{where} in '{rel}' lists {shown} in matcher '{m}', written as a "
                               "permission rule. A matcher is compared with the tool name only, so that "
                               "alternative matches no tool; the others still fire. Put "
                               f"{shown} in a handler's `if` field, in a group of its own (hooks).",
                               str(path))
            # "Matchers are case-sensitive" (hooks-guide), and a matcher made only of
            # letters, digits, `_ - , |` and spaces is compared as exact names (hooks):
            # `bash`, `Create` or `MCP` on a tool event matches no tool, ever.
            if (event in HOOK_TOOL_EVENTS and isinstance(m, str) and m.strip()
                    and re.fullmatch(r"[A-Za-z0-9_\-, |]+", m)):
                dead = [a for a in (x.strip() for x in re.split(r"[|,]", m)) if a
                        and a not in KNOWN_TOOLS and a not in TOOL_ALIASES and a not in HOOK_ONLY_TOOLS
                        and not a.startswith("mcp__")]
                alts = [x for x in (y.strip() for y in re.split(r"[|,]", m)) if x]
                if dead and len(dead) == len(alts):
                    report.add("35-hooks-matcher", "ERROR",
                               f"{where} in '{rel}' matches {', '.join(repr(x) for x in dead)}, "
                               "which names no tool: matchers are exact and case-sensitive, so "
                               f"this group never fires on '{event}' (hooks).", str(path))
                elif dead:
                    # `Edit|MultiEdit|Write` still fires for Edit and Write: only the dead
                    # alternative is noise (57 of 60 findings on 600 public repositories).
                    report.add("35-hooks-matcher", "NOTICE",
                               f"{where} in '{rel}' lists {', '.join(repr(x) for x in dead)}, which "
                               "names no current tool (a retired one, or a typo): that alternative "
                               "matches nothing, the others still fire (hooks).", str(path))
            if entry.get("matcher") and event in MATCHERLESS_HOOK_EVENTS:
                report.add("35-hooks-matcher", "WARN",
                           f"{where} declares matcher '{entry['matcher']}' on '{event}', which "
                           "always fires. The matcher filters nothing and reads as if it did.",
                           str(path))
            inner = entry.get("hooks")
            if isinstance(inner, list) and not inner:
                # `"hooks": []` is a list, and an empty one runs nothing: a placeholder, not a
                # malformed group. It read "has no 'hooks' list" as an ERROR until 2026-09-27
                # (5 in one fresh public repository).
                report.add("35-hooks-shape", "NOTICE",
                           f"{where} in '{rel}' has an empty 'hooks' list: the group runs "
                           "nothing.", str(path))
                continue
            if not isinstance(inner, list):
                report.add("35-hooks-shape", "ERROR",
                           f"{where} in '{rel}' has no 'hooks' list.", str(path))
                continue
            for j, hook in enumerate(inner):
                spot = f"{where}.hooks[{j}]"
                if not isinstance(hook, dict):
                    report.add("35-hooks-shape", "ERROR",
                               f"{spot} in '{rel}' is not an object.", str(path))
                    continue
                if "type" not in hook:
                    report.add("35-hooks-shape", "WARN",
                               f"{spot} in '{rel}' has no 'type': the handler field is "
                               "required (hooks).", str(path))
                kind = hook.get("type", "command")
                if not isinstance(kind, str) or kind not in HOOK_TYPE_FIELDS:
                    kind = kind if isinstance(kind, str) else json.dumps(kind)
                    report.add("35-hooks-shape", "ERROR",
                               f"{spot} in '{rel}' has type '{kind}', which is not a hook type "
                               f"({', '.join(sorted(HOOK_TYPE_FIELDS))}).", str(path))
                    continue
                if kind not in HOOK_EVENT_TYPES.get(event, HOOK_TYPE_FIELDS):
                    report.add("35-hooks-shape", "ERROR",
                               f"{spot} in '{rel}' is a '{kind}' hook on '{event}', which runs "
                               f"only {', '.join(sorted(HOOK_EVENT_TYPES[event]))} hooks: Claude "
                               "Code skips it (hooks).", str(path))
                    continue
                cond = hook.get("if")
                if cond is not None:
                    if event not in HOOK_TOOL_EVENTS:
                        report.add("35-hooks-if", "ERROR",
                                   f"{spot} in '{rel}' sets 'if' on '{event}': 'if' is evaluated "
                                   "on tool events only, and elsewhere the hook never runs "
                                   "(hooks).", str(path))
                    elif not isinstance(cond, str) or re.search(r"&&|\|\|", cond):
                        report.add("35-hooks-if", "ERROR",
                                   f"{spot} in '{rel}' combines rules in 'if': it holds exactly "
                                   "one permission rule, with no &&, || or list (hooks).",
                                   str(path))
                if "onFailure" in hook:
                    _check_on_failure(report, hook, kind, event, spot, rel, path)
                missing = [f for f in HOOK_TYPE_FIELDS[kind] if not hook.get(f)]
                if missing and kind != "command":
                    report.add("35-hooks-shape", "ERROR",
                               f"{spot} in '{rel}' is a '{kind}' hook with no "
                               f"{', '.join(repr(f) for f in missing)}.", str(path))
                if kind != "command":
                    continue
                command = hook.get("command")
                if isinstance(command, str) and isinstance(hook.get("args"), list):
                    # Exec form: the script can be any element, not just the command.
                    command = " ".join([command] + [str(a) for a in hook["args"]])
                if isinstance(command, str) and re.search(r'(?<!")\$\{?CLAUDE_PLUGIN_ROOT\}?/', command) \
                        and "args" not in hook:
                    report.add("35-hooks-command", "WARN",
                               f"{spot} in '{rel}' uses ${{CLAUDE_PLUGIN_ROOT}} unquoted in a "
                               "shell-form command: a plugin root with a space splits the "
                               "path. Wrap it in double quotes (plugins/manifest-reference).", str(path))
                if not isinstance(command, str) or not command.strip():
                    report.add("35-hooks-shape", "ERROR",
                               f"{spot} in '{rel}' is a command hook with no 'command'.",
                               str(path))
                    continue
                # hooks: "Claude Code doesn't enforce it on a command hook you run with
                # `async: true`" - such a hook blocks nothing, and a timeout does nothing.
                # `asyncRewake` keeps an enforced timeout, so it stays in.
                if "timeout" not in hook and not (hook.get("async") is True
                                                  and not hook.get("asyncRewake")):
                    default = HOOK_EVENT_TIMEOUT.get(event, HOOK_DEFAULT_TIMEOUT)
                    # NOTICE everywhere: `timeout` is optional and the docs recommend no value;
                    # no harm of the 600s default is documented or measured here (audit
                    # 2026-10-08). It was the most frequent finding of the 35 family.
                    report.add("35-hooks-timeout", "NOTICE",
                               f"{spot} in '{rel}' sets no 'timeout': the default on '{event}' "
                               f"is {default}s"
                               + (" (a budget shared by every SessionEnd hook)."
                                  if event == "SessionEnd" else ".")
                               + (" A hook that hangs holds the event it was meant to observe."
                                  if default >= 60 else ""), str(path))
                _check_relative_scripts(ctx, report, hook, event, spot, rel, path)
                for token in hook_paths(command):
                    if token.startswith(HOOK_PLUGIN_ROOT_VARS) and ctx.layout != "plugin":
                        report.add("35-hooks-command", "ERROR",
                                   f"{spot} in '{rel}' uses CLAUDE_PLUGIN_ROOT, which a project "
                                   "hook cannot resolve: one variable cannot designate one "
                                   "plugin among those installed. A hook that needs a plugin's "
                                   "files has to be shipped BY that plugin.", str(path))
                        continue
                    outside = token.startswith(HOME_PREFIXES) or token.startswith("/")
                    target = resolve_hook_path(token, root, HOOK_PLUGIN_ROOT_VARS + HOOK_PROJECT_DIR_VARS)
                    if target is None:
                        continue              # a second variable: its value exists at run time only
                    if not os.path.exists(target):
                        where_txt = (" on this machine: a path outside the repository resolves "
                                     "per machine, so it is missing for everyone else too unless "
                                     "they install it" if outside else
                                     _dot_slash_hint(ctx, root, path, token) if token.startswith("./") else
                                     "" if token.startswith(HOOK_PLUGIN_ROOT_VARS + HOOK_PROJECT_DIR_VARS) else
                                     " from the project root. A bare relative path is read from the "
                                     "current directory, which follows Claude's `cd`: prefer "
                                     "\"$CLAUDE_PROJECT_DIR\"/... (hooks)")
                        report.add("35-hooks-command", "ERROR",
                                   f"{spot} in '{rel}' runs '{token}', which does not exist{where_txt}. A "
                                   "dead anchor that executes is worse than one that is read.",
                                   str(path))
                    elif os.path.isfile(target) and not os.access(target, os.X_OK) \
                            and _runs_directly(hook, token):
                        report.add("35-hooks-command", "WARN",
                                   f"{spot} in '{rel}' runs '{token}' directly, but it is not "
                                   "executable (chmod +x).", str(path))
        if event in CONTEXT_INJECTING_HOOK_EVENTS and not (
                event == "SessionStart" and _only_the_setup_hook(entries)):
            injecting.append(event)

    if injecting:
        report.add("35-hooks-context", "NOTICE",
                   f"'{rel}' declares hooks on {', '.join(injecting)}: for these events Claude "
                   "Code adds plain-text stdout to the context. Whatever they print is paid in "
                   "tokens on every session - a cost the harness's own estimate leaves out, "
                   "because it prices the declaration and not the output.", str(path))
