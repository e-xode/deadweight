"""A file nobody wrote by hand is not read as a script, and costs no time.

    python3 -m unittest discover -s tests

Measured on 0.39.0: a 150 MB binary under `bin/` cost 5 s and 334 MB, a 30 MB corpus under
`src/` 14 s and 4 GB, and one minified line of 2 MB naming `claude` 4,000 times took 44 s -
the search for `claude -p` ran over the whole text and grew with the square of the line.
The check now reads scripts of at most 1 MB, line by line, and skips a line of more than
20,000 characters. Held here by what is reported, not by a stopwatch.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "config-auditor" / "scripts"))

from deadweight_audit.cli import main  # noqa: E402
from deadweight_audit.parsing.markdown import iter_relative_links  # noqa: E402

HEADLESS = 'claude -p "summarise the refunds" --allowedTools "Read"\n'


def audit(root: Path) -> list[dict]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--root", str(root), "--json", "--all"])
    return json.loads(out.getvalue())["findings"]


class LargeInputs(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "shop-api"
        (self.root / "scripts").mkdir(parents=True)
        (self.root / "CLAUDE.md").write_text("# shop-api\n\nRun `make test` before any change.\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def headless(self) -> list[str]:
        return [f["location"] for f in audit(self.root) if f["check"] == "50-security-headless-isolation"]

    def test_a_script_is_read(self) -> None:
        (self.root / "scripts" / "nightly.sh").write_text("#!/bin/sh\n" + HEADLESS, encoding="utf-8")
        self.assertEqual(len(self.headless()), 1)

    def test_a_file_over_one_megabyte_is_not_a_script(self) -> None:
        (self.root / "scripts" / "bundle.js").write_text(HEADLESS + "x = 1;\n" * 200_000, encoding="utf-8")
        self.assertEqual(self.headless(), [])

    def test_a_generated_line_is_skipped_and_the_next_one_is_read(self) -> None:
        # One line of 30,000 characters that ends on the command, then the command alone:
        # two findings in the same file until 0.40.0, one finding since - the second line's.
        minified = "x = 1; " * 4_300 + HEADLESS
        (self.root / "scripts" / "nightly.sh").write_text(minified + HEADLESS, encoding="utf-8")
        self.assertEqual(len(self.headless()), 1)
        (self.root / "scripts" / "nightly.sh").write_text(minified, encoding="utf-8")
        self.assertEqual(self.headless(), [])

    def test_the_limit_is_on_a_line_as_written_not_on_a_joined_command(self) -> None:
        # One readable command over 400 short lines, 28,000 characters once its `\\`
        # continuations are joined: reported by 0.39.0, lost when the limit was applied
        # after the join.
        long_prompt = "".join(f'  --append-system-prompt "rule {n}: keep every refund under review" \\\n'
                              for n in range(400))
        (self.root / "scripts" / "nightly.sh").write_text(
            "#!/bin/sh\nclaude -p \"summarise the refunds\" \\\n" + long_prompt + '  --allowedTools "Read"\n',
            encoding="utf-8")
        self.assertGreater(len(long_prompt), 20_000)
        self.assertEqual(len(self.headless()), 1)

    def test_a_corpus_over_one_megabyte_is_not_read_for_its_language(self) -> None:
        # The 30 MB corpus of the measurement above, at the size where the limit starts.
        line = ("Nous devons aussi verifier que les montants sont corrects pour chaque commande, avec une "
                "reponse dans les deux jours, parce que le service client attend toujours cette validation.\n")
        (self.root / "src").mkdir()
        corpus = self.root / "src" / "corpus.txt"

        def french() -> list[dict]:
            return [f for f in audit(self.root)
                    if f["check"] == "11-english-only" and "corpus.txt" in f["location"]]

        corpus.write_text(line * 40, encoding="utf-8")
        self.assertEqual(len(french()), 1)
        corpus.write_text(line * 6_000, encoding="utf-8")
        self.assertGreater(corpus.stat().st_size, 1_000_000)
        self.assertEqual(french(), [])


class LongPages(unittest.TestCase):
    """A page of many links is read in a time that grows with its length, not with its square.

    Before 0.40.0 shipped, the rule that tells a quoted link from a real one looked for the end
    of the block once per link: a list of 24,000 links took 13 s, where it takes 0.2 s. What is
    reported is the same either way, so this one cannot be held by what is reported. It is held
    by growth: four times the links may cost at most ten times the processor time - four when
    the reading is linear, sixteen when it is quadratic. Best of three, to leave the machine out.
    """

    @staticmethod
    def cost(links: int) -> float:
        text = "- [item](./references/dead.md) has some text here\n" * links
        best = float("inf")
        for _ in range(3):
            start = time.process_time()
            found = sum(1 for _ in iter_relative_links(text))
            best = min(best, time.process_time() - start)
        if found != links:
            raise AssertionError(f"{found} links read of {links}")
        return best

    def test_reading_links_grows_with_the_page_not_with_its_square(self) -> None:
        small, large = self.cost(6000), self.cost(24000)
        self.assertLess(large, 10 * max(small, 0.005),
                        f"6,000 links took {small:.3f} s and 24,000 links {large:.3f} s")


if __name__ == "__main__":
    unittest.main()
