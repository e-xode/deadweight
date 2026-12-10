"""The instrument's identity: which auditor produced a count.

A floor records the sha of the auditor that measured it, and `--check-floor` refuses to
compare counts taken by two different auditors (check 34). Until 0.21.0 the auditor was one
file and its sha was that file's. It is now a package, so the identity covers every module
of it - a change in any check changes the sha, and a floor taken before stops comparing.

What it covers is everything that can move a finding: the package's Python source, and
nothing else - no check reads the plugin's references at run time. `46-doctrine-copy`
did until 0.21.0, and a documentation page added to the plugin changed findings in
consuming projects under an unchanged sha; its vocabulary is now frozen in the package
(vocabulary/doctrine.py). A test holds that no module reads references/ again.

Since 0.38.0 the sha covers the source WITHOUT its comments, docstrings, blank lines and
trailing spaces (canonical_source): a comment cannot move a finding, and hashing the bytes
made every comment-only release break every floor (0.36.0: one line of comment outside the
vocabulary). What the auditor reads of its own source at run time (known_check_ids, check
37) reads the same canonical text, so a comment cannot move those either; a test holds that
no module reads a docstring (`__doc__`) at run time.
"""
from __future__ import annotations

import ast
import functools
import hashlib
import io
import json
import tokenize
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = PACKAGE_DIR.parent
SKILL_DIR = SCRIPTS_DIR.parent
PLUGIN_MANIFEST = SKILL_DIR.parent.parent / ".claude-plugin" / "plugin.json"

# Versions of the two documents other tools read. `--json` and `floor.json` carried no
# version until 0.38.0: a reader could not tell an old shape from a broken one. A reader
# that meets a schema newer than it knows says so instead of guessing; a file without the
# field predates 0.38.0 (format 0). Raise a number only when a key changes meaning or goes.
OUTPUT_SCHEMA = 1
FLOOR_SCHEMA = 1


def plugin_version() -> str:
    """The version in the plugin's manifest, or "unknown" outside a plugin checkout.

    Informative only: the floor compares auditors by sha, never by this version - two
    releases can ship the same auditor, and a working tree is not a release.
    """
    try:
        version = json.loads(PLUGIN_MANIFEST.read_text(encoding="utf-8-sig")).get("version")
    except (OSError, ValueError, UnicodeDecodeError, AttributeError):
        return "unknown"
    return version if isinstance(version, str) and version else "unknown"


def instrument_files() -> list[Path]:
    """The files that make the instrument: the entry point and every module of the package."""
    return [SCRIPTS_DIR / "audit.py"] + sorted(PACKAGE_DIR.rglob("*.py"))


def canonical_source(text: str) -> str:
    """The code of one module: comments, docstrings, blank lines and trailing spaces removed.

    Positions, not a re-serialised tree: `ast.dump` changes shape between Python versions
    (3.13 drops empty fields), and the same auditor must hash the same under every Python
    that runs it. Comments come from `tokenize`, docstrings from `ast` (the first statement
    of a module, class or function when it is a string), both as spans of the original text.
    A module that does not parse is hashed as written, line endings normalised.

    Known limit (external review, 2026-12-10): the last step drops blank lines and trailing
    spaces on every line, so inside a multi-line string literal that is not a docstring they
    are dropped too, and a change that only touches them keeps the same sha. No module of the
    auditor has such a literal today (checked on `audit.py` and `deadweight_audit/`).
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    spans: list[tuple[int, int, int, int]] = []        # (row, col, end row, end col), rows from 1
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.COMMENT:
                spans.append((*tok.start, *tok.end))
        tree = ast.parse(text)
    except (SyntaxError, tokenize.TokenError, ValueError):
        return text
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        first = node.body[0] if node.body else None
        if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)):
            # ast columns count UTF-8 bytes; the lines are characters.
            col = len(lines[first.lineno - 1].encode("utf-8")[:first.col_offset].decode("utf-8"))
            end = len(lines[first.end_lineno - 1].encode("utf-8")[:first.end_col_offset].decode("utf-8"))
            spans.append((first.lineno, col, first.end_lineno, end))
    for row, col, end_row, end_col in sorted(spans, reverse=True):
        if row == end_row:
            lines[row - 1] = lines[row - 1][:col] + lines[row - 1][end_col:]
        else:
            lines[row - 1] = lines[row - 1][:col]
            for i in range(row, end_row - 1):
                lines[i] = ""
            lines[end_row - 1] = lines[end_row - 1][end_col:]
    return "\n".join(line.rstrip() for line in lines if line.strip()) + "\n"


def instrument_source(files: list[Path] | None = None) -> str:
    """The canonical text of the instrument's modules, joined: what its self-readers read."""
    if files is None:
        return _own_source()
    return "".join(canonical_source(f.read_text(encoding="utf-8")) for f in files)


# The running auditor does not change under itself: read and canonicalise it once per process
# (about 0.13 s on 2026-11-22; the in-process test suite audits hundreds of repositories).
@functools.lru_cache(maxsize=1)
def _own_source() -> str:
    return "".join(canonical_source(f.read_text(encoding="utf-8")) for f in instrument_files())


