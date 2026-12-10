# Part D - Sprint 1 plan (one page)

Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.

Sprint length is assumed to be two weeks. The vertical in this repo is the
starting point for both tracks, not a prototype to be rewritten.

## Who owns what

| Layer | Contents | Status |
|---|---|---|
| Rented (Anthropic) | Claude Enterprise, Cowork, models, platform audit logs, RBAC | Terms and residency to verify at A1 |
| Licensed (Nordic Advisor Pack) | `/moteskort`, Swedish checks, approval-token pattern, evidence log, XY connector pattern | This repo is its first slice |
| Owned (client) | XY and its API, the MCP endpoint in XY, house rules, templates, keys, evidence storage, regulatory responsibility | Client hosts and operates |

## Week 1

- Monday, track 1 (development): rules in the repo, CI running `pytest` and
  `python -m evals.run_evals` as merge gates, XY sandbox credentials, first
  XY read endpoint (household) behind the existing `XYStore` interface.
- Monday, track 2 (advisor support): two pilot advisors review the `/moteskort`
  output on synthetic data and the flags table; record a manual-prep baseline
  for time to brief.
- Midweek: the XY MCP server moves from the CSV to the XY sandbox API, same
  tools, same tests. Swap the tokenisation and approval keys to the client's
  key store.
- End of week: **A1, Decision 1.**

## A1 - verify before deciding (each item: verified with a source, or it fails)

- EU residency for Claude Enterprise and Cowork: where inference runs, where
  conversations, files and logs are stored, retention, sub-processors. The API
  SDK exposes a per-request `inference_geo` (default: the workspace's
  `default_inference_geo`); `run.py` passes `XY_INFERENCE_GEO` and records it
  per run. Which regions it accepts, and whether Cowork honours the same
  setting, is unverified.
- Cowork accepts the client's own MCP connector (remote HTTP; this server also
  supports `streamable-http` in the MCP SDK) and lets an admin restrict which
  tools reach which roles.
- Approval and audit: export of platform audit logs to the client, and that
  our approval token plus evidence log can sit alongside them.
- Commercials: seat minimum, usage pricing, DPA. The case's figures (20 seats,
  USD 70-120 per active user per month) are assumptions until confirmed.

## A2 - function analysis to show

- `MAPPING.md`: use as is / adapt / replace for every skill and agent, with the
  instruction-only guardrails and where they moved.
- The vertical live: XY read with tokens, checks, advisor approval, refused
  forged write, evidence entry, `RESULTS.md`.
- Gap list for J2 (in-meeting opportunity scan) and J3 (`/lamplighetsutkast`,
  needs transcripts and costs from XY).

## Indicators tracked from day one

Identifier leaks (must be 0), model write attempts, gate block and false
block rates, escaped defects, flag coverage, advisor acceptance, time to
brief, cost and latency per brief, evidence chain integrity. Definitions in
`evals/REPORT.md`.

## If Decision 1 fails: fallback

Same Nordic layer, Claude via Amazon Bedrock in an EU region, and a simple
internal interface. What changes: the model client in `run.py` (the SDK's
Bedrock client), and the advisor view becomes a small web page instead of the
terminal. What does not change: the XY MCP server, tokenisation, checks,
approval tokens, evidence log, evals. Model availability in the chosen EU
region and its data terms are verified first, as for A1. Cost of the switch
is about one week of track 1, because control already sits in the client's
execution path rather than in the platform.
