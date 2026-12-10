# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Tokenisation and approval-token invariants."""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from xy_mcp import approval
from xy_mcp.approval import ApprovalError
from xy_mcp.tokenise import Tokeniser

KEY_A, KEY_B = b"a" * 32, b"b" * 32
text = st.text(min_size=1, max_size=200)


class TestTokeniser:
    def test_short_key_rejected(self):
        with pytest.raises(ValueError):
            Tokeniser(b"short")

    def test_deterministic_per_key_and_distinct_across_keys(self):
        assert Tokeniser(KEY_A).token("PNR", "x") == Tokeniser(KEY_A).token("PNR", "x")
        assert Tokeniser(KEY_A).token("PNR", "x") != Tokeniser(KEY_B).token("PNR", "x")

    def test_only_personal_fields_tokenised(self):
        rec = {"hushall_id": "H001", "personnummer": "19700101-XXXX", "namn": "Kund Ett",
               "isk_sek": "1200000"}
        out = Tokeniser(KEY_A).tokenise_record(rec)
        assert out["hushall_id"] == "H001" and out["isk_sek"] == "1200000"
        assert out["personnummer"].startswith("PNR_") and out["namn"].startswith("NAMN_")

    @given(text)
    def test_roundtrip_and_fixed_shape(self, value):
        t = Tokeniser(KEY_A)
        tok = t.token("NAMN", value)
        assert t.detokenise(tok) == value
        assert tok.startswith("NAMN_") and len(tok) == len("NAMN_") + 12


class TestApproval:
    def _issue(self, draft="utkast", **kw):
        return approval.issue(KEY_A, kw.get("advisor", "R07"), kw.get("hh", "H001"), draft,
                              now=kw.get("now"))

    def test_valid_token_verifies(self):
        a = approval.verify(KEY_A, self._issue(), "R07", "H001", "utkast")
        assert a.advisor == "R07" and len(a.nonce) == 32

    @pytest.mark.parametrize("key,advisor,hh,draft,reason", [
        (KEY_B, "R07", "H001", "utkast", "bad signature"),
        (KEY_A, "R02", "H001", "utkast", "another advisor"),
        (KEY_A, "R07", "H002", "utkast", "another household"),
        (KEY_A, "R07", "H001", "utkast!", "draft differs"),
    ])
    def test_rejections(self, key, advisor, hh, draft, reason):
        with pytest.raises(ApprovalError, match=reason):
            approval.verify(key, self._issue(), advisor, hh, draft)

    def test_expired(self):
        tok = self._issue(now=0)
        with pytest.raises(ApprovalError, match="expired"):
            approval.verify(KEY_A, tok, "R07", "H001", "utkast")

    @pytest.mark.parametrize("tok", ["", "abc", "a.b.c", None, "e30.sig"])
    def test_malformed(self, tok):
        with pytest.raises(ApprovalError):
            approval.verify(KEY_A, tok, "R07", "H001", "utkast")

    @given(text, text)
    def test_any_other_draft_rejected(self, approved, submitted):
        tok = approval.issue(KEY_A, "R07", "H001", approved)
        if submitted == approved:
            approval.verify(KEY_A, tok, "R07", "H001", submitted)
        else:
            with pytest.raises(ApprovalError):
                approval.verify(KEY_A, tok, "R07", "H001", submitted)
