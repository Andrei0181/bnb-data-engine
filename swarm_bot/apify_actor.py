import os, json
from swarm_bot.paid_v32_gateway import analyze_series_v32
from swarm_bot.live_collector import collect_and_analyze

def main():
    kv_dir = os.environ.get("APIFY_DEFAULT_KEY_VALUE_STORE_ID", "default")
    storage_root = os.environ.get("APIFY_LOCAL_STORAGE_DIR", "./storage")
    in_path = os.path.join(storage_root, "key_value_stores", kv_dir, "INPUT.json")
    ds_dir = os.path.join(storage_root, "datasets", os.environ.get("APIFY_DEFAULT_DATASET_ID", "default"))
    os.makedirs(ds_dir, exist_ok=True)

    payload = json.load(open(in_path)) if os.path.exists(in_path) else {
        "symbols": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"],
        "interval": "1m",
        "streams": []
    }

    rows = []
    if payload.get("symbols"):
        rows.extend(collect_and_analyze(payload["symbols"], interval=payload.get("interval", "1m")))
    for idx, item in enumerate(payload.get("streams", []), 1):
        name = item.get("name", f"stream_{idx}")
        vals = [float(v) for v in item.get("values", [])]
        rows.append({"stream_name": name, **analyze_series_v32(vals)} if len(vals) >= 6 else {"stream_name": name, "error": "Min 6 points"})

    for i, row in enumerate(rows, 1):
        json.dump(row, open(os.path.join(ds_dir, f"{i:09d}.json"), "w"), ensure_ascii=False, indent=2)
        print(f"[{i}/{len(rows)}] {row.get('symbol') or row.get('stream_name')} -> {row.get('regime')} | trust={row.get('organic_trust_score')}%")

if __name__ == "__main__":
    main()
