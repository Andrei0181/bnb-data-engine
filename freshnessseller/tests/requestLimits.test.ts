/**
 * Unit tests for application-level commerce rate limits.
 *
 * The limiter pair is injected, so every test drives a fresh recorder and
 * observes exactly which buckets were consumed and with which keys.
 */
import { test, mock } from "node:test";
import assert from "node:assert/strict";
import { RateLimitExceeded } from "@bnbagent/sdk/utils";
import {
  limitCommerceOperation,
  withTrustedCaller,
  setCommerceRateLimiters,
  isCommerceRateLimitError,
} from "../src/requestLimits.js";

type Recorder = {
  calls: string[];
  limiter: {
    check(key: string, signal?: AbortSignal): void | Promise<void>;
  };
};

function recorder(opts: { hang?: boolean; reject?: Error } = {}): Recorder {
  const calls: string[] = [];
  const limiter = {
    check(key: string, _signal?: AbortSignal): void | Promise<void> {
      calls.push(key);
      if (opts.hang) return new Promise<void>(() => {});
      if (opts.reject) throw opts.reject;
    },
  };
  return { calls, limiter };
}

function install(): { global: Recorder; caller: Recorder } {
  const global = recorder();
  const caller = recorder();
  setCommerceRateLimiters({ global: global.limiter, caller: caller.limiter });
  return { global, caller };
}

function withHeaderEnv(
  name: string | undefined,
  body: () => Promise<void> | void,
): Promise<void> | void {
  const previous = process.env.SELLER_TRUSTED_CALLER_HEADER;
  if (name === undefined) delete process.env.SELLER_TRUSTED_CALLER_HEADER;
  else process.env.SELLER_TRUSTED_CALLER_HEADER = name;
  try {
    return body();
  } finally {
    if (previous === undefined) delete process.env.SELLER_TRUSTED_CALLER_HEADER;
    else process.env.SELLER_TRUSTED_CALLER_HEADER = previous;
  }
}

test.afterEach?.(() => setCommerceRateLimiters(null));

test("global bucket is always consumed, even with no caller identity", async () => {
  await withHeaderEnv("x-edge-caller", async () => {
    const { global, caller } = install();
    await limitCommerceOperation("sell");
    assert.deepEqual(global.calls, ["sell"]);
    assert.deepEqual(caller.calls, []);
  });
});

test("caller bucket is keyed by operation and identity", async () => {
  await withHeaderEnv("x-edge-caller", async () => {
    const { global, caller } = install();
    await withTrustedCaller({ "x-edge-caller": "edge-a" }, () =>
      limitCommerceOperation("sell"),
    );
    assert.deepEqual(global.calls, ["sell", "sell"]);
    assert.deepEqual(caller.calls, ["sell:edge-a"]);
  });
});

test("different callers never share the personal bucket", async () => {
  await withHeaderEnv("x-edge-caller", async () => {
    const { caller } = install();
    await withTrustedCaller({ "x-edge-caller": "edge-a" }, () =>
      limitCommerceOperation("sell"),
    );
    await withTrustedCaller({ "x-edge-caller": "edge-b" }, () =>
      limitCommerceOperation("sell"),
    );
    assert.deepEqual(caller.calls, ["sell:edge-a", "sell:edge-b"]);
  });
});

test("unknown identity never touches the caller bucket", async () => {
  await withHeaderEnv("x-edge-caller", async () => {
    const { caller } = install();
    await withTrustedCaller({}, () => limitCommerceOperation("sell"));
    await withTrustedCaller({ "x-user-id": "spoofed" }, () =>
      limitCommerceOperation("sell"),
    );
    assert.deepEqual(caller.calls, []);
  });
});

test("payload headers are never treated as identities", async () => {
  await withHeaderEnv("x-edge-caller", async () => {
    const { caller } = install();
    await withTrustedCaller(
      { "x-caller-id": "attacker-chosen", "x-edge-caller": "edge-a" },
      () => limitCommerceOperation("sell"),
    );
    assert.deepEqual(caller.calls, ["sell:edge-a"]);
  });
});

test("unset header config disables the personal bucket", async () => {
  await withHeaderEnv(undefined, async () => {
    const { caller } = install();
    await withTrustedCaller({ "x-edge-caller": "edge-a" }, () =>
      limitCommerceOperation("sell"),
    );
    assert.deepEqual(caller.calls, []);
  });
});

test("underscores in the header name are rejected", async () => {
  await withHeaderEnv("x_caller_id", async () => {
    const { caller } = install();
    await withTrustedCaller({ x_caller_id: "edge-a" }, () =>
      limitCommerceOperation("sell"),
    );
    assert.deepEqual(caller.calls, []);
  });
});

test("uppercase env header name matches lowercase request headers", async () => {
  await withHeaderEnv("X-Edge-Caller", async () => {
    const { caller } = install();
    await withTrustedCaller({ "x-edge-caller": "edge-a" }, () =>
      limitCommerceOperation("sell"),
    );
    assert.deepEqual(caller.calls, ["sell:edge-a"]);
  });
});

test("empty, oversized and CRLF header values are rejected", async () => {
  await withHeaderEnv("x-edge-caller", async () => {
    const { caller } = install();
    for (const value of ["", "a".repeat(257), "edge\r\nX-Evil: 1"]) {
      await withTrustedCaller({ "x-edge-caller": value }, () =>
        limitCommerceOperation("sell"),
      );
    }
    assert.deepEqual(caller.calls, []);
  });
});

test("re-injection after clearing switches to the new limiters", async () => {
  await withHeaderEnv("x-edge-caller", async () => {
    const first = install();
    await limitCommerceOperation("sell");
    assert.deepEqual(first.global.calls, ["sell"]);
    setCommerceRateLimiters(null);
    const second = install();
    await limitCommerceOperation("negotiate");
    assert.deepEqual(second.global.calls, ["negotiate"]);
    assert.deepEqual(first.global.calls, ["sell"]);
  });
});

test("hung limiter fails closed within the shared timeout", async () => {
  await withHeaderEnv("x-edge-caller", async () => {
    const hanging = recorder({ hang: true });
    setCommerceRateLimiters({ global: hanging.limiter, caller: recorder().limiter });
    mock.timers.enable({ apis: ["setTimeout"] });
    try {
      const pending = limitCommerceOperation("sell");
      mock.timers.tick(5_000);
      await assert.rejects(pending, (error: unknown) => {
        assert.ok(error instanceof RateLimitExceeded);
        assert.match((error as Error).message, /unavailable/i);
        return true;
      });
    } finally {
      mock.timers.reset();
    }
  });
});

test("limiter rejection propagates the original error", async () => {
  await withHeaderEnv("x-edge-caller", async () => {
    const original = new RateLimitExceeded("custom limit");
    const rejecting = recorder({ reject: original });
    setCommerceRateLimiters({ global: rejecting.limiter, caller: recorder().limiter });
    await assert.rejects(
      limitCommerceOperation("sell"),
      (error: unknown) => error === original,
    );
  });
});

test("isCommerceRateLimitError classifies only rate-limit errors", () => {
  assert.equal(isCommerceRateLimitError(new RateLimitExceeded("x")), true);
  assert.equal(isCommerceRateLimitError(new Error("plain")), false);
  assert.equal(isCommerceRateLimitError(null), false);
  assert.equal(isCommerceRateLimitError("rate limit"), false);
  assert.equal(isCommerceRateLimitError({ name: "RateLimitExceeded" }), false);
});
