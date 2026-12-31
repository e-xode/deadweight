"""What a hook runs by a relative path, and the drive letter of a permission rule.

    python3 -m unittest tests.test_relative_hook_paths

The labelled cases hold the findings; these hold what a case cannot write: the list of scripts
read from one command, and a folder named `C:`, which Windows cannot hold.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "config-auditor" / "scripts"))

from deadweight_audit.checks.hooks import _EXIT_2_BLOCKS, _relative_scripts  # noqa: E402
from deadweight_audit.checks.settings import _drive_path  # noqa: E402
from deadweight_audit.vocabulary.hooks import KNOWN_HOOK_EVENTS  # noqa: E402

RUNS = {
    "sh hooks/a.sh": ["hooks/a.sh"],
    "./hooks/a.sh --fast": ["./hooks/a.sh"],
    "/usr/bin/env bash -e hooks/a.sh": ["hooks/a.sh"],
    "env --chdir=/srv sh hooks/a.sh": [],
    "env SHOP=1 bash -e hooks/a.sh": ["hooks/a.sh"],
    "python3.12 -u hooks/b.py": ["hooks/b.py"],
    "sh hooks/a.sh; python3 hooks/b.py": ["hooks/a.sh", "hooks/b.py"],
    "sh hooks/a.sh && sh hooks/a.sh": ["hooks/a.sh"],
    "sh hooks/a.sh > hooks/b.py": ["hooks/a.sh"],
    "sh hooks/gone.sh": [],
    "sh ../shop-api/hooks/a.sh": [],
    "sh a.sh": [],                                      # no `/`: not read
    "python3 -m hooks/b.py": [],
    "bash -lc hooks/a.sh": [],
    "cd /srv && sh hooks/a.sh": [],                     # moved first, in the same shell
    "(cd /srv && sh hooks/a.sh)": [],
    "(cd /srv && true); sh hooks/a.sh": ["hooks/a.sh"],
    "sh hooks/a.sh && cd /srv": ["hooks/a.sh"],
    '[ -n "$CI" ] && exit 0; sh hooks/a.sh': ["hooks/a.sh"],
    '[[ "$SHOP" == eu ]] && sh hooks/a.sh': ["hooks/a.sh"],
    "[ -f package.json ] && sh hooks/a.sh": [],         # a test on a file settles the question
    "[[ -n $SHOP && -d hooks ]] && sh hooks/a.sh": [],
    '[ "$PWD" = "$CLAUDE_PROJECT_DIR" ] && sh hooks/a.sh': [],
    'case "$PWD" in */web) exit 0;; esac; sh hooks/a.sh': [],
    'sh "$PWD"/hooks/a.sh': [],                         # a variable: not read
    "sh $(pwd)/hooks/a.sh": [],
    "sh 'hooks/a.sh": [],                               # an open quote: not read
    'umask 077 # private\ncd "$SHOP"\nsh hooks/a.sh': [],  # a comment keeps its newline
    "# sh hooks/a.sh": [],
    "echo a#b; sh hooks/a.sh": ["hooks/a.sh"],          # `#` inside a word is no comment
    "echo '# x'; sh hooks/a.sh": ["hooks/a.sh"],
    "cat <<'EOF'\nsh hooks/a.sh\nEOF": [],               # a heredoc: nothing is read
    "": [],
}

# What becomes of the exit code of `hooks/a.sh`.
FATES = {
    "sh hooks/a.sh": "kept",
    "cat | sh hooks/a.sh": "kept",
    "command -v jq >/dev/null || exit 0; sh hooks/a.sh": "kept",
    "sh hooks/a.sh && echo done": "kept",
    "if [ -n x ]; then sh hooks/a.sh; fi": "kept",
    "{ sh hooks/a.sh; }": "kept",
    "(sh hooks/a.sh)": "kept",
    "sh hooks/a.sh 2>&1\n": "kept",
    "sh hooks/a.sh || true": "hidden",
    "sh hooks/a.sh 2>/dev/null || :": "hidden",
    "sh hooks/a.sh || exit 0": "hidden",
    "sh hooks/a.sh; exit 0": "hidden",
    "sh hooks/a.sh\ntrue\n": "hidden",
    "set -e; sh hooks/a.sh; exit 0": "unknown",
    "python3 hooks/a.sh || echo '{}'": "unknown",
    "sh hooks/a.sh || exit 2": "blocks",
    "sh hooks/a.sh || exit $?": "kept",
    "sh hooks/a.sh; exit $?": "kept",
    "sh hooks/a.sh\nexit $?\n": "kept",
    "(sh hooks/a.sh || exit 2); true": "unknown",
    "sh hooks/a.sh  # advisory only\nexit 0": "hidden",
    "sh hooks/a.sh; echo done": "unknown",
    "sh hooks/a.sh | tee log": "unknown",
    "sh hooks/a.sh &": "unknown",
    "if sh hooks/a.sh; then exit 2; fi": "unknown",
    "! sh hooks/a.sh": "unknown",
    "(sh hooks/a.sh) || true": "unknown",
    "echo $(sh hooks/a.sh)": "unknown",
    "echo x | xargs sh hooks/a.sh": "unknown",
}


class RelativeScripts(unittest.TestCase):
    def test_what_a_command_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "shop-api"
            (root / "hooks").mkdir(parents=True)
            for name in ("hooks/a.sh", "hooks/b.py", "a.sh"):
                (root / name).write_text("", encoding="utf-8")
            for command, want in RUNS.items():
                with self.subTest(command=command):
                    self.assertEqual([s for s, _, _ in _relative_scripts({"command": command}, root)], want)
            for command, fate in FATES.items():
                with self.subTest(command=command):
                    self.assertEqual(_relative_scripts({"command": command}, root), [("hooks/a.sh", "", fate)])
            self.assertEqual(_relative_scripts({"command": "node", "args": ["hooks/a.sh"]}, root),
                             [("hooks/a.sh", "", "kept")])
            self.assertEqual(_relative_scripts({"command": ".venv/bin/python -u hooks/b.py"}, root),
                             [("hooks/b.py", ".venv/bin/python", "kept")])
            self.assertEqual(_relative_scripts({"command": ".venv/bin/python -m shop"}, root), [])
            self.assertEqual(_relative_scripts({"command": "sh hooks/a.sh", "shell": "powershell"}, root), [])

    def test_the_blocking_events_are_events(self) -> None:
        self.assertLessEqual(_EXIT_2_BLOCKS, set(KNOWN_HOOK_EVENTS))


class DrivePath(unittest.TestCase):
    def test_the_documented_form(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(_drive_path("C:/Users/**", root), "//c/Users/**")
            self.assertEqual(_drive_path("d:\\\\shop\\**", root), "//d/shop/**")
            for spec in ("//c/Users/**", "C:notes.md", "docs/C:/x", "CC:/x", "*"):
                self.assertIsNone(_drive_path(spec, root), spec)

    @unittest.skipIf(os.name == "nt", "Windows holds no folder of that name")
    def test_a_folder_of_that_name_is_a_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "C:").mkdir()
            self.assertIsNone(_drive_path("C:/notes/**", Path(tmp)))


if __name__ == "__main__":
    unittest.main()
