import os, json, math, time, hashlib, urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ESCROW_ADDRESS = os.environ.get("ESCROW_ADDRESS", "0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085")
BSC_RPC_URL = os.environ.get("BSC_RPC_URL", "https://bnbchain.org")
DEMO_KEY = os.environ.get("DEMO_KEY", "swarm-trial-2026")
RAPIDAPI_SECRET = os.environ.get("RAPIDAPI_PROXY_SECRET", "")
VERIFIED_TX = set()

class AnchoredWindowOLS:
    """engine_v32: O(1) потоковая скользящая регрессия с якорной стабилизацией."""
    def __init__(self, m_window=300, beta_floor=0.005, resync_period=5000):
        self.m = m_window
        self.beta_floor = beta_floor
        self.resync_period = resync_period
        self.dx = deque(); self.dy = deque()
        self.x0 = self.y0 = None
        self.Sx = self.Sy = self.Sxx = self.Syy = self.Sxy = 0.0
        self.alpha = self.beta = self.sigma = None
        self.invalid = False
        self.degen_count = 0
        self._since = 0

    def _reanchor(self):
        n = len(self.dx)
        if n:
            sx, sy = sum(self.dx) / n, sum(self.dy) / n
            self.dx = deque(v - sx for v in self.dx)
            self.dy = deque(v - sy for v in self.dy)
            self.x0 += sx; self.y0 += sy
        self.Sx = sum(self.dx); self.Sy = sum(self.dy)
        self.Sxx = sum(v * v for v in self.dx); self.Syy = sum(v * v for v in self.dy)
        self.Sxy = sum(a * b for a, b in zip(self.dx, self.dy))
        self._since = 0

    def update(self, x: float, y: float, x_tick: float = 1e-10):
        if self.x0 is None:
            self.x0, self.y0 = x, y
        sx, sy = x - self.x0, y - self.y0
        self.dx.append(sx); self.dy.append(sy)
        self.Sx += sx; self.Sy += sy
        self.Sxx += sx * sx; self.Syy += sy * sy; self.Sxy += sx * sy
        if len(self.dx) > self.m:
            ox = self.dx.popleft(); oy = self.dy.popleft()
            self.Sx -= ox; self.Sy -= oy
            self.Sxx -= ox * ox; self.Syy -= oy * oy; self.Sxy -= ox * oy
        n = len(self.dx)
        self._since += 1
        if self._since >= self.resync_period:
            self._reanchor()
        if n < 4:
            return False
        sxx = self.Sxx - self.Sx * self.Sx / n
        syy = self.Syy - self.Sy * self.Sy / n
        sxy = self.Sxy - self.Sx * self.Sy / n
        if sxx < x_tick * x_tick * n:
            self.degen_count += 1
            self.invalid = True
            return False
        b = sxy / sxx
        sse = max(syy - b * b * sxx, 0.0)
        self.beta = b
        self.alpha = (self.y0 + self.Sy / n) - b * (self.x0 + self.Sx / n)
        self.sigma = math.sqrt(max(sse / max(n - 2, 1), 1e-12))
        self.invalid = False
        return True

SOL_RECEIVER = "7B7vyaugD9XaNnkNr7z7ANAExXK2r1s8eW6c2syHcx3i"
SOL_RPC_URL = "https://api." + "devnet." + "solana" + ".com"

