"""A finding an exemption lowers to INFO is still called a finding.

    python3 -m unittest discover -s tests

`"severity": "INFO"` in `.claude/audit.local.json` keeps the finding in the report, marked
`[excused by overlay]`. Until 0.40.0 the last line of `audit.py` then counted it among the
"measurement(s) (INFO) [that] are not findings", and `deadweight` hid it behind
"N measurement(s) not shown" - on one large repository, 41 of 51 INFO lines were such findings.
"""
from __future__ import annotations

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "skills" / "config-auditor" / "scripts"))

from deadweight_audit.cli import main  # noqa: E402


def command():
    """scripts/deadweight has no .py suffix: load it by path."""
    loader = importlib.machinery.SourceFileLoader("deadweight_bin", str(ROOT / "scripts" / "deadweight"))
    spec = importlib.util.spec_from_loader("deadweight_bin", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def project(root: Path) -> None:
    """One WARN (a deny rule that matches nothing), lowered to INFO by an exemption."""
    (root / ".claude").mkdir(parents=True)
    (root / "CLAUDE.md").write_text("# shop-api\n\nRun `make test` before any change.\n", encoding="utf-8")
    (root / ".claude" / "settings.json").write_text(
        json.dumps({"permissions": {"deny": ["Bash(git:* push --force)"]}}), encoding="utf-8")
    (root / ".claude" / "audit.local.json").write_text(json.dumps({"exemptions": [{
        "check": "42-permissions-rule", "path": ".claude/settings.json", "severity": "INFO",
        "reason": "kept as written until the release freeze ends", "date": "2026-12-23"}]}),
        encoding="utf-8")


def audit(root: Path, *flags: str) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--root", str(root), *flags])
    return out.getvalue()


class ExcusedDownToInfo(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "shop-api"
        project(self.root)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_the_audit_counts_it_apart_from_the_measurements(self) -> None:
        text = audit(self.root)
        findings = json.loads(audit(self.root, "--json"))["findings"]
        excused = [f for f in findings if f["message"].endswith("[excused by overlay]")]
        self.assertEqual([(f["check"], f["severity"]) for f in excused], [("42-permissions-rule", "INFO")])
        infos = sum(f["severity"] == "INFO" for f in findings)
        self.assertIn(f"{infos - 1} measurement(s) (INFO) above are not findings", text)
        self.assertIn("1 finding(s) above are excused down to INFO by .claude/audit.local.json", text)

    def test_the_command_says_what_its_default_view_hides(self) -> None:
        cmd = command()
        cache = Path(self.tmp.name) / "cache.json"
        cache.write_text(audit(self.root, "--json"), encoding="utf-8")
        out = io.StringIO()
        with mock.patch.object(cmd, "cache_path", return_value=cache), \
                mock.patch.object(cmd, "remedy", return_value=""), \
                mock.patch.object(cmd, "statusline_module") as status, \
                mock.patch.dict(os.environ, {"NO_COLOR": "1"}), contextlib.redirect_stdout(out):
            status.return_value.update_available.return_value = ""
            self.assertEqual(cmd.show(self.root, False, False), 0)
        self.assertRegex(out.getvalue(),
                         r"\d+ measurement\(s\) and 1 finding\(s\) excused down to INFO by "
                         r"\.claude/audit\.local\.json not shown")

    def test_a_measurement_under_an_exemption_stays_a_measurement(self) -> None:
        # The exemption below also covers `24-settings-keys`, an INFO line from the start:
        # nothing was lowered, so it is not "excused down to INFO", and the count of excused
        # findings stays at the one WARN the exemption really lowered.
        overlay = self.root / ".claude" / "audit.local.json"
        data = json.loads(overlay.read_text(encoding="utf-8"))
        data["exemptions"].append({"check": "24-settings-keys", "path": ".claude/settings.json",
                                   "severity": "INFO", "reason": "listed for the record",
                                   "date": "2026-12-23"})
        overlay.write_text(json.dumps(data), encoding="utf-8")
        findings = json.loads(audit(self.root, "--json"))["findings"]
        keys = [f for f in findings if f["check"] == "24-settings-keys"]
        self.assertEqual(len(keys), 1)
        self.assertNotIn("[excused by overlay]", keys[0]["message"])
        self.assertIn("1 finding(s) above are excused down to INFO", audit(self.root))


if __name__ == "__main__":
    unittest.main()
