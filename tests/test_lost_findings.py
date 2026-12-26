"""The comparison of findings a pull request goes through (.github/scripts/lost_findings.py)."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "lost_findings.py"
spec = importlib.util.spec_from_file_location("lost_findings", SCRIPT)
lost_findings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lost_findings)

REASON = "False ERROR: the documentation accepts this value from 2.1.352."
LOST = Counter({("shop-a", "24-x", "ERROR"): 1, ("shop-b", "24-x", "ERROR"): 1})


def entry(**changed) -> dict:
    return {"check": "24-x", "severity": "ERROR", "inputs": ["shop-a", "shop-b"], "reason": REASON, **changed}


class Inputs(unittest.TestCase):
    def test_a_case_deleted_with_its_check_is_still_an_input(self):
        self.assertEqual(list(lost_findings.union({"shop-a": {"files": {}}}, {})), ["shop-a"])

    def test_an_edited_case_is_read_in_both_versions(self):
        base, new = {"id": "shop-a", "files": {"a": "1"}}, {"id": "shop-a", "files": {"a": "2"}}
        got = lost_findings.union({"shop-a": base}, {"shop-a": new})
        self.assertEqual([c["files"]["a"] for c in got.values()], ["1", "2"])
        self.assertEqual(len({c["id"] for c in got.values()}), 2)

    def test_a_case_with_only_new_expectations_is_read_once(self):
        base = {"id": "shop-a", "files": {"a": "1"}, "expected": []}
        self.assertEqual(len(lost_findings.union({"shop-a": base}, {"shop-a": {**base, "expected": [1]}})), 1)

    def test_the_contributed_cases_are_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            for folder in ("cases", "cases.d"):
                (Path(tmp) / "tests" / folder).mkdir(parents=True)
                (Path(tmp) / "tests" / folder / "x.json").write_text(json.dumps({"cases": [{"id": folder}]}))
            self.assertEqual(set(lost_findings.cases(Path(tmp))), {"cases", "cases.d"})


class Losses(unittest.TestCase):
    def test_a_finding_at_another_place_is_named_and_not_counted(self):
        was = Counter({("shop-a", "24-x", "WARN", "a.md, line 3"): 1})
        now = Counter({("shop-a", "24-x", "WARN", "b.md, line 3"): 1})
        self.assertEqual(lost_findings.moved(was, now, Counter()), [("shop-a", "24-x", "WARN", "a.md, line 3")])
        self.assertEqual(lost_findings.moved(was, now, Counter({("shop-a", "24-x", "WARN"): 1})), [])


class Reasons(unittest.TestCase):
    def check(self, *entries) -> tuple[list, list]:
        return lost_findings.unexplained(LOST, list(entries))

    def test_an_exact_entry_explains(self):
        self.assertEqual(self.check(entry()), ([], []))

    def test_an_input_that_loses_nothing_is_reported(self):
        left, wrong = self.check(entry(inputs=["shop-a", "shop-b", "shop-c"]))
        self.assertEqual(left, [])
        self.assertEqual(wrong, ["24-x ERROR: nothing is lost on shop-c"])

    def test_a_string_is_not_a_list_of_inputs(self):
        left, wrong = self.check(entry(inputs="shop-a and shop-b"))
        self.assertEqual((len(left), len(wrong)), (2, 1))

    def test_a_reason_that_says_nothing_explains_nothing(self):
        left, wrong = self.check(entry(reason="see changelog"))
        self.assertEqual((len(left), len(wrong)), (2, 1))


if __name__ == "__main__":
    unittest.main()
