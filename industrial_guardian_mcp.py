import json, struct

def evaluate_trading_guardian(entry_price: float, current_price: float, side: str = "LONG", leverage: float = 1.0, max_drawdown_pct: float = 5.0, margin_ratio: float = 0.25) -> dict:
    s = side.strip().upper()
    pnl_pct = ((current_price - entry_price) / max(entry_price, 1e-9)) * 100.0 * (1.0 if s == "LONG" else -1.0)
    leveraged_pnl_pct = pnl_pct * max(1.0, leverage)
    liq_distance_pct = max(0.0, (100.0 / max(1.0, leverage)) + pnl_pct)
    kill_switch = (leveraged_pnl_pct <= -abs(max_drawdown_pct)) or (margin_ratio >= 0.80) or (liq_distance_pct < 2.0)
    action = "EMERGENCY_CLOSE_POSITION" if kill_switch else ("REDUCE_LEVERAGE_WARN" if leveraged_pnl_pct <= -abs(max_drawdown_pct) * 0.65 else "HOLD_SAFE")
    return {"ok": True, "side": s, "leveraged_pnl_pct": round(leveraged_pnl_pct, 2), "liq_distance_pct": round(liq_distance_pct, 2), "kill_switch_triggered": kill_switch, "verdict": action}

def decode_modbus_telemetry(registers: list, scale: float = 0.1, unit: str = "C", min_safe: float = -20.0, max_safe: float = 85.0) -> dict:
    vals = []
    for reg in registers:
        raw = int(reg) & 0xFFFF
        signed = raw - 65536 if raw >= 32768 else raw
        vals.append(round(signed * scale, 3))
    out_of_bounds = [v for v in vals if not (min_safe <= v <= max_safe)]
    verdict = "ALARM_OUT_OF_RANGE" if out_of_bounds else ("EMPTY_REGISTERS" if not vals else "NOMINAL_TELEMETRY")
    return {"ok": True, "protocol": "MODBUS_RTU_TCP", "unit": unit, "decoded_values": vals, "anomalies": out_of_bounds, "verdict": verdict}

if __name__ == "__main__":
    print(json.dumps(evaluate_trading_guardian(100.0, 96.5, "LONG", 3.0, 8.0, 0.45), ensure_ascii=False))
    print(json.dumps(decode_modbus_telemetry([245, 65486, 910], 0.1, "C", -20.0, 85.0), ensure_ascii=False))
