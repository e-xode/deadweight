"""What the auditor assumes about itself, held in place.

    python3 -m unittest discover -s tests

Each test names an assumption that no finding on an audited repository would reveal if
it broke: the auditor reading its own files, its identity, and the state of one audit.
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "skills" / "config-auditor" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from deadweight_audit.catalog import known_check_ids  # noqa: E402
from deadweight_audit.cli import main  # noqa: E402
from deadweight_audit.identity import PACKAGE_DIR, instrument_files  # noqa: E402

CLAUDE_MD = "# shop-api\n\nRun `make test` before any change.\n"


def audit(root: Path) -> list[dict]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--root", str(root), "--json", "--all"])
    return json.loads(out.getvalue())["findings"]


def sha_of(scripts: Path) -> str:
    """The identity as a fresh interpreter computes it for the copied auditor."""
    code = ("import sys; sys.path.insert(0, sys.argv[1]); "
            "from deadweight_audit.identity import audit_sha; print(audit_sha())")
    return subprocess.run([sys.executable, "-B", "-c", code, str(scripts)], capture_output=True,
                          text=True, check=True).stdout.strip()


class Identity(unittest.TestCase):
    """The floor records the auditor's sha; the sha must move exactly when a count can."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.skill = Path(self.tmp.name) / "config-auditor"
        shutil.copytree(SCRIPTS, self.skill / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        self.scripts = self.skill / "scripts"
        self.before = sha_of(self.scripts)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def edit(self, rel: str, old: str, new: str) -> None:
        f = self.scripts / rel
        text = f.read_text(encoding="utf-8")
        self.assertIn(old, text)
        f.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_any_module_changes_it(self) -> None:
        f = self.scripts / "deadweight_audit" / "checks" / "skills.py"
        f.write_text(f.read_text(encoding="utf-8") + "\nCHANGED = 1\n", encoding="utf-8")
        self.assertNotEqual(sha_of(self.scripts), self.before)

    def test_the_entry_point_changes_it(self) -> None:
        f = self.scripts / "audit.py"
        f.write_text(f.read_text(encoding="utf-8") + "\nCHANGED = 1\n", encoding="utf-8")
        self.assertNotEqual(sha_of(self.scripts), self.before)

    def test_a_constant_changes_it(self) -> None:
        # The vocabulary is code: one number moved is a different instrument (0.38.0 moved this one).
        self.edit("deadweight_audit/vocabulary/frontmatter.py",
                  "AUTO_COMPACT_WINDOW_MIN = 100_000", "AUTO_COMPACT_WINDOW_MIN = 100_001")
        self.assertNotEqual(sha_of(self.scripts), self.before)

    def test_a_string_with_a_hash_sign_changes_it(self) -> None:
        # `#` inside a string is not a comment: tokenize, not a regex, finds comments.
        self.edit("deadweight_audit/vocabulary/frontmatter.py",
                  "AUTO_COMPACT_WINDOW_MIN = 100_000", "AUTO_COMPACT_WINDOW_MIN = 100_000; X = '# not a comment'")
        changed = sha_of(self.scripts)
        self.edit("deadweight_audit/vocabulary/frontmatter.py", "'# not a comment'", "'# not a comment!'")
        self.assertNotEqual(sha_of(self.scripts), changed)

    def test_comments_docstrings_and_blank_lines_do_not(self) -> None:
        # 0.38.0 (A1): a comment cannot move a finding, so it must not break every floor.
        f = self.scripts / "deadweight_audit" / "report.py"
        f.write_text("# a new header comment\n\n" + f.read_text(encoding="utf-8").replace(
            '"""Severity of a house convention', '"""Severity of a house convention, reworded.\n\n    More.\n    ', 1)
            + "\n\n# trailing comment   \n", encoding="utf-8")
        self.edit("audit.py", "# The auditor is the", "# Reworded: the auditor is the")
        self.edit("deadweight_audit/identity.py", '"""The instrument', '"""Reworded: the instrument')
        self.assertEqual(sha_of(self.scripts), self.before)

    def test_no_module_reads_a_docstring(self) -> None:
        # The sha ignores docstrings: a module that read one at run time (`__doc__`,
        # inspect.getdoc) could move a finding under an unchanged sha.
        readers = []
        for f in instrument_files():
            for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Attribute) and node.attr in ("__doc__", "getdoc", "cleandoc")) \
                        or (isinstance(node, ast.Name) and node.id == "__doc__"):
                    readers.append(f.name)
        self.assertEqual(readers, [])

    def test_canonical_source_keeps_code_and_drops_the_rest(self) -> None:
        # Pinned output: the same text under every Python the CI runs (3.11 on three systems)
        # and locally; a tokenizer or ast change that moved a span would fail here first.
        from deadweight_audit.identity import canonical_source
        src = ('#!/usr/bin/env python3\r\n"""Module doc."""\r\nimport re  # why\r\n\r\n'
               'def f(x):\n    """Doc \u00e9,\n    on two lines."""\n    s = "# kept"  # dropped\n'
               "    return f'{x}#'\n\nclass C:\n    'doc'\n    y = '\u00e9'; z = \"\"\"not a doc\"\"\"\n")
        self.assertEqual(canonical_source(src),
                         "import re\ndef f(x):\n    s = \"# kept\"\n    return f'{x}#'\n"
                         "class C:\n    y = '\u00e9'; z = \"\"\"not a doc\"\"\"\n")

    def test_documentation_and_bytecode_do_not(self) -> None:
        (self.skill / "references").mkdir()
        (self.skill / "references" / "x.md").write_text("doctrine\n", encoding="utf-8")
        (self.scripts / "README.md").write_text("notes\n", encoding="utf-8")
        (self.scripts / "deadweight_audit" / "__pycache__").mkdir()
        (self.scripts / "deadweight_audit" / "__pycache__" / "x.pyc").write_bytes(b"\0")
        self.assertEqual(sha_of(self.scripts), self.before)

    def test_line_endings_do_not(self) -> None:
        # git may check the same commit out with CRLF on Windows.
        for f in (self.scripts / "deadweight_audit").rglob("*.py"):
            f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(sha_of(self.scripts), self.before)


