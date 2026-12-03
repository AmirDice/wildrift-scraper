"use client";

import { useState, type CSSProperties, type ReactNode } from "react";

/**
 * The overlay's looks and layouts, drawn over real game screens.
 *
 * Built from live elements rather than screenshots so it scales with the page
 * and stays honest to the app: every option here is one the app offers.
 * Player names in both screens are blurred.
 *
 * Sizes use container query units (cqw) so the overlay keeps its proportion
 * to the game at any width.
 */

type LookKey = "glass" | "broadcast" | "frost" | "ghost";
type LayoutKey = "pods" | "ghost" | "bubble" | "edge" | "toasts" | "ticker";
type Moment = "draft" | "match";

const LOOKS: { key: LookKey; name: string; blurb: string }[] = [
  { key: "glass", name: "Rift Glass", blurb: "Almost transparent navy glass with one blue accent. Matches the site and stays out of the way." },
  { key: "broadcast", name: "Broadcast", blurb: "Hard edges, amber and condensed capitals, like an esports caster overlay. The most data per pixel." },
  { key: "frost", name: "Frost Cards", blurb: "Light, rounded cards that say it in words first. The easiest to read for newer players." },
  { key: "ghost", name: "Ghost", blurb: "No panels at all: shadowed text and hairlines on the game, about 90% transparent. The least distracting." },
];

const LAYOUTS: { key: LayoutKey; name: string; blurb: string }[] = [
  { key: "pods", name: "Pods", blurb: "Small panels in the free top strip, always visible." },
  { key: "ghost", name: "Ghost text", blurb: "One shadowed line in the top strip, no panel." },
  { key: "bubble", name: "Bubble", blurb: "One draggable circle: the ring colour is the state. Tap to open." },
  { key: "edge", name: "Edge tab", blurb: "Swipe it out from the bottom-left edge, it hides again by itself." },
  { key: "toasts", name: "Toasts", blurb: "Nothing on screen until something happens, plus map and ward reminders." },
  { key: "ticker", name: "Ticker", blurb: "One thin line that rotates through state, next item and timers." },
];

const PANEL: Record<LookKey, CSSProperties> = {
  glass: { background: "rgba(8,16,32,.30)", border: "1px solid rgba(160,200,255,.28)", borderRadius: "1.1cqw", color: "#fff", textShadow: "0 1px 2px rgba(0,0,0,.9)", backdropFilter: "blur(2px)" },
  broadcast: { background: "rgba(10,10,10,.92)", border: "2px solid #f0b232", borderRadius: 0, color: "#f5ead2", textTransform: "uppercase", letterSpacing: ".04em", fontStretch: "condensed" },
  frost: { background: "rgba(250,252,255,.95)", borderRadius: "1.6cqw", color: "#13213a", boxShadow: "0 6px 18px rgba(0,0,0,.28)" },
  ghost: { background: "transparent", color: "#fff", textShadow: "0 1px 2px #000, 0 0 6px rgba(0,0,0,.85)" },
};
const ACCENT: Record<LookKey, string> = { glass: "#7cc4ff", broadcast: "#22d3ee", frost: "#2a6fd6", ghost: "#7cc4ff" };
const AHEAD: Record<LookKey, string> = { glass: "#6ee7b7", broadcast: "#4ade80", frost: "#17a36b", ghost: "#6ee7b7" };
const ENEMY: Record<LookKey, string> = { glass: "#ffb0b2", broadcast: "#ff8080", frost: "#c0353a", ghost: "#ffb0b2" };

function Box({ look, style, children }: { look: LookKey; style: CSSProperties; children: ReactNode }) {
  return (
    <div style={{ position: "absolute", boxSizing: "border-box", padding: "0.5cqw 0.8cqw", fontWeight: 700, lineHeight: 1.25, ...PANEL[look], ...style }}>
      {children}
    </div>
  );
}

const small: CSSProperties = { fontSize: "0.85cqw", opacity: 0.85, fontWeight: 600 };

function DraftScene({ look }: { look: LookKey }) {
  return (
    <>
      <Box look={look} style={{ left: "24.4%", top: "1%", width: "16.8%" }}>
        <div style={small}>Best pick for you</div>
        <div style={{ fontSize: "1.25cqw" }}>Hecarim <span style={{ color: ACCENT[look] }}>55.3%</span></div>
      </Box>
      <Box look={look} style={{ left: "58.5%", top: "1%", width: "16.8%" }}>
        <div style={small}>Their comp, 2 of 5 seen</div>
        <div style={{ fontSize: "1.1cqw", color: ENEMY[look] }}>Lockdown · Dive</div>
      </Box>
    </>
  );
}

