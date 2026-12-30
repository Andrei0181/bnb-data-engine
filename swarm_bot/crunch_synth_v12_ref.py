from datetime import datetime, timezone
import numpy as np
from crunch_synth import TrackerBase

EQUITY_ASSETS = {"SP500", "NVDAX", "TSLAX", "AAPLX", "GOOGLX", "SPCX"}

def _robust_vol(arr: np.ndarray) -> float:
    if len(arr) < 4:
        return float(np.std(arr)) if len(arr) > 0 else 1e-6
    med = float(np.median(arr))
    mad = float(np.median(np.abs(arr - med))) * 1.4826
    std = float(np.std(arr))
    return 0.55 * mad + 0.45 * std if mad > 1e-12 else std

def _ewma_vol(arr: np.ndarray, lam: float = 0.94) -> float:
    if len(arr) < 4:
        return _robust_vol(arr)
    sq = arr ** 2
    w = np.power(lam, np.arange(len(sq) - 1, -1, -1, dtype=np.float64))
    w /= np.sum(w)
    return float(np.sqrt(np.sum(w * sq)))

class BerkeleySupercapTrackerV12(TrackerBase):
    """CRPS-calibrated incremental volatility tracker (V12) for CrunchDAO Synth."""

    def __init__(self):
        super().__init__()
        self.charge_by_asset = {}

    def predict(self, asset: str, horizon: int, step: int):
        resolution = 300
        price_points = self.prices.get_prices(asset, days=7, resolution=resolution)
        if not price_points or len(price_points) < 24:
            return []
        past_times, past_prices = zip(*price_points)
        prices = np.maximum(np.asarray(past_prices, dtype=np.float64), 1e-8)
        last_price = float(prices[-1])

        log_ret = np.diff(np.log(prices))
        if len(log_ret) < 12:
            return []

        current_time = datetime.fromtimestamp(past_times[-1], tz=timezone.utc)
        weekday = current_time.weekday()
        hour_utc = current_time.hour

        # Многомасштабная оценка волатильности (5m resolution)
        v_ewma = _ewma_vol(log_ret[-144:], lam=0.94)
        v_1h   = _robust_vol(log_ret[-12:])
        v_6h   = _robust_vol(log_ret[-72:]) if len(log_ret) >= 72 else v_1h
        v_24h  = _robust_vol(log_ret[-288:]) if len(log_ret) >= 288 else v_6h
        v_7d   = _robust_vol(log_ret)

        # Суперконденсаторный детектор локального всплеска волатильности
        storm_ratio = v_1h / max(v_24h, 1e-8)
        shock_z = abs(float(log_ret[-1])) / max(v_ewma, 1e-8)
        q = self.charge_by_asset.get(asset, 0.0)
        if storm_ratio > 1.30 or shock_z > 2.10:
            q = min(1.0, q + 0.35 * storm_ratio + 0.15 * shock_z)
        else:
            q = max(0.0, q * 0.85)

        burst_active = q >= 0.80
        if burst_active:
            q = 0.0
        self.charge_by_asset[asset] = q

        sigma_log_now = 0.35 * v_ewma + 0.25 * v_1h + 0.20 * v_6h + 0.12 * v_24h + 0.08 * v_7d
        if sigma_log_now <= 1e-12:
            sigma_log_now = max(v_7d, 1e-6)

        # Профиль торговых сессий (учитывает закрытие бирж для акций/нефти/золота в выходные)
        session_mult = 1.0
        if asset in EQUITY_ASSETS:
            if weekday >= 5:
                session_mult = 0.22
            elif 13 <= hour_utc <= 20:
                session_mult = 1.15
            else:
                session_mult = 0.55
        elif asset == "WTIOIL":
            session_mult = 0.28 if weekday >= 5 else (1.12 if 12 <= hour_utc <= 19 else 0.78)
        elif asset == "XAUT":
            session_mult = 0.32 if weekday >= 5 else (1.10 if 12 <= hour_utc <= 18 else 0.82)
        else:
            if weekday >= 5:
                session_mult = 0.90
            elif 13 <= hour_utc <= 18:
                session_mult = 1.06
            elif 1 <= hour_utc <= 6:
                session_mult = 0.92

        # Инкрементальный масштаб шага (step / resolution), БЕЗ раздувания на sqrt(k)!
        ratio = float(step) / float(resolution)
        sqrt_ratio = float(np.sqrt(ratio))
        num_segments = max(1, horizon // step)

        # Сбалансированная CRPS-смесь с единичной эффективной дисперсией
        if burst_active:
            spec = [
                ("norm", {"loc": 0.0}, 0.35, 0.72),
                ("t",    {"df": 5.0, "loc": 0.0}, 0.45, 1.08),
                ("t",    {"df": 3.5, "loc": 0.0}, 0.20, 1.65),
            ]
        else:
            spec = [
                ("norm", {"loc": 0.0}, 0.52, 0.68),
                ("t",    {"df": 5.0, "loc": 0.0}, 0.34, 1.02),
                ("t",    {"df": 3.5, "loc": 0.0}, 0.14, 1.55),
            ]

        distributions = []
        for k in range(1, num_segments + 1):
            decay = float(np.exp(-0.045 * (k - 1) * ratio))
            burst_boost = (1.0 + 0.14 * float(np.exp(-0.25 * (k - 1)))) if burst_active else 1.0
            sigma_log_k = (decay * sigma_log_now + (1.0 - decay) * v_7d) * session_mult * burst_boost
            sigma_price_k = max(last_price * sigma_log_k * sqrt_ratio, 1e-7)

            comps = []
            for dist_name, base_params, w, sm in spec:
                params = dict(base_params)
                params["scale"] = float(max(sigma_price_k * sm, 1e-7))
                comps.append({
                    "density": {
                        "type": "builtin",
                        "name": dist_name,
                        "params": params,
                    },
                    "weight": w,
                })
            distributions.append({"step": k * step, "type": "mixture", "components": comps})
        return distributions
