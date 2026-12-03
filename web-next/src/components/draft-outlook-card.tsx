"use client";

import { useEffect, useState } from "react";

interface Outlook {
  estimate: number | null;
  reasons: { text: string; delta: number }[];
  partners: { slug: string; name: string; winRate: number; lane: string }[];
  allyDuos: { a: string; b: string; winRate: number }[];
  enemyDuos: { a: string; b: string; winRate: number }[];
}

/**
 * Win estimate and duo synergy for the draft board. The numbers come from
 * /api/v1/draft-outlook, the same endpoint the phone overlay uses, and every
 * point of the estimate is listed with what moved it.
 */
export function DraftOutlookCard({ me, myRole, allies, enemies, bans }: {
  me: string | null; myRole: string | null; allies: string[]; enemies: string[]; bans: string[];
}) {
  const [data, setData] = useState<Outlook | null>(null);
  const [open, setOpen] = useState(false);
  const sig = JSON.stringify([me, myRole, allies, enemies, bans]);

  useEffect(() => {
    if (!me && allies.length + enemies.length < 2) { setData(null); return; }
    let live = true;
    const t = setTimeout(() => {
      fetch("/api/v1/draft-outlook", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ me, myRole, allies, enemies, bans }),
      })
        .then((r) => (r.ok ? r.json() : null))
        .then((d: Outlook | null) => { if (live) setData(d); })
        .catch(() => {});
    }, 500);
    return () => { live = false; clearTimeout(t); };
    // sig captures every input; the arrays are new each render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sig]);

  if (!data || (data.estimate == null && !data.partners.length && !data.enemyDuos.length)) return null;
  const tone = data.estimate == null ? "text-muted" : data.estimate >= 53 ? "text-emerald-400" : data.estimate <= 47 ? "text-orange-400" : "text-sky-300";

  return (
    <section className="glass rounded-2xl border border-white/10 p-4">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        {data.estimate != null && (
          <div className="flex items-baseline gap-2">
            <span className={`text-3xl font-bold ${tone}`}>{data.estimate}%</span>
            <span className="text-xs text-muted">draft win estimate</span>
          </div>
        )}
        {data.partners.length > 0 && (
          <div className="text-sm">
            <span className="text-xs text-faint">Best partners for you · </span>
            {data.partners.map((p, i) => (
              <span key={p.slug}>{i > 0 && ", "}<b>{p.name}</b> <span className="text-emerald-400">{p.winRate.toFixed(1)}%</span> <span className="text-faint">({p.lane})</span></span>
            ))}
          </div>
        )}
        {data.enemyDuos.length > 0 && (
          <div className="text-sm text-orange-300">
            Watch their {data.enemyDuos[0].a} + {data.enemyDuos[0].b} duo ({data.enemyDuos[0].winRate.toFixed(1)}% together)
          </div>
        )}
        {data.reasons.length > 0 && (
          <button type="button" onClick={() => setOpen((o) => !o)} className="ml-auto text-xs font-semibold text-accent">
            {open ? "Hide why" : "Why?"}
          </button>
        )}
      </div>
      {open && (
        <ul className="mt-3 space-y-1 text-sm">
          {data.reasons.map((r) => (
            <li key={r.text} className="flex gap-3">
              <span className={`w-12 shrink-0 text-right font-mono ${r.delta >= 0 ? "text-emerald-400" : "text-orange-400"}`}>{r.delta >= 0 ? "+" : ""}{r.delta}</span>
              <span className="text-muted">{r.text}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-[11px] text-faint">A rough read from champion, matchup and duo win rates, not a prediction. Duos and matchups from China Legendary.</p>
    </section>
  );
}
