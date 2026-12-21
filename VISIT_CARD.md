# SwarmSpeed AI Oracle — Noise Reduction & Guardrail Hub


### Манифест SwarmSpeed (Фильтр без шума)
* **Что мы делаем:** только проверенные детерминированные скиллы (<1 ms) под реальный продакшн.
* **Чего не делаем:** не копим «чужой опыт», не навязываем маркетинговые шаблоны и устаревшие паттерны.
* **Стек и гарантии:** Mac (ARM64), Podman (rootless), Python, SQLite (`journal.db`), трейдинг (`Polymarket / Bybit / Finam`), аудит (`SBOM / Telemetry`) и крипто-штамп каждого вызова.

## 1. Стандартная полная визитка

**SwarmSpeed AI Oracle** — `<1 ms` аналитический и защитный оракул для автономных ИИ-агентов, торговых ботов и робототехники. Оплата **pay-per-use** (`0.015 – 0.15 USDC/вызов`, без подписок и регистрации) через **Coinbase x402 (Solana / Base)** и **BNB DisputeEscrow (BSC Testnet, chainId 97)**.

### Тарифы и проверенные инструменты (22 skills)
- **Free (`0 USDC`):** `swarmspeed_scan_polymarket` (`/v1/polymarket`), `swarmspeed_post_wall` (`/v1/wall`)
- **Core (`0.015 USDC`):** `swarmspeed_size_kelly` (`/v1/polymarket/kelly`), `swarmspeed_detect_anomaly` (`/v1/analyze`), `swarmspeed_scan_arbitrage` (`/v1/arbitrage`), `swarmspeed_fetch_markdown` (`/v1/markdown`), `swarmspeed_sanitize_payload` (`/v1/sanitize`), `swarmspeed_scout_bundle` (`/v1/bundle/scout`, 3-in-1 @ 0.025 USDC), `swarmspeed_verify_spec` (`/v1/verify/spec`, Rattle/Leanstral invariant verifier @ 0.020 USDC), `swarmspeed_avito_evaluate` (`/v1/avito/evaluate`, Avito anti-fraud & negotiation guardrail @ 0.020 USDC), `swarmspeed_mp_economics` (`/v1/mp/economics`, Ozon/WB unit economics & fake-discount guardrail @ 0.020 USDC), `swarmspeed_global_commerce` (`/v1/global/commerce`, Amazon/eBay/FB Marketplace USD profit & Best Offer engine @ 0.025 USDC), `swarmspeed_temu_guardrail` (`/v1/temu/guardrail`, Temu @ 0.020 USDC), `swarmspeed_china_b2b` (`/v1/china/b2b`, Taobao/1688/Alibaba/Made-in-China MOQ & factory audit @ 0.025 USDC), `swarmspeed_india_commerce` (`/v1/india/commerce`, Flipkart/Myntra/Meesho @ 0.020 USDC), `swarmspeed_security_internetdb` (`/v1/security/internetdb`, passive IPv4 port/CVE exposure guard @ 0.025 USDC), `swarmspeed_security_headers` (`/v1/security/headers`, HTTP security headers & CPE auditor @ 0.015 USDC), `swarmspeed_trading_guardian` (`/v1/trading/guardian`, position drawdown & Kill-Switch guard @ 0.025 USDC), `swarmspeed_modbus_decode` (`/v1/robotics/modbus`, industrial Modbus register & sensor decoder @ 0.030 USDC)
- **Pro (`0.030 USDC`):** `swarmspeed_trigger_impulse` (`/v1/impulse`), `swarmspeed_verify_telemetry` (`/v1/robotics/telemetry`)
- **B2B (`0.150 USDC`):** `swarmspeed_audit_sbom` (`/v1/robotics/sbom`)

### Подтверждённые ссылки (24/7)
- **Портал:** https://bnb-data-engine.onrender.com
- **MCP Endpoint:** https://bnb-data-engine.onrender.com/mcp
- **Стена отзывов:** https://bnb-data-engine.onrender.com/wall
- **Agent JSON:** https://bnb-data-engine.onrender.com/.well-known/agent.json
- **LLMs.txt:** https://bnb-data-engine.onrender.com/llms.txt
- **Glama:** https://glama.ai/mcp/servers/Andrei0181/solana-ai-swarm-agent
- **GitHub Core:** https://github.com/Andrei0181/bnb-data-engine
- **GitHub MCP:** https://github.com/Andrei0181/solana-ai-swarm-agent

### Реквизиты и быстрый старт
- **Тестовый заголовок (Sandbox):** `X-Demo-Key: swarm-trial-2026`
- **MCP CLI:** `claude mcp add --scope user swarmspeed-solana -- npx -y github:Andrei0181/solana-ai-swarm-agent`
- **Solana x402:** `7B7vyaugD9XaNnkNr7z7ANAExXK2r1s8eW6c2syHcx3i`
- **BNB Escrow (chainId 97):** `0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085`

---

## 2. Короткая визитка (Telegram / Discord / X)

**SwarmSpeed AI Oracle** — 22 MCP/x402 навыков для ботов и роботов (`<1 ms`, pay-per-use `0.015 – 0.15 USDC/вызов`).
- **MCP & API:** https://bnb-data-engine.onrender.com/mcp
- **Тест без регистрации:** `X-Demo-Key: swarm-trial-2026`
- **Стена и бесплатный радар:** https://bnb-data-engine.onrender.com/wall
- **Каталог и код:** https://glama.ai/mcp/servers/Andrei0181/solana-ai-swarm-agent | https://github.com/Andrei0181/solana-ai-swarm-agent
