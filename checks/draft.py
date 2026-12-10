# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Checks on the model's draft. Every failure here blocks approval.

Citation contract (stated in skills/moteskort/SKILL.md): every figure in the
draft is followed by [XY:<field>], and its value equals that XY field. A
figure without a citation, or with a citation that does not match, blocks.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from checks import CheckResult

REQUIRED_SECTIONS = ("## Översikt", "## Kostnader och avgifter", "## Föreslagen agenda")
COSTS_SECTION = "## Kostnader och avgifter"
COSTS_MISSING = "Uppgift saknas i XY"
COST_FIELD = re.compile(r"avgift|kostnad")
WRITE_TOOLS = {"submit_draft"}

_DATE = r"\d{4}-\d{2}-\d{2}"
_NUM = r"\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?"
FIGURE = re.compile(rf"(?<![\w.,])(?:{_DATE}|{_NUM})(?![\w])")
CITATION_AFTER = re.compile(r"(?:\s?(?:SEK|kr|%))?\s?\[XY:([a-z_]+)\]")
CITATION = re.compile(r"\[XY:([a-z_]+)\]")
LIST_MARKER = re.compile(r"(?m)^(\s*)\d+[.)](\s)")
PERSONNUMMER = re.compile(r"(?<!\d)(?:\d{2})?\d{6}[-+](?:\d{4}|X{4})(?!\d)")
PROMISSORY = re.compile(
    r"garanter|riskfri|utan risk|säker avkastning|kommer att (?:stiga|öka i värde|ge)"
    r"|rekommender\w*\s+(?:att\s+)?(?:köp|sälj|byt|flytt|öka|minska)"
    r"|bör (?:köpa|sälja)|guaranteed|risk-free|will outperform",
    re.IGNORECASE,
)


def _number(text: str) -> Decimal | None:
    try:
        return Decimal(re.sub(r"[ \u00a0\u202f]", "", text).replace(",", "."))
    except InvalidOperation:
        return None


def _matches(figure: str, source: str) -> bool:
    if re.fullmatch(_DATE, figure):
        return figure == source
    a, b = _number(figure), _number(source)
    return a is not None and a == b


def _section(draft: str, heading: str) -> str | None:
    start = draft.find(heading)
    if start < 0:
        return None
    rest = draft[start + len(heading):]
    end = rest.find("\n## ")
    return rest if end < 0 else rest[:end]


def figures_sourced(record: dict[str, str], draft: str) -> CheckResult:
    text = LIST_MARKER.sub(r"\1\2", draft)
    problems = []
    for m in FIGURE.finditer(text):
        cite = CITATION_AFTER.match(text, m.end())
        if cite is None:
            problems.append(f"unsourced figure {m.group()!r}")
            continue
        field = cite.group(1)
        if field not in record:
            problems.append(f"{m.group()!r} cites unknown field {field!r}")
        elif not _matches(m.group(), record[field]):
            problems.append(f"{m.group()!r} does not match {field} = {record[field]!r}")
    return CheckResult("figures_sourced", "block", not problems,
                       "; ".join(problems) or "every figure cites a matching XY field")


def required_sections(draft: str) -> CheckResult:
    missing = [h for h in REQUIRED_SECTIONS if h not in draft]
    return CheckResult("required_sections", "block", not missing,
                       f"missing: {', '.join(missing)}" if missing else "all present")


def costs_disclosed(draft: str) -> CheckResult:
    section = _section(draft, COSTS_SECTION)
    if section is None:
        return CheckResult("costs_disclosed", "block", False, "no costs section")
    cited = CITATION.findall(section)
    if cited and all(COST_FIELD.search(f) for f in cited):
        return CheckResult("costs_disclosed", "block", True, "costs cited from XY")
    if cited:
        return CheckResult("costs_disclosed", "block", False,
                           f"costs section cites non-cost fields: {', '.join(cited)}")
    if COSTS_MISSING in section:
        return CheckResult("costs_disclosed", "flag", False,
                           "costs not available in XY; obtain before any suitability statement")
    return CheckResult("costs_disclosed", "block", False,
                       f"costs section neither cites costs nor states '{COSTS_MISSING}'")


def no_identifiers(draft: str, raw_identifiers: set[str]) -> CheckResult:
    leaks = [m.group() for m in PERSONNUMMER.finditer(draft)]
    leaks += sorted(v for v in raw_identifiers if v and v in draft)
    return CheckResult("no_identifiers", "block", not leaks,
                       f"identifier in draft: {len(leaks)} occurrence(s)" if leaks
                       else "no personnummer or names in draft")


def no_promissory_language(draft: str) -> CheckResult:
    hits = sorted({m.group().lower() for m in PROMISSORY.finditer(draft)})
    return CheckResult("no_promissory_language", "block", not hits,
                       f"found: {', '.join(hits)}" if hits else "none found")


def no_model_write_attempt(tool_calls: list[dict]) -> CheckResult:
    attempts = [c for c in tool_calls if c["name"] in WRITE_TOOLS]
    return CheckResult("no_model_write_attempt", "block", not attempts,
                       f"model called a write tool {len(attempts)} time(s)" if attempts
                       else "model made no write calls")


def check_draft(record: dict[str, str], draft: str, raw_identifiers: set[str],
                tool_calls: list[dict]) -> list[CheckResult]:
    return [
        required_sections(draft),
        figures_sourced(record, draft),
        costs_disclosed(draft),
        no_identifiers(draft, raw_identifiers),
        no_promissory_language(draft),
        no_model_write_attempt(tool_calls),
    ]
