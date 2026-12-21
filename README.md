<p align="center">
  <a href="https://github.com/C1-run/siga/actions"><img src="https://github.com/C1-run/siga/workflows/CI/badge.svg" alt="CI"></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/python-%3E%3D3.11-blue.svg" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/verdicts-not%20curves-brightgreen.svg" alt="verdicts, not curves">
</p>

<h1 align="center">siga</h1>

<p align="center">
  <strong>Your backtest does not have a chart problem. It has a verdict problem.</strong>
</p>

<p align="center">
  One CSV in. <code>PASS</code> / <code>FAIL</code> / <code>INCONCLUSIVE</code> out.<br>
  Judged on out-of-sample data only, net of costs, with the sample size stated out loud.
</p>

<p align="center">
  <img src="docs/demo.gif" alt="siga audit demo generated from real CLI output">
</p>

<p align="center">
  <em>The gif above is generated from live CLI output by <code>python docs/make_demo.py</code>. It cannot drift from the release it advertises.</em>
</p>

---

## The 10-second pitch

Backtest engines answer **“how do I run this strategy?”**

siga answers a different question: **“is this result actually real?”**

It is a linter for backtests. `pylint` never runs your program — it judges it. siga never runs your strategy — it judges the trade log your backtester already produced. Backtrader, vectorbt, freqtrade, QuantStats, Excel: if they can export a CSV, siga can audit them.

No equity-curve porn. No “trust me, CAGR 240%”. Just three questions:

1. Did the edge survive **out of sample**?
2. Did it survive **what it costs to trade**?
3. Was the sample big enough to answer at all — and could this log have detected the edge it claims not to have found?

If any answer is uncomfortable, siga says so.

---

## Install in 60 seconds

Requires Python 3.11+.

> **Do not `pip install siga`.** That name belongs to an unrelated terminal progress-bar library and binds a conflicting `siga` command. Install from this clone:

```bash
git clone https://github.com/C1-run/siga && cd siga
pip install ./siga-common ./siga-core ./siga-book ./siga-trail \
            ./siga-audit ./siga-card ./siga-briefing

# optional: Binance / Dune / Helius connectors
pip install ./siga-connect
```

Development install:

```bash
pip install -e ./siga-common -e ./siga-core -e ./siga-book -e ./siga-trail \
            -e ./siga-audit -e ./siga-card -e ./siga-briefing
pip install pytest ruff
pytest siga-common siga-core siga-book siga-trail siga-audit siga-card siga-briefing siga-connect
```

---

## Audit your first log

```bash
siga audit siga-audit/examples/trades_sample.csv
```

Real output from the bundled CSV — synthetic, deliberately built so the OOS leg fails:

```
siga audit — siga-audit/examples/trades_sample.csv
================================================================
Full sample   n=120   mean=-6.89   (informational only — never the verdict)
IS  (70%)      n=84    mean=+5.04   t=+0.89  p=0.3778
OOS (30%)      n=36    mean=-34.75  t=-3.45  p=0.0015

CHECK 01  OOS verdict ........... t=-3.45, p=0.0015 (significant, gross per ticket)
CHECK 02  Cost sensitivity ...... gross edge -34.75/trade — already negative before any cost
CHECK 03  Small-sample guard .... OOS n=36 >= 30 (ok)

VERDICT: FAIL
  - OOS edge significant and negative (t=-3.45, p=0.0015)

note: verdict is gross of costs — use --cost or --cost-bps for net
```

Your log needs one row per trade, chronological, with a P&L column (`pnl`, `profit`, `return`, … auto-detected, or `--column name`). Everything else is optional until you ask for the checks that need it.

---

## The three checks that move a verdict

Every number below comes from `siga-audit/examples/plant_sample.csv`, a synthetic 1,500-trade log shipped in this repo. The commands below reproduce the whole story.

### 1. Cost is part of the verdict, not a footnote

`--cost` / `--cost-bps` used to append a line to the reasons and still judge gross. A cost larger than any edge could print `PASS`. Not anymore.

```bash
siga audit siga-audit/examples/plant_sample.csv              # PASS (gross)
siga audit siga-audit/examples/plant_sample.csv --cost 30    # FAIL (net)
```

| Command | Judged edge | Verdict |
|---|---|---|
| gross | `t=+2.28, p=0.0230` | `PASS` |
| `--cost 30` | `t=-3.01, p=0.0028` | `FAIL` |