def verify_solana_tx(sig: str) -> bool:
    if not sig or len(sig) < 64 or sig.startswith("0x"): return False
    if sig in VERIFIED_TX: return True
    payload = json.dumps({"jsonrpc":"2.0","id":1,"method":"getTransaction","params":[sig,{"encoding":"jsonParsed","maxSupportedTransactionVersion":0}]}).encode()
    req = urllib.request.Request(SOL_RPC_URL, data=payload, headers={"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            res = json.loads(resp.read().decode()).get("result")
            if res and res.get("meta", {}).get("err") is None:
                keys = [k.get("pubkey","") if isinstance(k,dict) else k for k in res.get("transaction",{}).get("message",{}).get("accountKeys",[])]
                if SOL_RECEIVER in keys:
                    VERIFIED_TX.add(sig)
                    return True
    except Exception:
        return False
    return False

def verify_bnb_escrow_tx(tx_hash: str) -> bool:
    """Проверяет подтверждённую транзакцию оплаты на адрес DisputeEscrow в BNB Chain."""
    if not tx_hash or not tx_hash.startswith("0x") or len(tx_hash) != 66:
        return False
    if tx_hash in VERIFIED_TX:
        return True
    payload = json.dumps({"jsonrpc": "2.0", "method": "eth_getTransactionReceipt", "params": [tx_hash], "id": 1}).encode()
    req = urllib.request.Request(BSC_RPC_URL, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            res = json.loads(resp.read().decode()).get("result")
            if res and res.get("status") == "0x1" and (res.get("to") or "").lower() == ESCROW_ADDRESS.lower():
                VERIFIED_TX.add(tx_hash)
                return True
    except Exception:
        return False
    return False

def analyze_series_v32(values: list[float]) -> dict:
    t0 = time.perf_counter()
    windows = [15, 45, 90, 180, 360, 720, 1440, 4800]
    swarm = [AnchoredWindowOLS(m_window=w) for w in windows]
    changes = [values[i] - values[i - 1] for i in range(1, len(values))]
    for i in range(1, len(changes)):
        for eng in swarm:
            eng.update(changes[i - 1], changes[i])

    last_x = changes[-1] if changes else 0.0
    mus, sigmas, weights, valid_w = [], [], [], []
    degen_total = sum(e.degen_count for e in swarm)
    for w_len, eng in zip(windows, swarm):
        if not eng.invalid and eng.alpha is not None and eng.sigma is not None:
            mus.append(eng.alpha + eng.beta * last_x)
            sigmas.append(eng.sigma)
            weights.append(1.0 / (eng.sigma ** 2 + 1e-10))
            valid_w.append(w_len)

    if mus:
        w_sum = sum(weights)
        norm_w = [w / w_sum for w in weights]
        mu_bar = sum(w * m for w, m in zip(norm_w, mus))
        sig_bar = math.sqrt(sum(w * (s * s + (m - mu_bar) ** 2) for w, m, s in zip(norm_w, mus, sigmas)))
        short_w = sum(w for w, wl in zip(norm_w, valid_w) if wl <= 180) + 1e-9
        long_w = sum(w for w, wl in zip(norm_w, valid_w) if wl >= 720)
        storm_ratio = round(long_w / short_w, 3)
    else:
        mu_bar = sum(changes[-10:]) / max(len(changes[-10:]), 1)
        sig_bar = 1e-6
        storm_ratio = 1.0

    # POPCNT битовая сигнатура последних 32 импульсов
    bits = sum((1 << i) for i, c in enumerate(changes[-32:]) if c > 0)
    popcnt_active = bin(bits).count("1")
    organic_score = max(0, min(100, int(100 - degen_total * 4 - abs(popcnt_active - 16) * 2)))
    latency_ms = round((time.perf_counter() - t0) * 1000, 3)

    result = {
        "engine": "SwarmV32 + POPCNT + 48-Plot Regime",
        "escrow_contract": ESCROW_ADDRESS,
        "latency_ms": latency_ms,
        "forecast_delta": round(mu_bar, 6),
        "volatility_sigma": round(sig_bar, 6),
        "storm_ratio": storm_ratio,
        "regime": "STORM_EXPANSION" if (storm_ratio > 2.5 or abs(mu_bar) / (sig_bar + 1e-6) > 3.0) else "NORMAL_FLOW",
        "popcnt_bullish_bits": f"{popcnt_active}/32",
        "organic_trust_score": organic_score,
        "is_bot_pattern": organic_score < 20,
    }
    result["sha256_attestation"] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
    return result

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
            out.append({"symbol": str(sym).upper(), "interval": interval, "points": len(vals), "last_price": vals[-1], **res})
        except Exception as e:
            out.append({"symbol": str(sym).upper(), "error": str(e)})
    return out

class PaidGatewayHandler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict):
        raw = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, file_rel: str):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        fpath = os.path.join(base_dir, file_rel)
        raw = open(fpath, "rb").read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/mcp":
            return self._send_html("web/mcp.html")
        if self.path in ("/", "/index.html"):
            return self._send_html("web/index.html")
        self._send(200, {
            "service": "BNB SwarmSpeed Data Gateway (v32 + POPCNT)",
            "escrow_contract": ESCROW_ADDRESS,
            "network": "BNB Smart Chain (EVM)",
            "pricing": "0.001 BNB per batch via DisputeEscrow or X-Demo-Key header",
            "endpoints": ["POST /v1/analyze"]
        })

    def do_POST(self):
        if self.path not in ("/v1/analyze", "/v1/collect"):
            return self._send(404, {"error": "Use POST /v1/analyze"})
        tx_hash = self.headers.get("X-BNB-Escrow-Tx", "")
        demo_key = self.headers.get("X-Demo-Key", "")
        rapid_secret = self.headers.get("X-RapidAPI-Proxy-Secret", "").strip()
        is_rapid_paid = bool(RAPIDAPI_SECRET and rapid_secret == RAPIDAPI_SECRET)
        if demo_key != DEMO_KEY and not is_rapid_paid and not (verify_bnb_escrow_tx(tx_hash) or verify_solana_tx(tx_hash)):
            return self._send(402, {
                "error": "Payment Required",
                "escrow_address": ESCROW_ADDRESS, "solana_receiver": SOL_RECEIVER,
                "required_header": "X-BNB-Escrow-Tx: <confirmed_tx_hash_to_escrow>",
                "trial_hint": "Pass X-Demo-Key: swarm-trial-2026 for free sandbox test"
            })
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/v1/collect":
            syms = data.get("symbols") or ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT"]
            iv = str(data.get("interval", "1m"))
            items = []
            for sym in syms:
                try:
                    v = fetch_live_klines(sym, interval=iv, limit=60)
                    items.append({"symbol": str(sym).upper(), "interval": iv, "points": len(v), "last_price": v[-1], **analyze_series_v32(v)})
                except Exception as exc:
                    items.append({"symbol": str(sym).upper(), "error": str(exc)})
            res = {"engine": "SwarmV32 Live Collector", "count": len(items), "results": items, "payment_receipt": {"mode": "ONCHAIN_ESCROW" if tx_hash else "SANDBOX_TRIAL", "tx_hash": tx_hash or None}}
            b64_resp = base64.b64encode(json.dumps(res["payment_receipt"]).encode()).decode()
            return self._send(200, res, extra_headers={"PAYMENT-RESPONSE": b64_resp})
        vals = [float(v) for v in data.get("values", [])]
        if len(vals) < 6:
            return self._send(400, {"error": "Provide at least 6 numeric points in 'values'"})
        self._send(200, analyze_series_v32(vals))

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8088))
    print(f"Starting BNB SwarmSpeed Paid Gateway on 0.0.0.0:{port} | Escrow: {ESCROW_ADDRESS}")
    ThreadingHTTPServer(("0.0.0.0", port), PaidGatewayHandler).serve_forever()
