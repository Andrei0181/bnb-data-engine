/**
 * BNB Skill Exchange — isolated demo settlement module.
 * No network calls, private keys, wallet access, or real transfers.
 */

export const SKILLS = Object.freeze({
  freshness_analysis: Object.freeze({ label: "Freshness analysis", worker: 30, verifier: 8 }),
  rpc_audit: Object.freeze({ label: "RPC endpoint audit", worker: 40, verifier: 10 }),
  data_quality: Object.freeze({ label: "Data quality check", worker: 35, verifier: 9 }),
});

const asPositiveInt = (value, name) => {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new TypeError(`${name} must be a non-negative safe integer`);
  }
  return value;
};

export function createOrder({ id, description, skill, budget, balance }) {
  if (typeof id !== "string" || !id.trim()) throw new TypeError("id is required");
  if (typeof description !== "string" || description.trim().length < 8) {
    throw new TypeError("description must contain at least 8 characters");
  }
  const pricing = SKILLS[skill];
  if (!pricing) throw new RangeError("unsupported skill");
  asPositiveInt(budget, "budget");
  asPositiveInt(balance, "balance");

  const workerCredits = pricing.worker;
  const verifierCredits = pricing.verifier;
  const escrowCredits = workerCredits + verifierCredits;
  if (budget < escrowCredits) throw new RangeError("budget is below the skill price");
  if (balance < escrowCredits) throw new RangeError("insufficient demo balance");

  return Object.freeze({
    id,
    description: description.trim(),
    skill,
    skillLabel: pricing.label,
    workerCredits,
    verifierCredits,
    escrowCredits,
    status: "escrowed",
    balanceAfterEscrow: balance - escrowCredits,
  });
}

/**
 * Settlement requires an independently supplied verification result.
 * This module does not claim that a language model performed the work.
 */
export function settleOrder(order, { result, verification }) {
  if (!order || order.status !== "escrowed") {
    throw new Error("order is not awaiting settlement");
  }
  const hasResult = typeof result === "string" && result.trim().length >= 20;
  const verified = verification?.passed === true &&
    typeof verification.checkId === "string" &&
    verification.checkId.trim().length > 0;

  if (!hasResult || !verified) {
    return Object.freeze({
      orderId: order.id,
      status: "refunded",
      workerPayout: 0,
      verifierPayout: 0,
      refundCredits: order.escrowCredits,
      reason: !hasResult ? "missing_or_short_result" : "verification_not_passed",
    });
  }

  return Object.freeze({
    orderId: order.id,
    status: "settled",
    workerPayout: order.workerCredits,
    verifierPayout: order.verifierCredits,
    refundCredits: 0,
    verificationId: verification.checkId,
  });
}