@functools.lru_cache(maxsize=1)
def audit_sha() -> str:
    """Short sha of the auditor: relative paths and canonical contents.

    The canonical text has its line endings normalised, because git may check the same
    commit out with CRLF on Windows, and the same auditor must hash the same everywhere (a
    Windows runner found the difference on 2026-09-24); and no comment or docstring, which
    cannot move a finding (0.38.0). `__pycache__` is left out: only `*.py` is read.
    """
    h = hashlib.sha256()
    try:
        for f in instrument_files():
            h.update(f.relative_to(SCRIPTS_DIR).as_posix().encode("utf-8") + b"\0")
            h.update(canonical_source(f.read_bytes().decode("utf-8")).encode("utf-8") + b"\0")
    except (OSError, UnicodeDecodeError):
        return "unknown"
    return h.hexdigest()[:8]


# --- Logic and vocabulary (0.38.0, A2) -------------------------------------------------
# The vocabulary is what the docs list: names of tools, keys, events, fields. A release that
# moves only those lists (0.35.0, 0.37.0) changes the sha, and every floor stopped comparing.
# The floor now records the two parts apart, so `--check-floor` can say WHICH part moved and,
# when only the vocabulary did, still compare the ids (a degraded comparison, named as such).
# Vocabulary, narrowly: a module-level assignment in `vocabulary/` whose value is plain data
# (literals, names, set operators, frozenset/set/tuple/list/dict, comprehensions). Everything
# else is logic: a function of `vocabulary/` (is_known_tool), a regex, a list kept in a check
# module (BUILTIN_AGENTS). Misfiled that way, a list change refuses to compare - the strict
# answer, never a comparison that should not have happened.
VOCABULARY_DIR = PACKAGE_DIR / "vocabulary"
_DATA_NODES = (ast.Constant, ast.Set, ast.List, ast.Tuple, ast.Dict, ast.Name, ast.Load, ast.Store,
               ast.Attribute, ast.BinOp, ast.BitOr, ast.BitAnd, ast.Sub, ast.Add, ast.UnaryOp,
               ast.USub, ast.Starred, ast.DictComp, ast.SetComp, ast.ListComp, ast.GeneratorExp,
               ast.comprehension, ast.Call)
_DATA_CALLS = {"frozenset", "set", "tuple", "list", "dict"}


def _is_data(stmt: ast.stmt) -> bool:
    if isinstance(stmt, ast.Assign):
        targets, value = stmt.targets, stmt.value
    elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
        targets, value = [stmt.target], stmt.value
    else:
        return False
    if not all(isinstance(t, ast.Name) for t in targets):
        return False
    for node in ast.walk(value):
        if not isinstance(node, _DATA_NODES):
            return False
        if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name)
                                               and node.func.id in _DATA_CALLS):
            return False
        if isinstance(node, ast.comprehension) and node.ifs:
            return False
    return True


def split_source(text: str) -> tuple[str, str]:
    """(logic, vocabulary) of one module of `vocabulary/`, each in canonical form."""
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    try:
        tree = ast.parse(norm)
    except SyntaxError:
        return canonical_source(norm), ""
    lines = norm.split("\n")
    data = [s for s in tree.body if _is_data(s)]
    # A data statement sharing a line with another statement (`A = 1; f()`) stays logic.
    rows = [r for s in tree.body for r in range(s.lineno, s.end_lineno + 1)]
    data = [s for s in data if all(rows.count(r) == 1 for r in range(s.lineno, s.end_lineno + 1))]
    vocab = []
    for s in sorted(data, key=lambda s: s.lineno, reverse=True):
        vocab.append(canonical_source("\n".join(lines[s.lineno - 1:s.end_lineno])))
        lines[s.lineno - 1:s.end_lineno] = [""] * (s.end_lineno - s.lineno + 1)
    return canonical_source("\n".join(lines)), "".join(reversed(vocab))


@functools.lru_cache(maxsize=1)
def _part_shas() -> tuple[str, str]:
    d = _compute_part_shas()
    return d["logic"], d["vocabulary"]


def part_shas() -> dict[str, str]:
    """{"logic": sha, "vocabulary": sha}: the two halves of audit_sha(), for the floor."""
    logic, vocab = _part_shas()
    return {"logic": logic, "vocabulary": vocab}


def _compute_part_shas() -> dict[str, str]:
    logic, vocab = hashlib.sha256(), hashlib.sha256()
    try:
        for f in instrument_files():
            rel = f.relative_to(SCRIPTS_DIR).as_posix().encode("utf-8") + b"\0"
            text = f.read_bytes().decode("utf-8")
            if VOCABULARY_DIR in f.parents:
                code, words = split_source(text)
                vocab.update(rel + words.encode("utf-8") + b"\0")
            else:
                code = canonical_source(text)
            logic.update(rel + code.encode("utf-8") + b"\0")
    except (OSError, UnicodeDecodeError):
        return {"logic": "unknown", "vocabulary": "unknown"}
    return {"logic": logic.hexdigest()[:8], "vocabulary": vocab.hexdigest()[:8]}
