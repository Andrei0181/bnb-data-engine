import os, json
from swarm_bot.paid_v32_gateway import analyze_series_v32

def main():
    kv_dir = os.environ.get("APIFY_DEFAULT_KEY_VALUE_STORE_ID", "default")
    storage_root = os.environ.get("APIFY_LOCAL_STORAGE_DIR", "./storage")
    in_path = os.path.join(storage_root, "key_value_stores", kv_dir, "INPUT.json")
    ds_dir = os.path.join(storage_root, "datasets", os.environ.get("APIFY_DEFAULT_DATASET_ID", "default"))
    os.makedirs(ds_dir, exist_ok=True)

    if os.path.exists(in_path):
        payload = json.load(open(in_path))
    else:
        payload = {"streams": [{"name": "Demo_Storm", "values": [100, 102, 105.5, 111, 120, 134, 155, 185, 225, 280]}]}

    streams = payload.get("streams", [])
    for idx, item in enumerate(streams, 1):
        name = item.get("name", f"stream_{idx}")
        vals = [float(v) for v in item.get("values", [])]
        if len(vals) < 6:
            row = {"stream_name": name, "error": "Minimum 6 numeric points required"}
        else:
            res = analyze_series_v32(vals)
            row = {"stream_name": name, **res}
        out_file = os.path.join(ds_dir, f"{idx:09d}.json")
        json.dump(row, open(out_file, "w"), ensure_ascii=False, indent=2)
        print(f"[{idx}/{len(streams)}] {name} -> regime={row.get('regime')} | trust={row.get('organic_trust_score')}% | bot={row.get('is_bot_pattern')}")

if __name__ == "__main__":
    main()
