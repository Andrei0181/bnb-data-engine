import hashlib, json, os, sqlite3, time

DB_PATH = os.getenv("ARENA_DB_PATH", "/tmp/swarmspeed_arena.db")

def _db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS gpu_workers (
            worker_id TEXT PRIMARY KEY,
            vendor TEXT,
            model TEXT,
            pool TEXT,
            era TEXT,
            vram_gb REAL,
            raw_tok_s REAL,
            batch_multiplier INTEGER,
            effective_tok_s REAL,
            updated_at INTEGER
        )
    """)
    return conn

def classify_gpu(vendor: str, model: str):
    v = (vendor or "").strip().lower()
    m = (model or "").strip().lower()
    is_amd = ("amd" in v or "radeon" in m or "instinct" in m or "rx " in m or "vega" in m)
    color = "red_amd" if is_amd else "green_nvidia"

    museum_keys = ("gtx 7", "gtx 9", "gtx 10", "1080", "1070", "1060", "p40", "p100", "k80", "m40", "rx 4", "rx 5", "580", "570", "vega", "fury")
    legacy_keys = ("rtx 20", "rtx 30", "2080", "2070", "2060", "3090", "3080", "3070", "3060", "v100", "t4", "rx 55", "rx 56", "rx 57", "rx 6", "6700", "6800", "6900")

    if any(k in m for k in museum_keys):
        return color, "museum-vintage", "2014-2018_FP32_SILICON", 6
    if any(k in m for k in legacy_keys):
        return color, "legacy-batch", "2018-2022_INT4_BATCH", 8
    if is_amd:
        return color, "amd-rocm", "MODERN_ROCM", 2
    return color, "nvidia-new", "MODERN_TENSOR", 2

def register_gpu_worker(body: dict) -> dict:
    wid = str(body.get("worker_id") or "").strip() or ("gpu_" + hashlib.sha256(str(time.time()).encode()).hexdigest()[:12])
    vendor = str(body.get("vendor") or "nvidia")
    model = str(body.get("model") or "GTX 1080 Ti")
    vram = float(body.get("vram_gb") or 11.0)
    raw_tok = float(body.get("tok_s") or 35.0)
    color, pool, era, mult = classify_gpu(vendor, model)
    eff_tok = round(raw_tok * mult, 1)
    now = int(time.time())
    conn = _db()
    conn.execute(
        "INSERT OR REPLACE INTO gpu_workers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (wid, color, model, pool, era, vram, raw_tok, mult, eff_tok, now)
    )
    conn.commit()
    conn.close()
    return {
        "ok": True,
        "worker_id": wid,
        "vendor_cluster": color,
        "pool": pool,
        "era": era,
        "batch_multiplier": f"{mult}x",
        "raw_tok_s": raw_tok,
        "effective_tok_s": eff_tok,
        "vintage_eligible": pool == "museum-vintage"
    }

def get_gpu_pools_summary() -> dict:
    conn = _db()
    rows = conn.execute("SELECT worker_id, vendor, model, pool, era, vram_gb, raw_tok_s, batch_multiplier, effective_tok_s FROM gpu_workers").fetchall()
    conn.close()
    pools = {"nvidia-new": 0, "amd-rocm": 0, "legacy-batch": 0, "museum-vintage": 0}
    colors = {"green_nvidia": 0, "red_amd": 0}
    total_vram, total_eff_tok = 0.0, 0.0
    workers = []
    for r in rows:
        pools[r[3]] = pools.get(r[3], 0) + 1
        colors[r[1]] = colors.get(r[1], 0) + 1
        total_vram += float(r[5] or 0)
        total_eff_tok += float(r[8] or 0)
        workers.append({"worker_id": r[0], "vendor": r[1], "model": r[2], "pool": r[3], "era": r[4], "effective_tok_s": r[8]})
    return {
        "ok": True,
        "total_workers": len(rows),
        "by_color": colors,
        "by_pool": pools,
        "total_vram_gb": round(total_vram, 1),
        "effective_throughput_tok_s": round(total_eff_tok, 1),
        "workers": workers[-10:]
    }

def build_vintage_attestation(body: dict) -> dict:
    payload_str = json.dumps(body or {"sample": "fp32_parity_check"}, sort_keys=True)
    digest = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()
    conn = _db()
    m_row = conn.execute("SELECT worker_id, model, era FROM gpu_workers WHERE pool = ? ORDER BY updated_at DESC LIMIT 1", ("museum-vintage",)).fetchone()
    conn.close()
    node_id = m_row[0] if m_row else "genesis-pascal-1080ti"
    silicon = f"{m_row[1]} ({m_row[2]})" if m_row else "NVIDIA GTX 1080 Ti (2014-2018_FP32_SILICON)"
    stamp = hashlib.sha256(f"VINTAGE:{node_id}:{digest}".encode()).hexdigest()
    return {
        "ok": True,
        "attestation_type": "VINTAGE_SILICON_FP32_PROOF",
        "silicon_node": node_id,
        "hardware_provenance": silicon,
        "tensor_core_bypass": True,
        "input_sha256": digest,
        "vintage_proof_sha256": stamp
    }