function MatchScene({ look, layout }: { look: LookKey; layout: LayoutKey }) {
  const ahead = <span style={{ color: AHEAD[look] }}>Ahead +15</span>;
  if (layout === "bubble") {
    return (
      <div style={{ position: "absolute", left: "48%", top: "1.5%", width: "4.6cqw", height: "4.6cqw", borderRadius: "50%", border: `0.35cqw solid ${AHEAD[look]}`, background: look === "ghost" ? "transparent" : "rgba(8,16,32,.55)", display: "flex", alignItems: "center", justifyContent: "center", color: AHEAD[look], fontWeight: 800, fontSize: "1.2cqw", textShadow: "0 1px 2px #000" }}>+15</div>
    );
  }
  if (layout === "edge") {
    return (
      <Box look={look} style={{ left: 0, top: "58%", width: "10%", borderTopLeftRadius: 0, borderBottomLeftRadius: 0, fontSize: "0.95cqw", display: "flex", flexDirection: "column", gap: "0.3cqw" }}>
        <span>{ahead}</span>
        <span>Next: Infinity Edge</span>
        <span style={{ color: "#ffd77a" }}>Darius Flash 2:06</span>
        <span style={{ color: "#ffd77a" }}>Jinx Flash 4:32</span>
      </Box>
    );
  }
  if (layout === "toasts") {
    return (
      <>
        <Box look={look} style={{ left: "37%", top: "1.5%", width: "26%", fontSize: "1.05cqw" }}>Mid game: group for Dragon</Box>
        <Box look={look} style={{ left: "20.8%", top: "10%", fontSize: "1cqw" }}>Check map</Box>
        <Box look={look} style={{ left: "20.8%", top: "16%", fontSize: "1cqw", color: "#fde68a" }}>Ward river: Dragon soon</Box>
      </>
    );
  }
  if (layout === "ticker") {
    return (
      <Box look={look} style={{ left: "36%", top: "1%", width: "33%", padding: "0.3cqw 0.8cqw", textAlign: "center", fontSize: "0.95cqw", borderRadius: look === "broadcast" ? 0 : "999px" }}>
        {ahead} · Infinity Edge next · Darius Flash 2:06
      </Box>
    );
  }
  // pods and ghost text: the top-strip chip, Buy next under it, timers under the score
  const bare = layout === "ghost";
  const lk: LookKey = bare ? "ghost" : look;
  return (
    <>
      <Box look={lk} style={{ left: "36.5%", top: "1.2%", width: "31%", fontSize: "1.1cqw", textAlign: bare ? "center" : "left" }}>
        <div>{ahead} · Push for Dragon</div>
        <div style={{ ...small, marginTop: "0.2cqw" }}>Infinity Edge next · Q›W›E</div>
      </Box>
      <Box look={lk} style={{ left: "71.2%", top: "8.4%", fontSize: "0.9cqw", color: "#ffd77a" }}>
        <div>Darius Flash 2:06</div>
        <div>Jinx Flash 4:32</div>
      </Box>
    </>
  );
}

export function OverlayLooks() {
  const [look, setLook] = useState<LookKey>("glass");
  const [layout, setLayout] = useState<LayoutKey>("pods");
  const [moment, setMoment] = useState<Moment>("match");
  const chip = (active: boolean) =>
    `rounded-lg px-3 py-1.5 text-xs font-semibold transition ${active ? "bg-accent/20 text-accent ring-1 ring-accent/30" : "glass text-muted hover:text-text"}`;
  const lookInfo = LOOKS.find((l) => l.key === look)!;
  const layoutInfo = LAYOUTS.find((l) => l.key === layout)!;

  return (
    <section className="glass rounded-2xl border border-white/10 p-4 sm:p-5">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="text-lg font-semibold">Pick how it looks</h2>
        <span className="rounded-full border border-gold/30 bg-gold/10 px-2.5 py-0.5 text-[0.65rem] font-bold uppercase tracking-wide text-gold">Coming in the next app update</span>
      </div>
      <p className="mt-1 text-sm text-muted">Choose a look and a layout in the app. They combine, so any look works with any layout, and the draft always uses the two small panels beside the title.</p>

      <div className="mt-4 flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="w-16 text-xs text-faint">Look</span>
          {LOOKS.map((l) => (<button key={l.key} type="button" onClick={() => setLook(l.key)} className={chip(look === l.key)}>{l.name}</button>))}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="w-16 text-xs text-faint">Layout</span>
          {LAYOUTS.map((l) => (<button key={l.key} type="button" onClick={() => { setLayout(l.key); setMoment("match"); }} className={chip(layout === l.key)}>{l.name}</button>))}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="w-16 text-xs text-faint">Moment</span>
          <button type="button" onClick={() => setMoment("draft")} className={chip(moment === "draft")}>Draft</button>
          <button type="button" onClick={() => setMoment("match")} className={chip(moment === "match")}>In match</button>
        </div>
      </div>

      <div
        className="relative mt-4 w-full overflow-hidden rounded-xl border border-white/10 bg-cover bg-center"
        style={{
          containerType: "inline-size",
          aspectRatio: moment === "draft" ? "2340 / 1080" : "16 / 9",
          backgroundImage: `url(${moment === "draft" ? "/overlay/draft-pick.jpg" : "/overlay/in-game.jpg"})`,
          fontFamily: look === "broadcast" ? "'Barlow Condensed', 'Arial Narrow', sans-serif" : undefined,
        }}
        role="img"
        aria-label={`${lookInfo.name} look, ${moment === "draft" ? "during the draft" : `${layoutInfo.name} layout in a match`}`}
      >
        {moment === "draft" ? <DraftScene look={look} /> : <MatchScene look={look} layout={layout} />}
      </div>

      <div className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
        <p className="text-muted"><span className="font-semibold text-text">{lookInfo.name}.</span> {lookInfo.blurb}</p>
        {moment === "match" && <p className="text-muted"><span className="font-semibold text-text">{layoutInfo.name}.</span> {layoutInfo.blurb}</p>}
      </div>
      <p className="mt-2 text-xs text-faint">Real game screens with player names blurred. Example numbers.</p>
    </section>
  );
}
