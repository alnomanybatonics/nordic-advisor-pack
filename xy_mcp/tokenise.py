# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Keyed, deterministic tokenisation of personal identifiers.

Tokens are HMAC-SHA256 of (kind, value) under a key that lives only inside
the connector's trust boundary. The model sees tokens; the vault that maps
them back never leaves the process that built it.
"""

from __future__ import annotations

import hashlib
import hmac

PERSONAL_FIELDS = {"personnummer": "PNR", "namn": "NAMN"}
_TOKEN_HEX = 12


class Tokeniser:
    def __init__(self, key: bytes):
        if len(key) < 32:
            raise ValueError("tokenisation key must be at least 32 bytes")
        self._key = key
        self._vault: dict[str, str] = {}

    def token(self, kind: str, value: str) -> str:
        digest = hmac.new(self._key, f"{kind}\x1f{value}".encode(), hashlib.sha256)
        tok = f"{kind}_{digest.hexdigest()[:_TOKEN_HEX]}"
        self._vault[tok] = value
        return tok

    def tokenise_record(self, record: dict[str, str]) -> dict[str, str]:
        return {
            field: self.token(PERSONAL_FIELDS[field], value)
            if field in PERSONAL_FIELDS and value
            else value
            for field, value in record.items()
        }

    def detokenise(self, text: str) -> str:
        for tok, value in self._vault.items():
            text = text.replace(tok, value)
        return text

    def raw_values(self) -> set[str]:
        return set(self._vault.values())
