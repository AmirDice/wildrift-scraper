const { test } = require("node:test");
const assert = require("node:assert/strict");
const { DUEL_OPENINGS, duelSummary } = require("../src/lib/duel-summary.ts");
const { championTarget, duel, dummyTarget, mutualDuel, resolveStats, rotationDetail } =
  require("../src/lib/engine.ts");
const { simulateFights } = require("../src/lib/battle-sim.ts");
const engineData = require("../src/data/engine.json");

test("level-one Yi kills on Double Strike with the recorded Blade and Lethal Tempo", (t) => {
  const yi = engineData.champions["Master Yi"];
  const formula = engineData.formulas["Master Yi"];
  const items = ["blade-of-the-ruined-king"];
  const blade = engineData.itemFx[items[0]];
  const originalOrder = yi.skillOrder;
  const originalCombo = formula.combo;
  const originalBladeDamage = blade.onHitPctCurrentHp;
  t.after(() => {
    yi.skillOrder = originalOrder;
    formula.combo = originalCombo;
    blade.onHitPctCurrentHp = originalBladeDamage;
  });
  yi.skillOrder = { "3": [1] };
  formula.combo = ["3", "auto", "auto", "auto", "auto"];
  // This clip predates the 7.3h melee item buff.
  blade.onHitPctCurrentHp = 8;

  const secondary = ["Unshakeable", "Bone Plating", "Overgrowth", "Legend: Alacrity"];
  const runes = ["Lethal Tempo", ...secondary];
  const stats = resolveStats("Master Yi", 1, items, runes);
  const target = { ...dummyTarget(630, 30, 38), sustainPerSec: 1.4 };
  assert.equal(stats.lethalTempo.asPctPerStack, 6);
  assert.ok(!stats.timedSteroids.some((buff) => buff.slot === "4"));
  const first = rotationDetail("Master Yi", stats, target, 0.25, 1);
  assert.equal(Math.round(first.byType.true), 42);
  assert.equal(Math.round(first.byType.physical), 117);
  const withTempo = duel("Master Yi", items, runes, target, 1);
  const withoutTempo = duel("Master Yi", items, secondary, target, 1);
  assert.ok(Math.abs(withTempo.ttk - 2.84) <= 0.25);
  assert.equal(withTempo.autos, 4);
  assert.equal(withTempo.byType.true, Math.round(5 * first.byType.true));
  assert.ok(withTempo.ttk < withoutTempo.ttk);
});

test("Darius gains five-stack ultimate damage only after applying Hemorrhage", () => {
  const stats = resolveStats("Darius", 5, [],
    ["Conqueror", "Unshakeable", "Second Wind", "Perseverance", "Gathering Storm"]);
  const target = dummyTarget(10000, 100, 100);
  const early = rotationDetail("Darius", { ...stats, comboOverride: ["4"] }, target, 3.5, 5);
  const beforeFive = rotationDetail("Darius", stats, target, 4.25, 5);
  const afterFive = rotationDetail("Darius", stats, target, 5, 5);
  const stacked = rotationDetail("Darius", {
    ...stats, comboOverride: ["auto", "auto", "auto", "auto", "auto", "auto", "4"],
  }, target, 3.5, 5);
  assert.ok(Math.abs(stacked.bySlot["4"] - 404) <= 2);
  assert.ok(early.bySlot["4"] < stacked.bySlot["4"]);
  assert.equal(stacked.byType.true, stacked.bySlot["4"]);
  assert.ok(stacked.bySlot.P > 0);
  assert.equal(beforeFive.byType.true, 0);
  assert.equal(afterFive.casts["4"].casts, 1);
  assert.ok(afterFive.byType.true > early.byType.true);
});

test("Jinx's rocket applies the build's crit damage in short and sustained fights", () => {
  const target = dummyTarget(3000, 100, 100);
  const stats = resolveStats("Jinx", 15, ["infinity-edge"], []);
  const autoHit = (window, crit) => {
    const r = rotationDetail("Jinx", { ...stats, crit }, target, window, 15);
    return r.autoDamage / r.autos;
  };
  for (const window of [3.6, 8]) {
    const normal = autoHit(window, 0);
    const critical = autoHit(window, 1);
    assert.ok(Math.abs(normal - stats.ad * 1.12 / 2) < 1e-6);
    assert.ok(Math.abs(critical / normal - stats.critMult) < 1e-6);
    assert.ok(Math.abs(autoHit(window, 0.5) - (normal + critical) / 2) < 1e-6);
  }
});

test("Tibbers deals 15 timed single-target hits and only pounces after the lockout", () => {
  const target = dummyTarget(10000, 100, 100);
  const stats = resolveStats("Annie", 8, [], []);
  const ultDamage = (time, combo) => rotationDetail("Annie", { ...stats, comboOverride: combo }, target, time, 8);
  assert.equal(ultDamage(1, ["4", "4"]).bySlot["4"], 65);
  assert.equal(ultDamage(1.25, ["4"]).bySlot["4"], 100);
  assert.equal(ultDamage(2.5, ["auto", "4"]).bySlot["4"], 135);
  assert.equal(ultDamage(3, ["auto", "auto", "4"]).bySlot["4"], 135);
  const latePounce = ultDamage(3.2, ["4", "auto", "auto", "auto", "auto", "4"]);
  assert.equal(latePounce.casts["4"].casts, 2);
  assert.equal(latePounce.bySlot["4"], 65 + 3 * 35 + 35);
  const early = ultDamage(5);
  const full = ultDamage(20);
  assert.equal(full.bySlot["4"] - early.bySlot["4"], 11 * 35);
});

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
