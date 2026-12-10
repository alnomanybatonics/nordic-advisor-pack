# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""XYStore: advisor scoping, tokenisation at the boundary, approval-gated append-only write."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from xy_mcp import approval
from xy_mcp.store import XYStore
from xy_mcp.tokenise import Tokeniser

EXPORT = Path(__file__).resolve().parent.parent / "data" / "xy_export.csv"
TOKEN_KEY, APPROVAL_KEY = b"t" * 32, b"k" * 32
RAW = ("19700101-XXXX", "19850505-XXXX", "19620915-XXXX", "Kund Ett", "Kund Två", "Kund Tre")


@pytest.fixture
def outbox(tmp_path) -> Path:
    return tmp_path / "outbox.jsonl"


def store(outbox: Path, advisor: str = "R07") -> XYStore:
    return XYStore(EXPORT, advisor, Tokeniser(TOKEN_KEY), APPROVAL_KEY, outbox)


def test_reads_scoped_to_advisor(outbox):
    assert [h["hushall_id"] for h in store(outbox).list_households()] == ["H001", "H002"]
    assert [h["hushall_id"] for h in store(outbox, "R02").list_households()] == ["H003"]
    with pytest.raises(KeyError):
        store(outbox).get_household("H003")


def test_no_identifier_leaves_the_store(outbox):
    for advisor in ("R07", "R02"):
        blob = json.dumps(store(outbox, advisor).list_households(), ensure_ascii=False)
        assert not any(raw in blob for raw in RAW)


@pytest.mark.parametrize("token", ["", "forged", "e30.e30"])
def test_write_refused_without_valid_token(outbox, token):
    out = store(outbox).submit_draft("H001", "utkast", token)
    assert out["status"] == "refused"
    assert not outbox.exists()


def test_approved_write_is_detokenised_single_use_and_persistent(outbox):
    s = store(outbox)
    name_token = s.get_household("H001")["namn"]
    draft = f"Möte med {name_token}"
    tok = approval.issue(APPROVAL_KEY, "R07", "H001", draft)

    assert s.submit_draft("H001", draft, tok)["status"] == "written"
    assert s.submit_draft("H001", draft, tok)["reason"] == "approval token already used"
    assert store(outbox).submit_draft("H001", draft, tok)["status"] == "refused"

    entry = json.loads(outbox.read_text(encoding="utf-8"))
    assert entry["draft"] == "Möte med Kund Ett"


def test_token_cannot_cross_household_or_advisor(outbox):
    tok = approval.issue(APPROVAL_KEY, "R07", "H001", "utkast")
    assert store(outbox).submit_draft("H002", "utkast", tok)["status"] == "refused"
    assert store(outbox, "R02").submit_draft("H003", "utkast", tok)["status"] == "refused"


def test_export_never_modified(outbox):
    before = hashlib.sha256(EXPORT.read_bytes()).hexdigest()
    s = store(outbox)
    s.submit_draft("H001", "x", approval.issue(APPROVAL_KEY, "R07", "H001", "x"))
    assert hashlib.sha256(EXPORT.read_bytes()).hexdigest() == before
