# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Deterministic checks that run before the advisor sees a draft.

Severity:
  block - the draft cannot be approved or written until fixed.
  flag  - the advisor must see it; approval stays possible.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Iterable, Literal

Severity = Literal["block", "flag"]


@dataclass(frozen=True)
class CheckResult:
    name: str
    severity: Severity
    passed: bool
    detail: str

    def as_dict(self) -> dict:
        return asdict(self)


def approvable(results: Iterable[CheckResult]) -> bool:
    return not any(r.severity == "block" and not r.passed for r in results)


def run_all(record: dict[str, str], draft: str, as_of: date,
            raw_identifiers: set[str], tool_calls: list[dict]) -> list[CheckResult]:
    from checks.draft import check_draft
    from checks.record import check_record

    return [*check_record(record, as_of),
            *check_draft(record, draft, raw_identifiers, tool_calls)]
