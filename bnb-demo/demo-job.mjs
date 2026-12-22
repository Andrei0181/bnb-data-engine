// demo-job.mjs — полный цикл джобы ERC-8183 в одном процессе на BSC Testnet.
//
// Клиент и провайдер — один и тот же кошелёк: создаём джобу, фондим эскроу,
// сдаём результат, ждём dispute-окно, делаем settle. Все переходы статусов
// видны в консоли вживую.
//
// Запуск: node demo-job.mjs

import { loadEnv, EVMWalletProvider, ERC8183Client, JobStatus } from "@bnbagent/sdk";
import { ERC8183JobOps } from "@bnbagent/sdk/erc8183";
import { LocalStorageProvider } from "@bnbagent/sdk/storage";

// Хелпер: JSON.stringify не умеет BigInt без toJSON.
if (!BigInt.prototype.toJSON) {
  BigInt.prototype.toJSON = function () { return this.toString(); };
}

const DESCRIPTION = "Демо ERC-8183: посчитай 2+2 и верни ответ";
const DELIVERABLE = "Ответ: 4 (выполнено демо-агентом demo-bnb-agent)";

loadEnv();

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const nameOf = (s) => JobStatus[s] ?? String(s);

async function showStatus(client, jobId, label) {
  const job = await client.getJob(jobId);
  console.log(`  [${label}] статус: ${nameOf(job.status)}`);
  return job;
}

async function main() {
  const wallet = new EVMWalletProvider({
    password: process.env.WALLET_PASSWORD, // ключ уже на диске — нужен только пароль
    privateKey: process.env.PRIVATE_KEY,   // сработает и если строка ещё не удалена
  });

  const client = await ERC8183Client.create({
    walletProvider: wallet,
    network: process.env.NETWORK || "bsc-testnet",
  });

  // Провайдерская обвязка в том же процессе.
  // allowUnsignedJobs — только для демо: в реальном торговле провайдер
  // обязан проверять подписанный клиентом quote перед работой.
  const jobOps = await ERC8183JobOps.create({
    walletProvider: wallet,
    network: process.env.NETWORK || "bsc-testnet",
    storageProvider: new LocalStorageProvider(".agent-data"),
    agentUrl: process.env.ERC8183_AGENT_URL, // публичный базовый URL для file://-результатов
    servicePrice: 0n,           // принимаем бесплатную джобу (демо без U-токенов)
    allowUnsignedJobs: true,    // демо-режим, в бою не включать
  });

  console.log("Кошелёк (он же клиент и провайдер):", wallet.address);

  // Дедлайн джобы обязан перекрывать dispute-окно с запасом, иначе createJob бросит.
  const disputeWindow = await client.policy.disputeWindow();
  console.log("Dispute-окно (сек):", disputeWindow.toString());

  const provider = wallet.address; // покупаем работу у самих себя
  const expiredAt = BigInt(Math.floor(Date.now() / 1000)) + disputeWindow + 600n;

  console.log("\n1) createJob...");
  const { jobId } = await client.createJob({ provider, expiredAt, description: DESCRIPTION });
  console.log("  jobId:", jobId);
  await showStatus(client, jobId, "создана");

  console.log("2) registerJob — привязываю OptimisticPolicy...");
  await client.registerJob(jobId);

  console.log("3) setBudget(0) + fund(0) — демо-джоба без денег в эскроу...");
  await client.setBudget(jobId, 0n);
  await client.fund(jobId, 0n);
  await showStatus(client, jobId, "зафондирована");

  console.log("4) Провайдер сдаёт результат (на цепь уходит хеш, текст лежит локально)...");
  const submitted = await jobOps.submitResult(jobId, DELIVERABLE, { model: "demo-v1" });
  if (!submitted.success) throw new Error(submitted.error || "submitResult не удался");
  console.log("  tx:", submitted.txHash);
  await showStatus(client, jobId, "сдана");

  console.log("\n5) Ждём dispute-окно — тишина = одобрение...");
  const started = Date.now();
  const deadline = started + Number(disputeWindow) * 1000;
  while (Date.now() < deadline) {
    const left = Math.ceil((deadline - Date.now()) / 1000);
    process.stdout.write(`\r  до settle: ${left} сек   `);
    await sleep(10_000);
  }
  process.stdout.write("\n");

  console.log("6) settle (permissionless — мог бы позвать кто угодно)...");
  await client.settle(jobId);
  const final = await showStatus(client, jobId, "итог");

  console.log("\nГотово:", nameOf(final.status), "— вся государственная машина эскроу пройдена от руки до руки.");
}

main().catch((err) => {
  console.error("Ошибка:", err.message || err);
  process.exit(1);
});
