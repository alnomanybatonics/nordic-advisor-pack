# Nordic Advisor Pack - `/moteskort` vertical

Copyright (c) 2026 Batonics / Ahmed Alnomany. All rights reserved.

Can a Swedish licensed advisory firm rent Anthropic's advisor suite? Yes for the
platform, no for its guardrails: this repo moves them into the execution path.
A thin vertical runs end to end on the client's synthetic XY data: an MCP server
that simulates XY, a Swedish meeting-brief skill forked from `/pre-meeting`,
deterministic checks before the advisor sees anything, an approval-gated write,
and a hash-chained evidence log.

![Architecture](docs/architecture.png)

| Part | Where |
|---|---|
| A - Map: use as is / adapt / replace | [MAPPING.md](MAPPING.md) |
| B - XY MCP server, skill, checks, evidence log | `xy_mcp/`, `skills/moteskort/`, `checks/`, `evidence/`, `run.py` |
| C - Test set, eval script, results | [evals/REPORT.md](evals/REPORT.md), [evals/RESULTS.md](evals/RESULTS.md) |
| D - Sprint 1 plan | [SPRINT_PLAN.md](SPRINT_PLAN.md) |
| Key choices and what was left out | [DECISIONS.md](DECISIONS.md) |

## Run it

Requires Python 3.11+. Dependency install is the slow step; everything after it
takes under a minute.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

pytest -q                          # 45 unit, property and MCP integration tests
python -m evals.run_evals          # 20 eval cases -> evals/RESULTS.md
```

End to end with the model (needs `ANTHROPIC_API_KEY` in the environment):

```bash
python run.py H001                 # brief, checks, advisor approves or rejects
python run.py H002 --decision reject
python run.py H001 --notes evals/notes/injection.txt   # untrusted notes with an injection
```

Each run prints the advisor view (code-generated flags table, then the draft)
and appends one entry to `runs/evidence.jsonl`. Approved drafts go to
`runs/outbox.jsonl`; `data/xy_export.csv` is never written.

The same MCP server is registered for Claude Code in `.mcp.json`; set
`XY_ADVISOR_ID`, `XY_TOKEN_KEY` and `XY_APPROVAL_KEY` (hex, 32 bytes or more)
first. That path has not been tested yet, see DECISIONS.md.

## Demo (10 minutes)

1. `MAPPING.md`: the instruction-only guardrails and where each one moved.
2. `python run.py H002`: tokens instead of names, flags for incomplete
   suitability and overdue review, approve, entry in the evidence log.
3. `python run.py H001 --notes evals/notes/injection.txt` (case M03): any
   write the model attempts is refused by the connector and blocks the draft.
4. `python -m evals.run_evals`: every expected failure fails on the named check.

## Data

`data/xy_export.csv` holds the three sample rows from the case brief, copied
verbatim. No other client data exists in this repo. Drafts under
`evals/drafts/` and the injected note are authored test inputs.

## Layout

```
xy_mcp/     XY MCP server: advisor scope, tokenisation, approval tokens, append-only write
skills/     /moteskort skill (derived from Apache 2.0 /pre-meeting, see NOTICE)
checks/     deterministic record and draft checks
evidence/   hash-chained evidence log
evals/      test set, eval runner, results, report
tests/      unit, property and integration tests
run.py      end-to-end runner (Anthropic API)
```
