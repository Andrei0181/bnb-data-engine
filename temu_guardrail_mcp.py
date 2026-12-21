#!/usr/bin/env python3
"""Temu & Cross-Border E-Commerce Bait-and-Switch, Customs & Landed Cost Guardrail - Zero-Dependency MCP & CLI."""
import json
import sys

BAIT_KEYWORDS = (
    "case only", "cable only", "empty box", "refurbished grade c",
    "только чехол", "только кабель", "пустая коробка", "копия", "реплика",
    "demo unit", "dummy model", "муляж"
)

def evaluate_temu_offer(
    title: str,
    offer_price_usd: float,
    local_market_price_usd: float = 0.0,
    shipping_usd: float = 0.0,
    eur_usd_rate: float = 1.08,
    seller_sold_count: int = 100,
    description: str = ""
) -> dict:
    text_all = (title + " " + description).lower()
    flags = []

    if any(bk in text_all for bk in BAIT_KEYWORDS):
        flags.append("BAIT_AND_SWITCH_ACCESSORY_OR_REPLICA")
    if seller_sold_count < 15:
        flags.append("LOW_SALES_VOLUME_UNVERIFIED_LISTING")
    if local_market_price_usd > 0 and offer_price_usd < local_market_price_usd * 0.35:
        flags.append("SUSPICIOUSLY_CHEAP_BELOW_35PCT_MARKET")

    # Расчёт таможенной пошлины РФ (порог 200 EUR, 15% с превышения)
    duty_free_usd = 200.0 * eur_usd_rate
    customs_duty_usd = max(0.0, (offer_price_usd - duty_free_usd) * 0.15)
    landed_cost_usd = offer_price_usd + shipping_usd + customs_duty_usd

    savings_vs_local_usd = (local_market_price_usd - landed_cost_usd) if local_market_price_usd > 0 else 0.0
    savings_pct = (savings_vs_local_usd / max(local_market_price_usd, 0.01)) * 100.0 if local_market_price_usd > 0 else 0.0

    trust_score = max(0, min(100, 88 - 40 * len(flags) + min(12, seller_sold_count // 200)))

    if flags or trust_score < 65:
        verdict = "SKIP_BAIT_OR_RISK"
    elif local_market_price_usd > 0 and savings_pct < 12.0:
        verdict = "BUY_LOCAL_INSTEAD"
    else:
        verdict = "SAFE_CROSSBORDER_BUY"

    return {
        "ok": True,
        "platform": "TEMU / CROSS-BORDER",
        "offer_price_usd": round(offer_price_usd, 2),
        "shipping_usd": round(shipping_usd, 2),
        "customs_duty_usd": round(customs_duty_usd, 2),
        "landed_cost_usd": round(landed_cost_usd, 2),
        "local_market_price_usd": round(local_market_price_usd, 2),
        "net_savings_vs_local_usd": round(savings_vs_local_usd, 2),
        "net_savings_pct": round(savings_pct, 2),
        "trust_score": trust_score,
        "risk_flags": flags,
        "verdict": verdict
    }

def serve_mcp_stdio():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        req = json.loads(line)
        mid = req.get("id")
        method = req.get("method", "")
        if method == "initialize":
            res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "temu-crossborder-guardrail", "version": "1.0.0"}}
        elif method == "tools/list":
            res = {"tools": [{
                "name": "temu_evaluate_offer",
                "description": "Detects Temu bait-and-switch SKU tricks, calculates RF customs duty (>200 EUR), and compares landed cost vs local marketplaces.",
                "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "offer_price_usd": {"type": "number"}, "local_market_price_usd": {"type": "number"}}}
            }]}
        elif method == "tools/call":
            args = req.get("params", {}).get("arguments", {})
            out = evaluate_temu_offer(
                str(args.get("title", "")),
                float(args.get("offer_price_usd", 0)),
                float(args.get("local_market_price_usd", 0)),
                float(args.get("shipping_usd", 0)),
                float(args.get("eur_usd_rate", 1.08)),
                int(args.get("seller_sold_count", 100)),
                str(args.get("description", ""))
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
        demo = evaluate_temu_offer(
            title="Portable NVMe SSD 2TB USB 3.2 Gen2",
            offer_price_usd=68.0,
            local_market_price_usd=115.0,
            shipping_usd=0.0,
            seller_sold_count=1450,
            description="Original aluminum enclosure, 1050MB/s read speed"
        )
        print(json.dumps(demo, ensure_ascii=False, indent=2))
