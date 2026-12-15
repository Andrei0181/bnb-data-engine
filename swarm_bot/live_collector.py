import json, urllib.request
from swarm_bot.paid_v32_gateway import analyze_series_v32

def fetch_live_klines(symbol: str, interval: str = "1m", limit: int = 60) -> list[float]:
    sym = symbol.strip().upper()
    url = f"https://api.binance.com/api/v3/klines?symbol={sym}&interval={interval}&limit={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "SwarmSpeedCollector/2.1"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        rows = json.loads(resp.read().decode())
    return [float(r[4]) for r in rows if len(r) > 4]

def collect_and_analyze(symbols: list[str], interval: str = "1m", limit: int = 60) -> list[dict]:
    out = []
    for sym in symbols:
        try:
            vals = fetch_live_klines(sym, interval=interval, limit=limit)
            res = analyze_series_v32(vals)
            out.append({"symbol": sym.upper(), "interval": interval, "points": len(vals), "last_price": vals[-1], **res})
        except Exception as e:
            out.append({"symbol": sym.upper(), "error": str(e)})
    return out

if __name__ == "__main__":
    for row in collect_and_analyze(["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]):
        print(json.dumps(row, ensure_ascii=False))
