#!/usr/bin/env python3
"""Amazon, eBay & Facebook Marketplace AI Commerce & Anti-Fraud Guardrail - Zero-Dependency MCP & CLI."""
import json
import statistics
import sys

GLOBAL_SCAM_FLAGS = (
    "pay via zelle", "cashapp outside", "wire transfer only",
    "send gift card", "courier will bring cash", "whatsapp me",
    "text my personal number", "for parts not working"
)

def evaluate_global_commerce(
    platform: str,
    sale_price_usd: float,
    cogs_usd: float = 0.0,
    shipping_fba_usd: float = 4.50,
    return_rate_pct: float = 6.0,
    description: str = "",
    seller_feedback_score: int = 50,
    comp_prices_usd: list = None
) -> dict:
    plat = platform.strip().upper()
    desc_low = description.lower()

    if "AMAZON" in plat:
        fee_pct, fixed_fee = 15.0, 0.0
    elif "EBAY" in plat:
        fee_pct, fixed_fee = 13.25, 0.30
    else:
        fee_pct, fixed_fee = 10.0, 0.0

    flags = []
    if any(sf in desc_low for sf in GLOBAL_SCAM_FLAGS):
        flags.append("OFF_PLATFORM_PAYMENT_OR_SCAM_TRIGGER")
    if seller_feedback_score < 5 and sale_price_usd > 150:
        flags.append("LOW_FEEDBACK_HIGH_TICKET")

    trust_score = max(0, min(100, 80 - 40 * len(flags) + min(20, seller_feedback_score // 10)))
    platform_fee = sale_price_usd * (fee_pct / 100.0) + fixed_fee
    return_reserve = sale_price_usd * (return_rate_pct / 100.0) * 0.5
    net_profit = sale_price_usd - cogs_usd - platform_fee - shipping_fba_usd - return_reserve
    roi_pct = (net_profit / max(cogs_usd, 0.01)) * 100.0 if cogs_usd > 0 else 0.0

    out = {
        "ok": True,
        "platform": plat,
        "sale_price_usd": round(sale_price_usd, 2),
        "platform_fee_usd": round(platform_fee, 2),
        "shipping_fba_usd": round(shipping_fba_usd, 2),
        "return_reserve_usd": round(return_reserve, 2),
        "net_profit_usd": round(net_profit, 2),
        "roi_pct": round(roi_pct, 2),
        "trust_score": trust_score,
        "risk_flags": flags
    }

    if comp_prices_usd and len(comp_prices_usd) >= 3:
        med = statistics.median([float(x) for x in comp_prices_usd if float(x) > 0])
        target_buy = round(med * 0.72, 2)
        out["market_median_usd"] = round(med, 2)
        out["target_arbitrage_buy_usd"] = target_buy
        if flags or trust_score < 65:
            out["verdict"] = "SKIP_FRAUD_RISK"
            out["best_offer_message"] = ""
        elif sale_price_usd <= target_buy:
            out["verdict"] = "BUY_ARBITRAGE"
            out["best_offer_message"] = ""
        elif sale_price_usd <= med * 0.90:
            out["verdict"] = "SEND_BEST_OFFER"
            out["best_offer_message"] = f"Hi! Would you accept ${target_buy:.2f} with immediate payment via platform checkout? Ready to buy right away."
        else:
            out["verdict"] = "SKIP_OVERPRICED"
            out["best_offer_message"] = ""
    else:
        out["verdict"] = "SKIP_FRAUD_RISK" if flags else ("SCALE_LISTING" if net_profit > 0 and roi_pct >= 20.0 else "LOW_MARGIN")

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
            res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "global-commerce-guardrail", "version": "1.0.0"}}
        elif method == "tools/list":
            res = {"tools": [{
                "name": "global_commerce_evaluate",
                "description": "Amazon, eBay & Facebook Marketplace profit, FBA/referral fee, anti-fraud, and Best Offer engine (USD).",
                "inputSchema": {"type": "object", "properties": {"platform": {"type": "string"}, "sale_price_usd": {"type": "number"}, "cogs_usd": {"type": "number"}}}
            }]}
        elif method == "tools/call":
            args = req.get("params", {}).get("arguments", {})
            out = evaluate_global_commerce(
                str(args.get("platform", "AMAZON")),
                float(args.get("sale_price_usd", 0)),
                float(args.get("cogs_usd", 0)),
                float(args.get("shipping_fba_usd", 4.50)),
                float(args.get("return_rate_pct", 6.0)),
                str(args.get("description", "")),
                int(args.get("seller_feedback_score", 50)),
                args.get("comp_prices_usd")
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
        demo = evaluate_global_commerce(
            platform="eBay",
            sale_price_usd=215.0,
            cogs_usd=135.0,
            shipping_fba_usd=12.0,
            return_rate_pct=4.0,
            description="Mint condition, fast shipping via eBay checkout",
            seller_feedback_score=140,
            comp_prices_usd=[245.0, 260.0, 250.0, 255.0]
        )
        print(json.dumps(demo, ensure_ascii=False, indent=2))
