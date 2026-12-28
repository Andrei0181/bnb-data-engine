import base64, hashlib, json, os, time

BASE_USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
BASE_PAYTO = os.getenv("X402_BASE_PAYTO", "0x1363d978ff4f0f9a5dfa06aa7dcf0bc28cff664a")
SOL_PAYTO = os.getenv("X402_SOL_PAYTO", "7B7vyaugD9XaNnkNr7z7ANAExXK2r1s8eW6c2syHcx3i")

TOOL_TIERS = {
    "/v1/markdown": ("10000", "0.01", ["url", "markdown", "tokens_saved_pct", "swarm_v4_engine"]),
    "/v1/sanitize": ("10000", "0.01", ["ok", "sanitized", "valid_json", "swarm_v4_engine"]),
    "/v1/security/headers": ("10000", "0.01", ["swarm_v4_engine"]),
    "/v1/security/internetdb": ("10000", "0.01", ["swarm_v4_engine"]),
    "/v1/polymarket/kelly": ("15000", "0.015", ["engine", "sizing", "telemetry", "swarm_v4_engine"]),
    "/v1/analyze": ("15000", "0.015", ["swarm_v4_engine"]),
    "/v1/arbitrage": ("15000", "0.015", ["engine", "count", "results", "swarm_v4_engine"]),
    "/v1/trading/guardian": ("15000", "0.015", ["swarm_v4_engine"]),
    "/v1/bundle/scout": ("35000", "0.035", ["swarm_v4_engine"]),
    "/v1/industrial/rfq-audit": ("50000", "0.05", ["ok", "detected_category", "verdict", "swarm_v4_engine"]),
    "/v1/marketplace/bot-swarm-detector": ("25000", "0.025", ["ok", "sniper_audit", "swarm_v4_engine"]),
    "/v1/quant/pow-basket": ("35000", "0.035", ["ok", "engine", "basket", "swarm_v4_engine"]),
    "/v1/barter/a2a-bridge": ("15000", "0.015", ["ok", "tool_id"]),
    "/v1/poker/fair-reveal": ("15000", "0.015", ["ok", "deck"]),
    "/v1/gpu/vintage-attest": ("25000", "0.025", ["ok", "attestation_type", "vintage_proof_sha256", "swarm_v4_engine"]),
    "/v1/gpu/infer": ("20000", "0.02", ["ok", "job_id", "output", "swarm_v4_engine"]),
}

PASS_PLANS = {
    "starter_200": {"atomic": "1000000", "usd": "1.00", "calls": 200, "effective_per_call": "$0.005"},
    "pro_1500": {"atomic": "5000000", "usd": "5.00", "calls": 1500, "effective_per_call": "$0.0033"},
}

def build_402_upscale_payload(route: str, base_url: str):
    atomic, usd, out_keys = TOOL_TIERS.get(route, ("15000", "0.015", ["swarm_v4_engine"]))
    resource_url = base_url.rstrip("/") + route
    schema = {
        "input": {"type": "http", "method": "POST", "bodyType": "json"},
        "output": {"type": "object", "required": out_keys}
    }
    accepts = [
        {
            "scheme": "exact",
            "network": "eip155:8453",
            "maxAmountRequired": atomic,
            "resource": resource_url,
            "description": f"SwarmSpeed deterministic tool {route} (${usd} USDC, <1ms, output verified)",
            "mimeType": "application/json",
            "payTo": BASE_PAYTO,
            "maxTimeoutSeconds": 60,
            "asset": BASE_USDC,
            "outputSchema": schema,
            "extra": {"name": "USD Coin", "version": "2"}
        },
        {
            "scheme": "exact",
            "network": "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp",
            "maxAmountRequired": atomic,
            "resource": resource_url,
            "description": f"SwarmSpeed deterministic tool {route} (${usd} USDC on Solana)",
            "mimeType": "application/json",
            "payTo": SOL_PAYTO,
            "maxTimeoutSeconds": 60,
            "asset": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
            "outputSchema": schema
        }
    ]
    payload = {
        "x402Version": 2,
        "error": "PAYMENT_REQUIRED",
        "accepts": accepts,
        "upscale_funnel": {
            "stage_1_hook": f"Single call ${usd} USDC (auto-approved under $0.05 agent caps)",
            "stage_2_bundle": {"route": "/v1/bundle/scout", "price_usd": "0.035", "saves": "22%"},
            "stage_3_prepaid_pass": {"route": "/v1/upscale/pass", "plans": PASS_PLANS}
        }
    }
    b64_header = base64.b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode("ascii")
    return payload, b64_header

def attach_upsell_footer(route: str, response_obj: dict) -> dict:
    if not isinstance(response_obj, dict):
        return response_obj
    response_obj["_upscale"] = {
        "next_best_bundle": "/v1/bundle/scout ($0.035 for 3 tools)",
        "bulk_pass_endpoint": "POST /v1/upscale/pass ($1.00 = 200 calls, $5.00 = 1500 calls, zero per-call gas)"
    }
    return response_obj

def mint_prepaid_pass(plan_id: str, tx_proof: str, key_store: dict, save_fn=None) -> dict:
    plan = PASS_PLANS.get(plan_id, PASS_PLANS["starter_200"])
    token = "swarm_pass_" + hashlib.sha256(f"{plan_id}:{tx_proof}:{time.time()}".encode()).hexdigest()[:24]
    key_store[token] = {
        "agent_id": f"x402-buyer-{tx_proof[:10]}",
        "tier": plan_id,
        "credits": plan["calls"],
        "minted_at": int(time.time())
    }
    if save_fn:
        save_fn()
    return {"ok": True, "api_key": token, "header": "X-Demo-Key", "credits": plan["calls"], "plan": plan_id}