class ReadsItself(unittest.TestCase):
    """The auditor reads its own source in three places; each must see the whole package."""

    def test_check_ids_come_from_every_module(self) -> None:
        ids = known_check_ids()
        for expected in ("00-check-crashed", "01-claude-md-lines", "46-doctrine-copy",
                         "55-cursor-rule-ignored", "31-overlay-threshold"):
            self.assertIn(expected, ids)

    def test_documented_flags_are_found_in_the_package(self) -> None:
        # Auditing this plugin, 37 reads the flags its documentation shows from the
        # auditor's source. Found nowhere, it would fall silent instead of failing.
        src = "".join(f.read_text(encoding="utf-8") for f in instrument_files())
        for flag in ("--root", "--json", "--all", "--set-floor", "--check-floor", "--layout"):
            self.assertIn(f'"{flag}"', src)

    def test_no_module_reads_the_references(self) -> None:
        # The identity covers the package's Python source only. A check that read the
        # plugin's references/ at run time would change findings under an unchanged sha -
        # 46 did until 0.21.0. Its vocabulary is frozen in vocabulary/doctrine.py instead.
        readers = []
        for f in PACKAGE_DIR.rglob("*.py"):
            for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Name) and node.id == "SKILL_DIR":
                    readers.append(f.name)
        self.assertEqual([r for r in readers if r != "identity.py"], [])


class OneAuditLeavesNothing(unittest.TestCase):
    """Until 0.21.0 an overridden threshold was written into the module's globals."""

    def test_an_override_does_not_reach_the_next_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            moved, plain = Path(tmp) / "shop-api", Path(tmp) / "shop-web"
            for root in (moved, plain):
                (root / ".claude").mkdir(parents=True)
                (root / "CLAUDE.md").write_bytes(CLAUDE_MD.encode("utf-8"))
            (moved / ".claude" / "audit.local.json").write_text(json.dumps({"thresholds": {
                "CLAUDE_MD_MAX_LINES": {"value": 1, "reason": "test", "date": "2026-09-29"}}}),
                encoding="utf-8")
            lines = lambda fs: [f for f in fs if f["check"] == "01-claude-md-lines"]  # noqa: E731
            self.assertEqual(len(lines(audit(moved))), 1)
            self.assertEqual(lines(audit(plain)), [])



class HomeDirectory(unittest.TestCase):
    """The home directory holds USER-scope configuration: project rules are not applied to it
    (anthropics/claude-code#93109, 2026-10-08: 8 errors and 6 warnings on one machine)."""

    def test_home_is_not_audited_as_a_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".claude" / "agents").mkdir(parents=True)
            (home / ".claude" / "settings.json").write_text('{"permissions": {"defaultMode": "plan"}}\n')
            r = subprocess.run([sys.executable, str(SCRIPTS / "audit.py"), "--root", str(home), "--json"],
                               capture_output=True, text=True,
                               env={**os.environ, "HOME": str(home), "USERPROFILE": str(home)})
            findings = json.loads(r.stdout)["findings"]
            self.assertEqual([f for f in findings if f["severity"] in ("ERROR", "WARN")], [])
            self.assertTrue(any("home directory" in f["message"] for f in findings if f["check"] == "00-layout"))


