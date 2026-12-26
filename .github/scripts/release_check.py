#!/usr/bin/env python3
"""What a pull request must hold before it can reach main. Every failure is listed, then exit 1.

    python3 .github/scripts/release_check.py <base-ref>

The marketplace serves main, so a merge is a release:

- plugin.json and the marketplace entry declare the same version, and the CHANGELOG has its section;
- a change to a shipped file (anything outside .github/ and tests/) comes with a higher version;
- a change to the auditor bumps at least the minor, and the section's first paragraph says so;
- the audit floor was recorded by the auditor in this tree (a floor from another one compares
  nothing, and --check-floor still exits 0);
- the suite still holds at least MIN_TESTS tests (before Python 3.12, running none exits 0).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

MIN_TESTS = 392
NOT_SHIPPED = (".github/", "tests/")
AUDITOR = "skills/config-auditor/scripts/"


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8",
                          check=True).stdout


def numbers(version: str) -> tuple[int, ...]:
    return tuple(int(x) for x in version.split("-")[0].split("."))


def auditor_sha(root: Path) -> str | None:
    r = subprocess.run([sys.executable, str(root / AUDITOR / "audit.py"), "--root", str(root), "--json"],
                       capture_output=True, text=True, encoding="utf-8")
    try:
        return json.loads(r.stdout).get("audit_sha")
    except json.JSONDecodeError:
        return None


def count_tests(root: Path) -> int:
    r = subprocess.run([sys.executable, "-B", "-c", "import unittest; "
                        "print(unittest.defaultTestLoader.discover('tests').countTestCases())"],
                       cwd=root, capture_output=True, text=True, encoding="utf-8")
    words = r.stdout.split()
    return int(words[-1]) if r.returncode == 0 and words else 0


def is_auditor(path: str) -> bool:
    return path == AUDITOR + "audit.py" or (path.startswith(AUDITOR + "deadweight_audit/") and path.endswith(".py"))


def check(root: Path, base: str) -> list[str]:
    changed = git(root, "diff", "--name-only", "--no-renames", base, "HEAD").split("\n")
    shipped = [f for f in changed if f and not f.startswith(NOT_SHIPPED)]
    manifest = json.loads((root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    version, listed = manifest.get("version", ""), market["plugins"][0].get("version", "")
    before = json.loads(git(root, "show", f"{base}:.claude-plugin/plugin.json")).get("version", "")
    failures = []
    if version != listed:
        failures.append(f"plugin.json says {version}, the marketplace entry says {listed or 'nothing'}")
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    heading = re.search(rf"^## {re.escape(version)}(?![\w.-])[^\n]*\n", changelog, re.M)
    if not heading:
        failures.append(f"CHANGELOG.md has no '## {version}' section")
    if shipped and not numbers(version) > numbers(before):
        failures.append(f"shipped files changed and the version did not go up ({before} -> {version}): "
                        f"installed copies would not receive them ({', '.join(shipped[:5])})")
    if any(is_auditor(f) for f in shipped):
        if numbers(version)[:2] <= numbers(before)[:2]:
            failures.append(f"the auditor changed: at least a minor bump is needed ({before} -> {version})")
        if heading:
            section = re.split(r"^## ", changelog[heading.end():], maxsplit=1, flags=re.M)[0]
            first = next((b for b in section.split("\n\n") if b.strip()), "")
            if "audit.py" not in first:
                failures.append("the auditor changed: the first paragraph of the CHANGELOG section must name audit.py")
    try:
        recorded = json.loads((root / ".claude" / "audit" / "floor.json").read_text(encoding="utf-8"))["audit_sha"]
    except (OSError, KeyError, json.JSONDecodeError):
        recorded = None
    current = auditor_sha(root)
    if not recorded or recorded != current:
        failures.append(f"the audit floor was recorded by {recorded or 'no auditor'}, this tree's auditor is "
                        f"{current}: run audit.py --root . --set-floor")
    found = count_tests(root)
    if found < MIN_TESTS:
        failures.append(f"only {found} tests found, {MIN_TESTS} expected at least")
    return failures


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: release_check.py <base-ref>", file=sys.stderr)
        return 2
    failures = check(Path.cwd(), argv[0])
    for f in failures:
        print(f"::error::{f}")
    if not failures:
        print("release check: ok")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
