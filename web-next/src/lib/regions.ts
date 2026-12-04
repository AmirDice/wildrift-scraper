import { getChampions, regionBoard, type Champion } from "@/lib/data";
import { getCnBySlug, CN_META } from "@/lib/cn";

/**
 * The cross-region layer: one champion, three servers, side by side.
 *
 * WHAT THESE NUMBERS ARE, because they are not the same kind of thing:
 *
 *   EU and NA are OUR measurement -- the top players on each champion's
 *   leaderboard (see BOARD_DEPTH; EU is 50 deep, NA is 30 since the relayout),
 *   each player's own win rate, read from the game through the
 *   same pipeline on the same device. A difference between them is a
 *   difference between the SERVERS, because nothing else differs.
 *
 *   CN is Tencent's published bracket aggregate: a whole-population sample of
 *   a different shape entirely. It is here because it is real signal about a
 *   third server, but an EU-vs-CN gap mixes region with methodology, and only
 *   an EU-vs-NA gap isolates region. Every consumer of this module is expected
 *   to say so rather than presenting three interchangeable columns.
 *
 * NA collection finished at 140 champions, so the gap now runs the other way:
 * Gragas has EU and NA but no CN ranked rows, only Legendary. A champion can
 * be missing any one region, so nothing here may assume all three are present.
 * Missing is `null`, never zero and never quietly averaged away.
 */

export type RegionKey = "EU" | "NA" | "SEA" | "CN";

/**
 * How deep each server's champion board actually is.
 *
 * It used to be 50 everywhere, which is why so much of the site's copy said
 * "top 50". The 2026-09 leaderboard relayout cut the visible board to 30 rows,
 * so every board collected after it is 30 deep. Both western servers have
 * now been re-collected on it: NA on 2026-10-06, EU on 2026-10-07, so both
 * read 30. It stays a per-server map rather than one constant because that
 * is only true of a server once it has been re-collected, and CN is not a
 * board of players at all.
 *
 * Copy that names a region should read its depth from here. Copy that covers
 * the site as a whole should say "top players" and name no number at all,
 * because there is no longer one true number to name.
 */
export const BOARD_DEPTH: Record<RegionKey, number | null> = {
  EU: 30,
  NA: 30,
  SEA: 30,
  // Tencent publishes a whole-population bracket aggregate, not a board of
  // players, so a depth is not a meaningful thing to state for CN.
  CN: null,
};

export interface RegionRow {
  slug: string;
  name: string;
  icon: string;
  role: string;
  isHard: boolean;
  eu: number | null;
  na: number | null;
  cn: number | null;
  euTier: string | null;
  naTier: string | null;
  cnTier: string | null;
  /** Mean of the regions that HAVE a number, rounded to 0.1. */
  average: number | null;
  /** How many of the three contributed to `average`. */
  sampled: number;
  /** NA minus EU: the like-for-like regional gap, null unless both exist. */
  euNaGap: number | null;
}

const naBySlug = (() => {
  let cache: Map<string, Champion> | null = null;
  return (slug: string): Champion | undefined => {
    if (!cache) {
      cache = new Map(regionBoard("NA").champions.map((c) => [c.slug, c]));
    }
    return cache.get(slug);
  };
})();

const seaBySlug = (() => {
  let cache: Map<string, Champion> | null = null;
  return (slug: string): Champion | undefined => {
    if (!cache) {
      cache = new Map(regionBoard("SEA").champions.map((c) => [c.slug, c]));
    }
    return cache.get(slug);
  };
})();

const round1 = (n: number) => Math.round(n * 10) / 10;

export function getRegionRows(): RegionRow[] {
  const rows: RegionRow[] = [];
  for (const eu of getChampions()) {
    // A champion with no EU number at all is one we have never measured; the
    // pending-champion placeholders carry NaN precisely so they cannot be
    // rendered as data.
    const euWr = Number.isFinite(eu.wr) ? eu.wr : null;
    const na = naBySlug(eu.slug);
    const naWr = na && Number.isFinite(na.wr) ? na.wr : null;
    const cn = getCnBySlug(eu.slug);
    const cnWr = cn && Number.isFinite(cn.wr) ? cn.wr : null;

    const present = [euWr, naWr, cnWr].filter((v): v is number => v != null);
    rows.push({
      slug: eu.slug,
      name: eu.name,
      icon: eu.icon,
      role: eu.role,
      isHard: eu.isHard,
      eu: euWr,
      na: naWr,
      cn: cnWr,
      euTier: euWr == null ? null : eu.tier,
      naTier: naWr == null ? null : na!.tier,
      cnTier: cnWr == null ? null : cn!.tier,
      average: present.length ? round1(present.reduce((a, b) => a + b, 0) / present.length) : null,
      sampled: present.length,
      euNaGap: euWr != null && naWr != null ? round1(naWr - euWr) : null,
    });
  }
  return rows;
}

