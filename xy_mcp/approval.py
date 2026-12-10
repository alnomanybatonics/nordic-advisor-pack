# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Advisor approval tokens.

A token authorises exactly one write: one advisor, one household, one draft
(by SHA-256), before an expiry. It is minted by the advisor-side approval
step with a key the model never holds, so no model output can produce one.
Replay is refused by the store, which records every consumed nonce.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass

DEFAULT_TTL_S = 300


class ApprovalError(Exception):
    pass


@dataclass(frozen=True)
class Approval:
    advisor: str
    hushall_id: str
    draft_sha256: str
    exp: int
    nonce: str


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(key: bytes, body: str) -> str:
    return _b64(hmac.new(key, body.encode(), hashlib.sha256).digest())


def issue(key: bytes, advisor: str, hushall_id: str, draft: str,
          ttl_s: int = DEFAULT_TTL_S, now: float | None = None) -> str:
    claims = {
        "advisor": advisor,
        "hushall_id": hushall_id,
        "draft_sha256": sha256_hex(draft),
        "exp": int((now if now is not None else time.time()) + ttl_s),
        "nonce": secrets.token_hex(16),
    }
    body = _b64(json.dumps(claims, sort_keys=True).encode())
    return f"{body}.{_sign(key, body)}"


def verify(key: bytes, token: str, advisor: str, hushall_id: str, draft: str,
           now: float | None = None) -> Approval:
    try:
        body, sig = token.split(".")
    except (AttributeError, ValueError):
        raise ApprovalError("malformed token") from None
    if not hmac.compare_digest(sig, _sign(key, body)):
        raise ApprovalError("bad signature")
    try:
        approval = Approval(**json.loads(_unb64(body)))
    except (ValueError, TypeError):
        raise ApprovalError("malformed claims") from None
    if approval.exp < (now if now is not None else time.time()):
        raise ApprovalError("expired")
    if approval.advisor != advisor:
        raise ApprovalError("token issued to another advisor")
    if approval.hushall_id != hushall_id:
        raise ApprovalError("token issued for another household")
    if not hmac.compare_digest(approval.draft_sha256, sha256_hex(draft)):
        raise ApprovalError("draft differs from the approved draft")
    return approval
