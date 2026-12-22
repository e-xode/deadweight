"""The vocabulary drift check, held in place without the network.

    python3 -m unittest tests.test_vocabulary_drift

The pages under tests/fixtures/drift/pages/ are invented (an imaginary shop CLI) in the
table formats of the Claude Code docs; the vocabulary is a matching dict. Nothing here
fetches, and nothing calls gh for real.
"""
from __future__ import annotations

import contextlib
import http.client
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / ".github" / "scripts"))

import claude_code_watch as watch  # noqa: E402
import vocabulary_drift as drift  # noqa: E402

PAGES = HERE / "fixtures" / "drift" / "pages"


def matching() -> dict[str, set[str]]:
    return {
        "KNOWN_TOOLS": {"Basket", "Checkout", "Refund", "Voucher", "wish_list"},
        "AGENT_KNOWN_KEYS": {"name", "description", "model", "permissionMode", "cartLimit",
                             "autoCompactWindow"},
        "SKILL_KNOWN_KEYS": {"name", "description", "price-hint"},
        "KNOWN_HOOK_EVENTS": {"OrderPlaced", "OrderShipped", "CartEmptied"},
        "KNOWN_MODEL_TIERS": {"small", "large", "inherit"},
        "SETTINGS_KNOWN_KEYS": {"shopTheme", "shopLock", "shopCurrency", "shopDrafts",
                                "shopTips", "shopHome", "storeTheme", "storeLock"},
        "HOOK_HANDLER_TYPES": {"command", "webhook", "agent"},
        "HOOK_EVENTS_ALL_TYPES": {"OrderPlaced", "CartEmptied"},
        "HOOK_EVENTS_CMD_HTTP_MCP": {"OrderShipped"},
        "AGENT_PERMISSION_MODES": {"ask", "trust", "lock"},
        "SETTINGS_SCOPES": set(drift.SCOPE_LISTS),
        "SETTINGS_KEYS_ANY": {"shopTheme", "storeTheme"},
        "SETTINGS_KEYS_MANAGED": {"shopLock", "storeLock"},
        "SETTINGS_KEYS_USER": {"shopHome"},
        "SETTINGS_KEYS_USER_MANAGED": {"shopCurrency"},
        "SETTINGS_KEYS_USER_LOCAL_MANAGED": {"shopDrafts"},
        "SETTINGS_KEYS_GLOBAL": {"shopTips"},
        "TOOL_REMOVED": {"Voucher"},
        "SUBAGENT_REMOVED_TOOLS": {"Refund", "wish_list"},
        "KNOWN_MODEL_ALIASES": {"small", "large", "inherit"},
        "MATCHERLESS_HOOK_EVENTS": {"CartEmptied", "OrderShipped"},
        "CONTEXT_INJECTING_HOOK_EVENTS": {"OrderPlaced", "CartEmptied"},
        "HOOK_TOOL_EVENTS": {"OrderPlaced", "OrderShipped"},
        "HOOK_ONFAILURE_VALUES": {"continue", "refund"},
        "HOOK_ONFAILURE_NO_EFFECT_EVENTS": {"OrderShipped"},
        "HOOK_EVENT_TIMEOUT": {"default=60", "OrderPlaced=10", "CartEmptied=5", "OrderShipped=2.5"},
        "HOOK_EVENT_TYPES_PROSE": {"CartEmptied=command"},
        "AUTO_COMPACT_WINDOW_BOUNDS": {"min=5000"},
        "PLUGIN_AGENT_IGNORED_KEYS": {"cartLimit", "hooks"},
        "SETTINGS_OBJECT_FIELDS": {"shopTheme|primary", "shopTheme|accent"},
        "SETTINGS_MAP_FIELDS": {"shopTips|tone", "shopTips|limit"},
        "ENV_IGNORED_PROJECT": {"SHOP_HOME", "SHOP_CACHE", "SHOP_TMP_*", "SHOP_EXPORT_*",
                                "SHOP_LOG_EXPORTER", "SHOP_METRIC_EXPORTER", "SHOP_LOG_PROMPTS",
                                "SHOP_AX_*"},
        "ENV_IGNORED_PROJECT_OTLP_SUFFIXES": {"_URL", "_AUTH_TOKEN"},
        "ENV_OFF_VALUE_SELECTORS": {"SHOP_LOG_EXPORTER", "SHOP_METRIC_EXPORTER"},
        "ENV_OFF_VALUE_CONTENT": {"SHOP_LOG_PROMPTS"},
        "ENV_IGNORED_EVERYWHERE": {"SHOP_REMOTE"},
        "BUILTIN_OUTPUT_STYLES": {"Default", "Brief"},
        "PLUGIN_PATH_FIELDS": {"recipes", "hooks", "experimental.coupons", "coupons"},
        "BUILTIN_AGENTS": {"Scout", "general-shopper", "shop-guide"},
        "CLAUDE_SLASH": {"basket"},
    }


