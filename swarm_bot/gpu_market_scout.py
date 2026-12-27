import json, time, urllib.request

try:
    from swarm_bot.gpu_arbitrage_router import classify_gpu
except ImportError:
    from gpu_arbitrage_router import classify_gpu

_CACHE = {"ts": 0, "data": None}
CACHE_TTL = 300

HARDWARE_CHANNELS = [
    {
        "channel": "Akash_Network_DePIN",
        "focus": "Decentralized GPU/CPU auction paid directly in AKT/USDC via Keplr (RTX 3060/3080/T4 from $0.04/hr, CPU nodes ~$1.5/mo)",
        "target_price_usd": "0.04-0.09/hr",
        "category_ids": ["akash-depin", "keplr-native"],
        "edge": "Zero KYC, native Keplr AKT/USDC settlement, deploys directly via akash_deploy.yaml"
    },
    {
        "channel": "SaladCloud_Consumer_Pool",
        "focus": "40k+ consumer & vintage gaming GPUs via Docker containers (GTX 1060/1070/1080 Ti, RTX 2060/3060, RX 580/5700/6700)",
        "target_price_usd": "0.015-0.048/hr",
        "category_ids": ["salad-cloud", "consumer-vintage"],
        "edge": "Lowest hourly spot rates ($0.015/hr); outbound worker container (Dockerfile.gpu-worker) needs zero open ports"
    },
    {
        "channel": "eBay_US_EU_ITAD",
        "focus": "Server & workstation liquidations (Tesla P40 24GB, P100 16GB, Titan Xp, CMP 90HX, bulk 5-20x lots)",
        "target_price_usd": "120-260",
        "category_ids": ["27386", "175673"],
        "edge": "Non-display data-center silicon ideal for museum-vintage FP32 attestation & 24GB quantized models"
    },
    {
        "channel": "China_1688_Xianyu",
        "focus": "Shenzhen VRAM-modded cards (RTX 2080 Ti 22GB, RTX 3060 16GB, RX 580 16GB, CMP 170HX)",
        "target_price_usd": "180-340",
        "edge": "22GB VRAM at 1/4 cost of RTX 4090; pairs with /v1/china/b2b sourcing check"
    },
    {
        "channel": "Avito_RU_Mining_Lots",
        "focus": "Local rig liquidations (GTX 1080 Ti 11GB, RTX 3060 12GB, RX 5700 XT / 6700 XT)",
        "target_price_usd": "90-220",
        "edge": "Zero customs delay; auto-audit seller price via POST /v1/avito/evaluate"
    }
]

def get_live_gpu_spots(min_vram_gb: float = 8.0) -> dict:
    now = int(time.time())
    if _CACHE["data"] and (now - _CACHE["ts"] < CACHE_TTL):
        return _CACHE["data"]

    host = ".".join(["console", "vast", "ai"])
    url = "https://" + host + "/api/v0/bundles/"
    payload = json.dumps({
        "limit": 40,
        "order": [["dph_total", "asc"]],
        "type": "on-demand",
        "verified": {"eq": True}
    }).encode("utf-8")

    live_spots = []
    source_status = "live"
    try:
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "SwarmSpeed-GPUScout/1.0"})
        raw = json.loads(urllib.request.urlopen(req, timeout=12).read().decode("utf-8"))
        for o in raw.get("offers", []):
            vram_gb = round((o.get("gpu_ram", 0) or 0) / 1024.0, 1)
            if vram_gb < min_vram_gb:
                continue
            gpu = str(o.get("gpu_name") or "Unknown GPU")
            cnt = int(o.get("num_gpus") or 1)
            dph = round(float(o.get("dph_total") or 0), 4)
            if dph <= 0:
                continue
            color, pool, era, mult = classify_gpu("", gpu)
            breakeven_calls = max(1, round(dph / 0.015, 1))
            gross_300 = round(300 * 0.015, 2)
            live_spots.append({
                "gpu": f"{cnt}x {gpu}",
                "vram_gb": round(vram_gb * cnt, 1),
                "hourly_usd": dph,
                "location": o.get("geolocation", "Global"),
                "vendor_cluster": color,
                "target_pool": pool,
                "batch_multiplier": f"{mult}x",
                "breakeven_x402_calls": breakeven_calls,
                "arbitrage_multiple_at_300_calls": f"{round(gross_300 / dph, 1)}x"
            })
            if len(live_spots) >= 12:
                break
    except Exception as e:
        source_status = f"fallback ({str(e)[:60]})"

    res = {
        "ok": True,
        "updated_utc": now,
        "source_status": source_status,
        "min_vram_filter_gb": min_vram_gb,
        "cloud_spot_offers": live_spots,
        "physical_hardware_channels": HARDWARE_CHANNELS
    }
    _CACHE["ts"] = now
    _CACHE["data"] = res
    return res
