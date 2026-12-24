"""A configuration file holding a value of the wrong JSON type stops no check, and no audit.

    python3 -m unittest discover -s tests

A settings file, a manifest, an overlay are written by hand: any key may hold any JSON
value. Until 0.40.0 the auditor read each key as the type its schema promises. Measured on
0.39.0 with the 1,310 mutations below: 53 cost one check all its findings
(`00-check-crashed`, exit code 0), and 13 stopped the audit on a traceback with no report at
all (a `.claude-plugin/plugin.json` that is not an object, an exemption whose `check` is a
list).

Every key of valid files is replaced, one at a time, by a value of each other shape; the
audit must answer every time, and no check may crash. What a wrong type should be REPORTED
as is held by labelled cases (tests/cases/), not here.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "config-auditor" / "scripts"))

from deadweight_audit.cli import main  # noqa: E402

DESCRIPTION = ("Handle refund requests in the shop checkout: partial refunds, chargebacks, refund "
               "windows and receipts. Do not use for invoicing.")

PROJECT = {
    ".claude/settings.json": {
        "permissions": {"allow": ["Bash(npm test)"], "deny": ["Read(./.env)"], "ask": [],
                        "defaultMode": "plan", "additionalDirectories": ["../shop-ui"]},
        "env": {"SHOP_ENV": "dev"},
        "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
            {"type": "command", "command": "echo checked", "timeout": 5, "if": "Bash(git *)"}]}]},
        "statusLine": {"type": "command", "command": "echo shop", "refreshInterval": 5},
        "skillOverrides": {"shop-refunds": "off"},
        "sandbox": {"network": {"allowLocalBinding": True}},
        "outputStyle": "Explanatory",
        "modelSettings": {"opus": {"autoCompactWindow": 200000}},
        "skillListingBudgetFraction": 0.02, "skillListingMaxDescChars": 1000,
        "agent": "shop-reviewer",
        "enabledPlugins": {"shop-kit@shop-market": True},
        "enabledMcpjsonServers": ["shop-db"],
        "fileSuggestion": {"type": "command", "command": "echo shop"},
    },
    ".mcp.json": {"mcpServers": {
        "shop-db": {"command": "npx", "args": ["-y", "shop-mcp@1.0.0"], "env": {"SHOP_ENV": "dev"}},
        "shop-web": {"type": "http", "url": "https://mcp.shop.example/mcp", "headers": {"X-Shop": "1"}}}},
    ".claude/skills/shop-refunds/evals/evals.json": {"skill_name": "shop-refunds", "schema": "evals/1", "evals": [
        # `assertions` alone: beside `expectations` the code never reads them, and their repairs
        # went untested (external audit, 2026-12-23).
        {"id": 1, "prompt": "p", "assertions": [{"text": "t"}]},
        {"id": 2, "prompt": "p", "expectations": ["x"], "expected_output": "y"}]},
    ".claude/audit.local.json": {"profile": "doc", "exemptions": [
        {"check": "11-english-only", "path": ".claude/skills/shop-refunds/SKILL.md",
         "reason": "bilingual glossary", "date": "2026-01-01"}],
        "thresholds": {"CLAUDE_MD_MAX_LINES": {"value": 300, "reason": "ops repository", "date": "2026-01-01"}}},
}
PLUGIN = {
    ".claude-plugin/plugin.json": {
        "name": "shop-kit", "version": "1.0.0", "skills": "./skills", "agents": ["./agents/shop-reviewer.md"],
        "commands": {"refund": {"source": "./commands/refund.md"}}, "hooks": "./hooks/hooks.json",
        "mcpServers": {"shop-db": {"command": "npx", "args": ["-y", "shop-mcp@1.0.0"]}},
        "experimental": {"themes": ["./themes"]}},
    ".claude-plugin/marketplace.json": {"name": "shop-market", "plugins": [
        {"name": "shop-kit", "version": "1.0.0", "source": "./"}]},
    "hooks/hooks.json": {"hooks": {"PostToolUse": [{"matcher": "Edit", "hooks": [
        {"type": "command", "command": "echo edited", "timeout": 5}]}]}},
    ".mcp.json": {"mcpServers": {"shop-db": {"command": "npx", "args": ["-y", "shop-mcp@1.0.0"]}}},
}
# A falsy and a truthy value of each JSON type: `0`, `[]` and `{}` pass an `x or default` guard
# that `7`, `[1]` and `{"k": "v"}` do not. Lists of the wrong items are their own shape.
REPLACEMENTS = [None, True, 0, 7, "text", [], [1], [{}], {}, {"k": "v"}]


def paths(node, prefix=()):
    yield prefix
    if isinstance(node, dict):
        for key, value in node.items():
            yield from paths(value, prefix + (key,))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from paths(value, prefix + (index,))


def mutated(doc, path, value):
    if not path:
        return value
    clone = json.loads(json.dumps(doc))
    node = clone
    for step in path[:-1]:
        node = node[step]
    node[path[-1]] = value
    return clone


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def build(root: Path, kind: str) -> dict:
    skill = f"---\nname: shop-refunds\ndescription: {DESCRIPTION}\n---\n\nBody.\n"
    agent = ("---\nname: shop-reviewer\ndescription: Review shop code changes before merge. "
             "Do not use for writing code.\n---\n\nReview.\n")
    if kind == "project":
        write(root / "CLAUDE.md", "# shop-api\n\nRun `make test` before any change.\n")
        write(root / ".claude/skills/shop-refunds/SKILL.md", skill)
        write(root / ".claude/agents/shop-reviewer.md", agent)
        files = PROJECT
    else:
        write(root / "skills/shop-refunds/SKILL.md", skill)
        write(root / "agents/shop-reviewer.md", agent)
        write(root / "commands/refund.md", "---\ndescription: Refund an order.\n---\n\nRefund.\n")
        files = PLUGIN
    for rel, doc in files.items():
        write(root / rel, json.dumps(doc))
    return files


def problems(root: Path, *flags: str) -> list[str]:
    """What went wrong in one audit: an exception that left it, or a check that crashed."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            main(["--root", str(root), "--json", "--all", *flags])
        findings = json.loads(out.getvalue())["findings"]
    except Exception as exc:  # noqa: BLE001 - the defect this test exists for
        return [f"the audit stopped on {type(exc).__name__}: {exc}"]
    return [f["message"].split(". Its findings")[0] for f in findings if f["check"] == "00-check-crashed"]


