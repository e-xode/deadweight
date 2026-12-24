"""A skill folder the filesystem makes unusual stops no check.

    python3 -m unittest discover -s tests

Three shapes the labelled cases cannot hold - they are written inside one temporary
directory, with ordinary permissions - and that each stopped a check or the whole audit on
the first candidate of 0.40.0 (external audit, 2026-12-23):

- a skill folder that is a link to a folder outside the repository (a shared skills
  checkout): `check_skills` stopped on a ValueError, in a project and in a plugin, and with
  it every check that reads the skill list;
- a folder that cannot be entered, on Python up to 3.11, where `Path.is_file()` raises
  instead of answering False; and a folder the checks list themselves (`skills/`, `.claude/`,
  a folder `plugin.json` lists), where `iterdir()` raises on every Python (second pass);
- a `.git/` folder inside the configuration (a skill that is its own checkout), which the
  walk must not read as configuration.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent / "skills" / "config-auditor" / "scripts" / "deadweight_audit"
sys.path.insert(0, str(PACKAGE.parent))

from deadweight_audit.cli import main  # noqa: E402

DESCRIPTION = ("Handle refund requests in the shop checkout: partial refunds, chargebacks, refund "
               "windows and receipts. Do not use for invoicing.")
DEAD_LINK = "See [the policy](./gone.md).\n"


def skill(name: str, body: str = "Body.\n") -> str:
    return f"---\nname: {name}\ndescription: \"{DESCRIPTION}\"\n---\n\n{body}"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def audit(root: Path) -> list[dict]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--root", str(root), "--json", "--all"])
    return json.loads(out.getvalue())["findings"]


class SkillFolders(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "shop-api"
        self.outside = Path(self.tmp.name) / "shared-skills" / "shop-labels"
        write(self.outside / "SKILL.md", skill("shop-labels", DEAD_LINK))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def found(self) -> list[tuple[str, str]]:
        findings = audit(self.root)
        self.assertEqual([f["message"] for f in findings if f["check"] == "00-check-crashed"], [])
        return [(f["check"], Path(f["location"]).parent.name) for f in findings]

    def link(self, at: Path) -> None:
        at.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.symlink(self.outside, at, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:          # Windows without the privilege
            self.skipTest(f"cannot create a symbolic link here: {exc}")

    def test_a_linked_skill_folder_in_a_project_is_audited(self) -> None:
        write(self.root / "CLAUDE.md", "# shop-api\n")
        write(self.root / ".claude/skills/shop-refunds/SKILL.md", skill("shop-refunds", DEAD_LINK))
        self.link(self.root / ".claude/skills/shop-labels")
        found = self.found()
        self.assertIn(("07-skill-broken-link", "shop-refunds"), found)
        self.assertIn(("07-skill-broken-link", "shop-labels"), found)

    def test_a_linked_skill_folder_in_a_plugin_is_audited(self) -> None:
        write(self.root / ".claude-plugin/plugin.json", json.dumps({"name": "shop-kit", "version": "1.0.0"}))
        write(self.root / "skills/shop-refunds/SKILL.md", skill("shop-refunds", DEAD_LINK))
        self.link(self.root / "skills/shop-labels")
        found = self.found()
        self.assertIn(("07-skill-broken-link", "shop-refunds"), found)
        self.assertIn(("07-skill-broken-link", "shop-labels"), found)

    def test_a_linked_folder_the_manifest_lists_does_not_load_and_is_said_so(self) -> None:
        # "a path that resolves outside the plugin root doesn't load" (plugins-reference):
        # reported as such, and the skills of `skills/` are audited all the same.
        write(self.root / ".claude-plugin/plugin.json",
              json.dumps({"name": "shop-kit", "version": "1.0.0", "skills": ["./extra/shop-labels"]}))
        write(self.root / "skills/shop-refunds/SKILL.md", skill("shop-refunds", DEAD_LINK))
        self.link(self.root / "extra/shop-labels")
        found = self.found()
        self.assertIn(("07-skill-broken-link", "shop-refunds"), found)
        self.assertNotIn(("07-skill-broken-link", "shop-labels"), found)
        self.assertIn("44-plugin-path", [check for check, _ in found])

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs a folder the current user cannot enter")
    def test_a_folder_that_cannot_be_entered_stops_nothing(self) -> None:
        write(self.root / "CLAUDE.md", "# shop-api\n")
        write(self.root / ".claude/skills/shop-refunds/SKILL.md", skill("shop-refunds", DEAD_LINK))
        locked = [self.root / ".claude/skills/shop-locked", self.root / ".claude/skills/shop-refunds/private",
                  self.root / ".claude/docs/private"]
        for folder in locked:
            write(folder / "notes.md", "# Notes\n")
            os.chmod(folder, 0)
        try:
            self.assertIn(("07-skill-broken-link", "shop-refunds"), self.found())
        finally:
            for folder in locked:
                os.chmod(folder, 0o755)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs a folder the current user cannot enter")
    def test_a_configuration_folder_that_cannot_be_listed_stops_nothing(self) -> None:
        # The folders the checks LIST, not a folder under them: `iterdir()` raises there on
        # every Python, and up to 3.11 `glob()` raises on a folder whose parent is locked.
        for locked in (".claude/skills", ".claude"):
            with self.subTest(locked=locked):
                root = self.root / locked.replace("/", "-")
                write(root / "CLAUDE.md", "# shop-api\n")
                write(root / ".claude/skills/shop-refunds/SKILL.md", skill("shop-refunds"))
                os.chmod(root / locked, 0)
                try:
                    findings = audit(root)
                finally:
                    os.chmod(root / locked, 0o755)
                self.assertEqual([f["message"] for f in findings if f["check"] == "00-check-crashed"], [])
                self.assertIn("01-claude-md-size", [f["check"] for f in findings])     # the rest ran

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs a folder the current user cannot enter")
    def test_a_listed_plugin_folder_that_cannot_be_listed_keeps_the_other_skills(self) -> None:
        # 0.39.0 read the first listed folder only and never met the second one; reading every
        # listed folder must not make one locked folder cost the audit of all the skills.
        write(self.root / ".claude-plugin/plugin.json",
              json.dumps({"name": "shop-kit", "version": "1.0.0", "skills": ["./extra", "./more"]}))
        write(self.root / "extra/shop-refunds/SKILL.md", skill("shop-refunds", DEAD_LINK))
        write(self.root / "more/shop-labels/SKILL.md", skill("shop-labels"))
        for locked in ("more", "extra"):
            with self.subTest(locked=locked):
                os.chmod(self.root / locked, 0)
                try:
                    found = self.found()
                finally:
                    os.chmod(self.root / locked, 0o755)
                if locked == "more":
                    self.assertIn(("07-skill-broken-link", "shop-refunds"), found)

    def test_a_git_folder_inside_the_configuration_is_not_configuration(self) -> None:
        write(self.root / "CLAUDE.md", "# shop-api\n")
        write(self.root / ".claude/skills/shop-refunds/SKILL.md", skill("shop-refunds"))
        write(self.root / ".claude/skills/shop-refunds/.git/modules/README.md", "# Git\n\n" + DEAD_LINK)
        write(self.root / ".claude/docs/.git/README.md", "# Git\n\n" + DEAD_LINK)
        self.assertEqual([c for c, _ in self.found() if c in ("20-relative-links", "07-skill-broken-link")], [])


class OneWalk(unittest.TestCase):
    def test_no_check_walks_a_tree_by_itself(self) -> None:
        # `rglob` and a `**` glob enter `.claude/worktrees/`, `node_modules/`, a virtual
        # environment, `.git/`: every walk of configuration goes through repo.config_walk.
        # The three files below read the auditor's own source or define the walk.
        allowed = {"identity.py", "repo.py", "checks/plugin.py"}
        stray = []
        for source in sorted(PACKAGE.rglob("*.py")):
            rel = source.relative_to(PACKAGE).as_posix()
            if rel.startswith("vocabulary/"):
                continue                                   # lists of names: globs there are data
            for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("#", 1)[0]
                if re.search(r"rglob\(|glob\([^)]*\*\*", code) and rel not in allowed:
                    stray.append(f"{rel}:{number}: {line.strip()}")
        self.assertEqual(stray, [])

    def test_no_check_lists_a_folder_by_itself(self) -> None:
        # `Path.iterdir()` raises on a folder that may not be entered, and up to Python 3.11
        # `Path.glob()` raises on a folder whose parent may not: every listing goes through
        # repo.dir_entries, dir_glob or dir_rglob, which answer an empty list. identity.py
        # lists the running auditor's own package, not the audited repository.
        stray = []
        for source in sorted(PACKAGE.rglob("*.py")):
            rel = source.relative_to(PACKAGE).as_posix()
            if rel.startswith("vocabulary/") or rel == "identity.py":
                continue
            text = source.read_text(encoding="utf-8")
            if rel == "repo.py":                           # the three helpers themselves
                start = text.index("def dir_entries(")
                text = text[:start] + text[text.index("def config_walk("):]
            for number, line in enumerate(text.splitlines(), 1):
                if re.search(r"\.(iterdir|glob|rglob)\(", line.split("#", 1)[0]):
                    stray.append(f"{rel}: {line.strip()}")
        self.assertEqual(stray, [])

    def test_no_check_asks_pathlib_whether_a_path_exists(self) -> None:
        # Up to Python 3.11, Path.is_file(), is_dir(), exists() and is_symlink() raise
        # PermissionError under a folder that cannot be entered; os.path.isfile() and the
        # others answer False. A suite run on a newer Python never sees the difference: two
        # checks still stopped on a locked skill folder under 3.11 (2026-12-23).
        stray = []
        for source in sorted(PACKAGE.rglob("*.py")):
            rel = source.relative_to(PACKAGE).as_posix()
            if rel.startswith("vocabulary/"):
                continue
            for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
                if re.search(r"\.(is_file|is_dir|exists|is_symlink)\(\)", line.split("#", 1)[0]):
                    stray.append(f"{rel}:{number}: {line.strip()}")
        self.assertEqual(stray, [])


if __name__ == "__main__":
    unittest.main()
