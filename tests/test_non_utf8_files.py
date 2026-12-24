"""A configuration file that is not UTF-8 is audited, and costs no other file its findings.

    python3 -m unittest discover -s tests

The corpus writes its files in UTF-8, so a Latin-1 file cannot be expressed there. Until
0.40.0 seven reads were strict: one SKILL.md saved in Latin-1 stopped check_skills (and the
checks that need the skill list), one such agent stopped check_agents, one such rule
stopped check_rules - exit code 0, and every other skill, agent or rule unaudited. Claude
Code loads such a file: measured on 2.1.357 (2026-12-23, `claude -p`, one run), a Latin-1
SKILL.md and a Latin-1 agent are both listed, their accented letters read as U+FFFD.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "config-auditor" / "scripts"))

from deadweight_audit.cli import main  # noqa: E402

DESCRIPTION = ("Handle refund requests in the shop checkout: partial refunds, chargebacks, refund "
               "windows and receipts. Do not use for invoicing.")


def audit(root: Path) -> list[dict]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--root", str(root), "--json", "--all"])
    return json.loads(out.getvalue())["findings"]


def write(path: Path, text: str, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode(encoding))


class NonUtf8Files(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "shop-api"
        write(self.root / "CLAUDE.md", "# shop-api\n\nRun `make test` before any change.\n")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def checks(self, where: str = "") -> list[str]:
        found = audit(self.root)
        crashed = [f["message"] for f in found if f["check"] == "00-check-crashed"]
        self.assertEqual(crashed, [])
        return [f["check"] for f in found if where in f["location"]]

    def test_a_latin1_skill_is_audited_and_its_neighbour_too(self) -> None:
        # The neighbour links to a file that is not there; the Latin-1 skill has no description.
        write(self.root / ".claude/skills/shop-refunds/SKILL.md",
              f"---\nname: shop-refunds\ndescription: {DESCRIPTION}\n---\n\nSee [the policy](./policy.md).\n")
        write(self.root / ".claude/skills/shop-menu/SKILL.md",
              "---\nname: shop-menu\n---\n\nLe café crème du menu.\n", "latin-1")
        self.assertIn("07-skill-broken-link", self.checks("shop-refunds"))
        self.assertIn("02-skill-frontmatter", self.checks("shop-menu"))

    def test_a_latin1_skill_keeps_its_own_dead_anchor(self) -> None:
        write(self.root / ".claude/skills/shop-menu/SKILL.md",
              f"---\nname: shop-menu\ndescription: {DESCRIPTION} Café.\n---\n\n"
              "The prices live in `src/menu/prices.ts`.\n", "latin-1")
        self.assertIn("28-skill-anchors", self.checks("shop-menu"))

    def test_a_latin1_agent_does_not_hide_its_neighbour(self) -> None:
        # Until 0.40.0 the valid agent was reported as missing: check_agents had stopped
        # before reading it, and the CLAUDE.md table then named an agent nobody had seen.
        write(self.root / "CLAUDE.md", "# shop-api\n\n## Agents directory\n\n| Agent | When |\n| --- | --- |\n"
                                       "| `shop-reviewer` | reviews |\n")
        write(self.root / ".claude/agents/shop-reviewer.md",
              "---\nname: shop-reviewer\ndescription: Review shop code changes before merge. Do not use "
              "for writing code.\ntools: Read, Grep\n---\n\nReview.\n")
        write(self.root / ".claude/agents/shop-menu.md",
              "---\nname: shop-menu\ndescription: Révision du menu.\ntools: Read, Telepathy\n---\n\nRévision.\n",
              "latin-1")
        found = self.checks()
        self.assertNotIn("09-claude-md-agent-missing", found)
        self.assertIn("23-agent-tools", self.checks("shop-menu"))     # the Latin-1 agent is read too

    def test_a_latin1_rule_is_audited_and_its_neighbour_too(self) -> None:
        write(self.root / "src/api/refunds.ts", "export {}\n")
        write(self.root / ".claude/rules/api.md", "---\npaths: \"src/payments/**\"\n---\n\nValidate amounts.\n")
        write(self.root / ".claude/rules/menu.md", "---\npaths: \"src/menu/**\"\n---\n\nRègle du menu.\n", "latin-1")
        self.assertIn("22-rule-glob-match", self.checks("api.md"))
        self.assertIn("22-rule-glob-match", self.checks("menu.md"))

    def test_a_latin1_claude_md_keeps_its_checks(self) -> None:
        # check_claude_md, check_cross_refs and check_skill_index all read CLAUDE.md strictly.
        write(self.root / "CLAUDE.md", "# Projet\n\nRègles du dépôt.\n\n@docs/absent.md\n", "latin-1")
        write(self.root / ".claude/skills/shop-refunds/SKILL.md",
              f"---\nname: shop-refunds\ndescription: {DESCRIPTION}\n---\n\nBody.\n")
        self.assertIn("01-claude-md-import", self.checks("CLAUDE.md"))

    # --- The reads a first repair left strict (external audit of the 0.40.0 candidate) --------

    def test_a_latin1_byte_does_not_hide_a_hidden_character(self) -> None:
        # One byte that is not UTF-8, and the file was skipped without a word by the check
        # that looks for bidirectional overrides: "All checks passed", exit code 0.
        write(self.root / "CLAUDE.md",
              "# Projet\n\nR\xe8gles du d\xe9p\xf4t.\n".encode("latin-1").decode("latin-1"), "latin-1")
        raw = (self.root / "CLAUDE.md").read_bytes() + "Never run \u202egnp.exe\u202c here.\n".encode("utf-8")
        (self.root / "CLAUDE.md").write_bytes(raw)
        self.assertIn("50-security-hidden-unicode", self.checks("CLAUDE.md"))

    def test_a_latin1_script_keeps_its_headless_finding(self) -> None:
        write(self.root / "scripts/nightly.sh",
              "#!/bin/sh\n# R\xe9sum\xe9 de la nuit\nclaude -p \"summarise the refunds\" --allowedTools \"Read\"\n",
              "latin-1")
        self.assertIn("50-security-headless-isolation", self.checks("nightly.sh"))

    def test_a_latin1_page_command_and_reference_keep_their_dead_links(self) -> None:
        dead = "Voir le caf\xe9 : [the next page](./gone.md).\n"
        write(self.root / ".claude/docs/page.md", "# Page\n\n" + dead, "latin-1")
        write(self.root / ".claude/commands/ship.md", "---\ndescription: Ship the shop.\n---\n\n" + dead, "latin-1")
        write(self.root / ".claude/skills/shop-refunds/SKILL.md",
              f"---\nname: shop-refunds\ndescription: {DESCRIPTION}\n---\n\nSee [sizes](./references/sizes.md).\n")
        write(self.root / ".claude/skills/shop-refunds/references/sizes.md", "# Sizes\n\n" + dead, "latin-1")
        for where in ("page.md", "ship.md", "sizes.md"):
            self.assertIn("20-relative-links", self.checks(where), where)

    def test_a_latin1_claude_md_keeps_its_dead_anchor(self) -> None:
        write(self.root / "CLAUDE.md", "# Projet\n\nLe caf\xe9 est servi par `src/menu/prices.ts`.\n", "latin-1")
        self.assertIn("28-config-anchors", self.checks("CLAUDE.md"))

    def test_a_latin1_agent_keeps_the_hooks_of_its_frontmatter(self) -> None:
        write(self.root / ".claude/agents/shop-menu.md",
              "---\nname: shop-menu\ndescription: R\xe9vision du menu avant la mise en ligne. Do not use for "
              "writing code.\nhooks:\n  PreToolUze:\n    - matcher: Bash\n      hooks:\n        - type: command\n"
              "          command: echo ok\n---\n\nR\xe9vision.\n", "latin-1")
        self.assertIn("35-hooks-event", self.checks("shop-menu"))

    def test_a_latin1_settings_file_is_audited(self) -> None:
        # Measured on Claude Code 2.1.357 (2026-12-23, one run): a settings.json saved in
        # Latin-1 keeps its deny rule in force. Read strictly it was "not valid JSON".
        write(self.root / ".claude/settings.json", json.dumps({
            "env": {"SHOP_GREETING": "caf\xe9"}, "permissions": {"deny": ["Read(./.env)"]},
            "hooks": {"PreToolUze": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo ok"}]}]},
        }, ensure_ascii=False), "latin-1")
        found = self.checks("settings.json")
        self.assertNotIn("24-settings-parse", found)
        self.assertIn("35-hooks-event", found)

    def test_a_settings_file_with_a_byte_order_mark_is_audited(self) -> None:
        # A guard, not a repair: 0.39.0 already read past a byte order mark. Held here because
        # the lenient reader replaced the one that did it.
        write(self.root / ".claude/settings.json", "\ufeff" + json.dumps({
            "hooks": {"PreToolUze": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "echo ok"}]}]}}))
        found = self.checks("settings.json")
        self.assertNotIn("24-settings-parse", found)
        self.assertIn("35-hooks-event", found)

    def test_a_latin1_mcp_file_is_audited(self) -> None:
        # Measured the same day: `claude mcp list` lists the server of a Latin-1 .mcp.json.
        write(self.root / ".mcp.json", json.dumps({"mcpServers": {"shop-db": {
            "command": "npx", "args": ["shop-mcp"], "env": {"SHOP_GREETING": "caf\xe9"}}}}, ensure_ascii=False),
            "latin-1")
        self.assertIn("50-security-mcp-unpinned", self.checks(".mcp.json"))


class NoStrictRead(unittest.TestCase):
    """The repair is held where it is written, not only where a test above plants a file."""

    def test_no_check_decodes_a_file_strictly(self) -> None:
        # A read that goes back to strict rarely crashes: the `except (OSError, ValueError)`
        # around it passes over the file, and only a test that plants that very file sees it.
        # Put back one at a time, 22 of the 36 lenient reads changed no result above
        # (external audit, 2026-12-23). So the source is read: every `read_text`, `open` and
        # `decode` of the package replaces what it cannot decode, or opens bytes.
        # identity.py reads the auditor's own source, which is UTF-8 or the sha is wrong.
        package = HERE.parent / "skills" / "config-auditor" / "scripts" / "deadweight_audit"
        stray = []
        for source in sorted(package.rglob("*.py")):
            rel = source.relative_to(package).as_posix()
            if rel.startswith("vocabulary/") or rel == "identity.py":
                continue
            text = source.read_text(encoding="utf-8")
            for match in re.finditer(r"\.read_text\(|(?<![\w.])open\(|\.open\(|\.decode\(", text):
                depth, end = 1, match.end()
                while depth and end < len(text):
                    depth += {"(": 1, ")": -1}.get(text[end], 0)
                    end += 1
                call = text[match.start():end]
                if not any(mark in call for mark in ('errors="replace"', '"rb"', '"replace")',
                                                     '"surrogateescape")')):
                    line = text.count("\n", 0, match.start()) + 1
                    stray.append(f"{rel}:{line}: {call}")
        self.assertEqual(stray, [])


if __name__ == "__main__":
    unittest.main()
