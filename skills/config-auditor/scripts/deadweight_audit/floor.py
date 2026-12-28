"""The ratchet: counts frozen in `.claude/audit/floor.json`, compared on every run."""
from __future__ import annotations

import os
import json
import shlex
from datetime import date as _date
from pathlib import Path

from .compare import HELD, NOT_COMPARED, REGRESSED, Comparison
from .context import AuditContext, STATE_DIR
from .coverage import RESTORE, plugins_read, reads_something, uncompared, unreadable
from .identity import FLOOR_SCHEMA, audit_sha, part_shas, plugin_version
from .parsing.shapes import load_json
from .report import Report


def floor_path(root: Path) -> Path:
    return root / STATE_DIR / "audit" / "floor.json"


def set_floor(root: Path, report: Report, layout: str) -> Path | None:
    """Freeze the current counts as the floor this configuration may not fall below."""
    counts = report.counts()
    parts = part_shas()
    # The floor carries the check ids, not just the counts. They were the only thing
    # the run-history file held that this one did not - and a committed floor beats a
    # jsonl series on every other axis: `git log -p` on this file is the same
    # trajectory, timestamped to the second, with an author and a reason. The measure
    # belongs to the script, the judgement to the commit message.
    data = {
        "schema": FLOOR_SCHEMA,
        "plugin_version": plugin_version(),
        "date": _date.today().isoformat(),
        "layout": layout,
        "audit_sha": audit_sha(),
        # The two parts of the auditor (identity.part_shas): when only the vocabulary moved,
        # --check-floor still compares, and says the comparison is degraded (0.38.0).
        "logic_sha": parts["logic"],
        "vocabulary_sha": parts["vocabulary"],
        "errors": counts.get("ERROR", 0),
        "warnings": counts.get("WARN", 0),
        "error_ids": sorted({f.check for f in report.findings if f.severity == "ERROR"}),
        "warning_ids": sorted({f.check for f in report.findings if f.severity == "WARN"}),
    }
    out = floor_path(root)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    except OSError:
        return None
    return out


def require_floor(ctx: AuditContext, report: Report) -> tuple[Comparison, int]:
    """check_floor, once it is known that the audit read something: the configuration deleted or a
    check stopped gives low counts, which pass any floor."""
    gap = unreadable(ctx, report)                 # before 34-floor is added to the report
    if not gap and not reads_something(ctx):
        gap = "no-configuration", _nothing_here(ctx)
    comparison, code = check_floor(ctx, report)
    if not gap and comparison.state == HELD and not code and not report.has_errors():
        gap = uncompared(ctx)                     # it would have been green
    return (_not_compared(*gap) if gap else comparison), code


def _nothing_here(ctx: AuditContext) -> str:
    plugins = plugins_read(ctx.root) if ctx.layout == "marketplace" else []
    if plugins:
        first = shlex.quote(str(ctx.root / plugins[0]))
        return ("the audit of a marketplace's root reads no plugin. Compare them with `--against`, or give each "
                f"its own floor: `audit.py --root {first} --layout plugin --set-floor` once, then "
                f"`audit.py --root {first} --layout plugin --require-floor` ({len(plugins)} plugin(s) to read here: "
                f"{', '.join(plugins)})")
    return f"there is nothing here that this audit reads. {RESTORE}"


def _not_compared(reason: str, message: str) -> Comparison:
    if reason.startswith(("no-floor", "floor-", "other-")):
        message += ". Read the counts of this run, then write a floor with `--set-floor`"
    return Comparison("floor", NOT_COMPARED, message, reason)


