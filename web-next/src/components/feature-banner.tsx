"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Marquee } from "@/components/marquee";
import { useEffect, useState } from "react";
import { BUILD_TOOLS_LIVE } from "@/lib/flags";
import { ANNOUNCEMENT } from "@/lib/announcement";

// Top-of-page highlight for the newest feature. Dismissible (remembered in
// localStorage) so it grabs attention once without nagging forever. Bump the
// key when a new feature should re-surface it for everyone.
//
// While the build tools are held back, the banner promotes the Meta Report
// instead; when they launch it flips to advertising them (and re-surfaces via
// its own dismiss key).
const FLAG_PROMO = BUILD_TOOLS_LIVE
  ? {
      // The EU roster was re-collected through 2026-09-03 (all 141 champions,
      // 6,837 player rows), and this is the first EU board played entirely on
      // 7.2d, so the pre-patch notice that has sat on the tier list since the
      // patch landed now clears for EU. That is the news a returning reader
      // wants before trusting a number they saw last week. Key bumped to v9 so
      // everyone who dismissed v8 (the NA and Global refresh) sees this once.
      key: "wtm-feature-eu-refresh-v9",
      href: "/tier-list",
      lead: "EU data has been refreshed",
      body: "every champion re-collected from the live EU leaderboard on 3 September, the first board played entirely on patch 7.2d, with win rates, tiers and movement rebuilt since the last collection.",
      hideOn: ["/tier-list"],
      badges: ["Updated"],
      cta: "See it",
    }
  : {
      key: "wtm-feature-meta-report-v1",
      href: "/meta",
      lead: "New: Meta Overview",
      body: "maps the whole meta in charts, tier splits, win rate by class and role, and a win-rate-vs-popularity map of every champion.",
      hideOn: ["/meta"],
      badges: ["New"],
      cta: "See it",
    };

// A site-wide ANNOUNCEMENT outranks the feature promo while one is running.
// Skipping a patch is the kind of thing a returning reader needs before they
// trust a number, and it cannot wait behind whichever feature is newest. The
// copy lives in lib/announcement.ts because the /updates page and the notice
// on the win-rate pages say the same thing and must not drift from it.
//
// FLAG_PROMO above is untouched and takes over again the moment ANNOUNCEMENT
// is retired, so the feature rotation does not have to be rebuilt afterwards.
const NOTICE = {
  key: ANNOUNCEMENT.key,
  href: ANNOUNCEMENT.href,
  lead: ANNOUNCEMENT.lead,
  body: ANNOUNCEMENT.short,
  hideOn: [...ANNOUNCEMENT.hideOn] as string[],
  badges: [...ANNOUNCEMENT.badges] as string[],
  cta: ANNOUNCEMENT.cta,
} satisfies typeof FLAG_PROMO;

// A LAUNCH outranks both. The Draft Assistant went live on 2026-09-18, and a
// new tool is the one thing a returning visitor has not seen yet -- the patch
// notice had been up for a week and everybody who reads banners had read it.
// It keeps living where it always did (the /updates page and the notices on
// the win-rate pages read ANNOUNCEMENT directly), so only the top strip moves
// on. Retire the launch by pointing PROMO back at NOTICE.
// eslint-disable-next-line @typescript-eslint/no-unused-vars -- kept so the
// launch can be re-pointed at without rewriting it; see PROMO below.
const LAUNCH = {
  key: "wtm-launch-draft-assistant-v1",
  href: "/draft",
  lead: "Draft Assistant is live",
  body: "tap in the bans and picks as champion select happens, get picks from the champions you actually play, and a counter build against their five in one tap.",
  hideOn: ["/draft"],
  badges: ["New"],
  cta: "Try it",
} satisfies typeof FLAG_PROMO;

// The Draft Assistant launch is RETIRED (2026-10-04), the way the comment
// above says to retire it: point PROMO back at NOTICE. It had held the top
// strip since 2026-09-18, and a collection that is actually running right now
// outranks a tool that launched two weeks ago -- a reader about to trust a win
// rate needs to know the boards are mid-refresh before they need to know a
// feature exists.
//
// LAUNCH and FLAG_PROMO are both left defined on purpose. Neither is dead
// code: the rotation is meant to be re-pointed here rather than rebuilt, which
// is what made this a one-line change instead of a rewrite.
const PROMO = NOTICE;
const DISMISS_KEY = PROMO.key;
// pages the banner points at -- no reason to show it there
const HIDE_ON = PROMO.hideOn;