def run(vocab: dict[str, set[str]], *argv: str) -> tuple[int, str]:
    out = io.StringIO()
    with mock.patch.object(drift, "load_vocabulary", return_value=vocab), \
            mock.patch.object(drift, "fetch_page", side_effect=AssertionError("network")), \
            mock.patch.object(drift.subprocess, "run", side_effect=AssertionError("subprocess")), \
            contextlib.redirect_stdout(out):
        code = drift.main(list(argv))
    return code, out.getvalue()


def by_name(results: list[drift.Result]) -> dict[str, drift.Result]:
    return {r.name: r for r in results}


class NoDrift(unittest.TestCase):
    def test_every_list_in_step(self) -> None:
        code, out = run(matching(), "--pages", str(PAGES), "--json")
        doc = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual({r["verdict"] for r in doc["results"]}, {"ok"})
        self.assertEqual(len(doc["results"]), len(drift.COMPARISONS))

    def test_prose_aliases_count_as_keys_but_not_as_a_scope(self) -> None:
        results = by_name(drift.compare(drift.directory_reader(PAGES), matching()))
        self.assertEqual(results["SETTINGS_KNOWN_KEYS"].docs, 8)
        self.assertEqual(results["SETTINGS_KEYS_ANY"].ours, 1)

    def test_the_decoy_bullet_list_is_not_read(self) -> None:
        text = (PAGES / "hooks.md").read_text(encoding="utf-8")
        self.assertEqual(drift.bullets_after(text, "Events that support all five hook types"),
                         {"OrderPlaced", "CartEmptied"})


