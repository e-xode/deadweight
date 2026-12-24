"""What the frontmatter reader makes of a value, shape by shape.

    python3 -m unittest discover -s tests

The reader is home-made (the auditor has no dependency), so each shape it reads is held
here against what a YAML parser returns. Until 0.40.0 four of them were read wrong; three
were seen on real files:

- a quoted key (`"description": ...`) was glued to the value above it;
- a comment after a quoted value (`model: "sonnet" # fast enough`) stayed in the value;
- `\\"` inside a double-quoted value kept its backslash (15 descriptions of 690 real
  frontmatters were counted a few characters too long);
- a plain value ending with a quote (`Say 'refund'`) lost that quote.

Claude Code reads the first two as YAML does: measured on 2.1.357 (2026-12-23), see
`frontmatter-quoted` in skills/config-auditor/evidence.json.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "config-auditor" / "scripts"))

from deadweight_audit.parsing.frontmatter import (  # noqa: E402
    frontmatter_keys, frontmatter_list, frontmatter_raw_value, frontmatter_yaml_error, parse_frontmatter)


def fm(*lines: str) -> dict:
    data, _ = parse_frontmatter("---\n" + "\n".join(lines) + "\n---\n\nBody.\n")
    return data or {}


class FrontmatterValues(unittest.TestCase):
    def test_a_quoted_key_is_a_key(self) -> None:
        text = '---\n"name": shop-refunds\n\'description\': Handle refunds.\n---\n\nBody.\n'
        self.assertEqual(parse_frontmatter(text)[0], {"name": "shop-refunds", "description": "Handle refunds."})
        self.assertEqual(frontmatter_keys(text), ["name", "description"])
        self.assertEqual(frontmatter_raw_value(text, "description"), "Handle refunds.")
        self.assertIsNone(frontmatter_yaml_error(text))

    def test_a_comment_after_a_quoted_value_is_a_comment(self) -> None:
        data = fm('model: "sonnet" # fast enough', "tools: 'Read, Grep'   # read only", 'color: "a # b"')
        self.assertEqual(data["model"], "sonnet")
        self.assertEqual(frontmatter_list(data["tools"]), ["Read", "Grep"])
        self.assertEqual(data["color"], "a # b")              # a `#` inside the quotes is text

    def test_a_double_quoted_value_decodes_its_escapes(self) -> None:
        data = fm(r'description: "Say \"refund\"\tor \\return\\ - caf\u00e9"')
        self.assertEqual(data["description"], 'Say "refund"\tor \\return\\ - café')

    def test_a_single_quoted_value_only_undoubles_its_quotes(self) -> None:
        self.assertEqual(fm(r"description: 'It''s a \"path\" C:\shop'")["description"], r'It' "'" r's a \"path\" C:\shop')

    def test_a_plain_value_keeps_the_quotes_it_holds(self) -> None:
        self.assertEqual(fm("description: Use when the customer says 'refund'")["description"],
                         "Use when the customer says 'refund'")
        self.assertEqual(fm("description: An empty '' string is refused")["description"],
                         "An empty '' string is refused")

    def test_a_quoted_value_ending_with_the_other_quote_keeps_it(self) -> None:
        self.assertEqual(fm("description: \"Say 'refund' or 'return'\"")["description"], "Say 'refund' or 'return'")

    def test_a_block_scalar_keeps_its_quotes(self) -> None:
        self.assertEqual(fm("description: >", '  "Refunds" are handled here.')["description"],
                         '"Refunds" are handled here.')
        self.assertEqual(fm("description: |", "  'Refunds'")["description"], "'Refunds'")

    def test_a_quoted_value_over_several_lines_is_one_value(self) -> None:
        data = fm('description: "Handle refunds', '  in the shop checkout."', "name: shop-refunds")
        self.assertEqual(" ".join(data["description"].split()), "Handle refunds in the shop checkout.")
        self.assertEqual(data["name"], "shop-refunds")

    # --- Found by the external audit of the 0.40.0 candidate -------------------------------

    def test_a_hash_on_a_continuation_line_of_a_quoted_value_is_text(self) -> None:
        data = fm('description: "Handle refund requests: partial refunds,', '  chargebacks # and refund windows.',
                  '  Do not use for invoicing." # the listing text', "name: shop-refunds")
        self.assertEqual(" ".join(data["description"].split()),
                         "Handle refund requests: partial refunds, chargebacks # and refund windows. "
                         "Do not use for invoicing.")
        self.assertEqual(data["name"], "shop-refunds")

    def test_a_list_item_is_read_as_a_value_is(self) -> None:
        text = ("---\npaths:\n  - 'docs/it''s/**'\n  - \"docs/\\x61pi/**\"\n  - \"docs/release #1/**\"   # notes\n"
                "  - src/**  # code\n---\n\nBody.\n")
        data, _ = parse_frontmatter(text)
        self.assertEqual(frontmatter_list(data["paths"]),
                         ["docs/it's/**", "docs/api/**", "docs/release #1/**", "src/**"])
        flow = fm('paths: ["docs/release #1/**", \'docs/it\'\'s/**\', src/**]  # three')
        self.assertEqual(frontmatter_list(flow["paths"]), ["docs/release #1/**", "docs/it's/**", "src/**"])

    def test_a_quote_never_closed_does_not_swallow_the_next_key(self) -> None:
        # A value that opens a quote and never closes it runs to the next key, not through
        # it: `model` is still a key of this frontmatter, as it was read before 0.40.0.
        data = fm('description: "Handle refund requests', "model: sonnet", "effort: high")
        self.assertEqual(data.get("model"), "sonnet")
        self.assertEqual(data.get("effort"), "high")

    def test_a_quoted_list_written_without_brackets_loses_its_quotes(self) -> None:
        # `paths: "src/**", "src/*.ts"` is not one quoted value: each item drops the quote
        # characters at its ends, as before 0.40.0. Read as a value, the first kept one and
        # the glob `src/**"` matched no file.
        self.assertEqual(frontmatter_list(fm('paths: "src/**", "src/*.ts"')["paths"]), ["src/**", "src/*.ts"])
        self.assertEqual(frontmatter_list(fm("tools: 'Read', \"Grep\", Bash")["tools"]), ["Read", "Grep", "Bash"])

    def test_an_escaped_surrogate_pair_is_one_character(self) -> None:
        # `"\\ud83d\\ude80"` is how JSON-minded tools write a character past U+FFFF. Decoded
        # as two lone halves it could not be printed: the text report stopped on a
        # UnicodeEncodeError where 0.39.0 answered.
        data = fm('name: "shop-\\ud83d\\ude80"', 'description: "Lone half: \\ud83d."')
        self.assertEqual(data["name"], "shop-\U0001F680")
        data["description"].encode("utf-8")                    # printable: no lone surrogate left
        self.assertNotIn("\ud83d", data["description"])


class SurrogatesInAReport(unittest.TestCase):
    def test_the_text_report_prints_a_name_written_with_surrogates(self) -> None:
        import contextlib
        import io
        import tempfile

        from deadweight_audit.cli import main
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop-api"
            (root / ".claude" / "skills" / "shop-launch").mkdir(parents=True)
            (root / "CLAUDE.md").write_text("# shop-api\n", encoding="utf-8")
            (root / ".claude" / "skills" / "shop-launch" / "SKILL.md").write_text(
                '---\nname: "shop-\\ud83d\\ude80"\ndescription: "Launch \\ud83d the shop."\n---\n\nBody.\n',
                encoding="utf-8")
            raw = io.BytesIO()
            out = io.TextIOWrapper(raw, encoding="utf-8")       # strict, as a pipe to a file is
            with contextlib.redirect_stdout(out):
                main(["--root", str(root), "--all"])
            out.flush()
        self.assertIn("shop-\U0001F680", raw.getvalue().decode("utf-8"))

    def test_the_text_report_prints_a_file_whose_name_is_not_utf8(self) -> None:
        # The name of a file saved by a Latin-1 tool reaches Python with a lone surrogate in
        # it. In the message it was replaced; in the location it was not, and the report
        # stopped on the first finding that named the file.
        import contextlib
        import io
        import os
        import tempfile

        from deadweight_audit.cli import main
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop-api"
            (root / ".claude" / "rules").mkdir(parents=True)
            (root / "CLAUDE.md").write_text("# shop-api\n", encoding="utf-8")
            name = os.fsencode(str(root / ".claude" / "rules")) + b"/caf\xe9.md"
            try:
                with open(name, "wb") as handle:
                    handle.write(b"---\nglobs: src/**\n---\n\nSee [the page](./gone.md).\n")
            except (OSError, ValueError) as exc:
                # OSError: a filesystem that takes UTF-8 names only. ValueError: Windows, where a
                # name is not bytes and Python refuses these before asking the filesystem
                # (UnicodeDecodeError) - the first run of this test there stopped on it.
                self.skipTest(f"cannot create a file with such a name here: {exc}")
            raw = io.BytesIO()
            out = io.TextIOWrapper(raw, encoding="utf-8")       # strict, as a pipe to a file is
            with contextlib.redirect_stdout(out):
                main(["--root", str(root), "--all"])
            out.flush()
        self.assertIn("caf\ufffd.md", raw.getvalue().decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
