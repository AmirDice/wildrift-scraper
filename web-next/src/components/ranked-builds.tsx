"use client";

import { useEffect, useState } from "react";
import styles from "./ranked-studio.module.css";
import type { ChampionLoadoutLane } from "@/lib/cn-loadouts";
import { ChampionLoadouts } from "@/components/champion-loadouts";
import { ServerBuildsPanel } from "@/components/server-builds";

/**
 * The Build Studio's "Ranked Builds" tab: what players actually build, beside
 * the tools that suggest a build. Each server's top-player build first (it
 * used to sit under the generator), then China's Legendary loadouts: every
 * core, rune page, boots and spell pair with win and pick rates, sorted by
 * the best balance of the two.
 */
export function RankedBuilds({ champion, slug }: { champion: string; slug: string }) {
  const [loaded, setLoaded] = useState<{ slug: string; lanes: ChampionLoadoutLane[]; error?: boolean } | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let cancelled = false;
    fetch(`/api/cn-loadouts?champion=${encodeURIComponent(slug)}`)
      .then((response) => { if (!response.ok) throw new Error("Ranked builds unavailable"); return response.json(); })
      .then((data: { lanes?: ChampionLoadoutLane[] }) => { if (!cancelled) setLoaded({ slug, lanes: data.lanes ?? [] }); })
      .catch(() => { if (!cancelled) setLoaded({ slug, lanes: [], error: true }); });
    return () => { cancelled = true; };
  }, [slug, attempt]);
  const lanes = loaded?.slug === slug ? loaded.lanes : null;
  return (
    <div className={`space-y-5 ${styles.studio}`} data-ranked-studio>
      <header className={styles.heading}>
        <p className={styles.eyebrow}>Learn from ranked players</p>
        <h2>Ranked Builds</h2>
        <p>Compare what top players buy, then explore CN win rates and popularity. Each source answers a different question.</p>
      </header>
      {/* Most built by server first: no other Wild Rift site has each
          server's top players side by side (owner's call, 2026-10-16). */}
      <div data-tour="ranked-servers">
        <ServerBuildsPanel champion={champion} studio />
      </div>
      <div data-tour="ranked-loadouts">
        {loaded?.slug === slug && loaded.error ? (
          <div className="glass rounded-2xl p-5 text-sm text-muted" role="status">
            <p>CN ranked builds could not be loaded.</p>
            <button type="button" className={styles.retry} onClick={() => { setLoaded(null); setAttempt(value => value + 1); }}>Try again</button>
          </div>
        ) : lanes == null ? (
          <div className="glass rounded-2xl p-6 text-sm text-muted">Loading {champion}&rsquo;s ranked builds...</div>
        ) : (
          // Keyed by champion so its lane and tab reset with the champion.
          <ChampionLoadouts key={slug} champion={champion} loadouts={lanes} studio />
        )}
      </div>
    </div>
  );
}