class WrongTypes(unittest.TestCase):
    def test_no_value_of_the_wrong_type_stops_a_check(self) -> None:
        failures: list[str] = []
        audits = 0
        for kind in ("project", "plugin"):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "shop-api"
                files = build(root, kind)
                self.assertEqual(problems(root), [], f"the unmutated {kind} must audit cleanly")
                for rel, doc in files.items():
                    for path in paths(doc):
                        for value in REPLACEMENTS:
                            write(root / rel, json.dumps(mutated(doc, path, value)))
                            audits += 1
                            where = ".".join(map(str, path)) or "<the whole file>"
                            failures += [f"{kind} {rel}: {where} = {json.dumps(value)}: {p}"
                                         for p in problems(root)]
                    write(root / rel, json.dumps(doc))
                shutil.rmtree(root, ignore_errors=True)
        self.assertGreater(audits, 1000)                  # the mutation set did not shrink to nothing
        self.assertEqual(failures[:10], [], f"{len(failures)} of {audits} mutations crashed")

    def test_no_value_of_the_wrong_type_stops_the_floor_check(self) -> None:
        # `.claude/audit/floor.json` is written by `--set-floor` and merged by hand: until
        # 0.40.0 `"errors": null` stopped `--check-floor` on a traceback, with no report.
        failures: list[str] = []
        audits = 0
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop-api"
            build(root, "project")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                main(["--root", str(root), "--set-floor"])
            floor = root / ".claude" / "audit" / "floor.json"
            doc = json.loads(floor.read_text(encoding="utf-8"))
            self.assertIn("errors", doc)
            for path in paths(doc):
                for value in REPLACEMENTS + [[[1]], [{"k": "v"}], 1e400]:
                    write(floor, json.dumps(mutated(doc, path, value)))
                    audits += 1
                    where = ".".join(map(str, path)) or "<the whole file>"
                    failures += [f"floor.json: {where} = {json.dumps(value)}: {p}"
                                 for p in problems(root, "--check-floor")]
        self.assertGreater(audits, 50)
        self.assertEqual(failures[:10], [], f"{len(failures)} of {audits} mutations crashed")

    def test_a_floor_with_counts_that_are_not_numbers_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop-api"
            build(root, "project")
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                main(["--root", str(root), "--set-floor"])
            floor = root / ".claude" / "audit" / "floor.json"
            doc = json.loads(floor.read_text(encoding="utf-8"))
            for value in (None, "two", [0], True):
                write(floor, json.dumps({**doc, "errors": value}))
                out = io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                    code = main(["--root", str(root), "--json", "--check-floor"])
                found = [f for f in json.loads(out.getvalue())["findings"] if f["check"] == "34-floor"]
                self.assertEqual([f["severity"] for f in found], ["ERROR"], json.dumps(value))
                self.assertIn("whole numbers", found[0]["message"])
                self.assertEqual(code, 1, json.dumps(value))


class HostileValues(unittest.TestCase):
    """Values no schema promises and no mutation above produces: each stopped a check or the audit."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "shop-api"
        build(self.root, "project")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_a_file_nested_past_the_recursion_limit(self) -> None:
        # 200,000 levels: RecursionError is not a ValueError, and left every reader.
        for rel in (".claude/settings.json", ".mcp.json", ".claude/audit.local.json",
                    ".claude/skills/shop-refunds/evals/evals.json"):
            original = (self.root / rel).read_text(encoding="utf-8")
            write(self.root / rel, "[" * 200_000 + "]" * 200_000)
            self.assertEqual(problems(self.root), [], rel)
            write(self.root / rel, original)

    def test_a_number_python_refuses_to_convert(self) -> None:
        for rel in (".claude/settings.json", ".mcp.json", ".claude/audit.local.json"):
            original = (self.root / rel).read_text(encoding="utf-8")
            write(self.root / rel, '{"cleanupPeriodDays": ' + "9" * 5_000 + "}")
            self.assertEqual(problems(self.root), [], rel)
            write(self.root / rel, original)

    def test_an_infinite_number(self) -> None:
        write(self.root / ".claude/settings.json", '{"skillListingMaxDescChars": 1e999, '
                                                   '"skillListingBudgetFraction": 1e999}')
        write(self.root / ".claude/audit.local.json",
              '{"thresholds": {"CLAUDE_MD_MAX_LINES": {"value": 1e999, "reason": "ops", "date": "2026-01-01"},'
              ' "OVERLAP_THRESHOLD": {"value": 1e999, "reason": "ops", "date": "2026-01-01"}}}')
        self.assertEqual(problems(self.root), [])


if __name__ == "__main__":
    unittest.main()
