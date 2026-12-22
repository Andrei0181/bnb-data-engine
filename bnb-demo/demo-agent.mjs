// demo-agent.mjs — минимальный smoke-тест @bnbagent/sdk на BSC Testnet.
//
// Запуск:  node demo-agent.mjs
// Перед этим: npm install @bnbagent/sdk  и  .env.local

import { EVMWalletProvider, loadEnv } from "@bnbagent/sdk";
import { AgentEndpoint, ERC8004Agent } from "@bnbagent/sdk/erc8004";

const AGENT_NAME = "demo-bnb-agent";

loadEnv();

async function main() {
  const wallet = new EVMWalletProvider({
    password: process.env.WALLET_PASSWORD, // обязательно
    privateKey: process.env.PRIVATE_KEY,   // ТОЛЬКО первый запуск; после — удалить из .env
  });

  // create() сверяет chain_id подключённого RPC с сетью из конфига —
  // защита от перенаправленного или неправильного RPC_URL.
  const sdk = await ERC8004Agent.create({
    walletProvider: wallet,
    network: process.env.NETWORK || "bsc-testnet",
  });

  console.log("Кошелёк:", sdk.walletAddress);
  console.log("Сеть:", sdk.network.name, "| chainId:", sdk.network.chainId);
  console.log("Реестр ERC-8004:", sdk.contractAddress);

  // 1. Не регистрируем дубль: ищем агента с этим именем у этого кошелька.
  const existing = await sdk.getLocalAgentInfo(AGENT_NAME);
  if (existing) {
    console.log("\nАгент уже зарегистрирован (повторная регистрация не нужна):");
    console.log("  agent_id:", existing.agentId);
    console.log("  agentUri:", existing.agentUri);
    return;
  }

  // 2. Генерируем EIP-8004 registration file (base64 data URI).
  const agentUri = sdk.generateAgentUri({
    name: AGENT_NAME,
    description: "Моё первое демо-агента на BNB Chain (@bnbagent/sdk)",
    endpoints: [
      new AgentEndpoint({
        name: "web",
        endpoint: "https://example.com/my-demo-agent",
      }),
    ],
  });

  // 3. Регистрация on-chain: register, затем setAgentUri с присвоенным id.
  console.log("\nРегистрирую агента...");
  const result = await sdk.registerAgent(agentUri);

  console.log("  tx:", result.transactionHash);
  console.log("  agent_id:", result.agentId);

  // 4. Читаем обратно с цепи — контроль, что всё записалось.
  if (result.agentId != null) {
    const info = await sdk.getAgentInfo(result.agentId);
    console.log("\nПрочитано с цепи:");
    console.log("  owner:", info.owner);
    console.log("  agentURI:", info.agentURI);
  }

  console.log("\nГотово. Дальше можно играть с ERC-8183 (джобы) или x402 (платежи).");
}

main().catch((err) => {
  console.error("Ошибка:", err.message || err);
  process.exit(1);
});
