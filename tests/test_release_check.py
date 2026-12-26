"""The check a pull request passes before it can reach main (.github/scripts/release_check.py)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "release_check.py"
spec = importlib.util.spec_from_file_location("release_check", SCRIPT)
release_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_check)

AUDITOR = "skills/config-auditor/scripts/deadweight_audit/checks/shop.py"


class ReleaseCheckTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q", "-b", "main")
        self.release("1.0.0", "First.")
        self.write(".claude/audit/floor.json", json.dumps({"audit_sha": "aaaa1111"}))
        self.write(AUDITOR, "RULE = 1\n")
        self.write("README.md", "shop\n")
        self.commit()
        self.base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.root, check=True,
                                   capture_output=True, text=True).stdout.strip()
        real = (release_check.auditor_sha, release_check.count_tests)
        self.addCleanup(lambda: (setattr(release_check, "auditor_sha", real[0]),
                                 setattr(release_check, "count_tests", real[1])))
        release_check.auditor_sha = lambda root: "aaaa1111"
        release_check.count_tests = lambda root: release_check.MIN_TESTS

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                       cwd=self.root, check=True, capture_output=True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def release(self, version, first_paragraph, listed=None):
        self.write(".claude-plugin/plugin.json", json.dumps({"version": version}))
        self.write(".claude-plugin/marketplace.json", json.dumps({"plugins": [{"version": listed or version}]}))
        self.write("CHANGELOG.md", f"# Changelog\n\n## {version}\n\n{first_paragraph}\n")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def failures(self):
        self.commit()
        return " | ".join(release_check.check(self.root, self.base))

    def test_a_shipped_change_with_a_higher_version_passes(self):
        self.write("README.md", "shop, again\n")
        self.release("1.0.1", "Words.")
        self.assertEqual(self.failures(), "")

    def test_a_shipped_change_without_a_higher_version_fails(self):
        self.write("README.md", "shop, again\n")
        self.assertIn("did not go up", self.failures())

    def test_a_change_outside_what_ships_needs_no_version(self):
        self.write(".github/workflows/x.yml", "name: x\n")
        self.write("tests/test_x.py", "\n")
        self.assertEqual(self.failures(), "")

    def test_the_two_manifests_must_agree(self):
        self.release("1.0.1", "Words.", listed="1.0.0")
        self.assertIn("marketplace entry says", self.failures())

    def test_the_version_needs_its_changelog_section(self):
        self.release("1.1.0", "Words.")
        self.write("CHANGELOG.md", "# Changelog\n\n## 1.0.0\n\nFirst.\n")
        self.assertIn("no '## 1.1.0' section", self.failures())

    def test_an_auditor_change_is_not_a_patch(self):
        self.write(AUDITOR, "RULE = 2\n")
        self.release("1.0.1", "`audit.py` changed.")
        self.assertIn("at least a minor bump", self.failures())

    def test_an_auditor_change_is_announced_first(self):
        self.write(AUDITOR, "RULE = 2\n")
        self.release("1.1.0", "A new rule.")
        self.assertIn("must name audit.py", self.failures())
        self.release("1.1.0", "`audit.py` changed: a new rule.")
        self.assertEqual(self.failures(), "")

    def test_a_floor_from_another_auditor_fails(self):
        self.write(".github/x", "x\n")
        release_check.auditor_sha = lambda root: "bbbb2222"
        self.assertIn("audit floor was recorded", self.failures())

    def test_a_suite_that_lost_its_tests_fails(self):
        self.write(".github/x", "x\n")
        release_check.count_tests = lambda root: 0
        self.assertIn("only 0 tests", self.failures())


if __name__ == "__main__":
    unittest.main()
