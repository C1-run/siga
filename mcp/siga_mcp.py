#!/usr/bin/env python3
"""siga MCP server (stdio, stdlib only).

Exposes siga pro's verdict-as-a-service to any MCP-capable agent:
  - siga_vibe            natural-language idea -> deterministic backtest -> verdict
  - siga_symbols         list symbols with daily-bar data available to siga_vibe
  - siga_audit           audit a pnl_series / trades payload -> signed verdict + receipt
  - siga_verify_receipt  verify a receipt hash
  - siga_usage           check quota for your API key

Env:
  SIGA_API_URL  default https://api.siga.c1.run
  SIGA_API_KEY  required for siga_audit / siga_usage (Bearer key from siga pro)
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any, Dict

API_URL = os.environ.get("SIGA_API_URL", "https://api.siga.c1.run").rstrip("/")
API_KEY = os.environ.get("SIGA_API_KEY", "").strip()

TOOLS = [
    {
        "name": "siga_vibe",
        "description": (
            "Turn a natural-language trading idea into a constrained daily-bar strategy, backtest it "
            "deterministically (26 bp round-trip costs, no lookahead) and return the siga.audit verdict "
            "and receipt. Free, rate-limited."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea": {"type": "string", "description": "Plain-language strategy idea (max 600 chars)."},
                "symbol": {"type": "string", "description": "Optional symbol override, e.g. BTC."},
                "declared_m": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Number of variants tried (honesty tax)."},
            },
            "required": ["idea"],
        },
    },
    {
        "name": "siga_symbols",
        "description": "List symbols with daily-bar data available to siga_vibe (public, no key needed).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "siga_audit",
        "description": (
            "Run the siga.audit verdict engine on a backtest result: supply either `pnl_series` (net PnL per trade) "
            "or `trades` (full three-layer trade records). Requires SIGA_API_KEY (siga pro)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "hypothesis_id": {"type": "string"},
                "family": {"type": "string"},
                "pnl_series": {"type": "array", "items": {"type": "number"}},
                "trades": {"type": "array", "items": {"type": "object"}},
                "span_days": {"type": "number"},
                "declared_m": {"type": "integer", "minimum": 1, "maximum": 10},
                "cost_basis": {"type": "string", "enum": ["rt", "side"]},
            },
            "required": ["hypothesis_id"],
        },
    },
    {
        "name": "siga_verify_receipt",
        "description": "Verify a siga audit receipt hash (public, no key needed).",
        "inputSchema": {
            "type": "object",
            "properties": {"document": {"type": "object", "description": "The audit document object."}},
            "required": ["document"],
        },
    },
    {
        "name": "siga_usage",
        "description": "Check the monthly diagnose/audit quota for your siga pro API key.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _rate_limit(headers: Any) -> Dict[str, Any]:
    if headers is None:
        return {}
    out: Dict[str, Any] = {}
    for src, dst in (
        ("X-RateLimit-Limit", "limit"),
        ("X-RateLimit-Remaining", "remaining"),
        ("X-RateLimit-Reset", "reset"),
        ("Retry-After", "retry_after"),
    ):
        val = headers.get(src)
        if val is not None:
            out[dst] = val
    return out


def _error_payload(status: int, raw: bytes, headers: Any) -> str:
    try:
        detail = json.loads(raw.decode("utf-8"))
    except Exception:
        detail = None
    code = None
    message = None
    if isinstance(detail, dict):
        err = detail.get("detail") if isinstance(detail.get("detail"), dict) else detail
        if isinstance(err, dict) and isinstance(err.get("error"), dict):
            code = err["error"].get("code")
            message = err["error"].get("message")
        elif isinstance(err, dict):
            code = err.get("code")
            message = err.get("message")
        if message is None:
            message = json.dumps(detail, ensure_ascii=False)[:400]
    payload: Dict[str, Any] = {
        "ok": False,
        "status": status,
        "error": {"code": code or f"http_{status}", "message": message or f"HTTP {status}"},
    }
    rl = _rate_limit(headers)
    if rl:
        payload["rate_limit"] = rl
    return json.dumps(payload, ensure_ascii=False)


def _http(method: str, path: str, body: Any = None, auth: bool = False, timeout: float = 120.0) -> Any:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "siga-mcp/0.1 (+https://github.com/C1-run/siga)",
    }
    if auth:
        if not API_KEY:
            raise RuntimeError("SIGA_API_KEY is not set in the MCP server environment")
        headers["Authorization"] = "Bearer " + API_KEY
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(API_URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8")), _rate_limit(resp.headers)
    except urllib.error.HTTPError as e:
        try:
            raw = e.read()
        except Exception:
            raw = b""
        raise RuntimeError(_error_payload(e.code, raw, e.headers)) from e


def _call_tool(name: str, args: Dict[str, Any]) -> str:
    if name == "siga_vibe":
        payload = {"idea": args.get("idea", "")}
        if args.get("symbol"):
            payload["symbol"] = args["symbol"]
        if args.get("declared_m") is not None:
            payload["declared_m"] = int(args["declared_m"])
        res, rl = _http("POST", "/v1/vibe", payload)
        if not res.get("ok"):
            return json.dumps({"ok": False, "error": res.get("error"), "explanation": res.get("explanation")}, ensure_ascii=False)
        out = {
            "verdict": res.get("verdict"),
            "explanation": res.get("explanation"),
            "receipt": res.get("receipt"),
            "hypothesis_id": res.get("hypothesis_id"),
            "declared_m": res.get("declared_m"),
            "trades_count": res.get("trades_count"),
            "spec": res.get("spec"),
            "backtest": res.get("backtest"),
            "gates": res.get("gates"),
            "reasons": res.get("reasons"),
        }
        if rl:
            out["rate_limit"] = rl
        return json.dumps(out, ensure_ascii=False, indent=1)

    if name == "siga_symbols":
        res, _ = _http("GET", "/v1/vibe/symbols")
        return json.dumps(res, ensure_ascii=False, indent=1)

    if name == "siga_audit":
        payload = {k: args[k] for k in ("hypothesis_id", "family", "pnl_series", "trades", "span_days", "declared_m", "cost_basis") if k in args}
        res, _ = _http("POST", "/v1/audits", payload, auth=True)
        return json.dumps(res, ensure_ascii=False, indent=1)

    if name == "siga_verify_receipt":
        res, _ = _http("POST", "/v1/receipts/verify", {"document": args.get("document")})
        return json.dumps(res, ensure_ascii=False, indent=1)

    if name == "siga_usage":
        res, _ = _http("GET", "/v1/usage", auth=True)
        return json.dumps(res, ensure_ascii=False, indent=1)

    raise RuntimeError(f"unknown tool: {name}")


def _handle(msg: Dict[str, Any]) -> Any:
    method = msg.get("method")
    msg_id = msg.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "siga-audit", "version": "0.1.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name", "")
        args = params.get("arguments") or {}
        try:
            text = _call_tool(name, args)
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"content": [{"type": "text", "text": text}], "isError": False}}
        except Exception as e:
            return {"jsonrpc": "2.0", "id": msg_id, "result": {"content": [{"type": "text", "text": f"error: {e}"}], "isError": True}}
    if method in ("ping",):
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}
    if msg_id is None:
        return None
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = _handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
