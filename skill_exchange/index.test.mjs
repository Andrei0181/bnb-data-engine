import test from "node:test";
import assert from "node:assert/strict";
import { createOrder, settleOrder } from "./index.mjs";

test("creates an order and reserves the skill price", () => {
  const order = createOrder({
    id: "demo-1",
    description: "Check BNB RPC freshness report",
    skill: "freshness_analysis",
    budget: 50,
    balance: 100,
  });
  assert.equal(order.escrowCredits, 38);
  assert.equal(order.balanceAfterEscrow, 62);
  assert.equal(order.status, "escrowed");
});

test("rejects a budget below the combined skill and audit price", () => {
  assert.throws(() => createOrder({
    id: "demo-2",
    description: "Audit a BNB RPC endpoint",
    skill: "rpc_audit",
    budget: 49,
    balance: 100,
  }), /budget is below/);
});

test("pays worker and verifier only after independent verification", () => {
  const order = createOrder({
    id: "demo-3",
    description: "Validate freshness and endpoint response",
    skill: "rpc_audit",
    budget: 50,
    balance: 100,
  });
  const result = settleOrder(order, {
    result: "Endpoint check completed with timestamp and response evidence.",
    verification: { passed: true, checkId: "audit-001" },
  });
  assert.equal(result.status, "settled");
  assert.equal(result.workerPayout, 40);
  assert.equal(result.verifierPayout, 10);
  assert.equal(result.refundCredits, 0);
});

test("refunds escrow when verification does not pass", () => {
  const order = createOrder({
    id: "demo-4",
    description: "Check BNB data quality for a sample",
    skill: "data_quality",
    budget: 50,
    balance: 100,
  });
  const result = settleOrder(order, {
    result: "Sample inspected; duplicate and missing-value checks listed.",
    verification: { passed: false, checkId: "audit-002" },
  });
  assert.equal(result.status, "refunded");
  assert.equal(result.refundCredits, 44);
});
