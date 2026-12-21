#!/usr/bin/env python3
"""Avito AI Deal, Anti-Fraud & Negotiation Guardrail - Zero-Dependency MCP Server & CLI."""
import json
import statistics
import sys

STOP_PHRASES = (
    "предоплата на карту", "перевод на сбер", "без авито доставки",
    "только самовывоз предоплата", "пиши в ватсап", "пиши в телеграмм",
    "срок годности истек", "на запчасти не включается"
)

def evaluate_avito_lots(lots: list, target_margin_pct: float = 18.0, delivery_cost_rub: float = 450.0, avito_fee_pct: float = 5.0) -> dict:
    clean_lots = []
    for item in lots:
        price = float(item.get("price", 0))
        title = str(item.get("title", "")).strip()
        desc = str(item.get("description", "")).lower()
        reviews = int(item.get("seller_reviews", 0))
        account_days = int(item.get("account_age_days", 30))

        if price < 300:
            continue

        risk_flags = []
        if any(sp in desc for sp in STOP_PHRASES):
            risk_flags.append("SUSPICIOUS_PAYMENT_OR_DEFECT_PHRASE")
        if reviews == 0 and account_days < 14:
            risk_flags.append("FRESH_ACCOUNT_ZERO_REVIEWS")

        trust_score = max(0, min(100, 85 - 35 * len(risk_flags) + min(15, reviews // 2)))
        clean_lots.append({
            "id": item.get("id", "unknown"),
            "title": title,
            "price": price,
            "trust_score": trust_score,
            "risk_flags": risk_flags
        })

    if not clean_lots:
        return {"ok": False, "error": "NO_VALID_LOTS_AFTER_NOISE_FILTER"}

    prices = [x["price"] for x in clean_lots]
    med_price = statistics.median(prices)
    mad = statistics.median([abs(p - med_price) for p in prices]) * 1.4826
    fair_buy_ceiling = round(med_price * (1.0 - (target_margin_pct + avito_fee_pct) / 100.0) - delivery_cost_rub, 2)
    offer_price = int(round(fair_buy_ceiling / 100.0) * 100)

    deals = []
    for lot in clean_lots:
        net_profit = round(med_price * (1.0 - avito_fee_pct / 100.0) - lot["price"] - delivery_cost_rub, 2)
        roi_pct = round((net_profit / max(lot["price"], 1.0)) * 100.0, 2)
        negotiation_msg = ""
        if lot["risk_flags"] or lot["trust_score"] < 70:
            verdict = "SKIP_RISK"
        elif lot["price"] <= fair_buy_ceiling:
            verdict = "BUY_SIGNAL"
        elif lot["price"] <= med_price * 0.92:
            verdict = "NEGOTIATE"
            negotiation_msg = f"Здравствуйте! Готов оформить Авито Доставкой сегодня без лишних вопросов за {offer_price} руб. (ориентируюсь на среднюю цену по рынку). Если удобно, подтвердите — сразу оплачу."
        else:
            verdict = "SKIP_OVERPRICED"
        deals.append({
            **lot,
            "net_profit_rub": net_profit,
            "roi_pct": roi_pct,
            "verdict": verdict,
            "negotiation_message": negotiation_msg
        })

    deals.sort(key=lambda x: x["net_profit_rub"], reverse=True)
    return {
        "ok": True,
        "lots_analyzed": len(clean_lots),
        "median_market_price_rub": round(med_price, 2),
        "robust_mad_spread_rub": round(mad, 2),
        "max_safe_buy_price_rub": fair_buy_ceiling,
        "top_deals": deals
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
            res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}, "serverInfo": {"name": "avito-deal-guardrail", "version": "1.1.0"}}
        elif method == "tools/list":
            res = {"tools": [{
                "name": "avito_evaluate_deals",
                "description": "Filters price noise, checks seller trust score, calculates net profit, and generates polite negotiation offers on Avito listings.",
                "inputSchema": {"type": "object", "properties": {"lots": {"type": "array"}, "target_margin_pct": {"type": "number"}}}
            }]}
        elif method == "tools/call":
            args = req.get("params", {}).get("arguments", {})
            out = evaluate_avito_lots(args.get("lots", []), float(args.get("target_margin_pct", 18.0)))
            res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]}
        else:
            res = {"ok": True}
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": res}, ensure_ascii=False) + "\n")
        sys.stdout.flush()

if __name__ == "__main__":
    if "--mcp" in sys.argv:
        serve_mcp_stdio()
    else:
        sample = [
            {"id": "av_101", "title": "RTX 4070 Super (срочно)", "price": 43000, "seller_reviews": 14, "account_age_days": 420, "description": "Отправлю Авито Доставкой, любые проверки"},
            {"id": "av_102", "title": "RTX 4070 Super новая", "price": 39000, "seller_reviews": 0, "account_age_days": 2, "description": "Только предоплата на карту сбер, без авито доставки"},
            {"id": "av_103", "title": "RTX 4070 Super в идеале", "price": 56000, "seller_reviews": 28, "account_age_days": 900, "description": "Полный комплект, коробка"},
            {"id": "av_104", "title": "RTX 4070 Super", "price": 58000, "seller_reviews": 9, "account_age_days": 310, "description": "Торг минимальный"}
        ]
        print(json.dumps(evaluate_avito_lots(sample), ensure_ascii=False, indent=2))
