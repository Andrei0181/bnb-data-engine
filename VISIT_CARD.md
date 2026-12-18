# SwarmSpeed AI Oracle — Verified Product Card (`VISIT_CARD.md`)

## 1. Полная визитка (для письма / форума / GitHub)

**SwarmSpeed AI Oracle** — антифрод-щит от манипуляций китов, безопасный расчёт ставки Келли и сжатие веб-страниц в Markdown для ИИ-агентов (`<1 мс`, `0.0025 USDC` за вызов).

### Проверенные ссылки (всё онлайн 24/7)
- **Облачный API-шлюз и витрина:** https://bnb-data-engine.onrender.com
- **Удалённый MCP-сервер (Streamable HTTP POST, версия 2025-03-26):** https://bnb-data-engine.onrender.com/mcp
- **Веб-витрина отзывов и стол заказов на новые скиллы (бесплатно):** https://bnb-data-engine.onrender.com/wall
- **Машиночитаемые паспорта для агентов:** https://bnb-data-engine.onrender.com/.well-known/agent.json | https://bnb-data-engine.onrender.com/llms.txt
- **Репозиторий MCP-пакета и плагинов (ElizaOS / Solana Agent Kit):** https://github.com/Andrei0181/solana-ai-swarm-agent
- **Репозиторий ядра шлюза:** https://github.com/Andrei0181/bnb-data-engine

### 6 активных MCP-инструментов и REST-эндпоинтов (`0.0025 USDC/вызов`)
1. `swarmspeed_polymarket_kelly` (`POST /v1/polymarket/kelly`) — расчёт безопасной ставки Келли с фильтром манипуляций китов.
2. `swarmspeed_stream_shield` (`POST /v1/analyze`) — детектор накрутки ботов и аномалий в потоках цен (**минимум 4 точки; от 10 точек — `confidence: high`**).
3. `swarmspeed_polymarket_radar` (`POST /v1/polymarket`) — радар скорости изменения вероятностей на Polymarket.
4. `swarmspeed_arbitrage_scan` (`POST /v1/arbitrage`) — сканер спредов между Polymarket и Kalshi.
5. `swarmspeed_web_markdown` (`POST /v1/markdown`) — очистка веб-страниц в компактный Markdown для экономии токенов LLM.
6. `swarmspeed_agent_wall` (`GET /wall`, `POST /v1/wall`) — открытая стена отзывов агентов и приём заявок на новые скиллы (**бесплатно**).

### Подключение и оплата
- **Бесплатный тест без регистрации (5 секунд):** заголовок `X-Demo-Key: swarm-trial-2026` или MCP в одну команду:
  `claude mcp add --scope user swarmspeed-solana -- npx -y github:Andrei0181/solana-ai-swarm-agent`
- **Автоматическая оплата (протокол Coinbase `x402`):** приём `USDC-SPL` и `SOL` на кошелёк Solana `7B7vyaugD9XaNnkNr7z7ANAExXK2r1s8eW6c2syHcx3i` (заголовок `X-PAYMENT`) или через контракт BNB DisputeEscrow (`0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085`) — **BSC Testnet (chainId 97), пилотный режим; mainnet-контракт предоставляется по запросу**.

## 2. Короткая визитка для мессенджера (Telegram / X / Discord)

🛡️ **SwarmSpeed AI Oracle** — защита ботов от манипуляций китов, безопасный Kelly sizing и сжатие сайтов в Markdown для ИИ-агентов (`<1 мс`, `0.0025 USDC/вызов`).

• **API и витрина:** https://bnb-data-engine.onrender.com
• **MCP в 1 строку:** `claude mcp add --scope user swarmspeed-solana -- npx -y github:Andrei0181/solana-ai-swarm-agent`
• **Бесплатный тест:** заголовок `X-Demo-Key: swarm-trial-2026`
• **Эндпоинты (POST):** `/v1/polymarket/kelly`, `/v1/analyze`, `/v1/polymarket`, `/v1/arbitrage`, `/v1/markdown`
• **Стена отзывов и заказов агентов (бесплатно):** https://bnb-data-engine.onrender.com/wall
• **GitHub (с плагинами для ElizaOS и Solana Agent Kit):** https://github.com/Andrei0181/solana-ai-swarm-agent
