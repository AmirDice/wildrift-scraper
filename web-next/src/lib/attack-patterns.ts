const EPS = 1e-9;

export type TimedStrike = { time: number; attackRatio: number };

type AttackCadence = {
  baseAs: number;
  baseAsPct: number;
  innateAsBonus: number;
  externalAsMult?: number;
  lethalTempo?: { fullStacks: number; asPctPerStack: number };
};

export function yiStrikes(window: number, stats: AttackCadence, highlanderPct: number, first: number,
                          useHighlander: boolean): TimedStrike[] {
  const strikes: TimedStrike[] = [];
  const lt = stats.lethalTempo;
  const basePct = stats.baseAsPct - highlanderPct;
  for (let time = first, attacks = 1; time <= window + EPS; attacks++) {
    strikes.push({ time, attackRatio: 1 });
    if (attacks % 4 === 0 && time + 0.2 <= window + EPS)
      strikes.push({ time: time + 0.2, attackRatio: 0.5 });
    const rage = useHighlander && time < first + 7 ? highlanderPct : 0;
    const tempo = lt ? Math.min(attacks, lt.fullStacks) * lt.asPctPerStack : 0;
    const speed = stats.baseAs * (1 + stats.innateAsBonus + (basePct + rage + tempo) / 100);
    time += 1 / Math.max(0.1, Math.min(3, speed) * (stats.externalAsMult ?? 1));
  }
  return strikes;
}

// Riot published the per-level curve in 2.3 and added 10 AD at every level in 6.1d.
const MIGHT_AD = [32, 40, 48, 56, 68, 80, 92, 104, 122, 140, 158, 176, 196, 216, 236];

export function dariusHemorrhage(hits: number[], window: number, level: number, conquerorAd: number,
                                 ultimateTime: number | null) {
  const applications = hits.map((time) => ({ time, isUltimate: false }));
  if (ultimateTime != null) applications.push({ time: ultimateTime, isUltimate: true });
  applications.sort((a, b) => a.time - b.time);
  let stacks = 0, conqueror = 0, expires = -Infinity, mightUntil = -Infinity, index = 0;
  const ticks: { stacks: number; bonusAd: number }[] = [];
  let ultimate: { stacks: number; bonusAd: number } | null = null;
  let nextTick = applications.length ? applications[0].time + 1 : Infinity;
  const mightAd = MIGHT_AD[Math.max(0, Math.min(MIGHT_AD.length - 1, level - 1))];
  const bonusAd = (time: number) => conqueror * conquerorAd + (time < mightUntil ? mightAd : 0);

  while (Math.min(applications[index]?.time ?? Infinity, nextTick) <= window + EPS) {
    const nextHit = applications[index]?.time ?? Infinity;
    if (nextHit <= nextTick + EPS) {
      if (nextHit >= expires) {
        stacks = 0;
        nextTick = nextHit + 1;
      }
      if (applications[index].isUltimate) ultimate = { stacks, bonusAd: bonusAd(nextHit) };
      stacks = nextHit < mightUntil ? 5 : Math.min(5, stacks + 1);
      if (stacks === 5 && nextHit >= mightUntil) mightUntil = nextHit + 5;
      conqueror = Math.min(6, conqueror + 1);
      expires = nextHit + 5;
      index++;
    } else {
      if (nextTick <= expires + EPS) {
        ticks.push({ stacks, bonusAd: bonusAd(nextTick) });
        nextTick += 1;
      } else nextTick = Infinity;
    }
  }
  return { ticks, ultimate };
}
