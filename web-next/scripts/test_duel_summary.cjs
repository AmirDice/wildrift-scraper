const { test } = require("node:test");
const assert = require("node:assert/strict");
const { DUEL_OPENINGS, duelSummary } = require("../src/lib/duel-summary.ts");
const { mutualDuel, resolveStats } = require("../src/lib/engine.ts");

const fight = (verdict, yourClock, theirClock) =>
  Object.freeze({ verdict, yourClock, theirClock });

test("a late opponent wins at their kill time plus the engage delay", () => {
  assert.deepEqual(duelSummary(fight("them", null, 6.25)), {
    yourClock: null,
    theirClock: 6.25,
    duration: 6.25,
  });
});
test("your late-starting rotation uses the same shared clock", () => {
  assert.deepEqual(duelSummary(fight("you", 3.75, 8)), {
    yourClock: 3.75,
    theirClock: 8,
    duration: 3.75,
  });
});
test("simultaneous engagement preserves the original result", () => {
  assert.equal(duelSummary(fight("them", null, 5.75)).duration, 5.75);
});
test("a close trade displays the later shared clock", () => {
  assert.equal(duelSummary(fight("trade", 3, 3.25)).duration, 3.25);
});
test("a stalemate has no invented kill duration", () => {
  assert.deepEqual(duelSummary(fight("stalemate", null, null)), {
    yourClock: null,
    theirClock: null,
    duration: null,
  });
});

const mirror = ["trinity-force", "black-cleaver"];
const stronger = [...mirror, "deaths-dance", "steraks-gage", "guardian-angel"];
const weaker = ["black-cleaver"];

function run(yourItems, theirItems, opening, cap = 20) {
  const result = mutualDuel("Garen", yourItems, [], "Garen", theirItems, [], 15, cap, false,
    DUEL_OPENINGS[opening].headStart);
  assert.ok(result);
  return result;
}

test("the three opening controls tie or flip identical no-crit Garen builds", () => {
  assert.equal(resolveStats("Garen", 15, mirror, []).crit, 0);
  const same = run(mirror, mirror, "same");
  const you = run(mirror, mirror, "you");
  const them = run(mirror, mirror, "them");
  assert.equal(same.verdict, "trade");
  assert.equal(same.margin, 0);
  assert.equal(you.verdict, "you");
  assert.equal(them.verdict, "them");
  assert.equal(you.theirClock - you.yourClock, DUEL_OPENINGS.you.headStart);
  assert.equal(them.yourClock - them.theirClock, DUEL_OPENINGS.you.headStart);
  assert.equal(duelSummary(you).duration, duelSummary(same).duration);
  assert.equal(duelSummary(them).duration, duelSummary(same).duration);
  assert.equal(you.survivorHp, them.survivorHp);
});

test("the stronger Garen still wins when either side starts second", () => {
  const you = run(stronger, weaker, "them");
  const them = run(weaker, stronger, "you");
  assert.equal(you.verdict, "you");
  assert.equal(them.verdict, "them");
  assert.equal(duelSummary(you).duration, you.you.ttk + DUEL_OPENINGS.you.headStart);
  assert.equal(duelSummary(them).duration, duelSummary(you).duration);
});

test("the shared test window includes kills on the cutoff and excludes later kills", () => {
  const delay = DUEL_OPENINGS.you.headStart;
  const baseline = run(stronger, weaker, "same");
  assert.notEqual(baseline.you.ttk, null);
  const end = baseline.you.ttk + delay;
  const late = run(stronger, weaker, "them", end - 0.25);
  assert.equal(late.you.ttk, baseline.you.ttk, "the full rotation still has a kill");
  assert.equal(late.verdict, "stalemate");
  assert.equal(late.yourClock, null);
  assert.equal(duelSummary(late).duration, null);
  const onCutoff = run(stronger, weaker, "them", end);
  assert.equal(onCutoff.verdict, "you");
  assert.equal(duelSummary(onCutoff).duration, end);
});