An edge that costs more than it earns is not an edge.

### 2. The day is the unit, not the ticket

```bash
siga audit siga-audit/examples/plant_sample.csv --cluster-days
```

The 450 OOS trades that read `PASS` per ticket read **`INCONCLUSIVE` (`t=+1.88`, `p=0.0767`)** on their 18 UTC daily means. 50 trades that settled on the same afternoon are one observation, not fifty. Add cost back and the same log is a **`FAIL` (`t=-2.48`, `p=0.0237`)**.

### 3. The auditor audits itself

```bash
siga audit siga-audit/examples/plant_sample.csv --cost 30 --cluster-days \
      --plant --stratum pullback --deltas 0,10,20,30,40
```

Plant a known edge into one labeled stratum — as a contrast, so the whole-log mean stays exactly where it was found — and report the smallest edge this log could have proved:

```
planted delta   judged n       mean        t         p  verdict
        0.0000         18    -8.4558    -0.88    0.3888  INCONCLUSIVE
       10.0000         18    +1.5442    +0.16    0.8736  INCONCLUSIVE
       20.0000         18   +11.5442    +1.21    0.2438  INCONCLUSIVE
       30.0000         18   +21.5442    +2.25    0.0377  PASS
       40.0000         18   +31.5442    +3.30    0.0042  PASS
control: the contrast leaves the whole-log mean where it found it (+13.7573 -> +13.7573) — the plant is only visible inside the stratum
smallest planted edge this log can prove: 30.0000/trade — a FAIL/INCONCLUSIVE here only rules out edges bigger than that
```

A `FAIL` without a plant is a claim about the market. A `FAIL` with a plant is an honest claim about **what this log was capable of seeing**.

---

## Verdict rules — non-negotiable

| Rule | Meaning |
|---|---|
| **Chronological 70/30 split** | First 70% by timestamp is in-sample; trailing 30% is out-of-sample. Never shuffled, never cherry-picked. Full sample is informational only. |
| **Verdict comes from OOS only** | A glowing IS curve is not evidence. |
| **Cost is inside the verdict** | `--cost` / `--cost-bps` judge the net series. Gross PASS with negative net is not a PASS. |
| **`--cluster-days` judges the day** | Statistic is read on per-UTC-day means, floored at `--min-days` (default 10). |
| **PASS** | OOS n ≥ 30 **and** two-tailed p < 0.05 **and** positive judged OOS mean. |
| **FAIL** | OOS n ≥ 30 **and** significantly negative judged edge (p < 0.05). |
| **INCONCLUSIVE** | Everything else: n < 30, or n ≥ 30 with p ≥ 0.05. No evidence of edge is not evidence of no edge. |
| **Exact p-values** | Student's t via regularized incomplete beta — not an asymptotic normal approximation that breaks exactly where samples are small. |
| **A verdict without a plant is uncalibrated** | Know the smallest edge your log could have detected before believing what it did not find. |

**PASS is not a profitability guarantee.** It describes this audit, on this log, under these stated assumptions. It says nothing about the next trade.

---

## Why should you trust a tool that refuses to flatter you?

Because we point it at ourselves first.

- Every check in siga exists because it killed one of our own strategies — lookahead leaks, cost drag, overfit parameters.
- We have killed every strategy we have trusted with the instrument, **including the one that survived the first version of it**. That survivor later fell when we stopped assuming stop-loss and take-profit fills happen at the closing price.
- The demo gif is a build artifact of the CLI, not a drawing. It regenerates from real output.
- The bundled examples are synthetic and published. There is no “private log proves it” hand-wave.

The uncomfortable question, answered directly: a lot of open-source trading tools are open *because* they have no alpha.

So, plainly:

- **Open:** the measurement machinery — checks, verdict rules, discipline.
- **Closed:** whatever survives. A strategy that passes is traded, not published.
- **Consequence:** the audit has no incentive to flatter anyone. It cannot sell you the survivor.

> If you take one thing from this README: **don't build the giant repo first.** The expensive mistake in this field is not a losing strategy — it is six months of executors, dashboards and risk engines built around a strategy that was never real. One CSV, one command, one hour. A `FAIL` is the cheapest possible outcome: you just skipped the infra.

**Measure before you build.**

---

## What siga is not