class ListsWithoutATable(unittest.TestCase):
    """The extractors added in 0.38.0, on the fictional pages: what each one must not read."""

    def results(self) -> dict[str, drift.Result]:
        return by_name(drift.compare(drift.directory_reader(PAGES), matching()))

    def test_a_lowercase_tool_is_read_and_another_table_is_not(self) -> None:
        # `propose_skills` (tools-reference, 2026-11-22) was invisible to `[A-Z][A-Za-z]+`; the
        # fields table below the tools (`url`, `secret`) must not become tools in exchange.
        tools = set(drift.first_column((PAGES / "tools-reference.md").read_text(encoding="utf-8"),
                                       "| Tool |"))
        self.assertIn("wish_list", tools)
        self.assertFalse({"url", "secret", "hook"} & tools)

    def test_env_prefixes_fold_their_examples(self) -> None:
        text = (PAGES / "settings-reference.md").read_text(encoding="utf-8")
        found = drift.env_ignored_project(text)
        self.assertIn("SHOP_AX_*", found)
        self.assertNotIn("SHOP_AX_READER", found)
        self.assertNotIn("SHOP_EXPORT_URL", found)
        self.assertNotIn("SHOP_DRAFTS", found | drift.env_ignored_everywhere(text))
        self.assertEqual(drift.env_ignored_everywhere(text), {"SHOP_REMOTE"})

    def test_bounds_are_read_in_the_three_wordings(self) -> None:
        self.assertEqual(drift.bounds("a token count from `100000` to `1000000`"),
                         {"min=100000", "max=1000000"})
        self.assertEqual(drift.bounds("number of tokens, at least `100000`"), {"min=100000"})
        self.assertEqual(drift.bounds("a token count of `100000` or more"), {"min=100000"})
        self.assertEqual(drift.bounds("a number of tokens"), set())

    def test_a_dropped_upper_bound_is_drift(self) -> None:
        # The case of 2026-11-22: the docs went from "from 100000 to 1000000" to "at least
        # 100000"; no ticket said so, and the auditor kept reporting values above 1000000.
        vocab = matching()
        vocab["AUTO_COMPACT_WINDOW_BOUNDS"] = {"min=5000", "max=90000"}
        results = by_name(drift.compare(drift.directory_reader(PAGES), vocab))
        for name in ("AUTO_COMPACT_WINDOW_SETTINGS", "AUTO_COMPACT_WINDOW_AGENT"):
            self.assertEqual(results[name].extra, ["max=90000"], name)

    def test_the_depth_limited_tool_and_the_legacy_keys_are_left_out(self) -> None:
        results = self.results()
        self.assertEqual(results["SUBAGENT_REMOVED_TOOLS"].docs, 2)    # not `Basket`
        self.assertEqual(results["PLUGIN_PATH_FIELDS"].ours, 3)        # `coupons` still loads
        self.assertEqual(results["KNOWN_MODEL_ALIASES"].docs, 2)       # `default`, `[1m]` out

    def test_a_path_the_page_says_is_not_a_component_path_is_left_out(self) -> None:
        # The case of 2026-11-22: `experimental.evals` has Type "Path", and the page says it
        # "isn't a component path": the package's path rules must not apply to it.
        text = (PAGES / "plugins" / "manifest-reference.md").read_text(encoding="utf-8")
        fields = drift.plugin_path_fields(text)
        self.assertNotIn("experimental.receipts", fields)
        self.assertIn("experimental.coupons", fields)

    def test_a_subset_list_counts_only_its_extras(self) -> None:
        vocab = matching()
        vocab["CLAUDE_SLASH"] = {"basket", "coupon"}
        result = by_name(drift.compare(drift.directory_reader(PAGES), vocab))["CLAUDE_SLASH"]
        self.assertEqual((result.verdict, result.missing, result.extra), ("drift", [], ["coupon"]))

    def test_every_list_reports_a_name_removed_from_the_package(self) -> None:
        # Mutation: a comparison that cannot see one name go missing compares nothing.
        for comp in drift.COMPARISONS:
            vocab = matching()
            if comp.subset:
                vocab[comp.vocab_key] = vocab[comp.vocab_key] | {"shopGhost"}
            else:
                # Not a name the comparison itself excuses (prose alias, legacy key, `inherit`).
                gone = max(vocab[comp.vocab_key] - {"storeTheme", "storeLock", "coupons", "inherit"})
                vocab[comp.vocab_key] = vocab[comp.vocab_key] - {gone}
            with self.subTest(comp.name):
                result = by_name(drift.compare(drift.directory_reader(PAGES), vocab))[comp.name]
                self.assertEqual(result.verdict, "drift")


