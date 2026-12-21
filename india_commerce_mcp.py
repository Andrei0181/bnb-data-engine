import json
def evaluate_india_marketplace(platform: str, sale_price_inr: float, cogs_inr: float, gst_pct: float = 18.0, commission_pct: float = 16.0, forward_ship_inr: float = 65.0, rto_return_pct: float = 22.0) -> dict:
    rto = max(0.0, min(0.85, rto_return_pct / 100.0))
    eff_ship = forward_ship_inr + (rto / max(0.15, 1.0 - rto)) * (forward_ship_inr * 1.4)
    gst_amt = sale_price_inr * (gst_pct / (100.0 + gst_pct))
    comm_amt = sale_price_inr * (commission_pct / 100.0)
    net_inr = sale_price_inr - cogs_inr - gst_amt - comm_amt - eff_ship
    roi = (net_inr / max(cogs_inr, 1.0)) * 100.0
    return {"ok": True, "platform": platform.upper(), "sale_price_inr": round(sale_price_inr, 2), "gst_inr": round(gst_amt, 2), "effective_logistics_rto_inr": round(eff_ship, 2), "net_profit_inr": round(net_inr, 2), "roi_pct": round(roi, 2), "verdict": "PROFITABLE_INR_SKU" if (net_inr > 0 and roi >= 15.0) else "LOW_MARGIN"}
if __name__ == "__main__":
    print(json.dumps(evaluate_india_marketplace("Flipkart / Myntra / Meesho", 1499.0, 520.0, 18.0, 17.0, 70.0, 24.0), ensure_ascii=False))
