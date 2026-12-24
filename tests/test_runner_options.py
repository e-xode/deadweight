"""The options of a package runner that take a value: tables copied from each runner's documentation.

    python3 -m unittest discover -s tests

`50-security-mcp-unpinned` reads what `npx`, `uvx`, `bunx`, `pnpm dlx` or `yarn dlx` fetches. The
value of an option is not the package, so the check holds, per runner, the options documented
as taking one. A table is data typed by hand: written as wrapped text, five names of the npx
table were cut at a line break (`audit-` and `level`), and the value of `--audit-level` was the
package again. What each option does is held by labelled cases (tests/cases/); the shape of the
tables is held here.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "config-auditor" / "scripts"))

from deadweight_audit.checks import security  # noqa: E402


class RunnerOptionTables(unittest.TestCase):
    def test_every_entry_is_one_whole_option_name(self) -> None:
        for runner, table in security._SEC_RUNNER_VALUE_OPTIONS.items():
            for option in sorted(table):
                self.assertRegex(option, r"^(-[A-Za-z]|--[A-Za-z_][A-Za-z0-9_-]*[A-Za-z0-9])$", (runner, option))

    def test_the_npx_table_holds_no_half_of_a_name(self) -> None:
        # The halves a cut leaves behind are names too: only the whole ones are documented.
        table = security._SEC_RUNNER_VALUE_OPTIONS["npx"]
        for whole in ("--audit-level", "--fetch-retries", "--min-release-age-exclude", "--pack-destination",
                      "--script-shell"):
            self.assertIn(whole, table)
        for half in ("--level", "--retries", "--age-exclude", "--destination"):
            self.assertNotIn(half, table)

    def test_the_value_of_an_option_is_not_what_is_fetched(self) -> None:
        for option in ("--audit-level", "--fetch-retries", "--registry", "--script-shell"):
            self.assertEqual(security._runner_fetches("npx", [option, "x", "shop-mcp@1.4.2"]), ["shop-mcp@1.4.2"])
        # An option npm does not know takes nothing: the next argument is the package.
        self.assertEqual(security._runner_fetches("npx", ["--shop-unknown", "shop-mcp"]), ["shop-mcp"])

    def test_with_is_split_as_uv_splits_it(self) -> None:
        # uv, crates/uv-cli/src/comma.rs: commas outside brackets, and not before a version
        # operator. Split on every comma, a pinned requirement with two extras was a
        # package named `httpx[http2`.
        split = security._uv_requirements
        self.assertEqual(split("flask,anyio"), ["flask", "anyio"])
        self.assertEqual(split("flask,,anyio"), ["flask", "anyio"])
        self.assertEqual(split("psycopg[binary,pool], flask"), ["psycopg[binary,pool]", "flask"])
        self.assertEqual(split("requests>=2.1,<3, flask"), ["requests>=2.1,<3", "flask"])
        self.assertEqual(security._runner_fetches("uvx", ["--with", "httpx[http2,socks]==0.27.0", "shop-mcp==1.4.2"]),
                         ["httpx[http2,socks]==0.27.0", "shop-mcp==1.4.2"])
        # npm separates nothing at a comma: `--package` names one spec.
        self.assertEqual(security._runner_fetches("npx", ["--package", "shop-a,shop-b", "shop-cli"]), ["shop-a,shop-b"])


if __name__ == "__main__":
    unittest.main()
