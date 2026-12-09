import assert from "node:assert/strict";
import { test } from "node:test";
import { peekAgentQuota, withAgentQuota } from "../src/lib/agent-quota";
import { KV_CONFIGURED } from "../src/lib/kv";

assert.equal(KV_CONFIGURED, false, "Run quota tests without Redis credentials");

test("a missing or failed AI reply restores the allowance for a retry", async () => {
  const ip = "agent-retry-test";
  for (const generate of [
    async () => null,
    async () => { throw new Error("model request timed out"); },
  ]) {
    const failed = await withAgentQuota(null, ip, false, generate);
    assert.equal(failed.kind, "failed");
    assert.equal(failed.quota?.used, 0);
    assert.equal(failed.quota?.remaining, 1);
  }
  const success = await withAgentQuota(null, ip, false, async () => "An answer");
  assert.equal(success.kind, "answered");
  assert.equal(success.answer, "An answer");
  assert.equal(success.quota.remaining, 0);
  assert.equal((await peekAgentQuota(null, ip)).used, 1);
  const limited = await withAgentQuota(null, ip, false, async () => assert.fail("ran out of allowance"));
  assert.equal(limited.kind, "limited");
});

test("parallel requests cannot both use the same remaining question", async () => {
  const ip = "agent-parallel-test";
  let finish!: (answer: string | null) => void;
  const reply = new Promise<string | null>((resolve) => { finish = resolve; });
  const first = withAgentQuota(null, ip, false, () => reply);
  const second = await withAgentQuota(null, ip, false, async () => assert.fail("no free reservation"));
  assert.equal(second.kind, "limited");

  finish(null);
  await first;
  assert.equal((await peekAgentQuota(null, ip)).remaining, 1);
});

test("a refund after midnight cannot restore a question already used the next day", async (t) => {
  const before = new Date("2026-12-09T23:59:50Z");
  t.mock.timers.enable({ apis: ["Date"], now: before });
  const ip = "agent-midnight-test";
  let finish!: (answer: null) => void;
  const reply = new Promise<null>((resolve) => { finish = resolve; });
  const yesterday = withAgentQuota(null, ip, false, () => reply);

  t.mock.timers.setTime(Date.parse("2026-12-10T00:00:10Z"));
  assert.equal((await withAgentQuota(null, ip, false, async () => "Today")).kind, "answered");
  finish(null);
  const refund = await yesterday;
  assert.equal(refund.kind, "failed");
  assert.equal(refund.quota?.remaining, 0);
  assert.equal((await peekAgentQuota(null, ip)).used, 1);

  t.mock.timers.setTime(before.getTime());
  assert.equal((await peekAgentQuota(null, ip)).used, 0);
});

test("unlimited accounts keep unlimited access and record only successful answers", async () => {
  const ip = "agent-unlimited-test";
  const first = await withAgentQuota(null, ip, true, async () => "One answer");
  const second = await withAgentQuota(null, ip, true, async () => "Another answer");
  assert.equal(first.kind, "answered");
  assert.equal(second.kind, "answered");
  const failed = await withAgentQuota(null, ip, true, async () => null);
  assert.equal(failed.kind, "failed");
  assert.equal(failed.quota?.unlimited, true);
  assert.equal(failed.quota?.used, 2);
});