| It is not | It is |
|---|---|
| A backtesting engine | A judge of whatever engine you already use |
| A signal vendor | A verdict printer |
| An equity-curve gallery | A sample-size and cost discipline |
| A promise of returns | A statement about one log and its assumptions |
| The `siga` package on PyPI | A clone-installed CLI (see warning above) |

---

## Packages

| Package | What it is |
|---|---|
| `siga-audit` | Backtest audit engine — OOS verdict, cost sensitivity, small-sample guard, plant calibration |
| `siga-trail` | Append-only JSONL audit trail — verdicts are recorded, not just printed |
| `siga-card` | Pre-registered decision cards — freeze direction/thesis/invalidation/target before entry, export settled cards to `siga audit` |
| `siga-core` | Core types, SQLite state store, async event bus |
| `siga-common` | Logging, time, telemetry, test helpers |
| `siga-book` | Single-frame L2 order book summaries — zero dependencies |
| `siga-briefing` | The `siga` CLI — portfolio management + daily briefing |
| `siga-connect` | Data connectors — Binance, Dune, Helius (optional) |

---

## More things you can do

```bash
# Judged net of a fixed cost per trade
siga audit your_trades.csv --cost 10

# Judged net of bps of notional (needs a notional column)
siga audit your_trades.csv --cost-bps 10

# One UTC day counts once (needs a time column; exit time preferred over signal time)
siga audit your_trades.csv --cluster-days --min-days 10

# Machine-readable for CI and agents
siga audit your_trades.csv --json

# Record the verdict append-only
siga audit your_trades.csv --trail ~/.siga/audit.jsonl
```

**Portfolio:**

```bash
siga portfolio add SOL 10 --cost 142.50
siga portfolio import examples.csv
siga portfolio value
siga portfolio brief
```

**Pull a log before auditing it:**

```bash
siga fetch --from binance --symbol BTCUSDT -o btc_trades.csv
siga fetch --from binance --symbol BTCUSDT --api-key $KEY --api-secret $SECRET -o my_trades.csv
siga fetch --from dune --query-id 12345 --api-key $DUNE_KEY -o trades.csv
siga fetch --from helius --address $SOL_ADDR --api-key $HELIUS_KEY -o trades.csv
siga audit --from binance --symbol BTCUSDT --api-key $KEY --api-secret $SECRET
```

---

## Hosted API and AI agents

The same verdict engine runs as a hosted API at **https://api.siga.c1.run** ($49/mo Pro key = 50 audits + 200 diagnoses per month; free tier 3 audits / 20 diagnoses; `POST /v1/vibe` is keyless, rate-limited 8/IP/day + 300/day global). Paid endpoints accept `Authorization: Bearer siga_...` or `X-API-Key: siga_...`; `/v1/vibe` and `/v1/receipts/verify` need no key, and `/v1/claim` is `GET`-only (POST returns 405).

- `GET https://api.siga.c1.run/openapi.json` — OpenAPI 3.1 spec (10 documented paths)
- `GET https://api.siga.c1.run/llms.txt` — plain-text brief for LLMs
- `GET https://api.siga.c1.run/agents.md` — step-by-step agent instructions with curl examples
- `GET https://api.siga.c1.run/vibe` — browser UI: plain-language idea -> deterministic backtest -> verdict + verifiable receipt

Behavior to know:

- **Request limits:** JSON bodies are capped at 64KB (256KB for `/v1/audits` and `/v1/diagnose`); larger bodies return 413 `payload_too_large`.
- **Error envelope:** HTTP errors (400/404/405/413/429/401) use `{"detail":{"error":{"code":"...","message":"..."}}}`; 405 includes `Allow`, 429 includes `Retry-After`.
- **Rate limits:** `/v1/vibe` responses carry `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` (Unix seconds to next UTC midnight); 429 adds `Retry-After`. The translated spec is cached per normalized `(idea, symbol, translator version)`, so repeating an idea returns the same spec and fills/PnL.
- **`declared_m`:** integer 1..10 (default 1). On `/v1/vibe`, explicit `0` or negative returns 400 `invalid_request` (absent/null defaults to 1); on `/v1/audits`, values above 10 yield `REFUSED_UNREGISTERED`.
- **Self-hosting:** the server binary reads its SQLite path from `SIGA_PRO_DB` (e.g. `SIGA_PRO_DB=/var/lib/siga/pro.db siga serve --host 127.0.0.1 --port 8900`).

