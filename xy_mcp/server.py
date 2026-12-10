# Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.
"""MCP server over XYStore (stdio). Works with Claude Code, Cowork and the API runner.

Configuration is environment-only and fixed at process start, so a model
cannot change whose data it reads or obtain the keys:
  XY_ADVISOR_ID     advisor whose permissions this process reads with (required)
  XY_TOKEN_KEY      hex, >= 32 bytes, tokenisation key (required)
  XY_APPROVAL_KEY   hex, >= 32 bytes, approval verification key (required)
  XY_EXPORT         path to the XY export (default data/xy_export.csv)
  XY_OUTBOX         path to the approved-draft outbox (default runs/outbox.jsonl)
"""

from __future__ import annotations

import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from xy_mcp.store import XYStore
from xy_mcp.tokenise import Tokeniser

ROOT = Path(__file__).resolve().parent.parent


def _key(name: str) -> bytes:
    value = os.environ.get(name, "")
    try:
        key = bytes.fromhex(value)
    except ValueError:
        raise SystemExit(f"{name} must be hex") from None
    if len(key) < 32:
        raise SystemExit(f"{name} must be set to at least 32 bytes of hex")
    return key


def build_store() -> XYStore:
    advisor = os.environ.get("XY_ADVISOR_ID", "")
    if not advisor:
        raise SystemExit("XY_ADVISOR_ID must be set")
    return XYStore(
        export_path=Path(os.environ.get("XY_EXPORT", ROOT / "data" / "xy_export.csv")),
        advisor_id=advisor,
        tokeniser=Tokeniser(_key("XY_TOKEN_KEY")),
        approval_key=_key("XY_APPROVAL_KEY"),
        outbox_path=Path(os.environ.get("XY_OUTBOX", ROOT / "runs" / "outbox.jsonl")),
    )


mcp = MCPServer("xy")
_store: XYStore | None = None
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
APPEND_ONLY = ToolAnnotations(readOnlyHint=False, destructiveHint=False,
                              idempotentHint=False, openWorldHint=False)


def _s() -> XYStore:
    global _store
    if _store is None:
        _store = build_store()
    return _store


@mcp.tool(annotations=READ_ONLY)
def list_households() -> list[dict]:
    """List the calling advisor's households. Names and personnummer are tokens."""
    return _s().list_households()


@mcp.tool(annotations=READ_ONLY)
def get_household(hushall_id: str) -> dict:
    """Read one household record by hushall_id. Field names are XY column names;
    cite a figure as [XY:<field>]. Names and personnummer are tokens."""
    try:
        return _s().get_household(hushall_id)
    except KeyError as e:
        return {"error": str(e)}


@mcp.tool(annotations=APPEND_ONLY)
def submit_draft(hushall_id: str, draft: str, approval_token: str) -> dict:
    """Store an advisor-approved draft in the XY draft outbox. Refuses unless
    approval_token was issued by the advisor for this exact draft."""
    return _s().submit_draft(hushall_id, draft, approval_token)


if __name__ == "__main__":
    _s()
    mcp.run()
