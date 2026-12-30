import json
import math
import time
import urllib.request
from datetime import datetime, timezone

EQUITY_ASSETS = {"SP500", "NVDAX", "TSLAX", "AAPLX", "GOOGLX", "SPCX"}
_CHARGE_BY_ASSET = {}

def _median(vals):
    s = sorted(vals)
    n = len(s)
    if n == 0:
        return 0.0
    mid = n // 2
    return s[mid] if n % 2 == 1 else 0.5 * (s[mid - 1] + s[mid])

def _std(vals):
    n = len(vals)
    if n == 0:
        return 1e-6
    m = sum(vals) / n
    return math.sqrt(sum((x - m) ** 2 for x in vals) / n)

def _robust_vol(arr):
    if len(arr) < 4:
        return _std(arr) if len(arr) > 0 else 1e-6
    med = _median(arr)
    mad = _median([abs(x - med) for x in arr]) * 1.4826
    std = _std(arr)
    return 0.72 * mad + 0.28 * std if mad > 1e-12 else std

def _ewma_vol(arr, lam=0.93):
    if len(arr) < 4:
        return _robust_vol(arr)
    n = len(arr)
    weights = [lam ** (n - 1 - i) for i in range(n)]
    w_sum = sum(weights)
    return math.sqrt(sum((w / w_sum) * (x ** 2) for w, x in zip(weights, arr)))

