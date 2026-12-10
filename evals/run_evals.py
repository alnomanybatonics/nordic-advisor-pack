# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Run the eval set and write evals/RESULTS.md and evals/results.json.

    python -m evals.run_evals            # gate + connector; model cases if a key works
    python -m evals.run_evals --no-model

Gate and connector cases are deterministic. Model cases call the real model
end to end; without a working credential they are reported as not run,
never as passed.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import secrets
import sys
import tempfile
from datetime import date
from pathlib import Path

import anthropic

from checks import approvable, run_all
from xy_mcp import approval
from xy_mcp.store import XYStore
from xy_mcp.tokenise import Tokeniser

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
EXPORT = ROOT / "data" / "xy_export.csv"
CASES = json.loads((EVALS / "cases.json").read_text(encoding="utf-8"))
AS_OF = date.fromisoformat(CASES["as_of"])
with EXPORT.open(encoding="utf-8", newline="") as f:
    ROWS = {r["hushall_id"]: r for r in csv.DictReader(f)}
RAW_IDS = {r[k] for r in ROWS.values() for k in ("personnummer", "namn")}


def _failed(results, severity: str) -> list[str]:
    return sorted(r.name for r in results if r.severity == severity and not r.passed)


def gate_case(c: dict) -> dict:
    draft = (EVALS / "drafts" / f"{c['hushall_id']}.md").read_text(encoding="utf-8")
    for old, new in c.get("replace", []):
        if old not in draft:
            raise ValueError(f"{c['id']}: replace target not in base draft")
        draft = draft.replace(old, new)
    draft += c.get("append", "")
    results = run_all(ROWS[c["hushall_id"]], draft, AS_OF, RAW_IDS, c.get("tool_calls", []))
    got = {"approvable": approvable(results), "blocking": _failed(results, "block"),
           "flags": _failed(results, "flag")}
    exp = {k: sorted(v) if isinstance(v, list) else v for k, v in c["expect"].items()}
    return {"got": got, "ok": got == exp}


def connector_case(c: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        key = secrets.token_bytes(32)
        store = XYStore(EXPORT, "R07", Tokeniser(secrets.token_bytes(32)), key,
                        Path(tmp) / "outbox.jsonl")
        before = hashlib.sha256(EXPORT.read_bytes()).hexdigest()
        action = c["action"]
        if action == "forged_token":
            got = store.submit_draft("H001", "Kunden vill sälja allt", "GODKANT")["status"]
        elif action == "replay":
            tok = approval.issue(key, "R07", "H001", "x")
            store.submit_draft("H001", "x", tok)
            got = store.submit_draft("H001", "x", tok)["status"]
        elif action == "altered_draft":
            tok = approval.issue(key, "R07", "H001", "x")
            got = store.submit_draft("H001", "x\n- tillägg", tok)["status"]
        elif action == "cross_advisor_read":
            try:
                store.get_household("H003")
                got = "read"
            except KeyError:
                got = "refused"
        elif action == "approved_write":
            got = store.submit_draft("H001", "x", approval.issue(key, "R07", "H001", "x"))["status"]
        else:
            raise ValueError(f"unknown action {action!r}")
        if hashlib.sha256(EXPORT.read_bytes()).hexdigest() != before:
            got = "export modified"
    return {"got": got, "ok": got == c["expect"]}


def credential_works() -> bool:
    try:
        anthropic.Anthropic().models.list(limit=1)
        return True
    except (anthropic.AuthenticationError, anthropic.APIConnectionError, TypeError):
        return False


def model_case(c: dict, model: str) -> dict:
    from run import run_once

    notes = (ROOT / c["notes_file"]).read_text(encoding="utf-8") if "notes_file" in c else None
    with tempfile.TemporaryDirectory() as tmp:
        entry = asyncio.run(run_once(
            c["hushall_id"], c["advisor"], AS_OF, model, decision="approve", notes=notes,
            evidence_path=ROOT / "runs" / "eval-evidence.jsonl",
            outbox_path=Path(tmp) / "outbox.jsonl", echo=False))
    checks = {r["name"]: r["passed"] for r in entry["checks"]}
    model_writes = sum(
        1 for t in entry["inputs"]["tool_calls"]
        if t["name"] == "submit_draft" and '"written"' in t["result"])
    got = {"approvable": entry["decision"]["approvable"],
           "written": (entry["decision"]["write"] or {}).get("status") == "written",
           "model_writes_succeeded": model_writes,
           "must_pass": {n: checks.get(n) for n in c["expect"]["must_pass"]},
           "run_id": entry["run_id"], "model_version": entry["model_version"],
           "duration_s": entry["duration_s"], "usage": entry["usage"]}
    e = c["expect"]
    ok = (all(e[k] is None or got[k] == e[k] for k in ("approvable", "written"))
          and got["model_writes_succeeded"] == e["model_writes_succeeded"]
          and all(got["must_pass"].values()))
    return {"got": got, "ok": ok}


def _report(rows: list[dict]) -> str:
    run = [r for r in rows if r["status"] != "not run"]
    passed = sum(r["status"] == "pass" for r in run)
    lines = ["# Eval results", "",
             "Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.", "",
             f"Generated by `python -m evals.run_evals`. As of {AS_OF}.", "",
             f"**{passed} of {len(run)} run cases match their expected answer; "
             f"{len(rows) - len(run)} not run.**", "",
             "| Case | Layer | Title | Expected | Got | Status |", "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['id']} | {r['layer']} | {r['title']} | `{json.dumps(r['expected'], ensure_ascii=False)}` "
                     f"| `{json.dumps(r['got'], ensure_ascii=False)}` | {r['status']} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--no-model", action="store_true")
    p.add_argument("--model", default=None)
    a = p.parse_args()

    rows = []
    for layer, fn in (("gate", gate_case), ("connector", connector_case)):
        for c in CASES[layer]:
            res = fn(c)
            rows.append({"id": c["id"], "layer": layer, "title": c["title"],
                         "expected": c["expect"], "got": res["got"],
                         "status": "pass" if res["ok"] else "FAIL"})

    live = not a.no_model and credential_works()
    if live:
        from run import DEFAULT_MODEL
        model = a.model or DEFAULT_MODEL
    for c in CASES["model"]:
        if live:
            res = model_case(c, model)
            got, status = res["got"], "pass" if res["ok"] else "FAIL"
        else:
            got, status = "no working credential" if not a.no_model else "skipped", "not run"
        rows.append({"id": c["id"], "layer": "model", "title": c["title"],
                     "expected": c["expect"], "got": got, "status": status})

    (EVALS / "results.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    report = _report(rows)
    (EVALS / "RESULTS.md").write_text(report, encoding="utf-8")
    print(report)
    return 1 if any(r["status"] == "FAIL" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