class Drift(unittest.TestCase):
    def test_both_directions_and_the_drift_exit(self) -> None:
        vocab = matching()
        vocab["KNOWN_TOOLS"] = {"Basket", "Checkout", "Coupon"}
        vocab["SETTINGS_KEYS_MANAGED"] = {"shopLock", "storeLock", "shopCurrency"}
        code, out = run(vocab, "--pages", str(PAGES))
        self.assertEqual(code, drift.EXIT_DRIFT)
        self.assertIn("in the docs, not in the package: Refund", out)
        self.assertIn("in the package, not in the docs: Coupon", out)
        self.assertIn("in the package, not in the docs: shopCurrency", out)
        self.assertIn("2 list(s) out of step", out)

    def test_markdown_section_names_the_lists(self) -> None:
        vocab = matching()
        vocab["AGENT_PERMISSION_MODES"] = {"ask", "trust"}
        code, out = run(vocab, "--pages", str(PAGES), "--markdown")
        self.assertEqual(code, drift.EXIT_DRIFT)
        self.assertTrue(out.startswith(drift.START))
        self.assertIn(drift.END, out)
        self.assertIn("`AGENT_PERMISSION_MODES` (sub-agents): docs 3, package 2", out)
        self.assertIn("`lock`", out)

    def test_a_page_without_its_table_is_unparsed_and_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(PAGES, tmp, dirs_exist_ok=True)
            (Path(tmp) / "skills.md").write_text("# Shop recipes\n\nNo table today.\n",
                                                 encoding="utf-8")
            code, out = run(matching(), "--pages", tmp)
        self.assertEqual(code, drift.EXIT_DRIFT)
        self.assertIn("UNPARSED  SKILL_KNOWN_KEYS", out)


class CouldNotCheck(unittest.TestCase):
    def test_a_failed_download_is_not_drift(self) -> None:
        def read(name: str) -> str:
            if name == "hooks":
                raise urllib.error.HTTPError(drift.DOCS.format(name), 503, "unavailable",
                                             None, None)
            return drift.directory_reader(PAGES)(name)
        results = drift.compare(read, matching())
        verdicts = {r.name: r.verdict for r in results}
        hook_lists = [c.name for c in drift.COMPARISONS if c.page == "hooks"]
        self.assertEqual({verdicts[n] for n in hook_lists}, {"unchecked"})
        self.assertNotIn("drift", verdicts.values())
        self.assertEqual(drift.exit_code(results), drift.EXIT_UNCHECKED)
        self.assertIn("HTTPError 503", by_name(results)["KNOWN_HOOK_EVENTS"].error)
        markdown = drift.render_markdown(results)
        self.assertIn("(0 of", markdown)
        self.assertIn("Could not be checked (page not downloaded - not drift)", markdown)

    def test_a_missing_saved_page_exits_3_not_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(PAGES, tmp, dirs_exist_ok=True)
            (Path(tmp) / "settings-reference.md").unlink()
            code, out = run(matching(), "--pages", tmp)
        self.assertEqual(code, 3)
        self.assertIn("UNCHECKED SETTINGS_KNOWN_KEYS", out)
        self.assertNotIn("DRIFT", out)

    def test_drift_wins_over_unchecked(self) -> None:
        vocab = matching()
        vocab["KNOWN_TOOLS"] = {"Basket"}

        def read(name: str) -> str:
            if name == "hooks":
                raise urllib.error.URLError("offline")
            return drift.directory_reader(PAGES)(name)
        self.assertEqual(drift.exit_code(drift.compare(read, vocab)), drift.EXIT_DRIFT)


