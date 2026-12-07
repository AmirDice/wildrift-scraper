const { test } = require("node:test");
const assert = require("node:assert/strict");
const { duelSummary } = require("../src/lib/duel-summary.ts");

const fight = (verdict, you, them) =>
  Object.freeze({
    verdict,
    you: Object.freeze({ ttk: you }),
    them: Object.freeze({ ttk: them }),
  });

test("a late opponent wins at their kill time plus the engage delay", () => {
  assert.deepEqual(duelSummary(fight("them", null, 5.75), 0.5), {
    yourClock: null,
    theirClock: 6.25,
    duration: 6.25,
  });
});
test("your late-starting rotation uses the same shared clock", () => {
  assert.deepEqual(duelSummary(fight("you", 3.25, 8), -0.5), {
    yourClock: 3.75,
    theirClock: 8,
    duration: 3.75,
  });
});
test("simultaneous engagement preserves the original result", () => {
  assert.equal(duelSummary(fight("them", null, 5.75), 0).duration, 5.75);
});
test("a close trade displays the later shared clock", () => {
  assert.equal(duelSummary(fight("trade", 3, 2.75), 0.5).duration, 3.25);
});
test("a stalemate has no invented kill duration", () => {
  assert.deepEqual(duelSummary(fight("stalemate", null, null), 0), {
    yourClock: null,
    theirClock: null,
    duration: null,
  });
});
