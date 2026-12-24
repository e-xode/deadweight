"""The last line of a report says how many checks ran, not how many exist.

    python3 -m unittest discover -s tests

Until 0.40.0 the text report ended with the size of the catalogue: "Executed 52 check
groups ... All checks passed" on an empty folder, where two checks had run and fifty had
no subject. `checks_executed` in the JSON output carried the same number.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "config-auditor" / "scripts"))

from deadweight_audit.cli import main  # noqa: E402


def run(root: Path, *flags: str) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--root", str(root), *flags])
    return out.getvalue()


LAST_LINE = re.compile(r"Ran (\d+) checks(?: \((?:(\d+) skipped[^;)]*)?(?:; )?(?:(\d+) not run[^)]*)?\))?\.")
REGISTRY = HERE.parent / "skills" / "config-auditor" / "scripts" / "deadweight_audit" / "registry.py"


def counts(text: str) -> tuple[int, int, int]:
    """(ran, skipped, not run) as the last line of a text report gives them."""
    m = LAST_LINE.search(text)
    if not m:
        raise AssertionError(f"no 'Ran N checks' line in: {text[-300:]!r}")
    return int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0)


def dispatched() -> int:
    """How many checks the registry can dispatch: each `run(check_x, ...)` it holds, once."""
    return len(set(re.findall(r"\brun\((check_\w+)", REGISTRY.read_text(encoding="utf-8"))))


def project(root: Path) -> None:
    (root / ".claude" / "skills" / "shop-refunds").mkdir(parents=True)
    (root / "CLAUDE.md").write_text("# shop-api\n\nRun `make test` before any change.\n", encoding="utf-8")
    (root / ".claude" / "skills" / "shop-refunds" / "SKILL.md").write_text(
        "---\nname: shop-refunds\ndescription: \"Handle refund requests in the shop checkout: partial "
        "refunds, chargebacks, refund windows and receipts. Do not use for invoicing.\"\n---\n\nBody.\n",
        encoding="utf-8")


class ChecksRun(unittest.TestCase):
    def check(self, root: Path) -> tuple[int, int, int]:
        """The numbers of the text line, held against the JSON count and the registry."""
        text = run(root)
        ran, skipped, not_run = counts(text)
        self.assertEqual(ran, json.loads(run(root, "--json"))["checks_executed"])
        # Every check the registry holds is in exactly one of the three numbers: summed
        # over the two passes of a repository with two roles, they exceeded the catalogue.
        self.assertEqual(ran + skipped + not_run, dispatched(), text[-300:])
        return ran, skipped, not_run

    def test_an_empty_folder_does_not_pass_every_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            text = run(Path(tmp))
            ran, skipped, _ = self.check(Path(tmp))
        self.assertNotIn("All checks passed", text)
        self.assertLess(ran, 10)
        self.assertGreater(skipped, 30)

    def test_a_project_runs_most_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop-api"
            project(root)
            ran, _, not_run = self.check(root)
        self.assertGreater(ran, 30)
        self.assertEqual(not_run, 0)

    def test_a_repository_with_two_roles_counts_each_check_once(self) -> None:
        # A marketplace that is also a project is audited in two passes. Until the counts
        # were kept as sets, a check that ran in one pass was also "skipped" in the other:
        # more checks than exist, and "most checks had nothing to read here" on a clean one.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop-market"
            project(root)
            (root / ".claude-plugin").mkdir()
            (root / ".claude-plugin" / "marketplace.json").write_text(json.dumps({
                "name": "shop-market", "owner": {"name": "Shop"}, "plugins": []}), encoding="utf-8")
            text = run(root)
            ran, skipped, _ = self.check(root)
        self.assertLessEqual(ran, dispatched())
        self.assertGreater(ran, skipped)
        self.assertNotIn("most checks had nothing to read", text)

    def test_checks_that_wait_for_a_stopped_check_are_counted_apart(self) -> None:
        from deadweight_audit import registry
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop-api"
            project(root)
            def check_skills(ctx, report):
                raise RuntimeError("stopped")

            with mock.patch.object(registry, "check_skills", check_skills):
                text = run(root)
                _, _, not_run = self.check(root)
        self.assertGreater(not_run, 0)
        self.assertIn("not run: they read the list of a check that stopped", text)

    def test_a_check_that_ran_in_one_role_is_not_counted_as_not_run(self) -> None:
        # A plugin that is also a project is audited in two passes. A check that waits for
        # check_skills in the pass where it stopped, and ran in the other, ran: counted in
        # both numbers, the three exceeded the catalogue.
        from deadweight_audit import registry
        real = registry.check_skills

        def check_skills(ctx, report):
            if ctx.layout == "plugin":
                raise RuntimeError("stopped")
            return real(ctx, report)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop-kit"
            project(root)
            (root / "skills" / "shop-labels").mkdir(parents=True)
            (root / "skills" / "shop-labels" / "SKILL.md").write_text(
                (root / ".claude" / "skills" / "shop-refunds" / "SKILL.md").read_text(encoding="utf-8")
                .replace("shop-refunds", "shop-labels"), encoding="utf-8")
            (root / ".claude-plugin").mkdir()
            (root / ".claude-plugin" / "plugin.json").write_text(
                json.dumps({"name": "shop-kit", "version": "1.0.0"}), encoding="utf-8")
            with mock.patch.object(registry, "check_skills", check_skills):
                text = run(root)
                self.check(root)
        self.assertIn("check_skills stopped", text)

    def test_a_stopped_check_takes_nothing_from_the_skipped_ones(self) -> None:
        # A check with no subject in this kind of repository stays "skipped" when check_skills
        # stops. Counted "not run", it made the last line overstate what the stop had cost: by
        # one check in a project, by two in a plugin.
        from deadweight_audit import registry

        def check_skills(ctx, report):
            raise RuntimeError("stopped")

        for kind in ("project", "plugin"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "shop-api"
                project(root)
                if kind == "plugin":
                    (root / "CLAUDE.md").unlink()
                    (root / ".claude").rename(root / "plugin")
                    (root / "plugin" / "skills").rename(root / "skills")
                    (root / ".claude-plugin").mkdir()
                    (root / ".claude-plugin" / "plugin.json").write_text(
                        json.dumps({"name": "shop-kit", "version": "1.0.0"}), encoding="utf-8")
                _, skipped, _ = self.check(root)
                with mock.patch.object(registry, "check_skills", check_skills):
                    _, skipped_after, not_run = self.check(root)
                self.assertGreater(not_run, 0)
                self.assertEqual(skipped_after, skipped)


if __name__ == "__main__":
    unittest.main()
