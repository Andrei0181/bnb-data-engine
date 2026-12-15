import json, urllib.request

def fetch_live_klines(symbol: str, interval: str = "1m", limit: int = 60) -> list[float]:
    sym = symbol.strip().upper()
    url = f"https://data-api.binance.vision/api/v3/klines?symbol={sym}&interval={interval}&limit={limit}"
    req = urllib.request.Request(url, headers={"User-Agent": "SwarmSpeedCollector/2.1"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        rows = json.loads(resp.read().decode())
    return [float(r[4]) for r in rows if len(r) > 4]