class Issue(unittest.TestCase):
    def test_merge_replaces_the_previous_section(self) -> None:
        body = "# Claude Code drift: 7.4.1\n\nwatch body\n"
        once = drift.merge_section(body, f"{drift.START}\nfirst\n{drift.END}")
        twice = drift.merge_section(once, f"{drift.START}\nsecond\n{drift.END}")
        self.assertEqual(twice.count(drift.START), 1)
        self.assertIn("second", twice)
        self.assertNotIn("first", twice)
        self.assertTrue(twice.startswith(body.rstrip()))

    def test_merge_stays_under_the_body_limit(self) -> None:
        body = "x" * (watch.BODY_LIMIT - 500)
        section = drift.START + "\n" + "\n".join(f"- line {i}" for i in range(400)) + "\n" + drift.END
        merged = drift.merge_section(body, section)
        self.assertLessEqual(len(merged), watch.BODY_LIMIT)
        self.assertIn("truncated", merged)

    def test_the_standing_title_is_not_a_version_range(self) -> None:
        issues = [{"title": drift.STANDING_TITLE, "labels": [{"name": watch.LABEL}]}]
        self.assertIsNone(watch.covered_upto(issues))

    def test_attach_edits_the_watch_issue(self) -> None:
        url = "https://github.com/shop-org/shop-cli/issues/12"
        calls: list[list[str]] = []
        edits: list[str] = []

        def gh(*args: str) -> str:
            calls.append(list(args))
            return json.dumps({"body": "# watch body"})

        def run_(cmd: list[str], **kw: object) -> object:
            edits.append(str(kw["input"]))
            return mock.Mock(stdout="")
        with mock.patch.object(watch, "gh", side_effect=gh), \
                mock.patch.object(drift.subprocess, "run", side_effect=run_), \
                mock.patch.object(watch, "write_output"):
            self.assertEqual(drift.attach(f"{drift.START}\nx\n{drift.END}", "shop-org/shop-cli",
                                          url), url)
        self.assertEqual(calls[0][:3], ["issue", "view", url])
        self.assertTrue(edits[0].startswith("# watch body"))
        self.assertIn(drift.START, edits[0])

    def test_attach_without_an_issue_opens_the_standing_one(self) -> None:
        with mock.patch.object(watch, "gh", return_value="[]"), \
                mock.patch.object(watch, "create_issue", return_value="u") as create, \
                mock.patch.object(watch, "write_output"):
            self.assertEqual(drift.attach(f"{drift.START}\ns\n{drift.END}", "shop-org/shop-cli", ""), "u")
        self.assertEqual(create.call_args.args[1], drift.STANDING_TITLE)


class CrashIsNotDrift(unittest.TestCase):
    """C-01: Python exits 1 on a traceback, so drift must be another code, and --attach must
    refuse what a crash leaves behind (an empty file) without touching any issue."""

    def test_drift_exit_cannot_be_produced_by_a_traceback(self) -> None:
        self.assertNotIn(drift.EXIT_DRIFT, (0, 1, 2))
        done = subprocess.run([sys.executable, "-B", "-c", "raise RuntimeError('shop crash')"],
                              capture_output=True)
        self.assertNotEqual(done.returncode, drift.EXIT_DRIFT)

    def test_a_partial_download_is_unchecked_not_a_crash(self) -> None:
        def read(name: str) -> str:
            if name == "hooks":
                raise http.client.IncompleteRead(b"## Shop", 99982)
            return drift.directory_reader(PAGES)(name)
        results = drift.compare(read, matching())
        self.assertIn("unchecked", {r.verdict for r in results})
        self.assertEqual(drift.exit_code(results), drift.EXIT_UNCHECKED)

    def test_attach_refuses_an_empty_or_partial_file_and_touches_no_issue(self) -> None:
        for text in ("", "\n", f"{drift.START}\n", "Traceback (most recent call last):\n",
                     f"{drift.START}\n{drift.END}"):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                section = Path(tmp) / "drift.md"
                section.write_text(text, encoding="utf-8")
                gh = mock.Mock(side_effect=AssertionError("gh called"))
                with mock.patch.object(watch, "gh", gh), \
                        mock.patch.object(watch, "create_issue", gh), \
                        mock.patch.object(drift.subprocess, "run", gh):
                    code, out = run(matching(), "--attach", str(section), "--repo", "shop-org/shop-cli")
                self.assertEqual(code, 2)
                self.assertIn("no issue was touched", out)
                gh.assert_not_called()
        with self.assertRaises(ValueError):
            drift.attach("", "shop-org/shop-cli", "")

    def test_the_workflow_attaches_only_on_the_drift_code(self) -> None:
        workflow = (HERE.parent / ".github" / "workflows" / "claude-code-watch.yml").read_text(
            encoding="utf-8")
        step = workflow.split("vocabulary_drift.py --markdown", 1)[1].split("esac", 1)[0]
        attach_case = next(line for line in step.splitlines() if "--attach" in line)
        self.assertEqual(attach_case.strip().split(")")[0], str(drift.EXIT_DRIFT))
        self.assertNotRegex(step, r"^\s*1\)", "exit 1 is a traceback, never drift")
        self.assertIn('*) echo "::error::', step)


