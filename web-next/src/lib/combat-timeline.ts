const EPS = 1e-9;
const SLOTS = ["1", "2", "3", "4"] as const;
export type SpellSlot = typeof SLOTS[number];
type Slot = SpellSlot | "auto";
type Hit = {
  after: number; parts?: string[]; indices?: number[]; scale?: number; onHit?: boolean;
  store?: number; stacks?: number; perStack?: number; refreshOnFull?: SpellSlot; onlyAttacks?: boolean;
  reduceCooldowns?: number; cooldownSlots?: SpellSlot[]; refresh?: SpellSlot;
  mark?: string; markDuration?: number; consume?: string; markedParts?: string[]; refreshOnConsume?: SpellSlot;
  testMark?: string; markedScale?: number; rankFrom?: SpellSlot; missingHpScale?: number;
  echo?: "start" | "release"; echoPct?: number[];
  ticks?: number; every?: number;
  replaceAttack?: boolean; convertAttack?: boolean; followup?: Hit;
  sphereLife?: number; usesSpheres?: { initial: number; cap: number };
  execute?: { below: number; duration: number; delay: number };
  forceAttackCrit?: boolean; critBonusScale?: number;
};
type Recast = { after: number; window: number; hits: Hit[]; third?: Hit[]; thirdAfter?: number; autoFinish?: boolean };
type Spell = {
  lock?: number; alternateLock?: number; hits: Hit[]; recast?: Recast; reloadShell?: boolean;
  charges?: number; recharge?: number | number[]; spacing?: number; alternateEvery?: number; alternateHits?: Hit[];
  transform?: boolean; cooldown?: number;
  rapidAttacks?: { count: number; duration: number; pct: number[] };
  attackSpeedCooldown?: number; requiresMark?: string;
  ferocityHits?: Hit[]; camouflage?: boolean; evolvedIsolatedCooldown?: number;
  cooldownWindow?: { slot: SpellSlot; duration: number; max: number };
  channel?: { duration: number; allows: SpellSlot[] };
};
type CastTiming = {
  castS: number; lockS: number; impactS: number;
  minCastS?: number; minAlternateCastS?: number; castReductionSPerBonusAs?: number;
};

function delayHits(hits: Hit[], impact: number): Hit[] {
  const firstImpact = Math.min(impact, ...hits.map((hit) => hit.after));
  const shift = impact - firstImpact;
  return shift ? hits.map((hit) => ({ ...hit, after: hit.after + shift })) : hits;
}

export function applyCastTiming(spell: Spell, timing: CastTiming, bonusAttackSpeed: number): Spell {
  const reduction = bonusAttackSpeed * (timing.castReductionSPerBonusAs ?? 0);
  const cast = Math.max(timing.minCastS ?? 0, timing.castS - reduction);
  const offset = timing.castS - cast;
  const result = {
    ...spell, lock: Math.max(spell.lock ?? 0, timing.lockS - offset),
    hits: delayHits(spell.hits, timing.impactS - offset),
  };
  if (spell.alternateHits && timing.minAlternateCastS != null) {
    const alternateCast = Math.max(timing.minAlternateCastS, timing.castS - reduction);
    result.alternateLock = Math.max(spell.lock ?? 0, alternateCast);
    result.alternateHits = delayHits(spell.alternateHits, alternateCast);
  }
  return result;
}

export type CombatTiming = {
  opener?: Slot[];
  spells: Partial<Record<SpellSlot, Spell>>;
  alternateSpells?: Partial<Record<SpellSlot, Spell>>;
  scaledSpells?: Partial<Record<SpellSlot, Spell>>;
  scaledOpener?: Slot[];
  magazine?: { size: number; reload: number };
  empoweredAttack?: { stacks: number; duration: number; speed: number; parts?: string[]; initial?: number; triggers?: SpellSlot[] };
  attackSpeedOnAbilityHit?: { stacks: number; pct: number; duration: number };
  attackRefund?: { slot: SpellSlot; seconds: number; critSeconds?: number; empoweredOnly?: boolean };
  alternateAttackMagic?: number;
  dashSlots?: SpellSlot[];
  ferocity?: number;
};
type Pending = { slot: Slot; time: number; hit: Hit; empowered?: boolean; expire?: boolean; recastEnd?: number; attackPct?: number[] };
export type CombatEvent =
  | { kind: "cast"; slot: SpellSlot; time: number }
  | { kind: "attack"; time: number; empowered: boolean; pct?: number[] }
  | { kind: "hit"; slot: SpellSlot; time: number; parts?: string[]; indices?: number[]; scale: number; onHit?: boolean;
      replaceAttack?: boolean; convertAttack?: boolean; rankFrom?: SpellSlot; missingHpScale?: number;
      execute?: Hit["execute"]; forceAttackCrit?: boolean; critBonusScale?: number }
  | { kind: "echo"; slot: SpellSlot; time: number; release: boolean; pct?: number[] };

