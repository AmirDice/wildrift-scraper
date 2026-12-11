/**
 * Battle Sim: the Lab's fight tools, on top of the same engine every other
 * number on the site comes from (lib/engine.ts).
 *
 * The engine is an expected-value calculator: a crit counts at its average.
 * The ONLY randomness in a real fight against a target that stands still is
 * which attacks crit, so that is what the "200 fights" sample: for each build
 * the damage-over-time curve is computed twice, with crit chance forced to 0
 * and to 1, and each simulated fight rolls every attack's crit and follows the
 * curve between the two. A build with no crit chance has no spread, and the
 * result says so rather than inventing one.
 */
import {
  applyScaling, duel, resolveStats, rotationDetail, statsAgainstTarget, targetLockdown, type DuelTarget,
} from "@/lib/engine";

const STEP = 0.25;
const TTK_TEST_WINDOW = 30;
/** Seconds per action in the scripted opener; matches the engine's combo budget. */
export const COMBO_ACTION_SEC = 0.45;
export const COMBO_MAX_ACTIONS = 8;           // 8 x 0.45 = 3.6 s, inside the engine's 4 s opener window

export interface FightBuild { label: string; items: string[]; runes: string[] }

export interface FightSample {
  label: string;
  runs: number;
  /** Time-to-kill of every run that killed inside the cap, sorted. */
  kills: number[];
  /** Every run in order, null where it did not kill: what head-to-head pairs. */
  runTimes: (number | null)[];
  killRate: number;
  median: number | null;
  p10: number | null;
  p90: number | null;
  /** The expected-value answer (average crit), the same number the duel shows. */
  expectedTtk: number | null;
  critChance: number;
  deterministic: boolean;
  dpsMedian: number | null;
  byType: { physical: number; magic: number; true: number };
}

