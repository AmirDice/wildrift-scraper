import { NextResponse } from "next/server";
import { matchupFor } from "@/lib/counters";

/**
 * One lane matchup's win rate, measured in China Legendary ranked.
 *
 * For the second screen's in-match view, which knows both champions from the
 * draft. The full matchup table lives server-side (it is read from the China
 * loadout capture), so the browser asks for the one pair it needs.
 *
 *   GET /api/v1/matchup?champion=hecarim&vs=lee-sin
 *   -> { winRate: 52.4, pickRate: 6.1, lane: "jungle", source: "China Legendary" } | { winRate: null }
 */
export function GET(request: Request) {
  const url = new URL(request.url);
  const champion = (url.searchParams.get("champion") ?? "").toLowerCase();
  const vs = (url.searchParams.get("vs") ?? "").toLowerCase();
  if (!/^[a-z0-9-]{2,40}$/.test(champion) || !/^[a-z0-9-]{2,40}$/.test(vs)) {
    return NextResponse.json({ error: "champion and vs are champion slugs" }, { status: 400 });
  }
  const m = matchupFor(champion, vs);
  return NextResponse.json(
    m ? { ...m, source: "China Legendary" } : { winRate: null },
    { headers: { "cache-control": "public, s-maxage=3600, stale-while-revalidate=86400" } },
  );
}