export function combatTimeline(
  model: CombatTiming,
  cooldowns: Partial<Record<SpellSlot, number>>,
  window: number,
  attackSpeed: number,
  attackSpeedPerPct: number,
  script?: string[],
  crit = 0,
): CombatEvent[] {
  const slots = SLOTS.filter((slot) => model.spells[slot] && cooldowns[slot] != null);
  const choices: Slot[] = [...slots, "auto"];
  const opener = (script ?? model.opener ?? []).filter((slot): slot is Slot => choices.includes(slot as Slot));
  const ready: Record<Slot, number> = { "1": 0, "2": 0, "3": 0, "4": 0, auto: 0 };
  const recasts: Partial<Record<SpellSlot, { start: number; end: number; third?: boolean }>> = {};
  const stored: Partial<Record<SpellSlot, { expires: number; hit: Hit; stacks: number }>> = {};
  const marks = new Map<string, number>();
  const spent: Record<SpellSlot, number[]> = { "1": [], "2": [], "3": [], "4": [] };
  const castCounts: Record<SpellSlot, number> = { "1": 0, "2": 0, "3": 0, "4": 0 };
  const otherReady = { "1": 0, "2": 0, "3": 0 };
  let spheres: number[] = [];
  const { magazine, empoweredAttack, attackSpeedOnAbilityHit } = model;
  const queue: Pending[] = [];
  const events: CombatEvent[] = [];
  let actionReady = 0, ammo = magazine?.size ?? 0, reloadEnds = 0;
  let empowered = empoweredAttack?.initial ?? 0;
  let empoweredUntil = empowered ? Infinity : 0, attackStacks = 0, attackStacksUntil = 0;
  let alternateForm = false, rapidCharges = 0, rapidUntil = 0;
  let rapidPct: number[] | undefined;
  let ferocity = 0, camouflage = false;
  const cooldownCaps = new Map<SpellSlot, { until: number; max: number }>();
  let channel: { until: number; allows: SpellSlot[] } | undefined;
  const currentSpell = (slot: SpellSlot) =>
    (alternateForm ? model.alternateSpells?.[slot] : undefined) ?? model.spells[slot]!;

  const available = (slot: Slot) => {
    const earliest = Math.max(actionReady, channel && (slot === "auto" || !channel.allows.includes(slot)) ? channel.until : 0);
    let time = Math.max(earliest, ready[slot], slot === "auto" && magazine && !ammo ? reloadEnds : 0);
    if (slot !== "auto") {
      const spell = currentSpell(slot);
      if (model.ferocity && ferocity >= model.ferocity && spell.ferocityHits) return earliest;
      if (spell.charges === spent[slot].length) time = Math.max(time, spent[slot][0]);
      if (spell.requiresMark && (marks.get(spell.requiresMark) ?? -Infinity) < time - EPS) return Infinity;
    }
    const recast = slot === "auto" ? undefined : recasts[slot];
    if (recast && earliest <= recast.end + EPS) return Math.max(earliest, recast.start);
    return time;
  };
  const deal = (slot: SpellSlot, time: number, hit: Hit) => {
    const condition = hit.consume ?? hit.testMark;
    const marked = condition != null && (marks.get(condition) ?? -Infinity) >= time - EPS;
    if (marked) {
      if (hit.consume) marks.delete(hit.consume);
      if (hit.refreshOnConsume) ready[hit.refreshOnConsume] = time;
    }
    if (hit.mark) marks.set(hit.mark, time + (hit.markDuration ?? 4));
    if (hit.refresh) ready[hit.refresh] = time;
    events.push({ kind: "hit", slot, time, parts: (marked && hit.markedParts) || hit.parts, indices: hit.indices,
      scale: (hit.scale ?? 1) * (marked ? hit.markedScale ?? 1 : 1), onHit: hit.onHit,
      replaceAttack: hit.replaceAttack, convertAttack: hit.convertAttack, rankFrom: hit.rankFrom,
      missingHpScale: hit.missingHpScale, execute: hit.execute, forceAttackCrit: hit.forceAttackCrit,
      critBonusScale: hit.critBonusScale });
    if (hit.sphereLife) spheres.push(time + hit.sphereLife);
    if (attackSpeedOnAbilityHit) {
      attackStacks = Math.min(attackSpeedOnAbilityHit.stacks, 1 + (time < attackStacksUntil ? attackStacks : 0));
      attackStacksUntil = time + attackSpeedOnAbilityHit.duration;
    }
    if (hit.reduceCooldowns) {
      for (const ability of hit.cooldownSlots ?? slots) ready[ability] = Math.max(time, ready[ability] - hit.reduceCooldowns);
    }
  };
  const detonate = (slot: SpellSlot, time: number, mark: NonNullable<typeof stored[SpellSlot]>, full = false) => {
    delete stored[slot];
    deal(slot, time, { ...mark.hit, scale: 1 + mark.stacks * (mark.hit.perStack ?? 0) });
    if (full && mark.hit.refreshOnFull) ready[mark.hit.refreshOnFull] = time;
    if (mark.hit.followup) queue.push({ slot, time: time + mark.hit.followup.after, hit: mark.hit.followup });
  };
  while (true) {
    const preferred = opener[0];
    const next = preferred ?? (script ? undefined : choices.reduce((first, slot) =>
      available(slot) < available(first) - EPS ? slot : first));
    const action = next == null ? Infinity : available(next);
    queue.sort((a, b) => a.time - b.time);
    const pending = queue[0];
    if (pending && pending.time <= Math.min(action, window) + EPS) {
      const { slot, time, hit } = queue.shift()!;
      if (slot !== "auto" && pending.recastEnd != null) {
        if (recasts[slot]?.end !== pending.recastEnd) continue;
        delete recasts[slot];
      }
      if (slot !== "auto" && hit.echo) {
        events.push({ kind: "echo", slot, time, release: hit.echo === "release", pct: hit.echoPct });
        continue;
      }
      if (slot !== "auto" && hit.store) {
        if (pending.expire) {
          const mark = stored[slot];
          if (mark && Math.abs(mark.expires - time) <= EPS) detonate(slot, time, mark);
          continue;
        }
        stored[slot] = { expires: time + hit.store, hit, stacks: 0 };
        if (hit.stacks) queue.push({ slot, time: time + hit.store, hit, expire: true });
        continue;
      }
      if (slot === "auto") {
        events.push({ kind: "attack", time, empowered: Boolean(pending.empowered), pct: pending.attackPct });
        const refund = model.attackRefund;
        if (refund && (!refund.empoweredOnly || pending.empowered)) {
          const reduction = refund.seconds + (refund.critSeconds ?? 0) * crit;
          ready[refund.slot] = Math.max(time, ready[refund.slot] - reduction);
          spent[refund.slot] = spent[refund.slot].map((charge) => Math.max(time, charge - reduction));
        }
      } else deal(slot, time, hit);
      for (const source of slots) {
        const mark = stored[source];
        if (!mark) continue;
        if (time > mark.expires + EPS) {
          delete stored[source];
          continue;
        }
        if (mark.hit.onlyAttacks && slot !== "auto") continue;
        if (++mark.stacks >= (mark.hit.stacks ?? 1)) detonate(source, time, mark, true);
      }
      continue;
    }
    if (preferred && action === Infinity && preferred !== "auto" && currentSpell(preferred).requiresMark) {
      opener.shift();
      continue;
    }
    if (next == null || action > window + EPS) break;
    if (preferred) opener.shift();
    if (magazine && !ammo && action + EPS >= reloadEnds) ammo = magazine.size;
    if (next === "auto") {
      if (camouflage && model.ferocity) {
        ferocity = Math.min(model.ferocity, ferocity + 1);
        camouflage = false;
      }
      const charged = Boolean(empoweredAttack && empowered && action < empoweredUntil);
      if (charged) empowered--;
      const stacks = action < attackStacksUntil ? attackStacks : 0;
      const extraSpeed = stacks * (attackSpeedOnAbilityHit?.pct ?? 0) * attackSpeedPerPct;
      const rapid = rapidCharges > 0 && action < rapidUntil;
      if (rapid) rapidCharges--;
      const speed = rapid ? 3 : Math.min(3, attackSpeed + extraSpeed);
      const interval = 1 / Math.max(0.1, speed * (1 + (charged ? empoweredAttack!.speed : 0)));
      ready.auto = action + interval;
      if (magazine && --ammo === 0) reloadEnds = action + magazine.reload;
      queue.push({ slot: "auto", time: action + 0.12, hit: { after: 0 }, empowered: charged,
        attackPct: rapid ? rapidPct : undefined });
      actionReady = action + 0.16;
      continue;
    }
    const spell = currentSpell(next);
    const recast = recasts[next];
    const followup = recast && action <= recast.end + EPS;
    delete recasts[next];
    const castCount = ++castCounts[next];
    const enhanced = Boolean(model.ferocity && ferocity >= model.ferocity && spell.ferocityHits);
    const alternate = spell.alternateEvery != null && castCount % spell.alternateEvery === 0;
    const hits = enhanced ? spell.ferocityHits!
      : followup ? (recast.third ? spell.recast!.third! : spell.recast!.hits)
      : alternate ? spell.alternateHits! : spell.hits;
    if (model.ferocity && next !== "4") ferocity = enhanced ? 0 : Math.min(model.ferocity, ferocity + 1);
    if (spell.camouflage) camouflage = true;
    if (!followup && !enhanced) {
      if (spell.charges) {
        const timers = spent[next].filter((time) => time > action + EPS);
        const recharge = typeof spell.recharge === "number" ? spell.recharge : cooldowns[next]!;
        timers.push(Math.max(action, timers.at(-1) ?? action) + recharge);
        spent[next] = timers;
        ready[next] = action + (spell.spacing ?? spell.lock ?? 0.25);
      } else {
        const cap = cooldownCaps.get(next);
        const duration = spell.cooldown ?? cooldowns[next]!;
        ready[next] = next === "4" && !spell.transform ? Infinity
          : action + (cap && action < cap.until ? Math.min(duration, cap.max) : duration);
      }
      if (spell.recast) {
        const start = action + (hits[0]?.after ?? 0) + spell.recast.after;
        const end = start + spell.recast.window;
        recasts[next] = { start, end };
        if (spell.recast.autoFinish) {
          for (const hit of spell.recast.hits) queue.push({ slot: next, time: end + hit.after, hit, recastEnd: end });
        }
      }
    } else if (followup && spell.recast?.third && !recast.third) {
      const start = action + (spell.recast.thirdAfter ?? (hits[0]?.after ?? 0) + spell.recast.after);
      recasts[next] = { start, end: start + spell.recast.window, third: true };
    }
    if (spell.reloadShell && magazine) {
      ammo = Math.min(magazine.size, ammo + 1);
      ready.auto = Math.min(ready.auto, action + (spell.lock ?? 0.2));
    }
    if (empoweredAttack && (!empoweredAttack.triggers || empoweredAttack.triggers.includes(next))) {
      empowered = Math.min(empoweredAttack.stacks, 1 + (action < empoweredUntil ? empowered : 0));
      empoweredUntil = action + empoweredAttack.duration;
    }
    if (spell.rapidAttacks) {
      rapidCharges = spell.rapidAttacks.count;
      rapidUntil = action + spell.rapidAttacks.duration;
      rapidPct = spell.rapidAttacks.pct;
    }
    if (spell.cooldownWindow) {
      const { slot, duration, max } = spell.cooldownWindow;
      cooldownCaps.set(slot, { until: action + duration, max });
      ready[slot] = Math.min(ready[slot], action + max);
    }
    if (spell.channel) channel = { until: action + spell.channel.duration, allows: spell.channel.allows };
    events.push({ kind: "cast", slot: next, time: action });
    for (const hit of hits) {
      const sphereCast = hit.usesSpheres;
      let scheduled = hit;
      if (sphereCast) {
        spheres = spheres.filter((end) => end > action + EPS);
        const n = Math.min(sphereCast.cap, sphereCast.initial + spheres.length);
        spheres.splice(0, n - sphereCast.initial);
        scheduled = { ...hit, ticks: n, scale: (hit.scale ?? 1) / sphereCast.cap };
      }
      for (let tick = 0; tick < (scheduled.ticks ?? 1); tick++) {
        queue.push({ slot: next, time: action + scheduled.after + tick * (scheduled.every ?? 0), hit: scheduled });
      }
    }
    if (spell.transform) {
      alternateForm = !alternateForm;
      for (const slot of ["1", "2", "3"] as const) {
        [ready[slot], otherReady[slot]] = [otherReady[slot], ready[slot]];
      }
    }
    const lock = alternate && !followup && !enhanced ? spell.alternateLock : undefined;
    actionReady = action + (lock ?? spell.lock ?? 0.25);
  }
  return events;
}
