"""A path set aside as a template is counted in the report, not dropped from it.

    python3 -m unittest discover -s tests

`src/api/[feature]/[action].js` is a placeholder; `src/app/[id]/page.tsx` is a route file.
Neither can be told from the other when it is not on disk, so a bracketed name that is
absent is not called a dead anchor - and until the external audit of 0.40.0 it left no
trace at all: a route file that had been deleted vanished from the report, while its
skill still counted as "naming a path this check reads". The summary line now gives the
number and the first paths. The labelled cases hold counts, not wording: held here.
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


def summary(root: Path) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--root", str(root), "--json", "--all"])
    lines = [f["message"] for f in json.loads(out.getvalue())["findings"]
             if f["check"] == "28-skill-anchors" and f["severity"] == "INFO"]
    assert len(lines) == 1, lines
    return lines[0]


def notices(root: Path) -> list[str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["--root", str(root), "--json", "--all"])
    return [f["message"] for f in json.loads(out.getvalue())["findings"]
            if f["check"] == "28-skill-anchors" and f["severity"] != "INFO"]


class AnchorTemplates(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "shop-api"
        for rel in ("CLAUDE.md", "src/api/[id]/handler.ts", "src/app/(.)photo/page.tsx"):
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text("# shop-api\n" if rel == "CLAUDE.md" else "export {}\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def skill(self, body: str) -> None:
        path = self.root / ".claude" / "skills" / "shop-refunds" / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"---\nname: shop-refunds\ndescription: \"{DESCRIPTION}\"\n---\n\n{body}\n",
                        encoding="utf-8")

    def test_paths_under_a_bracketed_or_intercepting_segment_are_read_whole(self) -> None:
        # Both files exist: read whole, each is a live anchor. Cut at the bracket or the
        # parenthesis, neither is.
        self.skill("The handler is `src/api/[id]/handler.ts`; the overlay is `src/app/(.)photo/page.tsx`.")
        text = summary(self.root)
        self.assertIn("Live anchors 2, dead 0.", text)
        self.assertNotIn("template", text)

    def test_a_bracketed_path_that_is_not_on_disk_is_counted(self) -> None:
        self.skill("One handler per action: `src/api/[id]/[action].ts`. The removed route was "
                   "`src/app/[locale]/gone.ts`. The handler is `src/api/[id]/handler.ts`.")
        text = summary(self.root)
        self.assertIn("Live anchors 1, dead 0, and 2 path(s) not on disk read as a template", text)
        self.assertIn("src/api/[id]/[action].ts", text)
        self.assertIn("src/app/[locale]/gone.ts", text)

    def test_a_name_in_angle_brackets_is_read_as_part_of_the_path(self) -> None:
        # The summary line names angle brackets among the templates it counts. Cut at the
        # `<`, `src/<kind>/lib/gone.ts` was not counted: its tail was listed as the absolute
        # path `/lib/gone.ts`, "not verifiable", a path the skill never names.
        self.skill("One module per kind: `src/<kind>/lib/gone.ts`. One component per file: "
                   "`src/components/<Name>.tsx`, with its hook `src/hooks/use<Name>.ts`. "
                   "The handler is `src/api/[id]/handler.ts`.")
        text = summary(self.root)
        self.assertIn("Live anchors 1, dead 0, and 3 path(s) not on disk read as a template", text)
        self.assertIn("src/<kind>/lib/gone.ts", text)
        self.assertNotIn("not verifiable", text)

    def test_a_placeholder_in_an_absolute_path_is_a_template_too(self) -> None:
        # An absolute path names the machine it runs on, and is "not verifiable" - a NOTICE.
        # With a name in angle brackets it names no file at all: counted as a template.
        self.skill("Logs go to `/app/logs/<name>.access.log` and `~/app/ssl/<name>.crt`. "
                   "The handler is `src/api/[id]/handler.ts`.")
        text = summary(self.root)
        self.assertIn("Live anchors 1, dead 0, and 2 path(s) not on disk read as a template", text)
        self.assertNotIn("not verifiable", " ".join(notices(self.root)))

    def test_a_tag_around_a_path_is_not_part_of_it(self) -> None:
        # `<code>src/...</code>`: the tag is markup, the path inside is read as before.
        self.skill("The handler is <code>src/api/[id]/handler.ts</code>; the removed one was "
                   "<code>src/api/gone.ts</code><br>and nothing else.")
        text = summary(self.root)
        self.assertIn("Live anchors 1, dead 1.", text)

    def test_a_bracketed_name_alone_is_enough_to_set_a_path_aside(self) -> None:
        # `[id]` holds none of the sample names (Feature, Example, Foo...): only the
        # bracket reading sets it aside. Without it this path is a dead anchor.
        self.skill("The removed route was `src/app/[id]/gone.ts`.")
        text = summary(self.root)
        self.assertTrue(re.search(r"dead 0, and 1 path\(s\) not on disk read as a template", text), text)


if __name__ == "__main__":
    unittest.main()