def check_floor(ctx: AuditContext, report: Report) -> tuple[Comparison, int]:
    """Compare against the frozen floor. Returns the comparison and an exit code contribution.

    This is what turns a report into a ratchet. A measurement with no floor is a
    measurement people learn to ignore: the numbers move, nobody is accountable for
    the direction, and six months later the configuration has drifted with every
    individual step looking reasonable.

    The floor records the sha of this script, and the comparison REFUSES to run
    across a change of instrument. A count taken with a different auditor is not a
    worse or better state - it is a different measurement, and comparing the two
    silently is how an instrument change gets read as progress.
    """
    path = floor_path(ctx.root)
    if not os.path.isfile(path):
        report.add("34-floor", "NOTICE",
                   "No floor recorded. `--set-floor` freezes the current counts; until then "
                   "nothing stops the configuration from drifting upward.", str(path))
        return _not_compared("no-floor", "no floor is recorded"), 0
    try:
        data = load_json(path)
    except (OSError, ValueError):
        report.add("34-floor", "ERROR", "floor.json is unreadable or not valid JSON.", str(path))
        return _not_compared("floor-unreadable", "floor.json is unreadable or not valid JSON"), 1
    counts = report.counts()
    err, warn = counts.get("ERROR", 0), counts.get("WARN", 0)
    # The format of the file, before what it says. No `schema`: written before 0.38.0, read
    # as before. A schema this auditor does not know: nothing it holds is trusted.
    schema = data.get("schema") if isinstance(data, dict) else None
    if isinstance(data, dict) and "schema" in data and (
            not isinstance(schema, int) or isinstance(schema, bool) or schema > FLOOR_SCHEMA):
        report.add("34-floor", "WARN",
                   f"floor.json is in format {json.dumps(schema)}, which this auditor (format "
                   f"{FLOOR_SCHEMA}, plugin {plugin_version()}) does not read: it was written by a "
                   "newer auditor, or edited by hand. Nothing is compared. Update the plugin, or "
                   "re-set the floor with this one: `--set-floor`.", str(path))
        return _not_compared("floor-format", f"floor.json is in format {json.dumps(schema)}, this auditor "
                             f"reads format {FLOOR_SCHEMA}"), 0
    if not isinstance(data, dict):
        report.add("34-floor", "ERROR", "floor.json is not a JSON object.", str(path))
        return _not_compared("floor-unreadable", "floor.json is not a JSON object"), 1
    # Two counts, as numbers: `"errors": null` or `"two"`, left by a hand edit or a bad merge,
    # stopped `--check-floor` on a traceback with no report (external audit, 2026-12-23).
    f_err, f_warn = data.get("errors", 0), data.get("warnings", 0)
    if not all(isinstance(n, int) and not isinstance(n, bool) for n in (f_err, f_warn)):
        report.add("34-floor", "ERROR",
                   "floor.json does not hold its two counts as whole numbers (`errors`, `warnings`): "
                   "edited by hand, or damaged by a merge. Nothing is compared. Re-set it "
                   "deliberately: `--set-floor`.", str(path))
        return _not_compared("floor-unreadable", "floor.json does not hold its two counts as whole numbers"), 1
    origin = (f" (plugin {data['plugin_version']})" if isinstance(data.get("plugin_version"), str)
              else " (written before 0.38.0: the file has no `schema` field)" if schema is None else "")
    totals = f"{err} error(s) and {warn} warning(s), the floor holds {f_err} and {f_warn}"
    degraded = ""
    if data.get("audit_sha") != audit_sha():
        parts = part_shas()
        same_logic = (isinstance(data.get("logic_sha"), str) and data["logic_sha"] == parts["logic"]
                      and parts["logic"] != "unknown")
        if not same_logic:
            if "logic_sha" not in data:
                why = (" This floor predates 0.38.0 and does not record which part of the auditor "
                       "moved; a floor re-set with this auditor does, and a later update that "
                       "changes only the vocabulary is then still compared.")
            else:
                why = (f" The logic changed (`{data.get('logic_sha')}` -> `{parts['logic']}`), not "
                       "only the vocabulary.")
            report.add("34-floor", "WARN",
                       f"Floor was set by auditor `{data.get('audit_sha')}`{origin}, this run is "
                       f"`{audit_sha()}`. Counts across two instruments are not comparable, "
                       f"so nothing is compared: now {err} error(s), {warn} warning(s), the "
                       f"floor said {f_err}/{f_warn}. Read them side by side, then re-set "
                       f"deliberately: `--set-floor`. Until then this run detects no regression "
                       f"of the counts: any change to the auditor's code moves its sha." + why,
                       str(path))
            return _not_compared("other-auditor", f"the floor was set by auditor `{data.get('audit_sha')}`"
                                 f"{origin}, this run is `{audit_sha()}`, and its logic differs"), 0
        # Same logic, other vocabulary: what the docs list moved (a tool, a key, an event), the
        # code that judges did not. A finding can still come or go with a list, so a rise is
        # not proven to be the repository's: it is reported, and the exit code does not fail.
        degraded = (f"Degraded comparison: vocabulary changed, logic unchanged (auditor "
                    f"`{data.get('audit_sha')}` -> `{audit_sha()}`, vocabulary "
                    f"`{data.get('vocabulary_sha')}` -> `{parts['vocabulary']}`). Data of the "
                    "vocabulary package moved (a list of names from the docs, or a threshold), so a "
                    "finding may come or go with it rather than with this repository. ")
    # The ids the floor recorded, compared too. Counts alone let a new defect in whenever
    # an unrelated one of the same level was fixed in the same change: "At the floor",
    # exit 0. A WARN, not a regression: the documented contract is a ratchet on counts.
    # A floor written before the ids were recorded has none, and nothing is compared.
    new_ids = []
    for sev, key in (("ERROR", "error_ids"), ("WARN", "warning_ids")):
        known = data.get(key)
        if isinstance(known, list):
            new_ids += sorted({f.check for f in report.findings if f.severity == sev}
                              - {k for k in known if isinstance(k, str)})
    if new_ids and not degraded:          # the degraded message below names them itself
        report.add("34-floor", "WARN",
                   f"{len(new_ids)} check id(s) at ERROR or WARN that the floor of "
                   f"{data.get('date')} did not have: {', '.join(new_ids)}. The counts alone do "
                   "not show it when another finding went away in the same change: read these "
                   "before re-setting the floor.", str(path))
    if degraded:
        moved = ("higher" if err > f_err or warn > f_warn else
                 "lower" if err < f_err or warn < f_warn else "equal")
        report.add("34-floor", "WARN" if moved == "higher" or new_ids else "NOTICE",
                   degraded + f"Against the floor of {data.get('date')}: {err} error(s) / {warn} "
                   f"warning(s) against {f_err}/{f_warn} ({moved})"
                   + (f"; check id(s) the floor did not have: {', '.join(new_ids)}" if new_ids else "")
                   + ". Read the change, then re-set the floor with `--set-floor` to compare "
                   "strictly again.", str(path))
        # A rise the vocabulary may explain is no verdict either way.
        if moved == "higher" or new_ids:
            return _not_compared("other-vocabulary", f"{totals}, and the auditor's vocabulary changed since: "
                                 "the rise may come from it or from this repository"), 0
        return Comparison("floor", HELD, f"{totals}; the auditor's vocabulary changed since"), 0
    # Said in the state only: the counts are still compared below, as they always were.
    other = None
    if isinstance(data.get("layout"), str) and data["layout"] != ctx.layout:
        other = _not_compared("other-layout", f"the floor was set with layout `{data['layout']}`, this run has "
                              f"`{ctx.layout}`: the checks did not read the same files")
    if err > f_err or warn > f_warn:
        report.add("34-floor", "ERROR",
                   f"Regression against the floor of {data.get('date')}: {err} error(s) / "
                   f"{warn} warning(s) against {f_err}/{f_warn}. Fix it, or raise the floor "
                   "on purpose and say why.", str(path))
        return other or Comparison("floor", REGRESSED, totals), 1
    if err < f_err or warn < f_warn:
        report.add("34-floor", "NOTICE",
                   f"Below the floor of {data.get('date')} ({err}/{warn} against "
                   f"{f_err}/{f_warn}). Lower it with `--set-floor` so the gain is kept.",
                   str(path))
    else:
        report.add("34-floor", "INFO",
                   f"At the floor of {data.get('date')} ({f_err} error(s), {f_warn} warning(s)).",
                   str(path))
    return other or Comparison("floor", HELD, totals), 0
