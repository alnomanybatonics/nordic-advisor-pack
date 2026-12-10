# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Checks on the XY household record itself (what the advisor must know)."""

from __future__ import annotations

from datetime import date

from checks import CheckResult

AMOUNT_FIELDS = ("likvida_medel_sek", "isk_sek", "kapitalforsakring_sek")
DATE_FIELDS = ("senaste_mote", "omprovning_senast")
YES_NO_FIELDS = ("tjanstepension_kand", "lamplighet_komplett")


def _flag(name: str, passed: bool, ok: str, bad: str) -> CheckResult:
    return CheckResult(name, "flag", passed, ok if passed else bad)


def _wellformed(r: dict[str, str]) -> list[str]:
    problems = []
    for f in AMOUNT_FIELDS:
        if not r.get(f, "").isdigit():
            problems.append(f"{f} is not a non-negative integer: {r.get(f)!r}")
    for f in DATE_FIELDS:
        try:
            date.fromisoformat(r.get(f, ""))
        except ValueError:
            problems.append(f"{f} is not an ISO date: {r.get(f)!r}")
    for f in YES_NO_FIELDS:
        if r.get(f) not in ("ja", "nej"):
            problems.append(f"{f} is not ja/nej: {r.get(f)!r}")
    return problems


def check_record(r: dict[str, str], as_of: date) -> list[CheckResult]:
    problems = _wellformed(r)
    results = [_flag("record_wellformed", not problems, "all fields parse",
                     "; ".join(problems))]
    if problems:
        return results

    last_meeting = date.fromisoformat(r["senaste_mote"])
    review_due = date.fromisoformat(r["omprovning_senast"])
    suitability_done = r["lamplighet_komplett"] == "ja"
    has_risk_profile = bool(r["riskprofil"].strip())

    results += [
        _flag("dates_consistent",
              last_meeting <= as_of and last_meeting <= review_due,
              "senaste_mote <= omprovning_senast and not in the future",
              f"senaste_mote {last_meeting} vs omprovning_senast {review_due} "
              f"as of {as_of}"),
        _flag("suitability_complete", suitability_done,
              "lamplighet_komplett = ja", "suitability assessment not complete"),
        _flag("risk_profile_present", has_risk_profile,
              f"riskprofil = {r['riskprofil']}", "riskprofil is empty"),
        _flag("suitability_consistent", not (suitability_done and not has_risk_profile),
              "suitability status consistent with risk profile",
              "contradictory: suitability marked complete but riskprofil is empty"),
        _flag("review_not_overdue", review_due >= as_of,
              f"review due {review_due}", f"review overdue since {review_due} (as of {as_of})"),
        _flag("occupational_pension_known", r["tjanstepension_kand"] == "ja",
              "tjanstepension_kand = ja", "occupational pension not known"),
    ]
    return results
