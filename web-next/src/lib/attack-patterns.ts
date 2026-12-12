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

type AkaliAction = { time: number; slot: "1" | "2" | "3" | "4" | "auto"; recast?: boolean };

export function akaliActions(window: number, attackSpeed: number,
                             qCooldown?: number, wCooldown?: number, eCooldown?: number,
                             hasUltimate = false): AkaliAction[] {
  const actions: AkaliAction[] = [];
  const dashTime = 0.65;
  const addCasts = (slot: "1" | "2" | "3", first: number, interval: number) => {
    const times = periodicHits(first, interval, window);
    actions.push(...times.map((time) => ({ time, slot })));
    return times;
  };
  if (qCooldown != null) addCasts("1", eCooldown != null ? 1.2 : 0, qCooldown + 0.4);
  if (wCooldown != null) addCasts("2", 3.1, wCooldown);
  if (eCooldown != null) {
    // The next cooldown runs from the dash, after consuming the mark.
    for (const time of addCasts("3", 0, eCooldown + dashTime)) {
      if (time + dashTime <= window + EPS) actions.push({ time: time + dashTime, slot: "3", recast: true });
    }
  }
  if (hasUltimate) {
    const first = eCooldown != null ? 1.45 : qCooldown != null ? 0.45 : 0;
    if (first <= window + EPS) actions.push({ time: first, slot: "4" });
    // Leave time after the lockout to aim the second dash through the target.
    if (first + 2.8 <= window + EPS) actions.push({ time: first + 2.8, slot: "4", recast: true });
  }
  const dashes = actions.filter(({ slot, recast }) => (slot === "3" && recast) || slot === "4")
    .map(({ time }) => ({ start: time - 0.1, end: time + 0.25 }));
  const interval = 1 / Math.max(attackSpeed, 0.1);
  const firstAttack = eCooldown != null ? dashTime + 0.4 : interval;
  actions.push(...periodicHits(firstAttack, interval, window, dashes).map((time) => ({
    time, slot: "auto" as const,
  })));
  return actions.sort((a, b) => a.time - b.time);
}

type DianaSpell = "1" | "2" | "3" | "4";
type DianaAction = { slot: DianaSpell | "auto"; cast: number; hit: number };
const DIANA_HIT_DELAY = { "1": 0.45, "2": 0.2, "3": 0.2, "4": 1 };

export function dianaActions(window: number, attackSpeed: number, boostedAttackSpeed: number,
                             cooldowns: Partial<Record<DianaSpell, number>>, combo: string[],
                             scripted: boolean): DianaAction[] {
  const spells = ["1", "2", "3", "4"] as const;
  const learned = (slot: string): slot is DianaSpell => spells.some((spell) => spell === slot)
    && cooldowns[slot as DianaSpell] != null;
  const opener = combo.filter((slot): slot is DianaAction["slot"] => slot === "auto" || learned(slot));
  const actions: DianaAction[] = [];
  const ready: Record<DianaAction["slot"], number> = { "1": 0, "2": 0, "3": 0, "4": 0, auto: 0 };
  let marks: number[] = [];
  let nextAction = 0, attackBuffUntil = 0;
  let dashOnFullCooldown = false;
  const available = (slot: DianaAction["slot"]) => {
    const time = Math.max(nextAction, ready[slot]);
    if (slot !== "3") return time;
    // A dash can start while Crescent Strike or Moonfall is still in flight.
    // It only consumes a mark if the mark is present when the dash connects.
    const mark = marks.find((landed) => landed + 3 > time + DIANA_HIT_DELAY["3"]);
    return mark == null ? time : Math.max(time, mark - DIANA_HIT_DELAY["3"]);
  };
  while (true) {
    let slot = opener.shift();
    if (slot === "3" && !scripted && dashOnFullCooldown && ready["3"] > nextAction) continue;
    if (slot == null) {
      if (scripted) break;
      const options = [...spells.filter(learned), "auto"] as const;
      slot = options.reduce((first, option) => available(option) < available(first) - EPS ? option : first);
    }
    const cast = available(slot);
    if (cast > window + EPS) break;
    const hit = cast + (slot === "auto" ? 0 : DIANA_HIT_DELAY[slot]);
    actions.push({ slot, cast, hit });
    if (slot === "auto") {
      ready.auto = cast + 1 / (cast < attackBuffUntil ? boostedAttackSpeed : attackSpeed);
      nextAction = cast + 0.2;
      continue;
    }
    attackBuffUntil = cast + 4;
    ready[slot] = slot === "4" ? Infinity : cast + cooldowns[slot]!;
    if (slot === "1" || slot === "4") {
      marks.push(hit);
      marks.sort((a, b) => a - b);
    }
    if (slot === "3") {
      dashOnFullCooldown = !marks.some((landed) => landed <= hit + EPS && hit < landed + 3);
      if (!dashOnFullCooldown) ready["3"] = hit + 0.5;
      marks = marks.filter((landed) => landed > hit + EPS);
    }
    nextAction = cast + (slot === "1" ? 0.25 : 0.2);
  }
  return actions;
}

