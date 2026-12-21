import json
def evaluate_china_sourcing(platform: str, unit_price_usd: float, quantity: int = 10, moq: int = 1, shipping_per_unit_usd: float = 1.8, supplier_years: int = 3, trade_assurance: bool = True) -> dict:
    flags = []
    if quantity < moq: flags.append(f"BELOW_MOQ:{quantity}<{moq}")
    if supplier_years < 2: flags.append("NEW_FACTORY_UNDER_2Y")
    if not trade_assurance and unit_price_usd * quantity > 300: flags.append("NO_TRADE_ASSURANCE_ESCROW")
    trust = max(0, min(100, 75 + min(15, supplier_years * 3) + (10 if trade_assurance else -20) - 25 * len(flags)))
    landed = round(unit_price_usd + shipping_per_unit_usd, 2)
    return {"ok": True, "platform": platform.upper(), "quantity": quantity, "landed_unit_usd": landed, "total_order_usd": round(landed * quantity, 2), "trust_score": trust, "risk_flags": flags, "verdict": "RISK_HOLD" if (flags or trust < 65) else "APPROVED_SOURCING"}
if __name__ == "__main__":
    print(json.dumps(evaluate_china_sourcing("Alibaba / Made-in-China", 14.5, 50, 20, 2.1, 5, True), ensure_ascii=False))
