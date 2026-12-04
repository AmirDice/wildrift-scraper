import { tk } from "@/lib/ui-i18n";

/**
 * The per-server build vocabulary, with NO data behind it.
 *
 * Deliberately separate from ladder-build.ts: that module imports every
 * server's full records (~100KB each), and the card that renders them is a
 * Client Component. Importing the labels from there would have dragged all of
 * it into the browser bundle to render one champion's six items -- and calling
 * a helper exported from the client file on the server is a runtime error, not
 * a type one, which is exactly how this was found.
 *
 * So: shapes and words here, data in ladder-build.ts, pixels in
 * components/server-builds.tsx.
 */

/** "global" is not a server: it pools the three servers' most-built counts
 *  (lib/ladder-build.ts). It comes first because Global is the default view
 *  everywhere a region can be chosen. */
export const BUILD_SERVERS = ["global", "eu", "na", "sea"] as const;   // China retired 2026-11-24
export type BuildServer = (typeof BUILD_SERVERS)[number];
/** The real servers, for comparisons where Global would be compared with itself. */
export const REAL_BUILD_SERVERS = ["eu", "na", "sea"] as const;

export const SERVER_LABEL: Record<BuildServer, string> = { global: "Global", eu: "EU", na: "NA", sea: "SEA" };

/**
 * Why a server has nothing to show, in its own words.
 *
 * China used to be a permanent blank here, and the reason was sound while it
 * lasted: Tencent publishes per-lane win, pick and ban rates and no item
 * data, the per-champion build endpoint is not public, and CN builds sit
 * behind the in-app companion API with signed parameters. None of that
 * changed -- we stopped asking the API and read the client instead. The
 * China column is now the same thing as the other two: what the top 30
 * players on that champion's own leaderboard actually had equipped,
 * captured from the phone on 2026-10-11.
 */
export const SERVER_GAP: Record<BuildServer, string> = {
  global: tk("No ladder record for this champion on any server yet."),
  eu: tk("No ladder record for this champion yet."),
  na: tk("NA win rates are collected; NA builds are not, yet. They arrive with the next NA collection."),
  sea: tk("No SEA ladder record for this champion yet."),
};

/** Level-15 profile for a ladder build. These are deterministic engine
 * estimates, not another win-rate sample: they let readers compare what the
 * server builds do under the same champion and target assumptions. */
export interface ServerBuildStats {
  cost: number;
  dps8?: number;
  burst3?: number;
  ttk?: number | null;
  ehp?: number;
  sustain?: number;
  ad?: number;
  ap?: number;
  hp?: number;
  armor?: number;
  mr?: number;
  moveSpeed?: number;
  attackSpeed?: number;
  haste?: number;
  crit?: number;
  mana?: number;
  physicalPenFlat?: number;
  physicalPen?: number;
  magicPenFlat?: number;
  magicPen?: number;
  lethality?: number;
  lifesteal?: number;
  profile: string[];
}

/** What the card renders: one server's most-common build, already named. */
export interface ServerBuild {
  /** In purchase order when `ordered`, most-built first otherwise. */
  items: { slug: string; name: string; icon: string; rate?: number }[];
  boots?: { slug: string; name: string; icon: string; rate?: number } | null;
  /** Where the boots fall among all six in the purchase order, 0-based. */
  bootsAt?: number | null;
  /** The card may number these as a buying order only when this is true. */
  ordered?: boolean;
  runes: { keystone?: string; minors: string[]; flex?: string };
  /** Share of top players running each rune, 0-100, by rune name. */
  runeRates?: Record<string, number>;
  /** "41 of 50 players" behind the most-built item. */
  sample?: { count: number; of: number } | null;
  /** Optional engine/stat profile, calculated server-side for comparison. */
  stats?: ServerBuildStats;
}

/** The minimum a consensus build has to look like to be rendered. */
interface ConsensusLike {
  items: string[];
  /** Pick rate per item, when the ladder record includes counts. */
  itemRates?: Record<string, number>;
  boots?: string;
  bootsAt?: number;
  ordered?: boolean;
  runes: { keystone?: string; minors: string[]; flex?: string };
  runeRates?: Record<string, number>;
  sampleOf?: number;
  of?: number;
}

/** A consensus build in the shape the card renders. Server-side: the caller
 *  passes the item catalogue, which is another file the browser does not need. */
export function toServerBuild(
  build: ConsensusLike | null,
  item: (slug: string) => { slug: string; name: string; icon: string },
  stats?: ServerBuildStats,
): ServerBuild | null {
  if (!build) return null;
  return {
    items: build.items.map((slug) => ({ ...item(slug), rate: build.itemRates?.[slug] })),
    boots: build.boots ? { ...item(build.boots), rate: build.itemRates?.[build.boots] } : null,
    bootsAt: build.bootsAt ?? null,
    ordered: Boolean(build.ordered),
    runes: {
      keystone: build.runes.keystone,
      minors: build.runes.minors,
      flex: build.runes.flex,
    },
    runeRates: build.runeRates,
    sample: build.sampleOf && build.of ? { count: build.sampleOf, of: build.of } : null,
    stats,
  };
}
