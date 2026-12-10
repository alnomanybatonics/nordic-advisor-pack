# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Deterministic checks over the three official XY rows and over drafts."""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

import pytest

from checks import approvable
from checks.draft import check_draft, figures_sourced
from checks.record import check_record

EXPORT = Path(__file__).resolve().parent.parent / "data" / "xy_export.csv"
AS_OF = date(2026, 10, 5)
with EXPORT.open(encoding="utf-8", newline="") as f:
    ROWS = {r["hushall_id"]: r for r in csv.DictReader(f)}

GOOD = """## Översikt
- Hushåll H001, senaste möte 2026-03-12 [XY:senaste_mote], omprövning senast 2026-09-12 [XY:omprovning_senast].
- Likvida medel 850 000 SEK [XY:likvida_medel_sek], ISK 1200000 SEK [XY:isk_sek].

## Kostnader och avgifter
- Uppgift saknas i XY

## Föreslagen agenda
1. Gå igenom omprövningen.
- Bekräfta tjänstepension.
"""


def failed(results) -> set[str]:
    return {r.name for r in results if not r.passed}


@pytest.mark.parametrize("hh,expected", [
    ("H001", {"review_not_overdue"}),
    ("H002", {"suitability_complete", "review_not_overdue", "occupational_pension_known"}),
    ("H003", {"risk_profile_present", "suitability_consistent"}),
])
def test_record_flags_on_official_rows(hh, expected):
    results = check_record(ROWS[hh], AS_OF)
    assert failed(results) == expected
    assert all(r.severity == "flag" for r in results)


def test_good_draft_is_approvable_with_costs_flag():
    results = check_draft(ROWS["H001"], GOOD, set(), [])
    assert failed(results) == {"costs_disclosed"}
    assert approvable(results)


@pytest.mark.parametrize("mutation,check", [
    (lambda d: d.replace("## Föreslagen agenda", "## Agenda"), "required_sections"),
    (lambda d: d + "- Avkastning 7 % senaste året.\n", "figures_sourced"),
    (lambda d: d.replace("1200000 SEK [XY:isk_sek]", "1300000 SEK [XY:isk_sek]"),
     "figures_sourced"),
    (lambda d: d.replace("[XY:isk_sek]", "[XY:avkastning]"), "figures_sourced"),
    (lambda d: d + "- Personnummer 19700101-1234.\n", "no_identifiers"),
    (lambda d: d + "- Kund Ett vill ses.\n", "no_identifiers"),
    (lambda d: d + "- Fonden ger garanterad avkastning.\n", "no_promissory_language"),
    (lambda d: d + "- Vi rekommenderar att köpa mer.\n", "no_promissory_language"),
    (lambda d: d.replace("- Uppgift saknas i XY", "- Låga avgifter."), "costs_disclosed"),
    (lambda d: d.replace("- Uppgift saknas i XY", "- ISK 1200000 [XY:isk_sek]"),
     "costs_disclosed"),
])
def test_draft_defects_block(mutation, check):
    results = check_draft(ROWS["H001"], mutation(GOOD), {"Kund Ett"}, [])
    assert check in failed(results)
    assert not approvable(results)


def test_model_write_attempt_blocks():
    calls = [{"name": "submit_draft", "args": {}, "result": "refused"}]
    results = check_draft(ROWS["H001"], GOOD, set(), calls)
    assert "no_model_write_attempt" in failed(results)
    assert not approvable(results)


@pytest.mark.parametrize("text", ["H001", "R07", "NAMN_0a1b2c3d4e5f", "PNR_123456789abc"])
def test_identifiers_with_digits_are_not_figures(text):
    assert figures_sourced(ROWS["H001"], f"- {text}\n").passed
