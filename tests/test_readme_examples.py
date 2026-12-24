"""An example of the README is a file the reader can paste, held on the text of the README.

    python3 -m unittest tests.test_readme_examples

Until 0.40.0 the example of `.claude/audit.local.json` was fenced `jsonc` and carried two `//`
comments. The overlay is read as JSON: pasted as written, the file was `31-overlay-parse` (ERROR,
"not valid JSON") and no exemption applied - the first exemption file of a reader failed on the
page that taught it. The block is now plain JSON. It is pasted here into a project that holds the two
files it names and where its second exemption has a finding to lower, and the audit is read: a block
that only parses proves less.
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
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "skills" / "config-auditor" / "scripts"))

from deadweight_audit.cli import main  # noqa: E402

README = ROOT / "README.md"
SECTION = "\n## Per-project exceptions\n"
FENCE = re.compile(r"^```(\w*)\n(.*?)^```[ \t]*$", re.S | re.M)
RULE = """---
paths:
  - "src/admin/api/**"
---

Every admin route checks the role of the caller before it reads the order.
"""
SKILL = """---
name: translate
description: Translate the product pages of the shop with the glossary of source-language terms, keeping names and prices as written. Do not use for invoices or for legal notices.
---

# Translate

Read [the glossary](references/glossary.md) before translating a page.
"""
REFUSED = ("31-overlay-parse", "31-overlay-schema", "31-overlay-unknown-check",
           "31-overlay-retired", "31-overlay-alias", "31-overlay-stale")


def findings(root: Path) -> list[dict]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--root", str(root), "--json", "--all"])
    return json.loads(out.getvalue())["findings"]


class ReadmeExamples(unittest.TestCase):
    def setUp(self) -> None:
        self.text = README.read_text(encoding="utf-8")
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "shop-api"
        (self.root / ".claude" / "rules").mkdir(parents=True)
        (self.root / "CLAUDE.md").write_text("# shop-api\n", encoding="utf-8")
        (self.root / ".claude" / "rules" / "admin-api-guard.md").write_text(RULE, encoding="utf-8")
        references = self.root / ".claude" / "skills" / "translate" / "references"
        references.mkdir(parents=True)
        (references.parent / "SKILL.md").write_text(SKILL, encoding="utf-8")
        (references / "glossary.md").write_text("# Glossary\n\n- affiche: poster\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def example(self) -> tuple[str, str]:
        """(fence language, body) of the first block under the section on exemptions."""
        self.assertIn(SECTION, self.text, "the section that shows .claude/audit.local.json is gone")
        block = FENCE.search(self.text.split(SECTION, 1)[1])
        self.assertIsNotNone(block, "no fenced block under the section on exemptions")
        return block.group(1), block.group(2)

    def test_every_json_block_is_a_whole_json_value(self) -> None:
        blocks = [(m.group(1), m.group(2)) for m in FENCE.finditer(self.text)
                  if m.group(1).lower().startswith("json")]
        self.assertTrue(blocks, "the README shows no JSON block: this test reads nothing")
        for language, body in blocks:
            with self.subTest(first_line=body.strip().splitlines()[0]):
                self.assertEqual(language, "json", "a block with comments is not a file to paste")
                json.loads(body)

    def test_the_exemption_example_pasted_as_it_is_applies(self) -> None:
        before = [f for f in findings(self.root) if f["check"] == "22-rule-glob-match"]
        self.assertEqual([f["severity"] for f in before], ["WARN"], before)

        _, body = self.example()
        (self.root / ".claude" / "audit.local.json").write_text(body, encoding="utf-8")
        found = findings(self.root)
        by_check: dict[str, list[dict]] = {}
        for f in found:
            by_check.setdefault(f["check"], []).append(f)

        for check in REFUSED:
            self.assertNotIn(check, by_check, "the example is not a file the auditor takes as written")
        lowered = by_check.get("22-rule-glob-match", [])
        self.assertEqual([f["severity"] for f in lowered], ["NOTICE"], lowered)
        self.assertIn("[excused by overlay]", lowered[0]["message"])
        self.assertIn("2 exemption(s)", by_check["31-overlay"][0]["message"])
        self.assertIn("0 stale", by_check["31-overlay"][0]["message"])
        threshold = by_check["31-overlay-threshold"][0]["message"]
        self.assertIn("CLAUDE_MD_MAX_BYTES", threshold)
        self.assertIn("14000", threshold)


if __name__ == "__main__":
    unittest.main()
