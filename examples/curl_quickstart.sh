#!/usr/bin/env bash
# siga hosted API quickstart: health, symbols, and one free keyless /v1/vibe call.
# Optional paid examples (commented below) use SIGA_API_KEY.
set -euo pipefail

BASE_URL="${SIGA_API_URL:-https://api.siga.c1.run}"
IDEA='Buy BTC when it closes above its 50-day moving average and RSI(14) is below 40; take profit 8%, stop loss 4%, exit after 10 days.'

TMP_BODY="$(mktemp)"
TMP_HDRS="$(mktemp)"
trap 'rm -f "$TMP_BODY" "$TMP_HDRS"' EXIT

echo "== GET $BASE_URL/healthz"
curl -fsS "$BASE_URL/healthz"; echo; echo

echo "== GET $BASE_URL/v1/vibe/symbols (first 5)"
curl -fsS "$BASE_URL/v1/vibe/symbols" | python3 -c \
  'import json,sys; d=json.load(sys.stdin); print(", ".join(s["symbol"] for s in d.get("symbols", [])[:5]))'
echo

echo "== POST $BASE_URL/v1/vibe (keyless; identical idea reuses the cached spec)"
PAYLOAD="$(python3 -c 'import json,sys; print(json.dumps({"idea": sys.argv[1], "symbol": "BTC", "declared_m": 1}))' "$IDEA")"
curl -sS -D "$TMP_HDRS" -o "$TMP_BODY" -X POST "$BASE_URL/v1/vibe" \
  -H 'Content-Type: application/json' \
  --data-binary "$PAYLOAD"

echo "-- rate-limit headers"
grep -iE '^(HTTP/|x-ratelimit-|retry-after:)' "$TMP_HDRS" || true
echo "-- response summary"
python3 - "$TMP_BODY" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
if not d.get("ok"):
    print("error:", json.dumps(d.get("error") or d, ensure_ascii=False)[:500])
    raise SystemExit(1)
bt = d.get("backtest") or {}
print("verdict:", d.get("verdict"))
print("trades:", d.get("trades_count", bt.get("n_trades")))
print("net_pnl:", bt.get("net_pnl"))
print("receipt:", (d.get("receipt") or {}).get("receipt_sha256"))
PY

echo
echo "== Paid examples (require SIGA_API_KEY; uncomment to run)"
cat <<'EOF'
# curl -fsS "$BASE_URL/v1/diagnose" \
#   -H "Authorization: Bearer $SIGA_API_KEY" \
#   -H 'Content-Type: application/json' \
#   -d '{"hypothesis_id":"BTC-MA50-RSI-2026-01","family":"btc-trend","pnl_series":[12.5,-8.0,4.25,0.5,-2.1],"span_days":365,"declared_m":1,"cost_basis":"rt"}'
#
# curl -fsS "$BASE_URL/v1/usage" \
#   -H "Authorization: Bearer $SIGA_API_KEY"
EOF
