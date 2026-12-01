"use client";

import { useEffect, useState } from "react";
import { T } from "@/components/t";
export const REGIONS = ["EU", "NA", "SEA", "CN"] as const;
/** "Global" is not a server; it averages the EU and NA boards. "CN" is
 *  Tencent's published China rates (China's own top-30 board was retired
 *  on 2026-11-24). */
export type Region = (typeof REGIONS)[number] | "Global";

/** Regions/views we currently have data for. NA joined 2026-08-08; its
 *  collection is still running, so it covers fewer champions than EU and the
 *  pages that show it say which ones are missing rather than implying a
 *  champion has no players. */
export const REGIONS_WITH_DATA: Region[] = ["EU", "NA", "SEA", "CN", "Global"];

/**
 * Resolve a `?region=` query value to a Region, or null.
 *
 * The region tabs are client state seeded by a build-time `initialRegion`, so
 * the server-rendered HTML is deterministic and a crawler always gets one
 * known ranking. That is deliberate, and it is also why `?region=NA` did
 * nothing: nothing ever read the URL. Reading it in an effect after mount
 * keeps the prerendered shell exactly as it was while making shared links
 * land where they say they do.
 *
 * Deliberately NOT useSearchParams: on a statically rendered page that hook
 * forces a Suspense boundary or the production build fails, and both pages
 * that need this are static on purpose.
 *
 * Case-insensitive, because a link typed by hand says `?region=na`.
 */
export function regionFromQuery(
  search: string, allowed: readonly Region[],
): Region | null {
  const raw = new URLSearchParams(search).get("region");
  if (!raw) return null;
  const want = raw.trim().toLowerCase();
  return allowed.find((r) => r.toLowerCase() === want) ?? null;
}

export function RegionToggle({
  region,
  onChange,
  regions = REGIONS,
  soon = [],
}: {
  region: Region;
  onChange: (r: Region) => void;
  regions?: readonly Region[];
  /** Regions being collected but not exported yet: shown with a "soon" tag. */
  soon?: readonly Region[];
}) {
  return (
    <div className="inline-flex items-center gap-3">
      <span className="text-xs font-semibold uppercase tracking-wide text-faint"><T>{"Region"}</T></span>
      {/* liquid-glass, not the flat strip it was: this control decides what
          the whole page shows, and a quiet border on a dark ground was the
          most-missed element on the tier list. */}
      <div className="liquid-glass inline-flex rounded-full p-1">
        {regions.map((r) => {
          const hasData = REGIONS_WITH_DATA.includes(r) && !soon.includes(r);
          return (
            <button
              key={r}
              onClick={() => onChange(r)}
              className={`relative rounded-full px-4 py-1.5 text-sm font-semibold transition ${
                region === r ? "bg-accent text-[#07121f]" : "text-muted hover:text-text"
              }`}
            >
              {r}
              {!hasData && (
                <span className="ml-1 text-[0.55rem] font-medium uppercase opacity-70"><T>{"soon"}</T></span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** When a region still being collected is expected on the site. Shown on
 *  the coming-soon panel in the visitor's own time zone; the server renders
 *  the Berlin time, and the line disappears once the moment has passed. */
const REGION_ETA: Partial<Record<Region, { at: string; fallback: string }>> = {
  SEA: { at: "2026-12-01T15:00:00Z", fallback: "16:00 Berlin time" },
};

function useEtaLabel(region: Region): string | null {
  const eta = REGION_ETA[region];
  const [label, setLabel] = useState<string | null>(eta?.fallback ?? null);
  useEffect(() => {
    if (!eta) return;
    const at = new Date(eta.at);
    if (Date.now() > at.getTime()) { setLabel(null); return; }
    try {
      setLabel(new Intl.DateTimeFormat(undefined, {
        weekday: "short", hour: "numeric", minute: "2-digit", timeZoneName: "short",
      }).format(at));
    } catch { /* keep the Berlin fallback */ }
  }, [eta]);
  return label;
}

export function RegionComingSoon({ region }: { region: Region }) {
  const eta = useEtaLabel(region);
  return (
    <div className="glass rounded-2xl p-12 text-center">
      <p className="text-lg font-semibold"><T vars={{ region }}>{"{region} data is coming soon"}</T></p>
      {eta ? (
        <p className="mt-2 text-sm font-semibold text-accent">
          <T vars={{ time: eta }}>{"Expected {time}"}</T>
        </p>
      ) : null}
      <p className="mx-auto mt-2 max-w-md text-sm text-muted">
        <T vars={{ region }}>{"{region} is being collected right now. Its win rates and leaderboards appear here as soon as the first board is in."}</T>
      </p>
    </div>
  );
}
