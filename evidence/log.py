# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Append-only, hash-chained evidence log (one JSON object per run).

Each entry stores the SHA-256 of the previous entry, so editing or deleting
any past run breaks verification from that point on. The log holds only
tokenised data: exactly what the model saw and produced.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

GENESIS = "0" * 64


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _entries(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def append(path: Path, entry: dict) -> dict:
    existing = _entries(path)
    sealed = {**entry, "prev_hash": existing[-1]["hash"] if existing else GENESIS}
    sealed["hash"] = _digest(sealed)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(sealed, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return sealed


def verify(path: Path) -> int | None:
    """Return the index of the first broken entry, or None if the chain holds."""
    prev = GENESIS
    for i, entry in enumerate(_entries(path)):
        if entry.get("prev_hash") != prev or entry.get("hash") != _digest(entry):
            return i
        prev = entry["hash"]
    return None
