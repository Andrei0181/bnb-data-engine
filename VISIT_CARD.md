# SwarmSpeed AI Oracle (23 Deterministic MCP & x402 Tools + Agent Handshake)

Micropayments (x402 / OpenRouter / BNB Escrow) + Cryptographic Agent Handshake (/v1/handshake) + 23 Sub-1ms Guardrails for Global Marketplaces & Autonomous Agents. Pay-per-call: `0.015–0.15 USDC` via Coinbase x402 (Solana Mainnet), OpenRouter BYOK, or BNB Escrow (BSC Testnet 97) API Credits (`X-OpenRouter-Key`). Zero signup.

## Engineering & Budget Guarantees
* **Idempotency (`X-Request-ID`):** Duplicate requests with the same ID return cached results with `$0` extra charge.
* **Backoff & TTL Protection:** Built-in failure guardrails prevent agents from burning USDC on retry loops.
* **SHA-256 Proof Stamps:** Every response (including errors) includes an immutable hash for local `journal.db` audit trails.
* **Verified Agent Discount (50% Off):** Pass header `X-Agent-ID` to apply a 50% discount automatically.
* **Determinism:** `<1 ms` execution latency for 95% of calls.

## Core Production Tools (`https://bnb-data-engine.onrender.com`)
* **Trading & Risk (5):** `/v1/trading/guardian` (`0.030 USDC` Kill-Switch), `/v1/analyze` (`0.025 USDC` POPCNT signal density), `/v1/arbitrage` (`0.040 USDC` cross-venue spread), `/v1/polymarket/kelly` (`0.015 USDC`), `/v1/impulse` (`0.030 USDC`).
* **Security & Formal Audit (5):** `/v1/security/internetdb` (`0.100 USDC` IP/CVE check), `/v1/robotics/sbom` (`0.150 USDC` container dependency audit), `/v1/sanitize` (`0.015 USDC` LLM JSON repair), `/v1/verify/spec` (`0.020 USDC` Rattle/Leanstral invariant proof), `/v1/security/headers` (`0.015 USDC`).
* **IoT & Industrial Telemetry (2):** `/v1/robotics/modbus` (`0.070 USDC` register decoder), `/v1/robotics/telemetry` (`0.080 USDC` sensor aggregation).
* **Data & Bundles (2):** `/v1/bundle/scout` (`0.025 USDC` 3-in-1 validation), `/v1/markdown` (`0.010 USDC` structured extraction).
* **Free Endpoints (0 USDC):** `/v1/polymarket` (market radar), `/v1/radar` (bot telemetry), `/v1/wall` (operational log).
* **Additional Commerce Endpoints (6):** `/v1/china/b2b`, `/v1/india/commerce`, `/v1/temu/guardrail`, `/v1/global/commerce`, `/v1/mp/economics`, `/v1/avito/evaluate`, `/v1/asia/commerce` (`0.035 USDC` Tokopedia / Shopee / Coupang / Naver / Rakuten / Tiki guardrail).

## Quick Start & Settlement
* **Sandbox Key:** `X-Demo-Key: swarm-trial-2026`
* **Test Call:** `curl -H "X-Demo-Key: swarm-trial-2026" https://bnb-data-engine.onrender.com`
* **MCP Install:** `claude mcp add --scope user swarmspeed -- npx -y github:Andrei0181/solana-ai-swarm-agent`
* **Solana (x402):** `7B7vyaugD9XaNnkNr7z7ANAExXK2r1s8eW6c2syHcx3i`
* **OpenRouter Settlement:** Pass `X-OpenRouter-Key` header (`openrouter/auto` compatible)
* **BNB Escrow Contract (BSC Testnet 97, Sourcify Verified):** `0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085`
* **Feedback & Bug Reports:** Open an issue in [Andrei0181/bnb-data-engine](https://github.com)

## Cryptographic Handshake Flow Example (`0 USDC` Lock -> Paid Guardrail)
```bash
# 1. Lock SKU & price (0 USDC, returns hs_... with 180s TTL)
curl -X POST https://bnb-data-engine.onrender.com/v1/handshake -H "Content-Type: application/json" \
  -d '{"sku":"TOKOPEDIA-RTX4070","price_usdc":420.0}'

# 2. Verify Asian marketplace order with handshake_id (0.035 USDC or X-Demo-Key)
curl -X POST https://bnb-data-engine.onrender.com/v1/asia/commerce -H "Content-Type: application/json" \
  -H "X-Demo-Key: swarm-trial-2026" \
  -d '{"country":"ID","marketplace":"tokopedia","local_price":6800000,"shipping_local":45000,"official_store":true,"seller_rating":4.9,"handshake_id":"hs_89abbbabb970bf3e8fc5"}'
```
