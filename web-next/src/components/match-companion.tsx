"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Champion } from "@/lib/data";
import { playsRole } from "@/lib/draft";
import spellsData from "@/data/spells.json";
import type { SituationRead } from "@/lib/match-read";
import { deathWarning, standing, type HudRead } from "@/lib/hud-read";
import { BuyPlan, buySteps } from "@/lib/buy-plan";

/**
 * The second screen after the draft: what the phone overlay's game card does,
 * with the room a PC has.
 *
 *  - a match clock, ESTIMATED from when champion select ended (plus the
 *    loading screen), nudgeable by 30 seconds;
 *  - the counter build's advice for the current stage (early before 5:00,
 *    mid before 10:00, late after);
 *  - the lane opponent with its China Legendary win rate;
 *  - enemy summoner timers you click when a spell is used;
 *  - map and ward reminders, on the second screen so nothing ever covers
 *    the game.
 *
 * Read off the mirror once a second: the match clock, your own position and
 * Flash, the kill score, your K/D/A and your gold. From those: the No-Flash
 * warning, "ahead/behind" on team kills, a death warning, and the recall
 * prompt (what your gold buys next in the counter build).
 *
 * A match found by its clock with no draft on the board still gets the clock,
 * reminders, score and ahead/behind; the build-based parts need a draft.
 */

export interface PlayGuide {
  earlyGame?: string; powerSpike?: string; midGame?: string; lateGame?: string;
  teamfight?: string; pitfall?: string; laneMatchup?: string;
}

type LookKey = "glass" | "broadcast" | "frost";
const LOOKS: { key: LookKey; name: string }[] = [
  { key: "glass", name: "Rift Glass" },
  { key: "broadcast", name: "Broadcast" },
  { key: "frost", name: "Frost Cards" },
];
const CARD: Record<LookKey, string> = {
  glass: "rounded-2xl border border-white/10 bg-white/[0.04] backdrop-blur-sm",
  broadcast: "rounded-none border-2 border-[#f0b232] bg-[#0d0c09] uppercase tracking-wide",
  frost: "rounded-3xl bg-[#f6f9fd] text-[#13213a] shadow-[0_2px_0_#dbe5f2]",
};
const MUTED: Record<LookKey, string> = { glass: "text-muted", broadcast: "text-[#c9b88f]", frost: "text-[#4f607c]" };
const LOOK_KEY = "wrtm-match-look";
const REMIND_KEY = "wrtm-match-reminders";

const LOAD_MS = 35_000;
const STAGE_LABEL = { loading: "Loading", early: "Early game", mid: "Mid game", late: "Late game" } as const;
type Stage = keyof typeof STAGE_LABEL;

const SPELLS = (spellsData as { name: string; icon: string; cooldown: string }[])
  .map((s) => ({ name: s.name, icon: s.icon, cd: Number.parseInt(s.cooldown, 10) }))
  .filter((s) => Number.isFinite(s.cd) && s.cd > 30 && s.name !== "Smite");

function stageAt(s: number): Stage {
  if (s < 0) return "loading";
  if (s < 300) return "early";
  if (s < 600) return "mid";
  return "late";
}
const mmss = (s: number) => (s < 0 ? "loading" : `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`);
const firstSentence = (t: string) => { const i = t.indexOf(". "); return i > 0 ? t.slice(0, i + 1) : t; };

function beep() {
  try {
    const ctx = new AudioContext();
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.frequency.value = 880;
    g.gain.setValueAtTime(0.08, ctx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.25);
    o.connect(g).connect(ctx.destination);
    o.start();
    o.stop(ctx.currentTime + 0.26);
  } catch { /* no audio: the visual reminder still shows */ }
}

