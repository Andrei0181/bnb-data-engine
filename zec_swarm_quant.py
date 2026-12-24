import json, urllib.request
from datetime import datetime, timezone

BASKET = ["ZECUSDT", "ZENUSDT", "DASHUSDT", "LTCUSDT", "BCHUSDT", "XMRUSDT"]
OKX_MAP = {
    "ZEC-USDT-SWAP": "ZECUSDT", "ZEC-USDT": "ZECUSDT",
    "ZEN-USDT-SWAP": "ZENUSDT", "ZEN-USDT": "ZENUSDT",
    "DASH-USDT-SWAP": "DASHUSDT", "DASH-USDT": "DASHUSDT",
    "LTC-USDT-SWAP": "LTCUSDT", "LTC-USDT": "LTCUSDT",
    "BCH-USDT-SWAP": "BCHUSDT", "BCH-USDT": "BCHUSDT",
    "XMR-USDT-SWAP": "XMRUSDT", "XMR-USDT": "XMRUSDT"
}
WEIGHT_SLICES = [
    {"name": "slice_momentum_alpha", "w_ret": 0.45, "w_vol": 0.25, "w_range": 0.30},
    {"name": "slice_mean_reversion", "w_ret": -0.35, "w_vol": 0.40, "w_range": 0.25},
    {"name": "slice_breakout_swarm", "w_ret": 0.50, "w_vol": 0.35, "w_range": 0.15},
]

def fetch_24h_stats():
    headers = {"User-Agent": "Mozilla/5.0"}
    out = {}
    for inst_type in ("SWAP", "SPOT"):
        try:
            url = f"https://www." + "okx" + f".com/api/v5/market/tickers?instType={inst_type}"
            raw = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15).read().decode("utf-8"))
            for row in raw.get("data", []):
                sym = OKX_MAP.get(row.get("instId", ""))
                if sym and sym not in out:
                    last_p, open_p, high_p, low_p = float(row["last"]), float(row["open24h"]), float(row["high24h"]), float(row["low24h"])
                    vol_usd = float(row.get("volCcy24h", 0)) * (1.0 if inst_type == "SPOT" else last_p)
                    chg_pct = ((last_p - open_p) / open_p * 100.0) if open_p > 0 else 0.0
                    out[sym] = {"price": last_p, "chg_pct": chg_pct, "high": high_p, "low": low_p, "vol_m": vol_usd / 1_000_000.0, "market": f"OKX-{inst_type}"}
        except Exception:
            pass
    if len(out) >= 4:
        return out
    for cat in ("linear", "spot"):
        try:
            url = f"https://api." + "bybit" + f".com/v5/market/tickers?category={cat}"
            raw = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15).read().decode("utf-8"))
            for row in raw.get("result", {}).get("list", []):
                sym = row.get("symbol", "")
                if sym in BASKET and sym not in out:
                    out[sym] = {"price": float(row["lastPrice"]), "chg_pct": float(row["price24hPcnt"]) * 100.0, "high": float(row["highPrice24h"]), "low": float(row["lowPrice24h"]), "vol_m": float(row["turnover24h"]) / 1_000_000.0, "market": f"Bybit-{cat}"}
        except Exception:
            pass
    return out

def run_swarm_quant():
    stats = fetch_24h_stats()
    features = {sym: {"price": r["price"], "chg_pct": r["chg_pct"], "rng_pct": round(((r["high"] - r["low"]) / r["low"] * 100.0) if r["low"] > 0 else 0.0, 2), "vol_m": round(r["vol_m"], 2), "market": r["market"]} for sym, r in stats.items()}
    syms = list(features.keys())
    if not syms:
        print("Нет данных с биржи")
        return
    avg_chg = sum(features[s]["chg_pct"] for s in syms) / len(syms)
    avg_rng = sum(features[s]["rng_pct"] for s in syms) / len(syms)
    avg_vol = sum(features[s]["vol_m"] for s in syms) / len(syms)
    print(f"=== ИИ-РОЙ НАРЕЗКИ ВЕСОВ: КОРЗИНА ZCASH & АНАЛОГОВ ({datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}) ===")
    ranked = []
    for s in syms:
        f = features[s]
        z_ret = (f["chg_pct"] - avg_chg) / (abs(avg_chg) + 1.0)
        z_rng = (f["rng_pct"] - avg_rng) / (avg_rng + 1.0)
        z_vol = (f["vol_m"] - avg_vol) / (avg_vol + 1.0)
        score = round(sum(sl["w_ret"] * z_ret + sl["w_vol"] * z_vol + sl["w_range"] * z_rng for sl in WEIGHT_SLICES) / len(WEIGHT_SLICES), 4)
        ranked.append((score, s, f))
    ranked.sort(reverse=True)
    for score, s, f in ranked:
        verdict = "STRONG_LONG_IMPULSE" if score > 0.15 else ("ACCUMULATE_OR_PAIR_LONG" if score > 0 else "HEDGE_OR_SHORT_LEG")
        print(f"  • {s:<8} [{f['market']:<10}] | Цена: ${f['price']:<8} | 24ч: {f['chg_pct']:+6.2f}% | Размах: {f['rng_pct']:5.2f}% | Объём: ${f['vol_m']:6.1f}M | SwarmScore: {score:+7.4f} -> {verdict}")

if __name__ == "__main__":
    run_swarm_quant()
