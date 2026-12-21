---
name: siga-audit
description: Audit a trading strategy or backtest for real edge before risking money. Use when the user describes a trading idea, shares backtest results, or asks whether a strategy is profitable/robust. Turns a plain-language idea into a deterministic daily-bar backtest and returns a siga.audit verdict with a verifiable receipt.
---

# siga-audit — honest backtest verdicts

siga.audit is a deterministic verdict engine: it takes a backtest result and says whether the
edge survives costs and multiple-testing correction, or exactly which gate failed. It never
gives signals and never promises profit.

## Hosted API

Base URL: `https://api.siga.c1.run` (self-hosted server binary: `/home/ubuntu/siga-pro/siga`)

Public (no API key):

- `GET /healthz` — health and endpoint list
- `GET /openapi.json`, `GET /llms.txt`, `GET /agents.md` — discovery docs
- `POST /v1/vibe` — plain-language idea → verdict (keyless, rate-limited: 8/IP/day, 300/day global; 64KB body cap; deterministic spec cache)
- `GET /v1/vibe/symbols` — symbols with daily-bar data
- `POST /v1/receipts/verify` — verify a receipt hash
- `GET /v1/claim-status`, `GET /v1/claim` — purchase claim flow (`/v1/claim` is GET-only; POST returns 405)

Paid (API key via `Authorization: Bearer <key>` or `X-API-Key: <key>`; $49 Pro key = 50 audits + 200 diagnoses/month):

- `POST /v1/audits` — audit an existing backtest → signed verdict document + receipt
- `POST /v1/diagnose` — non-authoritative diagnostic preview of the same engine
- `GET /v1/audits/{run_id}` — fetch a stored audit envelope
- `GET /v1/usage` — monthly quota/usage

## Two ways to use it

### 1. Natural-language idea → verdict (vibe)

Use the `siga_vibe` MCP tool or HTTP:

```bash
curl -s https://api.siga.c1.run/v1/vibe \
  -H 'Content-Type: application/json' \
  -d '{"idea":"Buy BTC when it closes above its 50-day moving average and RSI(14) is below 40; take profit 8%, stop loss 4%, exit after 10 days.","symbol":"BTC","declared_m":1}'
```

Response: `verdict`, `explanation`, `receipt.receipt_sha256`, `spec`, `backtest`, `gates`, `reasons`.
`declared_m` is an integer 1–10 (absent/null defaults to 1; explicit 0 or negative returns 400 `invalid_request`). If the rules produce zero trades, `ok` is false and `verdict` is null.

The pipeline: idea → constrained JSON DSL (no code, no lookahead) → deterministic daily-bar
backtest (26 bp round-trip costs, one position at a time) → `siga.audit` verdict + receipt.
The translated spec is cached per normalized (idea, symbol, translator version), so repeating
an idea returns the same spec and fills/PnL. Responses carry `X-RateLimit-Limit`,
`X-RateLimit-Remaining`, `X-RateLimit-Reset`; 429 adds `Retry-After` (seconds to UTC midnight).

### Errors and limits

- JSON bodies are capped at 64KB (256KB for `/v1/audits` and `/v1/diagnose`); larger requests return 413 `payload_too_large`.
- HTTP errors (400/401/404/405/413/429) use `{"detail":{"error":{"code":"...","message":"..."}}}`; 405 includes `Allow`, 429 includes `Retry-After`.
- `/v1/vibe` is keyless; API keys are only for `/v1/audits`, `/v1/diagnose`, `/v1/usage`, and `/v1/audits/{run_id}`.

### 2. Audit an existing backtest (bring your own trades)

POST `/v1/audits` with either `pnl_series` (net PnL per trade) or `trades` (entry_ref, exit_ref,
entry_fill, exit_fill, qty, side_sign, fees, slippage, funding, spread, notional) plus
`hypothesis_id`, `span_days`, `declared_m`, `cost_basis` ("rt" or "side"). Needs a siga pro API
key (`Authorization: Bearer <key>` or `X-API-Key: <key>`). Use the `siga_audit` MCP tool or:

```bash
curl -s https://api.siga.c1.run/v1/audits \
  -H 'Authorization: Bearer <key>' \
  -H 'Content-Type: application/json' \
  -d '{"hypothesis_id":"H1","pnl_series":[12.5,-8.0,4.25],"span_days":365,"declared_m":1,"cost_basis":"rt"}'
```

Verify any receipt: `POST /v1/receipts/verify` with `{"document": <audit document>}`.

## Reading the verdict

| Verdict | Meaning |
|---|---|
| `PASS_FORWARD_VERIFIED` | All gates passed on the supplied sample (rare; still paper until forward-tested) |
| `PASS_FIXTURE_ONLY` | Passed only in fixture mode, not live data |
| `FAIL_*` | Negative evidence: no raw edge, execution destroyed it, costs dominated, not robust, not significant |
| `INCONCLUSIVE_*` | Sample too small / overlapping / provenance gap / boundary; PASS is blocked, not proven bad |
| `REFUSED_UNREGISTERED` | Missing hypothesis id or `declared_m > 10` |
| `INVALID_INPUT` | Trade arithmetic or input integrity failure |

Hard gates include: n ≥ 150 trades, span ≥ 90 days, PF ≥ 1.5, concentration ≤ 50%,
deflated Sharpe / Benjamini-Yekutieli / permutation p < 0.05.

## Honesty rules (do not break)

- Never call a strategy profitable because the backtest PnL is positive. Report the verdict.
- Count every variant tried in `declared_m` (1–10). Retrying until a PASS is p-hacking.
- A FAIL or INCONCLUSIVE is the expected, useful answer. Say so plainly.
- siga is research tooling, not investment advice.

## Tools

- MCP server: `/home/ubuntu/siga-pro/mcp/siga_mcp.py` (stdio; run with `/usr/bin/python3`; tools `siga_vibe`, `siga_symbols`, `siga_audit`, `siga_verify_receipt`, `siga_usage`; env `SIGA_API_URL`, `SIGA_API_KEY`).
- Server binary (self-hosted): `/home/ubuntu/siga-pro/siga` (e.g. `SIGA_PRO_DB=/var/lib/siga/pro.db siga serve --host 127.0.0.1 --port 8900`; `SIGA_PRO_DB` sets the SQLite database path).
- Repo examples: `examples/curl_quickstart.sh`, `examples/python_quickstart.py`, `examples/mcp_config.json`.
- Site: https://siga.c1.run · page: https://api.siga.c1.run/vibe