type WukongAction = {
  time: number;
  slot: "auto" | "1" | "2" | "3" | "4";
  scale: number;
  cast?: boolean;
  clone?: boolean;
};

type WukongCadence = {
  attackSpeed: number;
  nimbusAttackSpeed: number;
  staffCooldown?: number;
  staffPassiveCooldown: number;
  cloneCooldown?: number;
  cloneDuration: number;
  cloneDamage: number;
  nimbusCooldown?: number;
  hasUltimate: boolean;
};

export function wukongActions(window: number, cadence: WukongCadence): WukongAction[] {
  const { staffCooldown, staffPassiveCooldown, cloneCooldown, cloneDuration, cloneDamage,
    nimbusCooldown, hasUltimate } = cadence;
  const actions: WukongAction[] = [];
  const spins = hasUltimate ? [1.2, 5.2] : [];
  const channels = spins.map((start) => ({ start, end: start + 2 }));
  const afterSpin = (time: number) => channels.find(({ start, end }) =>
    time >= start - EPS && time < end - EPS)?.end ?? time;
  const clones = cloneCooldown == null ? [] : periodicHits(0, cloneCooldown, window, channels);
  const strikes = nimbusCooldown == null ? [] : periodicHits(0, nimbusCooldown, window, channels);
  const clonePresent = (time: number) => clones.some((start) => start <= time && time < start + cloneDuration);
  const attackInterval = (time: number) => 1 / (strikes.some((start) => start <= time && time < start + 4)
    ? cadence.nimbusAttackSpeed : cadence.attackSpeed);
  for (const time of clones) actions.push({ time, slot: "2", scale: 0, cast: true });
  for (const time of strikes) {
    actions.push({ time, slot: "3", scale: 1, cast: true });
    if (clonePresent(time + 0.18)) actions.push({ time: time + 0.18, slot: "3", scale: cloneDamage, clone: true });
  }
  for (const start of spins) {
    for (let tick = 0; tick < 4; tick++) {
      const time = start + tick / 2;
      actions.push({ time, slot: "4", scale: 0.25, cast: tick === 0 });
      if (clonePresent(start) && clonePresent(time))
        actions.push({ time, slot: "4", scale: cloneDamage / 4, clone: true });
    }
  }
  const cloneAttacks: number[] = [];
  for (const start of clones) {
    for (let time = afterSpin(start + 1.1); time < start + cloneDuration && time <= window + EPS;
         time = afterSpin(time + attackInterval(time))) {
      cloneAttacks.push(time);
      actions.push({ time, slot: "auto", scale: cloneDamage, clone: true });
    }
  }
  let attackReady = 0.3, staffReady = staffCooldown == null ? Infinity : 0.25;
  let passiveReady = 0, lastAttack = -Infinity, cloneIndex = 0;
  while (true) {
    const staffHit = afterSpin(Math.max(staffReady, lastAttack + 0.4));
    const normalHit = afterSpin(attackReady);
    const cloneHit = cloneAttacks[cloneIndex] ?? Infinity;
    const time = Math.min(staffHit, normalHit, cloneHit);
    if (time > window + EPS) break;
    if (time === cloneHit) {
      staffReady = Math.max(time, staffReady - 0.5);
      cloneIndex++;
      continue;
    }
    if (time === staffHit) {
      const empowered = time >= passiveReady - EPS;
      actions.push({ time, slot: "1", scale: empowered ? 1.5 : 1, cast: true });
      staffReady = time + staffCooldown!;
      if (empowered) passiveReady = time + staffPassiveCooldown;
      if (clonePresent(time + 0.1))
        actions.push({ time: time + 0.1, slot: "1", scale: cloneDamage, clone: true });
    } else {
      actions.push({ time, slot: "auto", scale: 1 });
      staffReady = Math.max(time, staffReady - 0.5);
    }
    lastAttack = time;
    attackReady = time + attackInterval(time);
  }
  return actions.filter(({ time }) => time <= window + EPS).sort((a, b) => a.time - b.time);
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