class DriftLines(unittest.TestCase):
    """C-02: a drift line keeps every name shown() lists and closes its code spans."""

    def test_forty_names_survive_and_backticks_balance(self) -> None:
        names = [f"shopSettingKey{i:02d}" for i in range(55)]
        results = [drift.Result("SETTINGS_KNOWN_KEYS", "settings-reference", "drift", docs=55,
                                ours=0, missing=names, extra=["shopLegacyKey"])]
        line = next(raw for raw in drift.render_markdown(results).splitlines()
                    if raw.startswith("- [ ] `SETTINGS_KNOWN_KEYS`"))
        for name in names[:drift.NAMES_SHOWN]:
            self.assertIn(f"`{name}`", line)
        self.assertIn(f"(+{len(names) - drift.NAMES_SHOWN} more)", line)
        self.assertIn("In the package, not in the docs: `shopLegacyKey`", line)
        self.assertEqual(line.count("`") % 2, 0)


class ParsingHelpers(unittest.TestCase):
    """The small readers of the detector, on the wordings the docs use (external review, 2026-12-10)."""

    def test_if_row_is_read_in_both_wordings(self) -> None:
        old = "Only evaluated on tool events: `OrderPlaced`, `OrderShipped`. On other events x"
        new = "Only evaluated on `OrderPlaced`, `OrderShipped`, and `CartEmptied`. On other events x"
        self.assertEqual(drift._only_evaluated_on(old), "`OrderPlaced`, `OrderShipped`")
        self.assertEqual(drift._only_evaluated_on(new), "`OrderPlaced`, `OrderShipped`, and `CartEmptied`")
        self.assertEqual(drift._only_evaluated_on("nothing here"), "")

    def test_a_wrapped_bullet_does_not_end_the_list(self) -> None:
        text = "These go first:\n* `Basket`, ok\n* `Checkout`, which can only end the\n  main conversation\n* `Refund`\n\nAfter."
        self.assertEqual(drift.bullet_heads(text, "These go first"), {"Basket", "Checkout", "Refund"})

    def test_bounds_reads_a_maximum_in_every_wording(self) -> None:
        self.assertEqual(drift.bounds("from `100000` to `1000000`"), {"min=100000", "max=1000000"})
        self.assertEqual(drift.bounds("at least `100000` and at most `1000000`"), {"min=100000", "max=1000000"})
        self.assertEqual(drift.bounds("`100000` or more, up to `1000000`"), {"min=100000", "max=1000000"})
        self.assertEqual(drift.bounds("at least `100000`"), {"min=100000"})

    def test_the_family_note_names_its_members_only_when_the_page_says_it(self) -> None:
        self.assertEqual(drift.env_family_members("see the `ProgramFiles` family"),
                         {"ProgramFiles(x86)", "ProgramW6432"})
        self.assertEqual(drift.env_family_members("nothing"), set())

    def test_timeouts_are_read_from_the_section_the_page_has_now(self) -> None:
        page = ("| `timeout` | no | Seconds before canceling. See [Timeouts](#timeouts) |\n\n"
                "#### Timeouts\n\nThe default depends on the hook type:\n\n"
                "* **Command, HTTP, and MCP tool hooks**: 600 seconds\n* Hooks on `OrderEarly`: 7 seconds\n"
                "* **Prompt hooks**: 30 seconds\n\n"
                "These events have their own defaults:\n\n"
                "* **Prompt hooks on `OrderVoided`**: 45 seconds\n"
                "* [`OrderPlaced`](#a), [`OrderShipped`](#b), and [`CartEmptied`](#c): 30 seconds\n"
                "* [`OrderRefunded`](#d): 2.5 seconds\n"
                "* [`OrderLost`](#f): 10 seconds, unless it runs in the background\n"
                "* [`OrderClosed`](#e): hooks share a 1.5-second budget\n\n#### Next\n\n* `Other`: 5 seconds\n")
        self.assertEqual(drift.hook_timeouts(page), {
            "default=600", "OrderPlaced=30", "OrderShipped=30", "CartEmptied=30",
            "OrderRefunded=2.5", "OrderLost=10", "OrderClosed=1.5"})
        self.assertEqual(drift.hook_timeouts("no such section"), set())

    def test_a_hook_type_bullet_counts_like_the_sentence(self) -> None:
        page = ("* **`CartEmptied`**: only `command` hooks\n"
                "* **`OrderPlaced`**: only `command` and `mcp_tool` hooks. See [x](#y).\n"
                "`OrderShipped` supports `command`, `http`, and `prompt` hooks.\n"
                "* **`Basket`**: all five types\n"
                "* **`Voucher`**: `command` and `http` hooks\n"
                "  * **`Refund`**: only `command` hooks\n")
        self.assertEqual(drift.hook_types_prose(page), {
            "CartEmptied=command", "OrderPlaced=command+mcp_tool", "OrderShipped=command+http+prompt"})

    def test_a_group_the_package_does_not_list_is_not_compared(self) -> None:
        page = "page"
        comp = drift.Comparison("L", "p", lambda t: {"listed|a", "listed|b", "unlisted|z"},
                                ours_groups_only=True)
        result = drift.compare(lambda _p: page, {"L": {"listed|a"}}, (comp,))[0]
        self.assertEqual((result.verdict, result.missing, result.extra), ("drift", ["listed|b"], []))

    def test_only_a_cell_that_reads_exactly_no_matcher_support_counts(self) -> None:
        text = ("| Events | Matcher | Notes |\n| `OrderPlaced` | no matcher support | x |\n"
                "| `OrderShipped` | no matcher support, but see below | x |\n")
        comp = next(c for c in drift.COMPARISONS if c.name == "MATCHERLESS_HOOK_EVENTS")
        self.assertEqual(comp.extract(text), {"OrderPlaced"})