function rng(seed: number) {
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function statsFor(name: string, b: FightBuild, level: number, scaled: boolean) {
  const st = resolveStats(name, level, b.items, b.runes);
  if (!st) return null;
  if (scaled) applyScaling(name, b.items, b.runes, level, st);
  return st;
}

/** Health a fight has to remove: the bar, less execute, plus unstrippable shield. */
function needOf(st: any, target: DuelTarget): number {
  return target.hp * (1 - (st.execute ?? 0)) + (target.shield ?? 0) * (1 - (st.shieldCut ?? 0));
}

export function simulateFights(name: string, build: FightBuild, target: DuelTarget,
                               level = 15, scaled = false, runs = 200, cap = 20, seed = 7): FightSample | null {
  const st = statsFor(name, build, level, scaled);
  const base = duel(name, build.items, build.runes, target, level, cap, scaled);
  if (!st || !base) return null;
  const lockdown = targetLockdown(st, target);
  const foe = statsAgainstTarget({ ...st, fightClock: true }, target);
  const need = needOf(st, target);
  const healRate = (target.sustainPerSec ?? 0) * (1 - (st.grievousWounds ?? 0));
  const crit = Math.max(0, Math.min(1, Number(st.crit) || 0));

  // Damage-over-time with no crits and with every attack critting, plus how
  // many attacks have landed by each tick.
  const ticks: { t: number; d0: number; d1: number; n: number }[] = [];
  for (let t = STEP; t <= cap + 1e-9; t += STEP) {
    const acting = Math.max(0, t - lockdown);
    if (acting <= 0) { ticks.push({ t, d0: 0, d1: 0, n: 0 }); continue; }
    const lo = rotationDetail(name, { ...foe, crit: 0 }, target, acting, level);
    const hi = crit > 0 ? rotationDetail(name, { ...foe, crit: 1 }, target, acting, level) : lo;
    ticks.push({ t, d0: lo.damage, d1: hi.damage, n: lo.autos });
  }
  // 0% or 100% crit: every fight is the same, so there is nothing to sample.
  const deterministic = crit === 0 || crit >= 1 || ticks.every((k) => Math.abs(k.d1 - k.d0) < 1e-6);
  const maxAutos = Math.max(1, ...ticks.map((k) => k.n));
  const roll = rng(seed);
  const kills: number[] = [];
  const runTimes: (number | null)[] = [];
  const total = deterministic ? 1 : runs;
  for (let r = 0; r < total; r++) {
    let hit: number | null = null;
    const crits = new Array(maxAutos + 1).fill(0);
    for (let i = 1; i <= maxAutos; i++) crits[i] = crits[i - 1] + (roll() < crit ? 1 : 0);
    for (const k of ticks) {
      const share = deterministic ? crit : (k.n ? crits[k.n] / k.n : 0);
      const dealt = k.d0 + share * (k.d1 - k.d0);
      if (dealt >= need + healRate * k.t) { hit = Math.round(k.t * 100) / 100; break; }
    }
    if (hit != null) kills.push(hit);
    runTimes.push(hit);
  }
  if (deterministic) while (runTimes.length < runs) runTimes.push(runTimes[0] ?? null);
  const list = deterministic ? Array(runs).fill(kills[0]).filter((x) => x != null) : kills;
  list.sort((a, b) => a - b);
  const q = (p: number) => (list.length ? list[Math.min(list.length - 1, Math.floor(p * list.length))] : null);
  const median = q(0.5);
  return {
    label: build.label, runs, kills: list, runTimes, killRate: list.length / runs,
    median, p10: q(0.1), p90: q(0.9), expectedTtk: base.ttk, critChance: crit, deterministic,
    dpsMedian: median ? Math.round(need / median) : null, byType: base.byType,
  };
}

export interface HeadToHead { a: FightSample; b: FightSample; aWins: number; bWins: number; ties: number }

/** Two builds, the same target, paired run by run: how often each kills first. */
export function headToHead(name: string, a: FightBuild, b: FightBuild, target: DuelTarget,
                           level = 15, scaled = false, runs = 200): HeadToHead | null {
  const sa = simulateFights(name, a, target, level, scaled, runs, TTK_TEST_WINDOW, 7);
  const sb = simulateFights(name, b, target, level, scaled, runs, TTK_TEST_WINDOW, 11);
  if (!sa || !sb) return null;
  let aWins = 0, bWins = 0, ties = 0;
  for (let i = 0; i < runs; i++) {
    const ta = sa.runTimes[i] ?? Infinity, tb = sb.runTimes[i] ?? Infinity;
    if (ta < tb) aWins++; else if (tb < ta) bWins++; else ties++;
  }
  return { a: sa, b: sb, aWins, bWins, ties };
}

export interface ComboBurst {
  seconds: number;
  damage: number;
  byType: { physical: number; magic: number; true: number };
  /** Share of the target's health the combo removes. */
  share: number;
  kills: boolean;
}

/** One scripted opener (slots and "auto"), timed at COMBO_ACTION_SEC per action. */
export function comboBurst(name: string, build: FightBuild, target: DuelTarget, combo: string[],
                           level = 15, scaled = false): ComboBurst | null {
  const st = statsFor(name, build, level, scaled);
  if (!st || !combo.length) return null;
  const seq = combo.slice(0, COMBO_MAX_ACTIONS);
  // The window holds exactly this many actions: floor(window / 0.45) = length.
  const seconds = Math.round((seq.length * COMBO_ACTION_SEC + 0.01) * 100) / 100;
  const d = rotationDetail(name, { ...st, comboOverride: seq }, target, seconds, level);
  const need = needOf(st, target);
  return {
    seconds, damage: Math.round(d.damage),
    byType: { physical: Math.round(d.byType.physical), magic: Math.round(d.byType.magic), true: Math.round(d.byType.true) },
    share: need > 0 ? d.damage / need : 0, kills: d.damage >= need,
  };
}

export interface WindowRow { seconds: number; damage: number; dps: number; killsUpTo: number }

/** Damage, DPS and the largest health bar (at these resistances) each window removes. */
export function shortWindows(name: string, build: FightBuild, target: DuelTarget,
                             level = 15, scaled = false, windows = [3, 5, 10]): WindowRow[] {
  const st = statsFor(name, build, level, scaled);
  if (!st) return [];
  const foe = statsAgainstTarget({ ...st, fightClock: true }, target);
  return windows.map((w) => {
    const d = rotationDetail(name, foe, target, w, level).damage;
    const execute = st.execute ?? 0;
    return { seconds: w, damage: Math.round(d), dps: Math.round(d / w), killsUpTo: Math.round(d / Math.max(0.01, 1 - execute)) };
  });
}