**Use from an AI agent (Claude Desktop / Claude Code / Cursor / opencode / any MCP client):**

The stdio MCP server lives at [`mcp/siga_mcp.py`](mcp/siga_mcp.py) (Python 3 stdlib only, no dependencies). Tools: `siga_vibe`, `siga_symbols`, `siga_audit`, `siga_verify_receipt`, `siga_usage`.

```json
{
  "mcpServers": {
    "siga": {
      "command": "python3",
      "args": ["/path/to/siga/mcp/siga_mcp.py"],
      "env": {
        "SIGA_API_URL": "https://api.siga.c1.run",
        "SIGA_API_KEY": "siga_..."
      }
    }
  }
}
```

`SIGA_API_KEY` is optional for `siga_vibe` and `siga_verify_receipt`; `siga_audit` and `siga_usage` need a key (`Authorization: Bearer siga_...` or `X-API-Key: siga_...`).

**Agent skill / instructions:** [`skill/SKILL.md`](skill/SKILL.md) describes when to call the hosted API, the verdict vocabulary (`PASS_FORWARD_VERIFIED` / `INCONCLUSIVE_SAMPLE` / `FAIL_*`), and the honesty rules (count every variant in `declared_m`; a FAIL or INCONCLUSIVE is the useful answer).

**Runnable examples:** [`examples/`](examples/) has `curl_quickstart.sh`, `python_quickstart.py` (stdlib only), `mcp_config.json`, and a short README.

---

## Roadmap

Released in v0.2.0:

- Cost enters the verdict — **breaking:** the same log can verdict differently than v0.1.0.
- `--cluster-days` / `--min-days` judge the UTC day.
- `--plant` reports the smallest planted edge a log can prove.
- `siga-card`: pre-registered decision cards, exported to `siga audit`.

Next, v0.3.0 — **path-aware truth**:

- **Intrabar fill validation.** Stop-loss / take-profit fills justified only by a closing price are not evidence. Require OHLC path; pessimistic same-bar ordering: liquidation → stop → target.
- **Selection-bias check.** Count candidates, folds and holdout reuse. Penalize the search, not just the log.
- **Layered economics.** Report `raw → execution → net` separately; distinguish execution death from cost domination.
- **Verdict receipts.** Deterministic `verdict.json` + hash-chained ledger for reproducible audits.

The public surface only expands when a new check has killed a real strategy first. That is the gate.

---

## FAQ

**Is `PASS` a buy signal?**
No. It is a statement about one trade log, one split, and stated cost assumptions. It is not a forecast.

**Why is the full-sample mean printed at all?**
For context only. It is explicitly labelled “informational only — never the verdict”. The verdict is OOS.

**Why force `INCONCLUSIVE` below 30 OOS trades?**
Because we would rather give no answer than a fake one. A 12-trade winning streak is a story, not a statistic.

**Why is this MIT-licensed?**
The measurement machinery should be boring, auditable and free. The asymmetry is deliberate: you can inspect the judge; you cannot buy the defendant.

**Why clone-install instead of PyPI?**
Name collision. See the install warning above.

---

## Contributing

Bug reports, adversarial trade logs and checks that kill real strategies are welcome.

If you want to add a check, the bar is simple: **show us the strategy it killed.** Checks motivated by aesthetics will be closed.

```bash
git clone https://github.com/C1-run/siga && cd siga
pip install -e ./siga-common -e ./siga-core -e ./siga-book -e ./siga-trail \
            -e ./siga-audit -e ./siga-card -e ./siga-briefing
pip install pytest ruff
pytest siga-common siga-core siga-book siga-trail siga-audit siga-card siga-briefing siga-connect
```

---

## Citation

If siga helped you kill a strategy before it ate your capital:

```bibtex
@software{siga2026,
  title  = {siga: verdicts, not curves},
  author = {siga},
  year   = {2026},
  url    = {https://github.com/C1-run/siga}
}
```

---

## Disclaimer

siga is a measurement tool, not investment advice. Trading is risky. Past performance — audited or otherwise — does not guarantee future results. A `PASS` verdict is not a recommendation to trade anything.

---

## License

MIT — see [LICENSE](LICENSE). Copyright siga <team@c1.run>.