class Overlay(unittest.TestCase):
    """The overlay's own ids: a renamed id keeps working, and only emitted ids are exemptable."""

    def write(self, root: Path, exemptions: list[dict], thresholds: dict | None = None) -> None:
        (root / ".claude").mkdir(parents=True, exist_ok=True)
        (root / "CLAUDE.md").write_bytes(CLAUDE_MD.encode("utf-8"))
        local = {"exemptions": [{"path": "CLAUDE.md", "reason": "test", "date": "2026-10-08", **e}
                                for e in exemptions]}
        if thresholds:
            local["thresholds"] = thresholds
        (root / ".claude" / "audit.local.json").write_text(json.dumps(local), encoding="utf-8")

    def test_an_alias_is_reported_and_still_exempts(self) -> None:
        # An alias added for this test only: patch.dict restores the shipped aliases after it,
        # which later tests in the same process rely on (audit externe 3, g9-01).
        from unittest import mock
        from deadweight_audit.catalog import CHECK_ID_ALIASES
        with mock.patch.dict(CHECK_ID_ALIASES, {"01-claude-md-lines-old": "01-claude-md-lines"}):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "shop-api"
                self.write(root, [{"check": "01-claude-md-lines-old"}],
                           {"CLAUDE_MD_MAX_LINES": {"value": 1, "reason": "test", "date": "2026-10-08"}})
                found = audit(root)
        checks = [f["check"] for f in found]
        self.assertIn("31-overlay-alias", checks)
        self.assertNotIn("01-claude-md-lines", checks)
        self.assertNotIn("31-overlay-unknown-check", checks)

    def test_the_alias_test_leaves_the_shipped_aliases_in_place(self) -> None:
        # Run in-process before or after the labelled cases, the test above must not erase
        # `34-audit-sha` -> `34-floor` (audit externe 3, g9-01). A test-hygiene guard: it checks
        # the test suite, not the auditor, and passes on an auditor without the fix; the alias
        # in a full run is the labelled case 31-alias-34-audit-sha (external audit 4, te-01).
        from deadweight_audit.catalog import CHECK_ID_ALIASES
        before = dict(CHECK_ID_ALIASES)
        self.test_an_alias_is_reported_and_still_exempts()
        self.assertEqual(CHECK_ID_ALIASES, before)
        self.assertEqual(CHECK_ID_ALIASES.get("34-audit-sha"), "34-floor")

    @staticmethod
    def emitted() -> set[str]:
        """Ids passed literally to `report.add`. known_check_ids() cannot answer this: it reads
        every quoted id in the package, the lists that name them included."""
        out = set()
        for f in instrument_files():
            for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add" \
                        and n.args and isinstance(n.args[0], ast.Constant):
                    out.add(n.args[0].value)
        return out

    def test_every_unexemptable_id_is_emitted(self) -> None:
        # Until 0.23.0 the set named `34-audit-sha`, which no code emits (the ratchet is 34-floor).
        from deadweight_audit.overlay import UNEXEMPTABLE
        self.assertEqual(sorted(UNEXEMPTABLE - self.emitted()), [])

    def test_every_emitted_id_is_known(self) -> None:
        # Until 0.26.0 known_check_ids() read `\d{2}-` only: an exemption for the emitted
        # `08b-agent-description` excused the finding and was still reported as never emitted.
        self.assertEqual(sorted(self.emitted() - known_check_ids()), [])

    def test_no_check_group_reads_as_an_id_nothing_emits(self) -> None:
        # "43-mcp" in CHECKS made an exemption for `43-mcp` pass the typo guard and excuse nothing.
        import re
        from deadweight_audit.catalog import CHECKS
        ids = [c for c in CHECKS if re.fullmatch(r"\d{2}-[a-z0-9-]+", c)]
        self.assertEqual(sorted(set(ids) - self.emitted()), [])