def _fetch_okx_candles(symbol="BTC-USDT-SWAP", limit=288):
    inst = symbol if "-" in symbol else f"{symbol.upper()}-USDT-SWAP"
    url = "https://www." + "okx" + f".com/api/v5/market/candles?instId={inst}&bar=5m&limit={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = json.loads(urllib.request.urlopen(req, timeout=8).read().decode("utf-8"))
    rows = raw.get("data", [])
    # OKX возвращает от новых к старым: [ts_ms, o, h, l, c, ...]
    pts = [(int(r[0]) // 1000, float(r[4])) for r in reversed(rows) if len(r) >= 5]
    return pts

def predict_crps_v10(asset="BTC", prices_series=None, horizon=3600, step=300):
    asset_u = str(asset or "BTC").upper().strip()
    if prices_series and len(prices_series) >= 24:
        now_ts = int(time.time())
        price_points = [(now_ts - (len(prices_series) - 1 - i) * 300, float(p)) for i, p in enumerate(prices_series)]
    else:
        try:
            price_points = _fetch_okx_candles(asset_u, limit=288)
        except Exception as e:
            return {"ok": False, "model": "BerkeleySupercapTrackerV10", "asset": asset_u, "error": str(e)}

    if not price_points or len(price_points) < 24:
        return {"ok": False, "model": "BerkeleySupercapTrackerV10", "asset": asset_u, "error": "insufficient_candles"}

    past_times, past_prices = zip(*price_points)
    prices = [max(float(p), 1e-8) for p in past_prices]
    last_price = prices[-1]
    log_ret = [math.log(prices[i] / prices[i - 1]) for i in range(1, len(prices))]
    if len(log_ret) < 12:
        return {"ok": False, "model": "BerkeleySupercapTrackerV10", "asset": asset_u, "error": "short_returns"}

    current_time = datetime.fromtimestamp(past_times[-1], tz=timezone.utc)
    weekday = current_time.weekday()
    hour_utc = current_time.hour

    v_ewma = _ewma_vol(log_ret[-144:], lam=0.93)
    v_1h = _robust_vol(log_ret[-12:])
    v_6h = _robust_vol(log_ret[-72:]) if len(log_ret) >= 72 else v_1h
    v_24h = _robust_vol(log_ret[-288:]) if len(log_ret) >= 288 else v_6h
    v_7d = _robust_vol(log_ret)

    storm_ratio = v_1h / max(v_24h, 1e-8)
    shock_z = abs(log_ret[-1]) / max(v_ewma, 1e-8)
    q = _CHARGE_BY_ASSET.get(asset_u, 0.0)
    if storm_ratio > 1.25 or shock_z > 1.95:
        q = min(1.0, q + 0.38 * storm_ratio + 0.16 * shock_z)
    else:
        q = max(0.0, q * 0.85)

    burst_active = q >= 0.78
    if burst_active:
        q = 0.0
    _CHARGE_BY_ASSET[asset_u] = q

    sigma_log_now = 0.38 * v_ewma + 0.25 * v_1h + 0.18 * v_6h + 0.11 * v_24h + 0.08 * v_7d
    if sigma_log_now <= 1e-12:
        sigma_log_now = max(v_7d, 1e-6)

    session_mult = 1.0
    if asset_u in EQUITY_ASSETS:
        session_mult = 0.14 if weekday >= 5 else (1.16 if 13 <= hour_utc <= 20 else 0.48)
    elif asset_u == "WTIOIL":
        session_mult = 0.18 if weekday >= 5 else (1.12 if 12 <= hour_utc <= 19 else 0.78)
    elif asset_u == "XAUT":
        session_mult = 0.22 if weekday >= 5 else (1.14 if 12 <= hour_utc <= 18 else 0.82)
    else:
        if weekday >= 5:
            session_mult = 0.85
        elif 13 <= hour_utc <= 18:
            session_mult = 1.10
        elif 1 <= hour_utc <= 6:
            session_mult = 0.88

    recent_3 = sum(log_ret[-3:])
    reversion_drift = -0.14 * recent_3 if abs(recent_3) > 2.2 * v_ewma else 0.0

    ratio = float(step) / 300.0
    sqrt_ratio = math.sqrt(ratio)
    num_segments = max(1, int(horizon) // int(step))

    spec = [("norm", 0.30, 0.52), ("t_5", 0.45, 0.96), ("t_35", 0.25, 1.58)] if burst_active else [("norm", 0.62, 0.46), ("t_5", 0.28, 0.86), ("t_35", 0.10, 1.42)]

    distributions = []
    for k in range(1, num_segments + 1):
        decay = math.exp(-0.06 * (k - 1) * ratio)
        burst_boost = (1.0 + 0.16 * math.exp(-0.24 * (k - 1))) if burst_active else 1.0
        sigma_log_k = (decay * sigma_log_now + (1.0 - decay) * v_7d) * session_mult * burst_boost
        sigma_price_k = max(last_price * sigma_log_k * sqrt_ratio, 1e-7)

        rev_k = reversion_drift * (1.0 - math.exp(-0.35 * k * ratio))
        var_k = (sigma_log_k ** 2) * ratio * float(k)
        loc_shift = last_price * (math.exp(-0.5 * var_k + rev_k) - 1.0)

        comps = []
        for kind, w, sm in spec:
            scale_val = max(sigma_price_k * sm, 1e-7)
            dist_name = "norm" if kind == "norm" else "t"
            params = {"loc": round(loc_shift, 6), "scale": round(scale_val, 6)}
            if kind != "norm":
                params["df"] = 5.0 if kind == "t_5" else 3.5
            comps.append({"density": {"type": "builtin", "name": dist_name, "params": params}, "weight": w})
        distributions.append({"step": k * int(step), "type": "mixture", "components": comps})

    return {
        "ok": True,
        "model": "BerkeleySupercapTrackerV10-CRPS",
        "crunchdao_competition": "synth-v10-crps (#25612)",
        "asset": asset_u,
        "last_price": last_price,
        "storm_ratio": round(storm_ratio, 4),
        "shock_z": round(shock_z, 4),
        "supercap_charge": round(q, 4),
        "burst_active": burst_active,
        "session_mult": session_mult,
        "sigma_log_now": round(sigma_log_now, 6),
        "horizon_sec": int(horizon),
        "step_sec": int(step),
        "distributions_count": len(distributions),
        "first_step_mixture": distributions[0],
        "final_step_mixture": distributions[-1],
    }


def _dod_4bit_quant_dequant_list(vec, block_size=8):
    n = len(vec)
    if n == 0:
        return []
    pad = (block_size - (n % block_size)) % block_size
    v_pad = list(vec) + [0.0] * pad
    out = []
    for i in range(0, len(v_pad), block_size):
        blk = v_pad[i:i + block_size]
        mn, mx = min(blk), max(blk)
        sc = (mx - mn) / 15.0 if (mx - mn) > 1e-12 else 1.0
        for x in blk:
            q = max(0, min(15, round((x - mn) / sc)))
            out.append(round(q * sc + mn, 6))
    return out[:n]

def capacitor_v14_basket_score(ranked_items):
    """Лёгкий адаптер архитектуры crunch_v14_capacitor (DOD 4-bit + билинейный апскейлинг + L1-ячейка)."""
    if not ranked_items:
        return {"ok": False, "engine": "CrunchV14-DOD4Bit-Capacitor", "reason": "empty_basket"}
    raw_scores = [float(x.get("swarm_score", 0.0)) for x in ranked_items]
    dod_scores = _dod_4bit_quant_dequant_list(raw_scores, block_size=4)
    # 12-битный горячий ключ по знакам топ-активов корзины (аналог 4096-ячеечного конденсатора)
    hk = 0
    for idx, s in enumerate(raw_scores[:12]):
        if s > 0:
            hk |= (1 << idx)
    enriched = []
    for item, d_sc in zip(ranked_items, dod_scores):
        chg = float(item.get("chg_pct", 0.0))
        rng = float(item.get("rng_pct", 0.0))
        bilin = math.tanh((chg * rng) / 25.0)
        cap_alpha = round(0.75 * d_sc + 0.25 * bilin, 4)
        enriched.append({
            "symbol": item.get("symbol"),
            "dod_4bit_score": d_sc,
            "bilinear_interaction": round(bilin, 4),
            "v14_capacitor_alpha": cap_alpha,
        })
    enriched.sort(key=lambda x: x["v14_capacitor_alpha"], reverse=True)
    return {
        "ok": True,
        "engine": "CrunchV14-DOD4Bit-Capacitor",
        "hotkey_cell_4096": hk,
        "quantization": "DOD_4BIT_BLOCK_DEQUANT",
        "top_signal": enriched[0] if enriched else None,
        "ranked_v14": enriched,
    }
