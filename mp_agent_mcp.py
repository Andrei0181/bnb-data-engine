#!/usr/bin/env python3
"""Ozon & Wildberries AI Unit Economics & Fake-Discount Guardrail - Zero-Dependency MCP & CLI."""
import json
import statistics
import sys

def analyze_marketplace_sku(
    platform: str,
    sale_price_rub: float,
    cogs_rub: float = 0.0,
    commission_pct: float = 19.0,
    logistics_rub: float = 95.0,
    reverse_logistics_rub: float = 50.0,
    buyout_rate_pct: float = 82.0,
    tax_pct: float = 6.0,
    history_prices: list = None
) -> dict:
    buyout = max(0.05, min(1.0, buyout_rate_pct / 100.0))
    # Эффективная логистика с учётом покатушек невыкупленных товаров
    effective_logistics = logistics_rub + ((1.0 - buyout) / buyout) * reverse_logistics_rub
    mp_fee = sale_price_rub * (commission_pct / 100.0)
    tax_rub = sale_price_rub * (tax_pct / 100.0)

    out = {
        "ok": True,
        "platform": platform.upper(),
        "sale_price_rub": round(sale_price_rub, 2)
    }

    if cogs_rub > 0:
        net_profit = sale_price_rub - cogs_rub - mp_fee - effective_logistics - tax_rub
        roi_pct = (net_profit / max(cogs_rub, 1.0)) * 100.0
        min_safe_price = (cogs_rub + effective_logistics) / max(0.1, 1.0 - (commission_pct + tax_pct) / 100.0)
        out["seller_economics"] = {
            "cogs_rub": round(cogs_rub, 2),
            "mp_commission_rub": round(mp_fee, 2),
            "effective_logistics_rub": round(effective_logistics, 2),
            "tax_rub": round(tax_rub, 2),
            "net_profit_rub": round(net_profit, 2),
            "roi_pct": round(roi_pct, 2),
            "min_breakeven_price_rub": round(min_safe_price, 2),
            "verdict": "PROFITABLE_SKU" if net_profit > 0 and roi_pct >= 15.0 else ("LOW_MARGIN" if net_profit > 0 else "LOSS_MAKER")
        }

    if history_prices and len(history_prices) >= 3:
        clean_h = [float(p) for p in history_prices if float(p) > 0]
        med = statistics.median(clean_h)
        real_discount_pct = round(((med - sale_price_rub) / max(med, 1.0)) * 100.0, 2)
        out["buyer_price_guard"] = {
            "median_30d_price_rub": round(med, 2),
            "real_discount_vs_median_pct": real_discount_pct,
            "verdict": "REAL_DEAL" if real_discount_pct >= 10.0 else ("FAIR_PRICE" if real_discount_pct >= -3.0 else "FAKE_DISCOUNT_OVERPRICED")
        }

    return out

def serve_mcp_stdio():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        mid = req.get("id")
        method = req.get("method", "")
        if method == "initialize":
            res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "ozon-wb-unit-guardrail", "version": "1.0.0"}}
        elif method == "tools/list":
            res = {"tools": [{
                "name": "mp_analyze_sku",
                "description": "Calculates Ozon/Wildberries seller unit economics (net profit with buyout rate & reverse logistics) and detects fake discounts.",
                "inputSchema": {"type": "object", "properties": {"platform": {"type": "string"}, "sale_price_rub": {"type": "number"}, "cogs_rub": {"type": "number"}}}
            }]}
        elif method == "tools/call":
            args = req.get("params", {}).get("arguments", {})
            out = analyze_marketplace_sku(
                str(args.get("platform", "OZON")),
                float(args.get("sale_price_rub", 0)),
                float(args.get("cogs_rub", 0)),
                float(args.get("commission_pct", 19.0)),
                float(args.get("logistics_rub", 95.0)),
                float(args.get("reverse_logistics_rub", 50.0)),
                float(args.get("buyout_rate_pct", 82.0)),
                float(args.get("tax_pct", 6.0)),
                args.get("history_prices")
            )
            res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]}
        else:
            res = {"ok": True}
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}, ensure_ascii=False) + "\n")
        sys.stdout.flush()

if __name__ == "__main__":
    if "--mcp" in sys.argv:
        serve_mcp_stdio()
    else:
        demo = analyze_marketplace_sku(
            platform="Wildberries",
            sale_price_rub=2490,
            cogs_rub=950,
            commission_pct=21.0,
            logistics_rub=85,
            reverse_logistics_rub=50,
            buyout_rate_pct=65.0,
            tax_pct=6.0,
            history_prices=[2590, 2450, 2520, 2480, 4990]
        )
        print(json.dumps(demo, ensure_ascii=False, indent=2))
