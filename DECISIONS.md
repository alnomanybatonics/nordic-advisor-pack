# Decisions

Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.

## Answer to the CEO

Rent the platform, but not its guardrails. The advisor suite is a good
orchestration pattern and is Apache 2.0, yet its own README says approval
before write and read-only connector use are enforced by the model following
instructions, and it is a reference implementation that is not maintained.
The client's principles require control in the execution path, so the Nordic
layer puts it there: in the XY connector and in deterministic code.

## Key choices

| Choice | Why | Trade-off |
|---|---|---|
| Built J1 (`/moteskort`), not J3 | J1 is the top-ranked use case; the data provided has no transcripts, which J3 needs | J3 is planned, not shown |
| Only the three official XY rows | No invented client data. The rows already contain an incomplete suitability, overdue reviews and a contradiction | Small scale; no holdings or costs |
| Advisor fixed at process start | The model cannot choose whose data it reads | One server process per advisor session |
| Keyed HMAC tokens, vault inside the connector | Model sees `NAMN_...`/`PNR_...` only; the connector detokenises on approved write | Tokens are not linkable across runs with per-run keys; production uses a managed key |
| `hushall_id` not tokenised | The case requires tokenising personal ID numbers and names; the household key is internal | Revisit if XY ids encode personal data |
| Approval token: HMAC over advisor, household, SHA-256 of the draft, expiry, nonce | Authorises exactly one write of exactly the approved text; replay refused across restarts | Key management moves to the client's key store |
| The runner, not the model, writes | Approval happens outside the conversation. The write tool stays visible to the model so refusal is demonstrable | None for the advisor |
| Flags rendered by code | A model cannot drop or soften a suitability or review flag | The model's draft and the flags are separate sections |
| Strict citation contract | Any number without a matching `[XY:field]` blocks. Fail closed first; relax only on measured false blocks | Early false blocks expected |
| Costs reported as a flag | The XY export has no cost fields; saying so beats implying costs were checked | Every brief carries the flag until XY exposes costs |
| Hash-chained JSONL evidence, tokenised only | Tamper-evident per run record without personal data | Production storage should be write-once |
| `mcp` 2.x (`MCPServer`) | Current SDK; pinned in `requirements.txt` | Older Cowork or Claude Code builds may expect 1.x servers: verify |

## Left out, and why

- **Running in Cowork**: no access. The same stdio MCP server is registered in
  `.mcp.json` for Claude Code; Cowork needs the remote transport (A1 item).
- **Claude Code run**: the API path was tested end to end; the Claude Code
  registration in `.mcp.json` has not been exercised yet.
- **`/lamplighetsutkast` (J3) and a Swedish LLM compliance pass**: need
  transcripts and cost data; the deterministic checks come first.
- **Real XY API, key management service, web UI**: sprint 1 track 1 work.

## Claims status

| Claim | Status |
|---|---|
| Plugin licence, maintenance status, instruction-only guardrails | Verified: plugin `README.md` at commit `15b480a` |
| EU residency of Claude Enterprise / Cowork | Assumption |
| Pricing and seat minimum | Assumption (from the case brief) |
| Default model `claude-sonnet-5-5` | Verified callable via `models.list` on 2026-12-10; availability under the client's contract is an assumption |
| Swedish regulatory mapping of the checks (suitability, cost disclosure) | To confirm with the client's compliance function; the client keeps regulatory responsibility |
