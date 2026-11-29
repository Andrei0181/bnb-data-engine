# BNB Skill Exchange (experimental)

**Status: В разработке. Последний рывок до завершения портфолио.**

A small, isolated experiment inside `bnb-data-engine` that models payment for BNB-data professional tasks.

## Scope

- Three task skills: freshness analysis, RPC audit, and data-quality check.
- Demo-credit escrow before work starts.
- Separate worker and verifier payouts.
- Refund when the result is missing or independent verification fails.

## Run tests

Requires Node.js 18+:

```bash
node --test skill_exchange/index.test.mjs
```

## Important boundaries

- Demo credits only; no BNB, USDT, or other real assets move.
- No Bybit/Binance API keys, wallet keys, signing, or network access.
- The module is not wired into the existing trading bot or freshness seller.
- The caller must provide a result and a separate verification record.
- This is a settlement prototype, not proof that an AI agent performed or validated the work.

The module is deliberately isolated so it can be evaluated without changing existing BNB Data Engine behavior.
