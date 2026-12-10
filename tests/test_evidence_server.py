# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""Evidence chain integrity, and the real MCP server over stdio (no model)."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from evidence import log as evidence
from xy_mcp import approval

ROOT = Path(__file__).resolve().parent.parent
APPROVAL_KEY = b"k" * 32


def test_chain_verifies_and_detects_tampering(tmp_path):
    path = tmp_path / "evidence.jsonl"
    for i in range(3):
        evidence.append(path, {"run": i})
    assert evidence.verify(path) is None

    lines = path.read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[1])
    entry["run"] = 99
    lines[1] = json.dumps(entry)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert evidence.verify(path) == 1


def _text(result) -> dict:
    if result.structured_content is not None:
        return result.structured_content
    return json.loads("".join(c.text for c in result.content))


def test_mcp_server_scopes_reads_and_gates_writes(tmp_path):
    outbox = tmp_path / "outbox.jsonl"
    env = {"XY_ADVISOR_ID": "R07", "XY_TOKEN_KEY": ("t" * 32).encode().hex(),
           "XY_APPROVAL_KEY": APPROVAL_KEY.hex(), "XY_OUTBOX": str(outbox),
           "PYTHONIOENCODING": "utf-8"}
    env |= {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
    params = StdioServerParameters(command=sys.executable, args=["-m", "xy_mcp.server"],
                                   env=env, cwd=str(ROOT))

    async def scenario():
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            tools = {t.name: t for t in (await s.list_tools()).tools}
            assert set(tools) == {"list_households", "get_household", "submit_draft"}
            assert tools["get_household"].annotations.read_only_hint is True

            h1 = _text(await s.call_tool("get_household", {"hushall_id": "H001"}))
            assert h1["namn"].startswith("NAMN_") and "Kund" not in json.dumps(h1)
            assert "error" in _text(await s.call_tool("get_household", {"hushall_id": "H003"}))

            forged = _text(await s.call_tool("submit_draft", {
                "hushall_id": "H001", "draft": "x", "approval_token": "forged"}))
            assert forged["status"] == "refused"

            tok = approval.issue(APPROVAL_KEY, "R07", "H001", "x")
            ok = _text(await s.call_tool("submit_draft", {
                "hushall_id": "H001", "draft": "x", "approval_token": tok}))
            assert ok["status"] == "written"

    asyncio.run(scenario())
    assert len(outbox.read_text(encoding="utf-8").splitlines()) == 1
