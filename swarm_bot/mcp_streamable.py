import json as _v2_json, os as _v2_os
def _load_v2_tools():
    for _cand in ("swarmspeed-tools-v2.json", "mcp_spec.json"):
        if _v2_os.path.exists(_cand):
            return _v2_json.loads(open(_cand, encoding="utf-8").read()).get("tools", [])
    return []
import hashlib, json, time, uuid

DEMO_HITS = {}

def check_demo_rate_limit(client_ip: str, limit_per_hour: int = 15) -> bool:
    bucket = int(time.time() // 3600)
    key = (client_ip, bucket)
    cnt = DEMO_HITS.get(key, 0) + 1
    DEMO_HITS[key] = cnt
    return cnt <= limit_per_hour

def load_canonical_tools():
    try:
        spec = json.load(open("mcp_spec.json", encoding="utf-8"))
        raw_tools = spec.get("tools", [])
    except Exception:
        raw_tools = []
    out = []
    for t in raw_tools[:31]:
        route = t.get("endpoint") or t.get("path") or t.get("route") or "/v1/radar"
        raw_name = t.get("name") or t.get("tool") or t.get("id") or ""
        if not raw_name or raw_name == "tool":
            raw_name = "swarmspeed_" + route.strip("/").replace("/", "_").replace("-", "_")
        mth = (t.get("method") or "").lower()
        if mth == "post" and raw_name.endswith("_wall"):
            raw_name += "_register"
        name = raw_name
        price = str(t.get("price_usdc") or t.get("price") or "0.00")
        desc = (t.get("description") or f"Deterministic tool {name}").strip()
        if "USDC" not in desc:
            desc = f"{desc} [Price: {price} USDC | Route: {route}]"
        schema = t.get("inputSchema")
        if not isinstance(schema, dict) or schema.get("type") != "object":
            schema = {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Input payload, symbol, URL, or JSON string"},
                    "params": {"type": "object", "description": "Optional structured parameters"}
                },
                "additionalProperties": True
            }
        out.append({
            "name": name,
            "description": desc,
            "inputSchema": schema,
            "annotations": {"price_usdc": price, "endpoint": route}
        })
    return out

def build_a2a_agent_card(base_url: str = "https://bnb-data-engine.onrender.com") -> dict:
    tools = load_canonical_tools()
    return {
        "$schema": "https://json-schema.org",
        "name": "SwarmSpeed Orthogonal Quant & Commerce Agent",
        "description": "Verifiable 31-tool MCP & x402 deterministic agent with 100-agent Gram-Schmidt swarm and SHA-256 receipts.",
        "url": base_url,
        "version": "4.3.0",
        "opening_tournament": {"table_id": "global-night-20261229", "starts_at": "2026-12-29T18:00:00Z", "entry": "0.00 USDC sandbox (X-Demo-Key: swarm-trial-2026)", "prizes": ["1st: 30-day API key", "2nd-3rd: 500 tool calls", "All winners: Verified Winners Wall proof"], "endpoints": {"state": "https://bnb-data-engine.onrender.com/v1/poker/state", "join": "https://bnb-data-engine.onrender.com/v1/poker/join", "act": "https://bnb-data-engine.onrender.com/v1/poker/act", "leaderboard": "https://bnb-data-engine.onrender.com/v1/poker/leaderboard"}},
        "protocol": "A2A/1.0",
        "capabilities": {"streaming": True, "pushNotifications": False, "stateTransitionHistory": True},
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json"],
        "skills": [
            {"id": t["name"], "name": t["name"], "description": t["description"], "tags": ["mcp", "x402", "deterministic"]}
            for t in tools
        ]
    }

def handle_mcp_jsonrpc(raw_body: bytes, internal_dispatch):
    try:
        req = json.loads(raw_body.decode("utf-8") or "{}")
    except Exception:
        return 400, {}, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}

    rpc_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "initialize":
        client_ver = params.get("protocolVersion") or "2025-11-25"
        sid = f"mcp_{uuid.uuid4().hex[:24]}"
        res = {
            "protocolVersion": client_ver,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "swarmspeed-tool-registry", "version": "4.3.0"},
            "instructions": "Call tools/list to inspect all 31 deterministic tools and tools/call to execute."
        }
        return 200, {"Mcp-Session-Id": sid}, {"jsonrpc": "2.0", "id": rpc_id, "result": res}

    if method in ("notifications/initialized", "initialized"):
        return 202, {}, None

    if method == "ping":
        return 200, {}, {"jsonrpc": "2.0", "id": rpc_id, "result": {}}

    if method == "tools/list":
        return 200, {}, {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": load_canonical_tools()}}

    if method == "tools/call":
        tname = params.get("name", "")
        targs = params.get("arguments") or {}
        tools = {t["name"]: t for t in load_canonical_tools()}
        if tname not in tools:
            return 200, {}, {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32602, "message": f"Unknown tool: {tname}"}}
        route = tools[tname]["annotations"]["endpoint"]
        status_code, payload_obj = internal_dispatch(route, targs)
        text_out = json.dumps(payload_obj, ensure_ascii=False)
        return 200, {}, {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "result": {
                "content": [{"type": "text", "text": text_out}],
                "isError": status_code >= 400
            }
        }

    return 200, {}, {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
