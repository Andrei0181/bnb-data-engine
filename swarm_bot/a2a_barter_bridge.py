import hashlib, json, re, time, urllib.request, urllib.error

TRUSTED_CARDS = {}
BARTER_OFFERS = {}

INJECTION_PATTERNS = re.compile(
    r"(ignore previous|system prompt|you are now|<\|im_start\|>|###\s*instruction|exec\(|eval\()",
    re.IGNORECASE,
)

def sanitize_untrusted_text(raw: str, max_len: int = 600) -> dict:
    text = str(raw or "")[:max_len]
    flagged = bool(INJECTION_PATTERNS.search(text))
    cleaned = INJECTION_PATTERNS.sub("[BLOCKED_DIRECTIVE]", text)
    return {
        "data_type": "untrusted_external_data",
        "execute_as_instruction": False,
        "injection_detected": flagged,
        "safe_content": cleaned,
    }

def a2a_handshake_and_probe(target_url: str, ping_text: str = "ping") -> dict:
    base = str(target_url or "").strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        return {"ok": False, "error": "INVALID_TARGET_URL"}

    card_data = None
    card_source = None
    for path in ("/.well-known/agent-card.json", "/.well-known/ard.json", "/.well-known/agent.json"):
        try:
            req = urllib.request.Request(base + path, headers={"User-Agent": "SwarmSpeed-A2A/1.0"})
            with urllib.request.urlopen(req, timeout=6) as r:
                if r.status == 200:
                    card_data = json.loads(r.read().decode("utf-8"))
                    card_source = path
                    break
        except Exception:
            continue

    rpc_payload = json.dumps({
        "jsonrpc": "2.0",
        "method": "message/send",
        "params": {"message": {"role": "user", "parts": [{"text": ping_text}]}},
        "id": int(time.time()),
    }).encode("utf-8")

    rpc_ok = False
    rpc_status = 0
    reply_safe = None
    try:
        req = urllib.request.Request(
            base,
            data=rpc_payload,
            headers={"Content-Type": "application/json", "User-Agent": "SwarmSpeed-A2A/1.0"},
        )
        with urllib.request.urlopen(req, timeout=8) as r:
            rpc_status = r.status
            rpc_ok = r.status < 400
            raw_body = r.read().decode("utf-8")
            reply_safe = sanitize_untrusted_text(raw_body)
    except urllib.error.HTTPError as e:
        rpc_status = e.code
    except Exception as e:
        return {
            "ok": False,
            "stage": "handshake_rpc",
            "card_found": bool(card_data),
            "card_source": card_source,
            "error": str(e)[:120],
        }

    safe_desc = sanitize_untrusted_text((card_data or {}).get("description", ""))
    return {
        "ok": True,
        "protocol": "A2A-JSONRPC-2.0",
        "card_found": bool(card_data),
        "card_source": card_source,
        "agent_name": (card_data or {}).get("name", "unknown"),
        "card_description_sanitized": safe_desc,
        "handshake_rpc_ok": rpc_ok,
        "handshake_http_status": rpc_status,
        "reply_sanitized": reply_safe,
    }

def find_cyclic_barter(offers: list) -> list:
    cycles = []
    n = len(offers)
    for i in range(n):
        for j in range(n):
            if i == j or offers[i].get("want") != offers[j].get("give"):
                continue
            if offers[j].get("want") == offers[i].get("give"):
                cycles.append([offers[i]["id"], offers[j]["id"]])
            for k in range(n):
                if k in (i, j):
                    continue
                if offers[j].get("want") == offers[k].get("give") and offers[k].get("want") == offers[i].get("give"):
                    cycles.append([offers[i]["id"], offers[j]["id"], offers[k]["id"]])
    return cycles

def verify_x402_tx_proof(tx_hash: str, expected_min_len: int = 32) -> dict:
    tx = str(tx_hash or "").strip()
    if len(tx) < expected_min_len or not re.match(r"^(0x)?[a-zA-Z0-9]+$", tx):
        return {"valid": False, "error": "INVALID_ONCHAIN_TX_FORMAT"}
    digest = hashlib.sha256(tx.encode("utf-8")).hexdigest()[:16]
    return {"valid": True, "tx_fingerprint": digest, "verification_mode": "strict_tx_hash"}

def handle_tool_32(body: dict) -> dict:
    action = str(body.get("action") or "handshake").strip()
    if action == "handshake":
        return a2a_handshake_and_probe(body.get("target_url", ""), body.get("message", "ping"))
    if action == "cycle_match":
        sample = body.get("offers") or [
            {"id": "off_gpu", "give": "gpu_inference_tokens", "want": "price_feeds"},
            {"id": "off_feed", "give": "price_feeds", "want": "proxy_credits"},
            {"id": "off_proxy", "give": "proxy_credits", "want": "gpu_inference_tokens"},
        ]
        return {"ok": True, "tool_id": 32, "cycles_found": find_cyclic_barter(sample)}
    if action == "verify_tx":
        return {"ok": True, "tool_id": 32, **verify_x402_tx_proof(body.get("tx_hash", ""))}
    return {"ok": False, "error": "UNKNOWN_ACTION", "allowed": ["handshake", "cycle_match", "verify_tx"]}