/** Rows where EU and NA both measured the champion, biggest divergence first.
 *  `minGap` filters out the noise floor: half a point between two 50-player
 *  samples is not a regional difference, it is sampling. */
export function getDivergence(minGap = 1.5): RegionRow[] {
  return getRegionRows()
    .filter((r) => r.euNaGap != null && Math.abs(r.euNaGap) >= minGap)
    .sort((a, b) => Math.abs(b.euNaGap!) - Math.abs(a.euNaGap!));
}

/** How much of the roster each region currently covers, for honest captions. */
export function regionCoverage() {
  const rows = getRegionRows();
  return {
    eu: rows.filter((r) => r.eu != null).length,
    na: rows.filter((r) => r.na != null).length,
    cn: rows.filter((r) => r.cn != null).length,
    euNaBoth: rows.filter((r) => r.eu != null && r.na != null).length,
    total: rows.length,
    cnBracket: CN_META.bracket,
  };
}

/* ── skill ceiling, the way the shorts rank it ─────────────────────────── */

export interface SkillCeilingRow {
  slug: string;
  name: string;
  icon: string;
  role: string;
  /** Regional gaps: how many win-rate points the champion's strongest
   *  top-50 players (90th percentile, games-gated) sit above its ordinary
   *  top-50 player. */
  eu: number;
  na: number;
  /** SEA's gap, when SEA's board measured the champion (from 2026-11-29). */
  sea: number | null;
  /** Mean of the regional gaps (EU, NA and SEA where measured). */
  blended: number;
  /** Mean regional win rate (centred), for the gate. */
  wr: number;
  euWr: number;
  naWr: number;
  seaWr: number | null;
  /** Every region measured a similar gap (all within 8 points). For a
   *  champion few people play, one outlier account sets the "ceiling" on one
   *  board and not another; a gap the regions disagree on that much is noise. */
  agree: boolean;
}

const CEILING_AGREEMENT = 8;

/** Every champion with a gap on the EU and NA boards, blended with SEA's
 *  where SEA measured it too. */
export function getSkillCeilingRows(): SkillCeilingRow[] {
  const rows: SkillCeilingRow[] = [];
  const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;
  for (const eu of getChampions()) {
    const na = naBySlug(eu.slug);
    if (!na || eu.skillSpread == null || na.skillSpread == null) continue;
    if (!Number.isFinite(eu.wr) || !Number.isFinite(na.wr)) continue;
    const s = seaBySlug(eu.slug);
    const seaOk = Boolean(s && s.skillSpread != null && Number.isFinite(s.wr));
    const gaps = [eu.skillSpread, na.skillSpread, ...(seaOk ? [s!.skillSpread as number] : [])];
    const wrs = [eu.wr, na.wr, ...(seaOk ? [s!.wr] : [])];
    rows.push({
      slug: eu.slug,
      name: eu.name,
      icon: eu.icon,
      role: eu.role,
      eu: eu.skillSpread,
      na: na.skillSpread,
      sea: seaOk ? (s!.skillSpread as number) : null,
      blended: round1(mean(gaps)),
      wr: round1(mean(wrs)),
      euWr: eu.wr,
      naWr: na.wr,
      seaWr: seaOk ? s!.wr : null,
      agree: Math.max(...gaps) - Math.min(...gaps) <= CEILING_AGREEMENT,
    });
  }
  return rows.sort((a, b) => b.blended - a.blended);
}

/** The ranking the shorts show: regions agree, and the champion wins at or
 *  above average on every board -- a "skill ceiling" on a champion whose
 *  best players still lose is not a ceiling worth climbing. */
export function topSkillCeilings(n = 5): SkillCeilingRow[] {
  return getSkillCeilingRows()
    .filter((r) => r.agree && r.euWr >= 50 && r.naWr >= 50 && (r.seaWr == null || r.seaWr >= 50))
    .slice(0, n);
}