function SparklesGlyph() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
      <path d="M18.259 8.715L18 9.75l-.259-1.035a3.375 3.375 0 00-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 002.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 002.456 2.456L21.75 6l-1.035.259a3.375 3.375 0 00-2.456 2.456z" />
      <path d="M16.894 20.567L16.5 21.75l-.394-1.183a2.25 2.25 0 00-1.423-1.423L13.5 18.75l1.183-.394a2.25 2.25 0 001.423-1.423l.394-1.183.394 1.183a2.25 2.25 0 001.423 1.423l1.183.394-1.183.394a2.25 2.25 0 00-1.423 1.423z" />
    </svg>
  );
}

export function FeatureBanner() {
  const pathname = usePathname();
  const [show, setShow] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    // Reading storage throws where the browser blocks it (Safari private
    // mode: "SecurityError: The operation is insecure", Sentry SERVER-T).
    // Treat that as "not dismissed" and show the banner.
    let dismissed = false;
    try { dismissed = Boolean(localStorage.getItem(DISMISS_KEY)); } catch { /* storage blocked */ }
    if (dismissed) return;
    const frame = requestAnimationFrame(() => setShow(true));
    return () => cancelAnimationFrame(frame);
  }, []);

  // never show on the pages it points to
  if (!show || HIDE_ON.includes(pathname)) return null;

  const dismiss = () => {
    try { localStorage.setItem(DISMISS_KEY, "1"); } catch { /* ignore */ }
    setShow(false);
  };

  return (
    <div className="relative overflow-hidden border-b border-emerald-400/25 bg-gradient-to-r from-accent/20 via-emerald-400/15 to-accent/20">
      {/* moving sheen to draw the eye */}
      <div aria-hidden className="pointer-events-none absolute inset-y-0 -left-1/3 w-1/3 skew-x-[-20deg] bg-white/10 blur-md motion-safe:animate-[sheen_3.5s_ease-in-out_infinite]" />
      {/* Wraps on a phone: the headline and the buttons hold the first row and
          the sentence gets the whole of the second, because sharing one row
          left it about 70px to scroll through, which is unreadable. From sm up
          there is room for everything on one line. */}
      <div className="relative mx-auto flex max-w-6xl flex-wrap items-center gap-x-2.5 gap-y-1 px-5 py-2 text-sm sm:flex-nowrap sm:gap-3">
        <span className="text-emerald-300 motion-safe:animate-pulse"><SparklesGlyph /></span>
        <span className="hidden shrink-0 items-center gap-1 sm:inline-flex">
          {PROMO.badges.map((badge, i) => (
            <span
              key={badge}
              className={
                i === 0
                  ? "rounded bg-emerald-400/20 px-1.5 py-0.5 text-[0.6rem] font-bold uppercase tracking-wide text-emerald-300"
                  : "rounded bg-gold/20 px-1.5 py-0.5 text-[0.6rem] font-bold uppercase tracking-wide text-gold"
              }
            >
              {badge}
            </span>
          ))}
        </span>
        <span className="shrink-0 whitespace-nowrap font-semibold text-text">
          {PROMO.lead}
        </span>
        <Marquee
          text={PROMO.body}
          className="order-last w-full sm:order-none sm:w-auto sm:flex-1"
        />
        <Link
          href={PROMO.href}
          className="ml-auto inline-flex shrink-0 items-center gap-1 rounded-lg bg-emerald-400 px-3 py-1 text-xs font-bold text-black transition hover:brightness-110 sm:ml-0"
        >
          {PROMO.cta} <span aria-hidden>→</span>
        </Link>
        <button
          onClick={dismiss}
          aria-label="Dismiss announcement"
          className="grid h-6 w-6 shrink-0 place-items-center rounded-md text-muted transition hover:bg-white/10 hover:text-text"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
            <line x1="6" y1="6" x2="18" y2="18" />
            <line x1="18" y1="6" x2="6" y2="18" />
          </svg>
        </button>
      </div>
    </div>
  );
}
