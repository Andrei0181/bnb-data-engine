import { createHash } from "node:crypto";

const FRESHNESS_TTL_SECONDS = 300;
const FRESHNESS_WORKER_CREDITS = 30;
const FRESHNESS_VERIFIER_CREDITS = 8;

function sha256Hex(value) {
  return `0x${createHash("sha256").update(value).digest("hex")}`;
}

/**
 * Convert an actual freshnessseller checkFreshness() result into a
 * deterministic SkillExchangeV2 order draft.
 *
 * Only a fresh, structurally valid Binance result is accepted. This function
 * does not create an order, sign a transaction, or contact a network.
 */
export function freshnessResultToOrderDraft(result) {
  if (!result || typeof result !== "object" || Array.isArray(result)) {
    throw new TypeError("freshness result must be an object");
  }
  if (result.skill !== "check_freshness") {
    throw new TypeError("unexpected source skill");
  }
  if (result.status !== "FRESH" || result.purchaseAllowed !== true) {
    throw new Error("freshness result is not eligible for a paid task");
  }
  if (result.source !== "Binance Spot REST /api/v3/trades") {
    throw new Error("untrusted freshness source");
  }
  if (result.ttlSeconds !== FRESHNESS_TTL_SECONDS) {
    throw new Error("unexpected freshness TTL");
  }
  if (typeof result.symbol !== "string" || result.symbol !== result.symbol.toUpperCase() || !/^[A-Z0-9]{5,20}$/.test(result.symbol)) {
    throw new TypeError("invalid market symbol");
  }

  const { checkedAtMs, eventTimestampMs, ageMs, ageSeconds, expiresAtMs } = result;
  for (const [name, value] of Object.entries({
    checkedAtMs, eventTimestampMs, ageMs, ageSeconds, expiresAtMs,
  })) {
    if (!Number.isSafeInteger(value) || value < 0) {
      throw new TypeError(`${name} must be a non-negative safe integer`);
    }
  }
  if (checkedAtMs <= 0 || eventTimestampMs <= 0 || eventTimestampMs > checkedAtMs || ageMs !== checkedAtMs - eventTimestampMs) {
    throw new Error("freshness timestamps are inconsistent");
  }
  if (ageMs > FRESHNESS_TTL_SECONDS * 1000 ||
      ageSeconds !== Math.floor(ageMs / 1000) ||
      expiresAtMs !== eventTimestampMs + FRESHNESS_TTL_SECONDS * 1000) {
    throw new Error("freshness evidence does not satisfy TTL");
  }

  const evidence = Object.freeze({
    skill: result.skill,
    symbol: result.symbol,
    source: result.source,
    ttlSeconds: result.ttlSeconds,
    checkedAtMs,
    eventTimestampMs,
    ageMs,
    ageSeconds,
    expiresAtMs,
  });

  const canonicalEvidence = JSON.stringify(evidence);
  const skillId = sha256Hex("bnb-data-engine:skill:freshness_analysis:v2");
  const description = `Fresh Binance Spot trade freshness check for ${result.symbol}; TTL=${FRESHNESS_TTL_SECONDS}s`;

  return Object.freeze({
    skill: "freshness_analysis",
    skillId,
    description,
    descriptionHash: sha256Hex(description),
    resultHash: sha256Hex(canonicalEvidence),
    workerCredits: FRESHNESS_WORKER_CREDITS,
    verifierCredits: FRESHNESS_VERIFIER_CREDITS,
    evidence,
  });
}
