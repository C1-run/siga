# siga hosted API examples

Base URL: `https://api.siga.c1.run`. Docs: `/openapi.json`, `/llms.txt`, `/agents.md`.
`/v1/vibe` is keyless (8 requests/IP/day + 300/day global); paid endpoints
(`/v1/audits`, `/v1/diagnose`, `/v1/usage`) need `SIGA_API_KEY`
(`Authorization: Bearer siga_...` or `X-API-Key: siga_...`).

- `curl_quickstart.sh` — healthz, symbols, one free `/v1/vibe` call, and the
  rate-limit headers; commented `/v1/diagnose` + `/v1/usage` examples.
- `python_quickstart.py` — same flow using only the Python standard library
  (`urllib`); reads optional `SIGA_API_KEY` and prints verdict/trades/net_pnl.
- `mcp_config.json` — MCP server config for `mcp/siga_mcp.py` (replace
  `/path/to/siga` with your clone path and set `SIGA_API_KEY` for paid tools).

Run them from the repo root:

```bash
./examples/curl_quickstart.sh
python3 examples/python_quickstart.py
```

Both use the same idea and symbol, so the second call reuses the cached
translated spec. Set `SIGA_API_URL` to point at a local/self-hosted server.
