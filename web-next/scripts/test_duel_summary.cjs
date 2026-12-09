const { test } = require("node:test");
const assert = require("node:assert/strict");
const { DUEL_OPENINGS, duelSummary } = require("../src/lib/duel-summary.ts");
const { championTarget, duel, dummyTarget, mutualDuel, resolveStats, rotationDetail } =
  require("../src/lib/engine.ts");
const { simulateFights } = require("../src/lib/battle-sim.ts");

test("the damage split includes health-threshold amplification in both rotation paths", () => {
  const target = dummyTarget(1000, 40, 35);
  const stats = resolveStats("Lux", 15, ["infinity-orb"], ["Cut Down"]);
  const withoutThreshold = { ...stats, targetThresholdAmps: [] };
  for (const window of [3, 8]) {
    const result = rotationDetail("Lux", stats, target, window, 15);
    const baseline = rotationDetail("Lux", withoutThreshold, target, window, 15);
    assert.ok(result.damage > baseline.damage);
    const { physical, magic, true: trueDamage } = result.byType;
    assert.ok(Math.abs(result.damage - physical - magic - trueDamage) < 1e-6);
  }
});

test("the scripted opener never reports more landed attacks than possible attacks", () => {
  const stats = resolveStats("Annie", 1, [], []);
  const result = rotationDetail("Annie", stats, dummyTarget(1000), 2, 1);
  assert.ok(result.autos > 0);
  assert.ok(result.autos <= result.autosIdeal);
});

test("a fully locked duel records zero actions and damage", () => {
  const target = { ...dummyTarget(1000), stasisSec: 2 };
  const result = duel("Annie", [], [], target, 15, 1);
  assert.equal(result.ttk, null);
  assert.equal(result.damage, 0);
  assert.equal(result.autos, 0);
  assert.equal(result.autosIdeal, 0);
  assert.deepEqual(result.casts, []);
});

test("repeated fights use the same anti-attack gear as the expected duel", () => {
  const build = { label: "On-hit", items: ["blade-of-the-ruined-king", "wits-end"], runes: ["Lethal Tempo"] };
  const target = championTarget("Malphite", 15, ["frozen-heart", "plated-steelcaps"], []);
  assert.ok(target.basicAttackDr > 0 && target.asSlow > 0);
  const result = simulateFights("Master Yi", build, target);
  const unprotected = simulateFights("Master Yi", build, { ...target, basicAttackDr: 0, asSlow: 0 });
  assert.equal(result.expectedTtk, null);
  assert.equal(result.killRate, 0);
  assert.equal(unprotected.killRate, 1);
});

test("repeated fights use the full precision of the lockdown clock", () => {
  const target = { ...dummyTarget(1), stasisSec: 0.249 };
  const result = simulateFights("Annie", { label: "No items", items: [], runes: [] }, target, 15, false, 4, 0.25);
  assert.equal(result.expectedTtk, 0.25);
  assert.deepEqual(result.runTimes, [0.25, 0.25, 0.25, 0.25]);
});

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