class OutputContract(unittest.TestCase):
    """`--json`, `floor.json` and `--version` are read by other tools: their shape is versioned (0.38.0)."""

    MANIFEST = HERE.parent / ".claude-plugin" / "plugin.json"

    def run_audit(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", str(SCRIPTS / "audit.py"), *args],
                              capture_output=True, text=True)

    def project(self, tmp: str) -> Path:
        root = Path(tmp) / "shop-api"
        root.mkdir()
        (root / "CLAUDE.md").write_bytes(CLAUDE_MD.encode("utf-8"))
        return root

    def test_json_keys(self) -> None:
        # A key added, renamed or dropped is a contract change: raise OUTPUT_SCHEMA with it.
        from deadweight_audit.identity import OUTPUT_SCHEMA
        with tempfile.TemporaryDirectory() as tmp:
            out = json.loads(self.run_audit("--root", str(self.project(tmp)), "--json").stdout)
        self.assertEqual(list(out), ["schema", "plugin_version", "checks_executed", "layout",
                                     "audit_sha", "counts", "findings"])
        self.assertEqual(out["schema"], OUTPUT_SCHEMA)
        self.assertEqual(set(out["findings"][0]), {"check", "severity", "message", "location"})

    def test_version_exits_0_with_the_manifest_version(self) -> None:
        version = json.loads(self.MANIFEST.read_text(encoding="utf-8"))["version"]
        r = self.run_audit("--version")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith(f"deadweight {version} (auditor "), r.stdout)

    def test_floor_records_its_format_and_the_plugin_version(self) -> None:
        from deadweight_audit.identity import FLOOR_SCHEMA
        version = json.loads(self.MANIFEST.read_text(encoding="utf-8"))["version"]
        with tempfile.TemporaryDirectory() as tmp:
            root = self.project(tmp)
            self.run_audit("--root", str(root), "--set-floor")
            floor = json.loads((root / ".claude" / "audit" / "floor.json").read_text(encoding="utf-8"))
        self.assertEqual((floor["schema"], floor["plugin_version"]), (FLOOR_SCHEMA, version))

    def floor_findings(self, floor: dict) -> list[dict]:
        with tempfile.TemporaryDirectory() as tmp:
            root = self.project(tmp)
            (root / ".claude" / "audit").mkdir(parents=True)
            (root / ".claude" / "audit" / "floor.json").write_text(json.dumps(floor), encoding="utf-8")
            r = self.run_audit("--root", str(root), "--json", "--check-floor")
        return [f for f in json.loads(r.stdout)["findings"] if f["check"] == "34-floor"]

    def test_a_floor_without_schema_is_read_and_named_old(self) -> None:
        # What every floor of the fleet is on the day 0.38.0 ships: no field, another sha.
        found = self.floor_findings({"date": "2026-11-14", "layout": "project", "audit_sha": "d01d0ca0",
                                     "errors": 0, "warnings": 0, "error_ids": [], "warning_ids": []})
        self.assertEqual([f["severity"] for f in found], ["WARN"])
        self.assertIn("written before 0.38.0", found[0]["message"])
        self.assertIn("--set-floor", found[0]["message"])

    def test_a_floor_from_a_newer_format_is_not_compared(self) -> None:
        found = self.floor_findings({"schema": 99, "date": "2030-01-01", "audit_sha": "ffffffff",
                                     "errors": 0, "warnings": 0})
        self.assertEqual([f["severity"] for f in found], ["WARN"])
        self.assertIn("format 99", found[0]["message"])
        self.assertIn("Nothing is compared", found[0]["message"])

