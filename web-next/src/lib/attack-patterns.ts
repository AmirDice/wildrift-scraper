const EPS = 1e-9;

export type Channel = { start: number; end: number };

export function periodicHits(first: number, interval: number, window: number, channels: Channel[] = []): number[] {
  const hits: number[] = [];
  for (let time = first; time <= window + EPS;) {
    const channel = channels.find(({ start, end }) => time >= start - EPS && time < end - EPS);
    if (channel) {
      time = channel.end;
      continue;
    }
    hits.push(time);
    time += interval;
  }
  return hits;
}

export function shunpoTimes(first: number, cooldown: number, window: number,
                            daggers: number[], channel?: Channel): number[] {
  const times: number[] = [];
  let daggerIndex = 0;
  let ready = first;
  while (ready <= window + EPS || daggerIndex < daggers.length) {
    if (channel && times.length && ready >= channel.start - 0.35 - EPS && ready < channel.end - EPS) {
      ready = channel.end;
    }
    const dagger = daggers[daggerIndex] ?? Infinity;
    if (dagger <= ready + EPS) {
      // The rank-four clip shows a roughly 1.2s effective cooldown after
      // picking up a dagger. Credit the refund when the dagger is picked up.
      if (times.length) ready = Math.max(dagger + 0.15, ready - cooldown * 0.85);
      daggerIndex++;
      continue;
    }
    if (ready > window + EPS) break;
    times.push(ready);
    ready += cooldown;
  }
  return times;
}

export function spellbladeProcsOnHits(casts: number[], hits: number[], cooldown: number): number {
  const orderedCasts = [...casts].sort((a, b) => a - b);
  let nextCast = 0;
  let readyAt = 0;
  let armedAt = -Infinity;
  let procs = 0;
  for (const hit of hits) {
    while (nextCast < orderedCasts.length && orderedCasts[nextCast] <= hit + EPS) {
      const cast = orderedCasts[nextCast++];
      if (cast + EPS >= readyAt) armedAt = cast;
    }
    if (hit - armedAt > 10) continue;
    procs++;
    readyAt = hit + cooldown;
    armedAt = -Infinity;
  }
  return procs;
}

export function resonanceProcs(hits: number[]): number {
  let stacks = 0;
  let procs = 0;
  let ready = 0;
  for (const hit of [...hits].sort((a, b) => a - b)) {
    if (hit + EPS < ready) continue;
    if (++stacks < 3) continue;
    stacks = 0;
    procs++;
    ready = hit + 5;
  }
  return procs;
}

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
  const mightWindows: { start: number; end: number }[] = [];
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
      if (stacks === 5 && nextHit >= mightUntil) {
        mightUntil = nextHit + 5;
        mightWindows.push({ start: nextHit, end: mightUntil });
      }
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
  return { ticks, ultimate, mightWindows, mightAd };
}
