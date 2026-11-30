# Skill Exchange V2 — isolated BNB testnet experiment

**Status: В разработке.** This folder is a separate experiment. It does not replace the earlier `skill_exchange/` prototype, the existing ERC-8183 seller, the trading bot, or any deployed contract.

## What this version adds

- `contracts/SkillExchangeV2.sol`: a standalone Solidity escrow ledger using demo credits only.
- Separate buyer, worker, and verifier roles. Worker and verifier must be different addresses.
- Escrow at order creation; separate worker/verifier credit payouts after a passing audit.
- Full refund after a failed audit, or buyer refund after the deadline.
- No ERC-20, no native BNB transfers, no payable functions, no wallet signing, and no withdrawal path.
- `freshnessAdapter.mjs`: converts a real `checkFreshness()` response from `freshnessseller/src/freshnessCheck.ts` into an order draft. Stale or unavailable results are rejected.

## Demo economics

The contract owner can mint non-transferable accounting credits in the contract ledger. The faucet is capped at 10,000 credits per call and 1,000,000 credits total. Credits have no token backing and no monetary value.

Freshness task example: 30 credits to the worker and 8 credits to the independent verifier.

## Adapter tests

Requires Node.js 18+:

```bash
node --test skill_exchange_v2/freshnessAdapter.test.mjs
```

## Deployment boundary

The Solidity source is **not deployed** by this commit. No private key, wallet file, RPC credential, or transaction is used here. Compile, review, test, and deploy it to BNB testnet only as a separate explicitly controlled step. Record its new address and deployment transaction independently; do not reuse the address of the previous contract.

The adapter produces hashes and a draft only. It does not itself create on-chain orders. An authorized client must submit the order, worker result hash, and independent verifier decision.

## Verification limitation

The chain stores the result hash and verifier's decision; it cannot prove that the off-chain Binance data was genuine by itself. The verifier must independently inspect the evidence and recompute the hash before calling `verifyResult`.
