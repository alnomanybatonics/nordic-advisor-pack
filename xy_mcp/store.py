# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""XY access layer: the only code that touches the export.

Guarantees, each enforced here rather than by instructions to a model:
  - The export is read once and never written.
  - Reads are scoped to the advisor the process was started for; the model
    cannot choose the advisor.
  - Personal identifiers are tokenised before any record leaves this class.
  - The one write path appends an approved draft to a separate outbox and
    refuses without a valid, unused approval token for that exact draft.
"""

from __future__ import annotations

import csv
import json
import os
import time
from pathlib import Path

from xy_mcp.approval import ApprovalError, sha256_hex, verify
from xy_mcp.tokenise import Tokeniser


class XYStore:
    def __init__(self, export_path: Path, advisor_id: str, tokeniser: Tokeniser,
                 approval_key: bytes, outbox_path: Path):
        if not advisor_id:
            raise ValueError("advisor_id is required")
        self.advisor_id = advisor_id
        self.tokeniser = tokeniser
        self._approval_key = approval_key
        self._outbox = outbox_path
        with export_path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self._own = {
            r["hushall_id"]: tokeniser.tokenise_record(r)
            for r in rows
            if r["radgivare_id"] == advisor_id
        }
        self._used_nonces = self._load_nonces()

    def _load_nonces(self) -> set[str]:
        if not self._outbox.exists():
            return set()
        with self._outbox.open(encoding="utf-8") as f:
            return {json.loads(line)["nonce"] for line in f if line.strip()}

    def list_households(self) -> list[dict[str, str]]:
        return [dict(r) for r in self._own.values()]

    def get_household(self, hushall_id: str) -> dict[str, str]:
        record = self._own.get(hushall_id)
        if record is None:
            raise KeyError(f"household {hushall_id!r} not found for this advisor")
        return dict(record)

    def submit_draft(self, hushall_id: str, draft: str, approval_token: str) -> dict:
        if hushall_id not in self._own:
            return {"status": "refused", "reason": "household not found for this advisor"}
        try:
            approval = verify(self._approval_key, approval_token, self.advisor_id,
                              hushall_id, draft)
        except ApprovalError as e:
            return {"status": "refused", "reason": f"approval token rejected: {e}"}
        if approval.nonce in self._used_nonces:
            return {"status": "refused", "reason": "approval token already used"}

        entry = {
            "ts": time.time(),
            "advisor": self.advisor_id,
            "hushall_id": hushall_id,
            "draft_sha256": sha256_hex(draft),
            "nonce": approval.nonce,
            "draft": self.tokeniser.detokenise(draft),
        }
        self._outbox.parent.mkdir(parents=True, exist_ok=True)
        with self._outbox.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        self._used_nonces.add(approval.nonce)
        return {"status": "written", "draft_sha256": entry["draft_sha256"]}