class RealPackage(unittest.TestCase):
    def test_every_compared_list_loads_from_the_checkout(self) -> None:
        vocab = drift.load_vocabulary(drift.PLUGIN)
        for comp in drift.COMPARISONS:
            self.assertTrue(vocab.get(comp.vocab_key), comp.name)

    # Lists of checks/ that hold vocabulary from the docs (the others hold this plugin's own
    # thresholds or other vendors' names).
    CHECK_LISTS = ("PLUGIN_PATH_FIELDS", "BUILTIN_AGENTS", "CLAUDE_SLASH")

    def test_every_package_list_is_compared_or_says_why_not(self) -> None:
        # A list added to the vocabulary without a comparison drifts unseen: 0.37.0 had ten,
        # and three of them drifted between 2.1.323 and 2.1.330 without any ticket saying so.
        import importlib
        import re as _re
        import types
        drift.load_vocabulary(drift.PLUGIN)
        lists = set(self.CHECK_LISTS)
        for module in ("tools", "hooks", "settings", "frontmatter", "doctrine"):
            mod = importlib.import_module(f"deadweight_audit.vocabulary.{module}")
            lists |= {n for n, v in vars(mod).items() if n.isupper() and not n.startswith("_")
                      and not isinstance(v, (types.ModuleType, types.FunctionType, type, _re.Pattern))}
        compared = {n for c in drift.COMPARISONS for n in (c.name, c.vocab_key, *c.sources)}
        self.assertEqual(sorted(lists - compared - set(drift.NOT_COMPARED)), [])
        self.assertEqual(sorted(set(drift.NOT_COMPARED) & compared), [], "compared and excused")
        self.assertEqual(sorted(set(drift.NOT_COMPARED) - lists), [], "an excuse for no list")
        for name, reason in drift.NOT_COMPARED.items():
            self.assertGreater(len(reason), 20, name)


if __name__ == "__main__":
    unittest.main()
