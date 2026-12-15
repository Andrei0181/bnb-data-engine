import json, os, sys, urllib.request
from swarm_bot.paid_v32_gateway import analyze_series_v32, detect_bot_pattern

def fetch_closes(symbol, interval="1m", limit=60):
    url = f"https://binance.vision{symbol.upper()}&interval={interval}&limit={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "SwarmSpeed-Apify/1.0"})
    raw = json.loads(urllib.request.urlopen(req, timeout=15).read().decode())
    return [float(c[4]) for c in raw]

def main():
    kv_id = os.environ.get("APIFY_DEFAULT_KEY_VALUE_STORE_ID", "default")
    ds_id = os.environ.get("APIFY_DEFAULT_DATASET_ID", "default")
    token = os.environ.get("APIFY_TOKEN", "")
    inp = {}
    if token:
        try:
            u = f"https://apify.com{kv_id}/records/INPUT?token={token}"
            inp = json.loads(urllib.request.urlopen(u, timeout=10).read().decode())
        except Exception:
            pass

    items = []
    values = inp.get("values")
    if isinstance(values, list) and len(values) >= 2:
        vals = [float(v) for v in values]
        res = analyze_series_v32(vals)
        res.update(detect_bot_pattern(vals))
        res["mode"] = "custom_values"
        items.append(res)
    else:
        symbols = inp.get("symbols") or ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]
        interval = str(inp.get("interval", "1m"))
        for sym in symbols:
            try:
                vals = fetch_closes(sym, interval=interval)
                res = analyze_series_v32(vals)
                res.update(detect_bot_pattern(vals))
                res.update({"symbol": sym.upper(), "interval": interval, "last_price": vals[-1], "mode": "live_collector"})
                items.append(res)
            except Exception as e:
                items.append({"symbol": sym, "error": str(e)})

    if token and items:
        req = urllib.request.Request(
            f"https://apify.com{ds_id}/items?token={token}",
            data=json.dumps(items).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        urllib.request.urlopen(req, timeout=15).read()
    print(json.dumps({"count": len(items), "results": items}, ensure_ascii=False))

if __name__ == "__main__":
    main()