class DegradedFloor(unittest.TestCase):
    """A2 (0.38.0): a floor compares across a vocabulary-only change, and says so; a logic change
    still refuses. Each test sets the floor with one copy of the auditor and checks it with an
    edited copy, as a consumer does across a plugin update."""

    AGENT = "---\nname: shop-qa\ndescription: Review shop checkout changes before merge.\ntools: Read, Grep\n---\n\nReview.\n"

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.scripts = base / "config-auditor" / "scripts"
        shutil.copytree(SCRIPTS, self.scripts, ignore=shutil.ignore_patterns("__pycache__"))
        self.root = base / "shop-api"
        (self.root / ".claude" / "agents").mkdir(parents=True)
        (self.root / "CLAUDE.md").write_bytes(CLAUDE_MD.encode("utf-8"))
        (self.root / ".claude" / "agents" / "shop-qa.md").write_text(self.AGENT, encoding="utf-8")
        self.run_copy("--set-floor")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_copy(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-B", str(self.scripts / "audit.py"), "--root", str(self.root),
                               *args], capture_output=True, text=True)

    def edit(self, rel: str, old: str, new: str) -> None:
        f = self.scripts / rel
        text = f.read_text(encoding="utf-8")
        self.assertIn(old, text)
        f.write_text(text.replace(old, new, 1), encoding="utf-8")

    def check(self) -> tuple[int, list[dict]]:
        r = self.run_copy("--json", "--check-floor")
        return r.returncode, [f for f in json.loads(r.stdout)["findings"] if f["check"] == "34-floor"]

    def test_the_floor_records_both_parts(self) -> None:
        floor = json.loads((self.root / ".claude" / "audit" / "floor.json").read_text(encoding="utf-8"))
        self.assertRegex(floor["logic_sha"], r"^[0-9a-f]{8}$")
        self.assertRegex(floor["vocabulary_sha"], r"^[0-9a-f]{8}$")

    def test_a_vocabulary_change_compares_and_names_the_part_that_moved(self) -> None:
        # A tool the docs list, added: the auditor's sha moves, its logic does not.
        self.edit("deadweight_audit/vocabulary/tools.py", '"Agent", "Artifact",', '"Agent", "Artifact", "ShopTool",')
        rc, found = self.check()
        self.assertEqual(rc, 0)
        self.assertEqual(len(found), 1, found)
        self.assertEqual(found[0]["severity"], "NOTICE")
        self.assertIn("Degraded comparison: vocabulary changed, logic unchanged", found[0]["message"])
        self.assertIn("against 0/0 (equal)", found[0]["message"])

    def test_a_vocabulary_change_that_adds_a_finding_names_its_id(self) -> None:
        # `Grep` dropped from the known tools: the agent now grants an unknown tool (WARN 23).
        self.edit("deadweight_audit/vocabulary/tools.py", '"Glob", "Grep",', '"Glob",')
        rc, found = self.check()
        self.assertEqual(rc, 0)                     # a rise the vocabulary may explain: reported, not failed
        self.assertEqual([f["severity"] for f in found], ["WARN"])
        self.assertIn("(higher)", found[0]["message"])
        self.assertIn("23-agent-tools", found[0]["message"])

    def assert_refused(self) -> None:
        rc, found = self.check()
        self.assertEqual(rc, 0)
        self.assertEqual(len(found), 1, found)
        self.assertIn("nothing is compared", found[0]["message"])
        self.assertIn("The logic changed", found[0]["message"])
        self.assertNotIn("Degraded", found[0]["message"])

    def test_a_logic_change_still_refuses(self) -> None:
        self.edit("deadweight_audit/checks/agents.py", "unknown = []", "unknown: list = []")
        self.assert_refused()

    def test_a_function_of_the_vocabulary_package_is_logic(self) -> None:
        self.edit("deadweight_audit/vocabulary/tools.py", 'if name == "*" or', 'if name in ("*",) or')
        self.assert_refused()

    def test_a_list_kept_in_a_check_module_is_logic(self) -> None:
        # Misfiled as logic, a list change refuses: the strict answer, never a wrong comparison.
        self.edit("deadweight_audit/checks/agent_names.py", '"claude-code-guide", "web-fetch"',
                  '"claude-code-guide", "web-fetch", "shop-guide"')
        self.assert_refused()

    def test_a_computed_value_in_the_vocabulary_package_is_logic(self) -> None:
        self.edit("deadweight_audit/vocabulary/frontmatter.py", "AUTO_COMPACT_WINDOW_MIN = 100_000",
                  "AUTO_COMPACT_WINDOW_MIN = int('100000')")
        self.assert_refused()

    def test_a_comment_compares_strictly(self) -> None:
        self.edit("deadweight_audit/checks/agents.py", "unknown = []", "unknown = []  # reworded")
        rc, found = self.check()
        self.assertEqual((rc, [f["severity"] for f in found]), (0, ["INFO"]))
        self.assertIn("At the floor", found[0]["message"])

    def test_a_floor_from_0_37_0_gives_a_migration_message(self) -> None:
        path = self.root / ".claude" / "audit" / "floor.json"
        path.write_text(json.dumps({"date": "2026-11-14", "layout": "project", "audit_sha": "d01d0ca0",
                                    "errors": 0, "warnings": 0, "error_ids": [], "warning_ids": []}),
                        encoding="utf-8")
        rc, found = self.check()
        self.assertEqual((rc, [f["severity"] for f in found]), (0, ["WARN"]))
        self.assertIn("written before 0.38.0", found[0]["message"])
        self.assertIn("This floor predates 0.38.0", found[0]["message"])
        self.assertIn("--set-floor", found[0]["message"])


if __name__ == "__main__":
    unittest.main()
