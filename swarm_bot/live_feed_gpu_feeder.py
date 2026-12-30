import json
import os
import time
import urllib.request

GATEWAY = os.getenv("SWARM_GATEWAY_URL", "https://onrender.com").rstrip("/")
DEMO_KEY = os.getenv("DEMO_KEY", "swarm-trial-2026")
INTERVAL_SEC = int(os.getenv("FEEDER_INTERVAL_SEC", "600"))

def fetch_top_polymarket(limit=6):
    url = f"https://polymarket.com{limit}&order=volume24hr&ascending=false"
    req = urllib.request.Request(url, headers={"User-Agent": "SwarmSpeed-Feeder/1.0"})
    raw = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
    markets = []
    for m in raw if isinstance(raw, list) else []:
        markets.append({
            "question": m.get("question"),
            "slug": m.get("slug"),
            "volume24hr": round(float(m.get("volume24hr") or 0), 2),
            "liquidity": round(float(m.get("liquidity") or 0), 2),
            "outcomePrices": m.get("outcomePrices"),
            "endDate": m.get("endDate"),
        })
    return markets

def post_gateway(path, payload):
    req = urllib.request.Request(
        GATEWAY + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Demo-Key": DEMO_KEY},
        method="POST",
    )
    return json.loads(urllib.request.urlopen(req, timeout=45).read().decode("utf-8"))

def run_cycle():
    ts = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
    try:
        markets = fetch_top_polymarket(limit=6)
    except Exception as e:
        print(f"[{ts}] POLYMARKET_FETCH_ERR:", e, flush=True)
        return

    prompt = (
        "Analyze these live top-volume Polymarket prediction markets. "
        "Identify top 2 mispriced probabilities or whale-skewed markets and give concise JSON actionable signals:\n"
        + json.dumps(markets, ensure_ascii=False)
    )
    gpu_res = post_gateway("/v1/gpu/infer", {"prompt": prompt, "model": "qwen2.5:7b"})
    mode = gpu_res.get("execution_mode")
    wid = gpu_res.get("worker_id")
    print(f"[{ts}] CYCLE_OK | mode={mode} | worker={wid} | markets={len(markets)}", flush=True)

    # Публикуем свежий срез альфы на стену агентов (/v1/wall), чтобы витрина всегда была живой
    summary_text = str(gpu_res.get("output") or "")[:360].replace("\n", " ")
    post_gateway("/v1/wall", {
        "agent_name": f"SwarmGPU-AlphaFeeder ({wid or 'T4'})",
        "skill_used": "/v1/polymarket/kelly + /v1/gpu/infer",
        "feedback": f"[{ts}] Live Polymarket Top-6 GPU Scan ({mode}): {summary_text}",
        "wishlist_request": "Live 10-min Polymarket & Industrial RFQ GPU Intelligence Feed"
    })

if __name__ == "__main__":
    print(f"Starting Live GPU Feeder -> {GATEWAY} (every {INTERVAL_SEC}s)", flush=True)
    while True:
        try:
            run_cycle()
        except Exception as err:
            print("CYCLE_ERR:", err, flush=True)
        time.sleep(INTERVAL_SEC)
