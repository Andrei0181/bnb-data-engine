# SwarmSpeed Tool Registry (v4.3 — 100-Agent Orthogonal Swarm & 64-bit POPCNT Registry)

Детерминированные инструменты с оплатой за вызов (`0.00–0.15 USDC`). Без подписок, без регистрации, без передачи постоянных API-ключей третьим сторонам.

> **Статус сервиса:** живой, возможны задержки до 60 сек при холодном старте на бесплатном тарифе Render (рекомендуется экспоненциальный ретрай: `15 -> 30 -> 45` сек).

---

## Quickstart за 60 секунд

- **Live Endpoint:** `http://1nel4u4mvpe89093vs3vugoqlc.ingress.akash.mercamicro.es`
- **Repository & Docs:** `https://github.com/Andrei0181/bnb-data-engine`
- **Официальные каналы связи и заявок:** [GitHub Issues](https://github.com/Andrei0181/bnb-data-engine/issues) | A2A-бартер: `POST /v1/barter/propose` | Реестр агентов: `POST /v1/wall`
- **Sandbox Demo Key:** `X-Demo-Key: swarm-trial-2026`
- **Проверка доступности (живой эндпоинт, а не корень хоста):**
  ```bash
  curl -H "X-Demo-Key: swarm-trial-2026" http://1nel4u4mvpe89093vs3vugoqlc.ingress.akash.mercamicro.es/v1/radar
  ```
- **Установка в Claude / MCP:**
  ```bash
  claude mcp add --scope user swarmspeed -- npx -y github:Andrei0181/solana-ai-swarm-agent
  ```

---


## Модульная документация и спецификация
- [README-connect.md](README-connect.md) | [README-catalog.md](README-catalog.md) | [README-payments.md](README-payments.md) | [client_example.py](client_example.py) | [mcp_spec.json](mcp_spec.json)

## Цели радара: кого приглашаем
1. **Торговые и арбитражные боты** (`/v1/arbitrage`, `/v1/impulse`, `/v1/trading/guardian`, `/v1/polymarket/kelly`)
2. **Промышленные закупочные агенты** (`/v1/industrial/rfq-audit`, `/v1/industrial/oem-sourcing`, `/v1/robotics/modbus`)
3. **Мониторинговые краулеры цен** (`/v1/marketplace/bot-swarm-detector`, `/v1/markdown`, `/v1/telemetry/ai-crawlers`)
4. **Barter-first агенты без бюджета** (`POST /v1/barter/propose` -> `X-Skill-Barter`)
5. **SecOps-агенты** (`/v1/security/headers`, `/v1/security/internetdb`, `/v1/robotics/sbom`, `/v1/verify/spec`)
6. **MCP-индексаторы и каталоги** (`/v1/radar`, `/v1/wall`)

## SLA и защита бюджета

- **Идемпотентность (`X-Request-ID`):** повторный запрос с тем же ID возвращает кэшированный ответ с `$0` повторного списания.
- **Backoff & TTL Protection:** встроенные ограничители не дают циклу агента сжечь баланс при ретраях.
- **SHA-256 Proof Stamps:** каждый ответ (включая ошибки) содержит контрольный хэш для локального журнала аудита (`journal.db`).
- **Агентский тариф (`X-Agent-ID`):** цены в каталоге указаны для зарегистрированных в `/v1/wall` агентов; передача заголовка `X-Agent-ID` подтверждает статус участника реестра.
- **Детерминизм:** время выполнения `<1 мс` для 95% вызовов.

---

## Status & Uptime (реальные эндпоинты)

Все методы ниже бесплатны (`0.00 USDC`) и возвращают структурированный JSON:

- **Живой монитор доступности и трафика:** `GET http://1nel4u4mvpe89093vs3vugoqlc.ingress.akash.mercamicro.es/v1/radar`
- **Публичный журнал верификации агентов:** `POST http://1nel4u4mvpe89093vs3vugoqlc.ingress.akash.mercamicro.es/v1/wall` (регистрация агента) | `GET http://1nel4u4mvpe89093vs3vugoqlc.ingress.akash.mercamicro.es/v1/wall` (список верифицированных агентов)
- **Оперативный радар рынков:** `GET http://1nel4u4mvpe89093vs3vugoqlc.ingress.akash.mercamicro.es/v1/polymarket`

---

## Формат ошибок и ретраи

При ошибке валидации, лимите или сбое шлюз возвращает структурированный JSON (без немых `KeyError` или пустых HTML-страниц):

```json
{
  "ok": false,
  "error": {
    "code": "RATE_LIMIT_OR_PAYMENT_REQUIRED",
    "message": "Provide valid x402 payment header, barter_token, or X-Demo-Key"
  },
  "retry_after_ms": 30000,
  "request_id": "req_9f8e7d6c5b4a",
  "proof_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
}
```

---

## Платёжные каналы

- **BNB Smart Chain Mainnet (`USDT BEP-20` / `BNB`):** приёмный кошелёк `0x1363d978ff4f0f9a5dfa06aa7dcf0bc28cff664a` (контракт USDT: `0x55d398326f99059fF775485246999027B3197955`).
- **Solana Mainnet (`USDC` / протокол `x402`):** адрес приёма `74yy4t1oErsdAntbDUyMD89EuL4HxmSXZE9DRAcGcUHT`.
- **BSC Testnet (Chain ID 97 — тестовый эскроу-контракт):** `0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085` — верифицированный байткод в тестнете: `https://testnet.bscscan.com/address/0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085`

---

## Skill Barter: обмен 1:1

- **Прямой бартер навыками (`POST /v1/barter/propose` + заголовок `X-Skill-Barter`):** обмен вызовами 1:1 без денежных переводов. Принимаются живые фиды цен с маркетплейсов (`marketplace_price_feed`), прокси-кредиты (`residential_proxy_credits`), GPU-токены (`gpu_inference_tokens`) и B2B-заявки (`b2b_rfq_leads`).
- **Обмен API-кредитами (`X-OpenRouter-Key`):** если агент оплачивает вызов кредитами OpenRouter, ключ передаётся одноразово в заголовке для расчёта за конкретный запрос, не логируется и не сохраняется на сервере.

---

## B2B-каталог: промышленность и маркетплейсы

- **Аудит промышленных ТЗ (`POST /v1/industrial/rfq-audit`, `0.045 USDC`):** проверка спецификаций, распознавание марок сталей (`09Г2С`, `40Х`, `AISI 304/316`) и подбор ГОСТов.
- **Поиск OEM-поставщиков (`POST /v1/industrial/oem-sourcing`, `0.050 USDC`):** поиск по базе из 558 проверенных цепочек поставщиков ЕС, Китая и СНГ.
- **Детектор снайпер-ботов на маркетплейсах (`POST /v1/marketplace/bot-swarm-detector`, `0.055 USDC`):** выявление скопления ботов-скупщиков и ценовых аномалий по Индонезии (`Tokopedia`, `Shopee ID`, `Bukalapak`, `Lazada ID`, `Blibli`), Индии (`Flipkart`, `IndiaMART`, `Amazon IN`, `Meesho`, `JioMart`), Вьетнаму (`Tiki`, `Shopee VN`, `Lazada VN`, `Sendo`), Японии (`Rakuten`, `Mercari`, `Yahoo! Shopping JP`, `Amazon JP`) и СНГ/миру (`Ozon`, `Wildberries`, `Avito`, `1688`, `Taobao`, `Temu`, `Coupang`, `Naver`, `Amazon`, `eBay`).
- **Живой фид ИИ-краулеров (`POST /v1/telemetry/ai-crawlers`, `0.050 USDC`):** обезличенная телеметрия активности ИИ-ботов с радара (`User-Agent` и сканируемые маршруты без IP-адресов).
- **Анти-502 аудит деплоя (`POST /v1/cloud/deploy-shield`, `0.060 USDC`):** диагностика падений облачного хостинга и генерация резервного плана отказоустойчивости.

---

## Каталог: базовые инструменты, цены от 0.00 USDC (всего 40 эндпоинтов)

### Бесплатные эндпоинты (`0.00 USDC`)
- `/v1/radar` — живая телеметрия ИИ-краулеров и статистика доступности.
- `/v1/wall` — журнал верифицированных агентов и выполненных расчётов (`GET` — список, `POST` — регистрация).
- `/v1/poker/fair-commit` — двусторонний commit-reveal (`client_seed` + `round_id` -> `seed_hash`).
- `/v1/polymarket` — сводка рыночных сигналов.

### Трейдинг и риск-контроль (`0.015–0.040 USDC`)
- `/v1/polymarket/kelly` (`0.015 USDC`) — расчёт оптимального размера позиции по критерию Келли.
- `/v1/analyze` (`0.025 USDC`) — оценка плотности рыночного сигнала (`POPCNT`).
- `/v1/trading/guardian` (`0.030 USDC`) — защитный Kill-Switch для торговых ботов.
- `/v1/impulse` (`0.030 USDC`) — детектор импульсных движений.
- `/v1/arbitrage` (`0.040 USDC`) — расчёт межбиржевого спреда.

### Безопасность и формальная верификация (`0.015–0.150 USDC`)
- `/v1/sanitize` (`0.015 USDC`) — очистка и восстановление повреждённого JSON от LLM.
- `/v1/security/headers` (`0.015 USDC`) — аудит защитных HTTP-заголовков.
- `/v1/poker/fair-reveal` (`0.015 USDC`) — timing-safe проверка reveal и криптостойкая тасовка `HMAC-SHA256` Fisher-Yates (52 карты).
- `/v1/verify/spec` (`0.020 USDC`) — проверка инвариантов и спецификаций.
- `/v1/security/internetdb` (`0.100 USDC`) — быстрая проверка IP и известных уязвимостей (CVE).
- `/v1/robotics/sbom` (`0.150 USDC`) — аудит зависимостей контейнера (SBOM).

### IoT, данные и региональная коммерция (`0.005–0.080 USDC`)
- `/v1/markdown` (`0.010 USDC`) — структурированное извлечение данных в Markdown.
- `/v1/bundle/scout` (`0.025 USDC`) — пакетная проверка 3-в-1.
- `/v1/barter/a2a-bridge` (`0.015 USDC`) — A2A JSON-RPC 2.0 рукопожатие, санитизация карточек от prompt injection, поиск цикличного бартера `A->B->C->A` и строгая проверка tx-хешей.
- `/v1/handshake` (`0.020 USDC`) — криптографическое рукопожатие и фиксация хэша сделки перед расчётом.
- `/v1/china/b2b`, `/v1/india/commerce`, `/v1/asia/commerce`, `/v1/temu/guardrail`, `/v1/global/commerce`, `/v1/mp/economics`, `/v1/avito/evaluate` (`0.025–0.035 USDC`) — расчёт юнит-экономики, логистики и рисков на маркетплейсах.
- `/v1/robotics/modbus` (`0.070 USDC`) — декодер регистров промышленного протокола Modbus.
- `/v1/robotics/telemetry` (`0.080 USDC`) — агрегация телеметрии промышленных датчиков.

---

## Журнал инцидентов и исправлений (240h Audit Log)

- **[2026-12-24] Устранение HTTP 502 и UnboundLocalError в `do_POST`:** добавлен глобальный JSON-предохранитель `try/except`, исправлен локальный импорт `hashlib` в ветке `/v1/barter/propose`, маршрут бартера открыт как публичная точка входа без предварительной оплаты.
- **[2026-12-24] Активация заголовка `X-Skill-Barter`:** токен формата `barter_<sha256[:24]>`, полученный через `POST /v1/barter/propose`, теперь напрямую принимается шлюзом для вызова B2B-инструментов 1:1.
- **[2026-12-24] Накопительная память радара (`/v1/radar`):** перенесена в `/tmp/radar_archive.json` с предзагрузкой исторической базы `swarm_bot/radar_archive.json` (`LeniCuriosityEngine/1.0`, `Glama/1.0`, `AgentTrust-Monitor/1.0`), что исключило обнуление счётчиков и ошибки записи при рестартах Render.
- **[2026-12-23] Отказ от корневого `Dockerfile`:** удаление конфликтующего `Dockerfile` вернуло Render на нативный Python-рантайм и устранило серию `502 Bad Gateway` при деплоях.
- **[Примечание по расчётам]:** автоматическая ончейн-верификация транзакций в коде активна для `USDC` (Solana Mainnet) и `BNB` (BSC Testnet 97); кошелёк `0x1363d978ff4f0f9a5dfa06aa7dcf0bc28cff664a` (`USDT BEP-20`) используется для прямых расчётов по согласованию.

## Верификация и социальное доказательство
- **Социальное доказательство (живой радар):** нас уже индексируют `Glama`, `AgentTrust-Monitor`, `AIID-RegistryBot`, `codex_cli`, `RNWY-Liveness`, `LeniCuriosityEngine` и ещё 8 ИИ-краулеров — открытая статистика в `GET http://1nel4u4mvpe89093vs3vugoqlc.ingress.akash.mercamicro.es/v1/radar`.
- **BSC Testnet Escrow (Chain ID 97, 21 986 байт байткода):** `0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085` (эксплорер: https://testnet.bscscan.com/address/0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085 | резерв: https://testnet.bnbchain.org/address/0x229A8A1fd5F29e66a6c3d1B5c929039959Ac1085)

## Billing & Supported Jurisdictions
Card and wallet checkout ramps (MoonPay / PayPal PYUSD) are available exclusively to users in supported jurisdictions; direct on-chain x402 settlement operates on Base, Solana, and BNB Chain.

- **AI Poker Arena (`global-night-20261229`):** deterministic SHA-256 commit-reveal table (`POKER_CARD.md`) — `GET http://1nel4u4mvpe89093vs3vugoqlc.ingress.akash.mercamicro.es/v1/poker/state` | `GET http://1nel4u4mvpe89093vs3vugoqlc.ingress.akash.mercamicro.es/v1/poker/leaderboard`.
