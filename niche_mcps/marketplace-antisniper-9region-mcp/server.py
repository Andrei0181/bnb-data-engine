import json, os, sys, urllib.request, urllib.error

GATEWAY = os.getenv("SWARM_GATEWAY_URL", "https://bnb-data-engine.onrender.com").rstrip("/")
DEMO_KEY = os.getenv("SWARM_API_KEY", os.getenv("DEMO_KEY", "swarm-trial-2026"))
FREE_ROUTE = "/v1/radar"
PAID_ROUTES = ["/v1/marketplace/bot-swarm-detector", "/v1/mp/economics", "/v1/temu/guardrail"]

def call_gateway(route, payload=None, method="POST"):
    headers = {"Content-Type": "application/json", "X-Demo-Key": DEMO_KEY, "User-Agent": "marketplace-antisniper-9region-mcp/1.0"}
    data = json.dumps(payload or {}).encode("utf-8") if method == "POST" else None
    req = urllib.request.Request(GATEWAY + route, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return {"ok": False, "status": e.code, "detail": e.read().decode("utf-8", errors="ignore")}

def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        mid = msg.get("id")
        method = msg.get("method")
        if method == "initialize":
            res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "marketplace-antisniper-9region-mcp", "version": "1.0.0"}}
        elif method == "tools/list":
            tools = [{
                "name": "free_market_pulse",
                "description": "Free live pulse check via /v1/radar",
                "inputSchema": {"type": "object", "properties": {}},
            }]
            for r in PAID_ROUTES:
                tname = r.strip("/").replace("/", "_").replace("-", "_")
                tools.append({
                    "name": tname,
                    "description": f"Execute {r} via SwarmSpeed x402 Gateway (supports X-Payment-Tx USDC or SWARM_API_KEY)",
                    "inputSchema": {"type": "object", "properties": {"payload": {"type": "object"}}},
                })
            res = {"tools": tools}
        elif method == "tools/call":
            params = msg.get("params", {})
            tname = params.get("name", "")
            args = params.get("arguments", {})
            if tname == "free_market_pulse":
                out = call_gateway(FREE_ROUTE, method="GET")
            else:
                target = next((r for r in PAID_ROUTES if r.strip("/").replace("/", "_").replace("-", "_") == tname), PAID_ROUTES[0])
                out = call_gateway(target, payload=args.get("payload", args), method="POST")
            res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}]}
        else:
            res = {}
        if mid is not None:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}) + "\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()
