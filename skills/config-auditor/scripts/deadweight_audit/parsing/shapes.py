"""Values read from a hand-written file: the type the schema promises is not the type found.

A settings file, a manifest or an overlay is edited by hand, and any key may hold any JSON
value: `"allow": "Bash(npm test)"` for a list, `"env": []` for an object. Read as written,
a string was walked one character at a time (14 findings, one per letter of a rule) and a
number raised an exception that cost a whole check its findings - 106 of 2,618 type
mutations of valid files on 0.39.0, 21 of them stopping the audit on a traceback.
"""
from __future__ import annotations

import json
from pathlib import Path


def as_dict(value: object) -> dict:
    """`value` when it is a JSON object, an empty one otherwise."""
    return value if isinstance(value, dict) else {}


def as_list(value: object) -> list:
    """`value` when it is a JSON array, an empty one otherwise."""
    return value if isinstance(value, list) else []


def read_lenient(path: Path, encoding: str = "utf-8") -> str:
    """A Markdown file as Claude Code reads it: a byte that is not UTF-8 becomes U+FFFD.

    Measured on Claude Code 2.1.357 (2026-12-23, `claude -p`, one run): a SKILL.md and an
    agent file saved in Latin-1 both load, and the model is given their description with
    U+FFFD where the accented letters were. Read strictly, one such file raised
    UnicodeDecodeError and took the findings of every other skill, agent or rule with it
    (seven reads), or was skipped without a word by the check that read it (the others).
    `encoding="utf-8-sig"` where the caller also drops a leading byte order mark.
    """
    return path.read_text(encoding=encoding, errors="replace")


class UnreadableJson(ValueError):
    """A JSON text this auditor cannot load, though it may be valid JSON.

    A ValueError, so every reader that already sets aside a broken file sets this one
    aside too. Kept apart for the message: such a file is not "not valid JSON", and what
    Claude Code does with it is not measured.
    """


def json_trouble(name: str, exc: ValueError) -> str:
    """How a report names a JSON file that did not load: broken, or beyond this reader.

    Written at each check, a valid file holding a 5,000-digit number was "not valid JSON: it
    holds a number too long for this auditor to read" - a sentence that contradicts itself
    (external audit, second pass, 2026-12-23).
    """
    if isinstance(exc, UnreadableJson):
        return (f"'{name}' is not read: {exc}. Nothing in it is audited, and what Claude Code "
                "makes of such a file is not measured.")
    return f"'{name}' is not valid JSON: {exc}"


def load_json(path: Path):
    """A JSON file as Claude Code reads it: a byte order mark dropped, a byte that is not UTF-8 replaced.

    Measured on Claude Code 2.1.357 (2026-12-23, one run each; evidence.json, `files-not-utf8`):
    a `.claude/settings.json` saved in Latin-1 keeps its deny rule in force (`claude -p`),
    and a `.mcp.json` saved in Latin-1 lists its server (`claude mcp list`). Read strictly,
    such a file was "not valid JSON" - an ERROR - and its rules, hooks and servers were not
    audited. The other JSON files are read the same way; for them it is not measured.

    Raises OSError when the file cannot be read, and ValueError for everything `json` cannot
    turn into a value: a syntax error, an integer past the interpreter's digit limit,
    nesting past its recursion limit. Two of the three were not JSONDecodeError, and stopped
    the audit on a traceback (external audit, 2026-12-23).
    """
    try:
        return json.loads(read_lenient(path, "utf-8-sig"))
    except json.JSONDecodeError:
        raise
    except ValueError as exc:
        # Python's own limit, not a rule of JSON: `int` refuses past 4,300 digits.
        raise UnreadableJson("it holds a number too long for this auditor to read") from exc
    except RecursionError as exc:
        raise UnreadableJson("it is nested too deeply for this auditor to read") from exc
