import "server-only";
import partnersData from "@/data/cn_partners.json";
import { getChampion, getChampions, type Champion } from "@/lib/data";
import { getGlobalBySlug } from "@/lib/cn";
import { matchupFor } from "@/lib/counters";
import { compProfile, DRAFT_ROLES, type DraftRole } from "@/lib/draft";

/**
 * A rough read of how a draft stands, and who pairs well with whom.
 *
 * Not a prediction. It adds up four things the site measures, each shown as
 * its own line so the number can be argued with:
 *
 *  - strength: the average top-player win rate of each side's champions
 *    (Global: EU + NA + SEA);
 *  - lanes: China Legendary win rate in each lane where exactly one champion
 *    per side plays it;
 *  - duos: known strong partner pairs on either side (China, solo queue);
 *  - comp: a side with no frontline, or all one damage type.
 *
 * The total is clamped to 30-70%, and nothing is said until both sides have
 * at least two champions.
 */

export interface OutlookReason { text: string; delta: number }
export interface DuoPick { slug: string; name: string; winRate: number; lane: string }
export interface DuoPair { a: string; b: string; winRate: number }
export interface DraftOutlook {
  estimate: number | null;
  reasons: OutlookReason[];
  partners: DuoPick[];
  allyDuos: DuoPair[];
  enemyDuos: DuoPair[];
}

type Pair = { a: string; aLane: string; b: string; bLane: string; winRate: number; pickRate: number };
const SOLO = ((partnersData as { queues: { id: string; pairs: Pair[] }[] }).queues
  .find((q) => q.id === "solo")?.pairs) ?? [];
const key = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");
const LANE_OF: Record<string, DraftRole> = { baron: "Baron", jungle: "Jungle", mid: "Mid", dragon: "Dragon", support: "Support" };

const r1 = (n: number) => Math.round(n * 10) / 10;

let BY_KEY: Map<string, Champion> | null = null;
/** Partner data writes slugs without separators ("leesin"); the site has "lee-sin". */
function byKey(): Map<string, Champion> {
  BY_KEY ??= new Map(getChampions().map((c) => [key(c.slug), c]));
  return BY_KEY;
}

function wr(slug: string): number | null {
  const g = getGlobalBySlug(slug);
  const c = g ?? getChampion(slug);
  return c && Number.isFinite(c.wr) ? c.wr : null;
}

function pairsAmong(team: Champion[]): DuoPair[] {
  const keys = new Map(team.map((c) => [key(c.slug), c]));
  const out: DuoPair[] = [];
  for (const p of SOLO) {
    const a = keys.get(key(p.a)), b = keys.get(key(p.b));
    if (a && b && a !== b && p.pickRate >= 0.3 && (p.winRate >= 53 || p.winRate <= 47)) {
      out.push({ a: a.name, b: b.name, winRate: p.winRate });
    }
  }
  return out.sort((x, y) => Math.abs(y.winRate - 50) - Math.abs(x.winRate - 50)).slice(0, 2);
}

export function draftOutlook(input: {
  me?: string | null; myRole?: string | null;
  allies?: string[]; enemies?: string[]; bans?: string[];
}): DraftOutlook {
  const champ = (s: string) => getChampion(s);
  const me = input.me ? champ(input.me) : undefined;
  const allies = [me, ...(input.allies ?? []).map(champ)].filter((c): c is Champion => Boolean(c));
  const enemies = (input.enemies ?? []).map(champ).filter((c): c is Champion => Boolean(c));
  const reasons: OutlookReason[] = [];

  // Strength: average top-player win rate.
  const avg = (team: Champion[]) => {
    const v = team.map((c) => wr(c.slug)).filter((x): x is number => x != null);
    return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
  };
  const aw = avg(allies), ew = avg(enemies);
  if (aw != null && ew != null && allies.length >= 2 && enemies.length >= 2) {
    const d = (aw - ew) * 0.8;
    reasons.push({ text: `Your picks average ${r1(aw)}% against their ${r1(ew)}% (top-player win rate)`, delta: d });
  }

  // Lanes: China Legendary matchups where each side has one player there.
  const roleOf = (c: Champion) => (me && c.slug === me.slug && input.myRole ? input.myRole : c.role);
  for (const role of DRAFT_ROLES) {
    const a = allies.filter((c) => roleOf(c) === role);
    const e = enemies.filter((c) => c.role === role);
    if (a.length !== 1 || e.length !== 1) continue;
    const m = matchupFor(a[0].slug, e[0].slug);
    if (!m) continue;
    const d = (m.winRate - 50) * 0.35;
    if (Math.abs(d) >= 0.2) {
      reasons.push({ text: `${role}: ${a[0].name} wins ${r1(m.winRate)}% against ${e[0].name} (China Legendary)`, delta: d });
    }
  }

  // Duos on either side.
  const allyDuos = pairsAmong(allies);
  const enemyDuos = pairsAmong(enemies);
  for (const p of allyDuos) reasons.push({ text: `Your ${p.a} and ${p.b} pair wins ${r1(p.winRate)}% together in China`, delta: (p.winRate - 50) * 0.2 });
  for (const p of enemyDuos) reasons.push({ text: `Their ${p.a} and ${p.b} pair wins ${r1(p.winRate)}% together in China`, delta: -(p.winRate - 50) * 0.2 });

  // Comp shape, once a side is mostly picked.
  const bySlug = new Map([...allies, ...enemies].map((c) => [c.slug, c]));
  const shape = (team: Champion[], whose: "Your" | "Their", sign: number) => {
    if (team.length < 4) return;
    const p = compProfile(team.map((c) => c.slug), bySlug);
    if (p.frontline === 0) reasons.push({ text: `${whose} team has no frontline`, delta: -2.5 * sign });
    if (p.ap === 0) reasons.push({ text: `${whose} damage is all physical, easy to itemise against`, delta: -2 * sign });
    else if (p.ad === 0) reasons.push({ text: `${whose} damage is all magic, easy to itemise against`, delta: -2 * sign });
  };
  shape(allies, "Your", 1);
  shape(enemies, "Their", -1);

  const ready = allies.length >= 2 && enemies.length >= 2;
  const total = reasons.reduce((s, r) => s + r.delta, 0);
  const estimate = ready ? Math.round(Math.max(30, Math.min(70, 50 + total))) : null;

  // Best partners for your pick that are still available.
  const gone = new Set([...(input.bans ?? []), ...(input.enemies ?? []), ...(input.allies ?? [])].map(key));
  const partners: DuoPick[] = [];
  if (me) {
    const mk = key(me.slug);
    for (const p of SOLO) {
      const other = key(p.a) === mk ? p.b : key(p.b) === mk ? p.a : null;
      const lane = key(p.a) === mk ? p.bLane : p.aLane;
      if (!other || gone.has(key(other)) || p.pickRate < 0.3) continue;
      const c = byKey().get(key(other));
      if (!c) continue;
      partners.push({ slug: c.slug, name: c.name, winRate: p.winRate, lane: LANE_OF[lane] ?? lane });
    }
    partners.sort((a, b) => b.winRate - a.winRate);
  }

  reasons.sort((a, b) => Math.abs(b.delta) - Math.abs(a.delta));
  return {
    estimate,
    reasons: reasons.map((r) => ({ text: r.text, delta: r1(r.delta) })),
    partners: partners.slice(0, 3),
    allyDuos,
    enemyDuos,
  };
}
