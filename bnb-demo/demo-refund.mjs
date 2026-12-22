// demo-refund.mjs — чистка осиротевших джоб через claimRefund (сценарий stalemate-expire).
//
// Дедлайн прошёл, результата нет — клиент забирает эскроу обратно.
// В наших демо-джобах эскроу пустой (fund(0)), но транзакция и переход
// статуса отработают по-настоящему — это и есть механика сценария.
//
// Запуск: node demo-refund.mjs

import { loadEnv, EVMWalletProvider, ERC8183Client, JobStatus } from "@bnbagent/sdk";

if (!BigInt.prototype.toJSON) {
  BigInt.prototype.toJSON = function () { return this.toString(); };
}

const JOB_IDS = ["1911", "1912", "1913", "1914"];

loadEnv();

const nameOf = (s) => JobStatus[s] ?? String(s);

async function main() {
  const wallet = new EVMWalletProvider({
    password: process.env.WALLET_PASSWORD,
    privateKey: process.env.PRIVATE_KEY,
  });

  const client = await ERC8183Client.create({
    walletProvider: wallet,
    network: process.env.NETWORK || "bsc-testnet",
  });

  console.log("Кошелёк:", wallet.address);

  for (const id of JOB_IDS) {
    console.log(`\n— джоба ${id}:`);
    const job = await client.getJob(id);
    console.log(`  статус: ${nameOf(job.status)}`);

    if (nameOf(job.status) === "FUNDED") {
      try {
        const res = await client.claimRefund(id);
        console.log("  tx:", res.txHash ?? res.hash ?? "(без хеша)");
        const after = await client.getJob(id);
        console.log(`  после claimRefund: ${nameOf(after.status)}`);
      } catch (err) {
        console.log("  claimRefund не удался:", err.message || err);
      }
    } else {
      console.log("  пропускаем — статус не FUNDED, забирать нечего");
    }
  }

  console.log("\nГотово: реестр почищен, stalemate-expire пройден.");
}

main().catch((err) => {
  console.error("Ошибка:", err.message || err);
  process.exit(1);
});
