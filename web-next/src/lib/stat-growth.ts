/**
 * Levels of growth a champion has at `level`, on the game's curve.
 *
 * Wild Rift grows every base stat by perLevel x (0.7 + 0.04 x l) per level l
 * gained: the curve patch 7.3 published for attack speed, and the one the CN
 * app's level 1-15 stat tables follow for health, mana, AD, armor and MR on
 * all 138 champions measured (2026-12-06). It totals exactly 14 at level 15,
 * so level-15 stats match the old straight line (perLevel x (level - 1));
 * levels between are lower, by up to 7% of total growth at level 8.
 *
 * Closed form of the sum over l = 1..level-1. Mirrors level_steps in
 * web/fight_engine.py; the two engines must agree (scripts/engine_parity).
 */
export function levelSteps(level: number): number {
  const n = Math.max(0, level - 1);
  return 0.7 * n + 0.02 * n * (n + 1);
}
