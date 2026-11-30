import test from "node:test";
import assert from "node:assert/strict";
import { freshnessResultToOrderDraft } from "./freshnessAdapter.mjs";

const valid = {
  skill: "check_freshness",
  symbol: "BTCUSDT",
  status: "FRESH",
  purchaseAllowed: true,
  source: "Binance Spot REST /api/v3/trades",
  ttlSeconds: 300,
  checkedAtMs: 1_700_000_100_000,
  eventTimestampMs: 1_700_000_099_000,
  ageMs: 1_000,
  ageSeconds: 1,
  expiresAtMs: 1_700_000_399_000,
};

test("converts a valid fresh market-data result into deterministic order draft", () => {
  const draft = freshnessResultToOrderDraft(valid);
  assert.equal(draft.skill, "freshness_analysis");
  assert.equal(draft.workerCredits, 30);
  assert.equal(draft.verifierCredits, 8);
  assert.match(draft.skillId, /^0x[0-9a-f]{64}$/);
  assert.match(draft.descriptionHash, /^0x[0-9a-f]{64}$/);
  assert.match(draft.resultHash, /^0x[0-9a-f]{64}$/);
  assert.equal(draft.evidence.symbol, "BTCUSDT");
});

test("rejects stale market data", () => {
  assert.throws(
    () => freshnessResultToOrderDraft({ ...valid, status: "STALE_NO_CHARGE", purchaseAllowed: false }),
    /not eligible/,
  );
});

test("rejects unavailable or non-fresh data", () => {
  assert.throws(
    () => freshnessResultToOrderDraft({ ...valid, status: "SOURCE_UNAVAILABLE", purchaseAllowed: false }),
    /not eligible/,
  );
});

test("rejects a forged/unknown source and incorrect TTL", () => {
  assert.throws(() => freshnessResultToOrderDraft({ ...valid, source: "unknown" }), /untrusted/);
  assert.throws(() => freshnessResultToOrderDraft({ ...valid, ttlSeconds: 600 }), /TTL/);
});

test("rejects inconsistent timestamps and altered expiry", () => {
  assert.throws(() => freshnessResultToOrderDraft({ ...valid, ageMs: 0 }), /inconsistent/);
  assert.throws(() => freshnessResultToOrderDraft({ ...valid, expiresAtMs: 1 }), /TTL/);
});

test("returns stable hashes for identical evidence", () => {
  assert.equal(
    freshnessResultToOrderDraft(valid).resultHash,
    freshnessResultToOrderDraft({ ...valid }).resultHash,
  );
});
