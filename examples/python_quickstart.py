#!/usr/bin/env python3
"""siga hosted API quickstart (stdlib only).

Calls /healthz, /v1/vibe/symbols, and one keyless POST /v1/vibe.
Set SIGA_API_URL to override the base URL. SIGA_API_KEY is optional; when set,
the script also prints /v1/usage for that key.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

BASE_URL = os.environ.get("SIGA_API_URL", "https://api.siga.c1.run").rstrip("/")
API_KEY = os.environ.get("SIGA_API_KEY", "").strip()

IDEA = (
    "Buy BTC when it closes above its 50-day moving average and RSI(14) is below 40; "
    "take profit 8%, stop loss 4%, exit after 10 days."
)


def request(method: str, path: str, body: dict | None = None, auth: bool = False) -> tuple[dict, dict]:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": "siga-quickstart/0.1 (+https://github.com/C1-run/siga)",
    }
    if auth and API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8")), dict(resp.headers.items())
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            detail = json.loads(raw)
            err = detail.get("detail", detail)
            if isinstance(err, dict) and isinstance(err.get("error"), dict):
                err = err["error"]
        except Exception:
            err = {"code": f"http_{e.code}", "message": raw[:300]}
        print(f"HTTP {e.code} {path}: {json.dumps(err, ensure_ascii=False)}", file=sys.stderr)
        retry_after = e.headers.get("Retry-After") if e.headers else None
        if retry_after:
            print(f"Retry-After: {retry_after}s", file=sys.stderr)
        raise SystemExit(1) from e


def print_rate_limit(headers: dict) -> None:
    lower = {k.lower(): v for k, v in headers.items()}
    for key in ("x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset", "retry-after"):
        if key in lower:
            print(f"{key}: {lower[key]}")


def main() -> int:
    health, _ = request("GET", "/healthz")
    print(f"healthz: ok={health.get('ok')} service={health.get('service')} version={health.get('version')}")

    symbols, _ = request("GET", "/v1/vibe/symbols")
    names = [s.get("symbol") for s in symbols.get("symbols", [])[:5]]
    print(f"symbols ({len(symbols.get('symbols', []))} total, first 5): {', '.join(n for n in names if n)}")

    result, headers = request(
        "POST",
        "/v1/vibe",
        {"idea": IDEA, "symbol": "BTC", "declared_m": 1},
    )
    if not result.get("ok"):
        print("vibe error:", json.dumps(result.get("error") or result, ensure_ascii=False)[:500], file=sys.stderr)
        return 1

    backtest = result.get("backtest") or {}
    receipt = result.get("receipt") or {}
    print(f"verdict: {result.get('verdict')}")
    print(f"trades: {result.get('trades_count', backtest.get('n_trades'))}")
    print(f"net_pnl: {backtest.get('net_pnl')}")
    print(f"receipt: {receipt.get('receipt_sha256')}")
    print_rate_limit(headers)

    if API_KEY:
        usage, _ = request("GET", "/v1/usage", auth=True)
        print(f"usage: tier={usage.get('tier')} remaining={usage.get('remaining')}")
    else:
        print("SIGA_API_KEY not set: skipping /v1/usage (paid endpoints need a key)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