export function MatchCompanion({ me, myRole, enemies, guide, items, zeroAt, situation, hud, buildItems, boots, onNudge, onEnd }: {
  /** Your own position and Flash, read off the mirror (null until a frame). */
  situation?: SituationRead | null;
  /** Score, K/D/A and gold, read off the mirror (null until a frame). */
  hud?: HudRead | null;
  /** The counter build in order, for the recall prompt. */
  buildItems?: string[];
  boots?: string | null;
  /** Null when the match was found by its clock without a draft. */
  me: Champion | null;
  myRole: string | null;
  enemies: Champion[];
  guide: PlayGuide | null;
  items: string[];
  /** Wall-clock ms of the in-game 0:00. */
  zeroAt: number;
  onNudge: (deltaMs: number) => void;
  onEnd: () => void;
}) {
  const [now, setNow] = useState(() => Date.now());
  const [look, setLook] = useState<LookKey>("glass");
  // Every feature is a switch. The plan and lane cards are on out of the
  // box; everything that reads the match or interrupts you is off until
  // turned on, the same rule as the phone overlay.
  const [remind, setRemind] = useState({ map: false, mapEvery: 25, ward: false, sound: false, noFlash: false, recall: false, standing: false, deaths: false, plan: true, lane: true });
  const pushStreak = useRef(0);
  const lastPushWarn = useRef(0);
  const [toast, setToast] = useState<{ text: string; until: number } | null>(null);
  const [timers, setTimers] = useState<Record<string, { spell: string; readyAt: number }>>({});
  const [spellOf, setSpellOf] = useState<Record<string, string>>({});
  const [matchup, setMatchup] = useState<{ winRate: number | null; source?: string } | null>(null);

  useEffect(() => {
    try {
      const l = localStorage.getItem(LOOK_KEY) as LookKey | null;
      if (l && LOOKS.some((x) => x.key === l)) setLook(l);
      const r = localStorage.getItem(REMIND_KEY);
      if (r) setRemind((p) => ({ ...p, ...JSON.parse(r) }));
    } catch { /* storage blocked: defaults */ }
  }, []);
  const saveLook = (l: LookKey) => { setLook(l); try { localStorage.setItem(LOOK_KEY, l); } catch {} };
  const saveRemind = (r: typeof remind) => { setRemind(r); try { localStorage.setItem(REMIND_KEY, JSON.stringify(r)); } catch {} };

  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);

  const secs = Math.floor((now - zeroAt) / 1000);
  const stage = stageAt(secs);

  // Lane opponent: the one enemy in my role, the same rule the generator uses.
  const foe = useMemo(() => {
    if (!myRole) return null;
    const primary = enemies.filter((e) => e.role === myRole);
    if (primary.length === 1) return primary[0];
    const any = enemies.filter((e) => playsRole(e, myRole));
    return primary.length === 0 && any.length === 1 ? any[0] : null;
  }, [enemies, myRole]);

  useEffect(() => {
    if (!foe || !me) return;
    let live = true;
    fetch(`/api/v1/matchup?champion=${me.slug}&vs=${foe.slug}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (live) setMatchup(d); })
      .catch(() => {});
    return () => { live = false; };
  }, [me, foe]);

  // Reminders, on whole seconds of the match clock.
  const last = useRef(-1);
  const show = useCallback((text: string) => {
    setToast({ text, until: Date.now() + 5000 });
    if (remind.sound) beep();
  }, [remind.sound]);
  useEffect(() => {
    if (secs === last.current || secs <= 0) return;
    last.current = secs;
    if (remind.ward && secs >= 150 && (secs - 150) % 150 === 0) show("Ward up: river or the next objective");
    else if (remind.map && secs >= 60 && secs % Math.max(10, remind.mapEvery) === 0) show("Check your map");
    if (secs === 300 || secs === 600) show(`${STAGE_LABEL[stageAt(secs)]} starts: ${firstSentence(stageText(stageAt(secs)))}`);
  });

  // Past the river with your Flash down, for three readings in a row: warn,
  // at most once every 45 seconds. Reads only your own icon and Flash.
  const pushed = Boolean(situation?.meFound && situation.progress > 1.15);
  const flashDown = situation?.flashReady === false;
  useEffect(() => {
    if (!situation || !remind.noFlash) return;
    pushStreak.current = pushed && flashDown ? pushStreak.current + 1 : 0;
    if (pushStreak.current >= 3 && Date.now() - lastPushWarn.current > 45_000) {
      lastPushWarn.current = Date.now();
      show("Past the river without Flash: play safe");
    }
  }, [situation, pushed, flashDown, remind.noFlash, show]);

  // The build as a shopping list; a new list only when the build changes.
  const planKey = `${(buildItems ?? []).join(",")}|${boots ?? ""}`;
  const plan = useMemo(() => new BuyPlan(buySteps(buildItems ?? [], boots ?? null)), [planKey]); // eslint-disable-line react-hooks/exhaustive-deps
  const lastRecall = useRef({ key: "", at: 0 });
  const standingSeen = useRef({ state: "", n: 0, last: "even", at: 0 });
  const lastDeath = useRef({ deaths: -1, at: 0 });
  // One prompt per read at most: recall first (it has a deadline), then
  // ahead/behind, then your own deaths. Same rules as the phone overlay.
  useEffect(() => {
    if (!hud) return;
    const t = Date.now(), s = Math.floor((t - zeroAt) / 1000);
    let shown = false;
    if (remind.recall && hud.gold >= 0 && plan.steps.length) {
      plan.onGold(hud.gold, s);
      const a = s >= 120 ? plan.advice(hud.gold) : null;
      if (a && a.key !== lastRecall.current.key && t - lastRecall.current.at > 75_000) {
        lastRecall.current = { key: a.key, at: t };
        show(a.text);
        shown = true;
      }
    }
    if (remind.standing) {
      const st = standing(hud.ally, hud.enemy, s);
      const seen = standingSeen.current;
      if (st) {
        if (st.state === seen.state) seen.n++; else { seen.state = st.state; seen.n = 1; }
        if (seen.n >= 3 && st.state !== seen.last) {
          seen.last = st.state;
          if (!shown && st.state !== "even" && t - seen.at > 90_000) { seen.at = t; show(st.line); shown = true; }
        }
      }
    }
    if (remind.deaths) {
      const dw = deathWarning(hud.kills, hud.deaths);
      if (!shown && dw && hud.deaths >= lastDeath.current.deaths + 2 && t - lastDeath.current.at > 120_000) {
        lastDeath.current = { deaths: hud.deaths, at: t };
        show(dw);
      }
    }
  }, [hud]); // eslint-disable-line react-hooks/exhaustive-deps
  const st = hud ? standing(hud.ally, hud.enemy, secs) : null;
  const next = plan.nextStep;

  function stageText(st: Stage): string {
    if (!guide || !remind.plan) return "";
    if (st === "mid") return guide.midGame || guide.powerSpike || "";
    if (st === "late") return guide.lateGame || guide.teamfight || "";
    return guide.earlyGame || "";
  }

  const muted = MUTED[look];
  const card = `${CARD[look]} p-4 sm:p-5 flex flex-col gap-2`;
  const btn = look === "frost"
    ? "rounded-full bg-[#e3ecf8] px-3 py-1.5 text-xs font-bold text-[#2a5aa8]"
    : look === "broadcast"
      ? "border-2 border-[#3a3220] bg-[#141210] px-3 py-1.5 text-xs font-bold text-[#f5ead2]"
      : "rounded-lg border border-white/10 bg-white/[0.05] px-3 py-1.5 text-xs font-semibold text-text hover:bg-white/10";
  const page = look === "frost" ? "bg-[#e6eef8] text-[#13213a]" : look === "broadcast" ? "bg-[#070604] text-[#f5ead2]" : "";

  return (
    <section className={`rounded-3xl p-3 sm:p-4 ${page}`} style={look === "broadcast" ? { fontFamily: "'Barlow Condensed','Arial Narrow',sans-serif" } : undefined}>
      <div className="flex flex-wrap items-center gap-2 pb-3">
        <h2 className="mr-auto text-lg font-bold">In match{me ? ` · ${me.name}` : ""}</h2>
        {LOOKS.map((l) => (
          <button key={l.key} type="button" onClick={() => saveLook(l.key)}
            className={`${btn} ${look === l.key ? "ring-2 ring-accent/60" : "opacity-70"}`}>{l.name}</button>
        ))}
        <button type="button" onClick={onEnd} className={btn}>Next draft</button>
      </div>

      {toast && toast.until > now && (
        <div role="status" className={`${card} mb-3 border-accent/50 text-base font-bold`}>{toast.text}</div>
      )}

      {!me && (
        <div className={`${card} mb-3`}>
          <p className="text-sm">Started from the match clock: no draft was read for this game, so there is no build or game plan. The clock, reminders, score and ahead/behind still work.</p>
        </div>
      )}

      {hud && (hud.ally >= 0 || hud.gold >= 0 || hud.kills >= 0) && (
        <div className={`${card} mb-3 flex-row flex-wrap items-center gap-x-6`}>
          <span className={`text-xs font-bold uppercase tracking-wider ${muted}`}>Scoreboard</span>
          {hud.ally >= 0 && hud.enemy >= 0 && (
            <span className="text-sm font-semibold">
              Kills <span className="text-sky-400">{hud.ally}</span> v <span className="text-rose-400">{hud.enemy}</span>
              {st && st.state !== "even" && (
                <span className={`ml-2 ${st.state === "ahead" ? "text-emerald-400" : "text-orange-400"}`}>{st.state}</span>
              )}
            </span>
          )}
          {hud.kills >= 0 && <span className="text-sm font-semibold">You {hud.kills}/{hud.deaths}/{hud.assists}</span>}
          {hud.gold >= 0 && <span className="text-sm font-semibold text-gold">{hud.gold.toLocaleString("en-US")}g</span>}
          {next && hud.gold >= 0 && (
            <span className="text-sm">Next buy: <span className="font-semibold">{next.name}</span> {next.price}g</span>
          )}
          <span className={`text-xs ${muted}`}>Read from your mirror: the kill score, your K/D/A and gold.</span>
        </div>
      )}

      {situation && (
        <div className={`${card} mb-3 flex-row flex-wrap items-center gap-x-6`}>
          <span className={`text-xs font-bold uppercase tracking-wider ${muted}`}>Your situation</span>
          <span className="text-sm font-semibold">
            {!situation.meFound ? "Looking for your icon on the minimap…"
              : situation.progress > 1.15 ? <span className="text-orange-400">Past the river</span>
              : situation.progress > 0.85 ? "Near the river" : <span className="text-emerald-400">Your side of the map</span>}
          </span>
          <span className="text-sm font-semibold">
            Flash: {situation.flashReady == null ? <span className={muted}>finding the button…</span>
              : situation.flashReady ? <span className="text-emerald-400">ready</span>
              : <span className="text-orange-400">down</span>}
          </span>
          <span className={`text-xs ${muted}`}>Read from your mirror once a second. Only your own icon and Flash button.</span>
        </div>
      )}

      <div className="grid gap-3 md:grid-cols-[1.4fr_1fr]">
        <div className={card}>
          <div className="flex items-center gap-3">
            <span className={`text-xs font-bold uppercase tracking-wider ${stage === "late" ? "text-rose-400" : stage === "mid" ? "text-gold" : "text-sky-400"}`}>{STAGE_LABEL[stage]}</span>
            <span className="font-mono text-sm">{mmss(secs)}</span>
            <span className={`ml-auto text-xs ${muted}`}>clock off?</span>
            <button type="button" onClick={() => onNudge(30_000)} className={btn}>-30s</button>
            <button type="button" onClick={() => onNudge(-30_000)} className={btn}>+30s</button>
          </div>
          {remind.plan && (
            <p className="text-lg font-semibold leading-snug">
              {stageText(stage) || (guide ? "No advice for this stage." : "The game plan comes with the counter build. Generate it from the draft board.")}
            </p>
          )}
          {remind.plan && guide?.pitfall && <p className={`text-sm ${muted}`}>Avoid: {guide.pitfall}</p>}
          {items.length > 0 && (
            <div className="flex flex-wrap gap-2 pt-1">
              {items.map((slug) => (
                // eslint-disable-next-line @next/next/no-img-element
                <img key={slug} src={`/items/${slug}.webp`} alt={slug.replace(/-/g, " ")} title={slug.replace(/-/g, " ")}
                  className="h-10 w-10 rounded-lg border border-white/10" />
              ))}
            </div>
          )}
        </div>

        {remind.lane && <div className={card}>
          <span className={`text-xs font-bold uppercase tracking-wider ${muted}`}>{foe ? `Lane · vs ${foe.name}` : "Your lane"}</span>
          {foe && matchup?.winRate != null && (
            <p className="text-2xl font-bold">
              <span className={matchup.winRate >= 50 ? "text-emerald-400" : "text-orange-400"}>{matchup.winRate.toFixed(1)}%</span>
              <span className={`ml-2 text-xs font-normal ${muted}`}>{me?.name}&apos;s win rate, {matchup.source}</span>
            </p>
          )}
          <p className="text-sm leading-relaxed">
            {guide?.laneMatchup || (foe ? "No lane notes yet: they come with the counter build." : "Set your role on the draft board to see your lane opponent.")}
          </p>
        </div>}
      </div>

      <div className={`${card} mt-3`}>
        <div className="flex flex-wrap items-center gap-2">
          <span className={`mr-auto text-xs font-bold uppercase tracking-wider ${muted}`}>Enemy summoners · click when used</span>
        </div>
        <div className="grid gap-2 sm:grid-cols-5">
          {enemies.map((e) => {
            const spell = spellOf[e.slug] ?? "Flash";
            const t = timers[e.slug];
            const left = t ? Math.ceil((t.readyAt - now) / 1000) : 0;
            const cd = SPELLS.find((s) => s.name === spell)?.cd ?? 150;
            return (
              <div key={e.slug} className="flex flex-col gap-1">
                <button type="button"
                  onClick={() => setTimers((p) => ({ ...p, [e.slug]: { spell, readyAt: Date.now() + cd * 1000 } }))}
                  className={`${btn} text-left ${left > 0 ? "!border-gold !text-gold" : ""}`}>
                  <span className="block font-bold">{e.name}</span>
                  <span className="font-mono">{left > 0 ? `${spell} ${mmss(left)}` : `${spell} up`}</span>
                </button>
                <select aria-label={`${e.name}'s tracked spell`} value={spell}
                  onChange={(ev) => setSpellOf((p) => ({ ...p, [e.slug]: ev.target.value }))}
                  className="rounded-md border border-white/10 bg-transparent px-1 py-0.5 text-[11px]">
                  {SPELLS.map((s) => <option key={s.name} value={s.name}>{s.name} ({s.cd}s)</option>)}
                </select>
              </div>
            );
          })}
        </div>
      </div>

      <div className={`${card} mt-3`}>
        <span className={`text-xs font-bold uppercase tracking-wider ${muted}`}>Features</span>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => saveRemind({ ...remind, map: !remind.map })} className={`${btn} ${remind.map ? "ring-2 ring-accent/60" : ""}`}>Check map: {remind.map ? "on" : "off"}</button>
          <button type="button" onClick={() => saveRemind({ ...remind, mapEvery: remind.mapEvery >= 40 ? 15 : remind.mapEvery + 5 })} className={btn}>Every {remind.mapEvery}s</button>
          <button type="button" onClick={() => saveRemind({ ...remind, ward: !remind.ward })} className={`${btn} ${remind.ward ? "ring-2 ring-accent/60" : ""}`}>Ward up: {remind.ward ? "on" : "off"}</button>
          <button type="button" onClick={() => saveRemind({ ...remind, noFlash: !remind.noFlash })} className={`${btn} ${remind.noFlash ? "ring-2 ring-accent/60" : ""}`}>No-Flash warning: {remind.noFlash ? "on" : "off"}</button>
          <button type="button" onClick={() => saveRemind({ ...remind, plan: !remind.plan })} className={`${btn} ${remind.plan ? "ring-2 ring-accent/60" : ""}`}>Game plan: {remind.plan ? "on" : "off"}</button>
          <button type="button" onClick={() => saveRemind({ ...remind, lane: !remind.lane })} className={`${btn} ${remind.lane ? "ring-2 ring-accent/60" : ""}`}>Lane card: {remind.lane ? "on" : "off"}</button>
          <button type="button" onClick={() => saveRemind({ ...remind, deaths: !remind.deaths })} className={`${btn} ${remind.deaths ? "ring-2 ring-accent/60" : ""}`}>Death warning: {remind.deaths ? "on" : "off"}</button>
          <button type="button" onClick={() => saveRemind({ ...remind, recall: !remind.recall })} className={`${btn} ${remind.recall ? "ring-2 ring-accent/60" : ""}`}>Recall prompt: {remind.recall ? "on" : "off"}</button>
          <button type="button" onClick={() => saveRemind({ ...remind, standing: !remind.standing })} className={`${btn} ${remind.standing ? "ring-2 ring-accent/60" : ""}`}>Ahead/behind: {remind.standing ? "on" : "off"}</button>
          <button type="button" onClick={() => saveRemind({ ...remind, sound: !remind.sound })} className={`${btn} ${remind.sound ? "ring-2 ring-accent/60" : ""}`}>Sound: {remind.sound ? "on" : "off"}</button>
        </div>
        <p className={`text-xs ${muted}`}>Reminders show here, never on your game. Ward up comes every 2.5 minutes from 2:30 and cannot see whether you warded. The recall prompt follows your gold through the counter build: it cannot see your items, so buying off the build makes it drift. The clock is read off the mirror once it is visible.</p>
      </div>
    </section>
  );
}
