"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { CHANGELOG } from "@/lib/announcement";
import { navT } from "@/lib/nav-i18n";
import type { SiteLanguage } from "@/lib/preferred-language";

/** How many of the newest site updates the panel lists; /updates has the rest. */
const SHOWN = 6;
/** The newest entry the visitor has opened the panel on, kept in this browser
 *  only: no account, nothing sent anywhere. */
const SEEN_KEY = "wrtm:notifications-seen";
/** A first-time visitor sees the dot for updates from the last week, not for
 *  the whole changelog. */
const FRESH_DAYS = 7;

const MONTHS: Record<string, number> = {
  january: 0, february: 1, march: 2, april: 3, may: 4, june: 5, july: 6,
  august: 7, september: 8, october: 9, november: 10, december: 11,
};

/** "4 December 2026" -> a Date. Parsed by hand: Safari does not read that form. */
function parseDate(text: string): Date | null {
  const m = /^(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})$/.exec(text.trim());
  if (!m || MONTHS[m[2].toLowerCase()] === undefined) return null;
  return new Date(Number(m[3]), MONTHS[m[2].toLowerCase()], Number(m[1]));
}

const keyOf = (entry: { date: string; title: string }) => `${entry.date}|${entry.title}`;

function unreadCount(seen: string | null): number {
  if (seen) {
    const index = CHANGELOG.findIndex((entry) => keyOf(entry) === seen);
    // An entry that no longer exists (edited title): treat as caught up rather
    // than lighting up the whole history.
    return index < 0 ? 0 : index;
  }
  const cutoff = Date.now() - FRESH_DAYS * 86_400_000;
  return CHANGELOG.filter((entry) => (parseDate(entry.date)?.getTime() ?? 0) >= cutoff).length;
}

function BellGlyph() {
  return (
    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor"
         strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
      <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
    </svg>
  );
}

/** First sentence of an entry, so the panel previews rather than reprints. */
function preview(body: string): string {
  const end = body.search(/[.!?](\s|$)/);
  const first = end > 0 ? body.slice(0, end + 1) : body;
  return first.length > 150 ? `${first.slice(0, 147).trimEnd()}...` : first;
}

export function NavNotifications({ lang }: { lang: SiteLanguage }) {
  const ref = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  // Read after mount: localStorage is not there during server rendering, and
  // reading it in the first render would make the dot a hydration mismatch.
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    try {
      setUnread(unreadCount(window.localStorage.getItem(SEEN_KEY)));
    } catch {
      setUnread(0);
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    const escape = (event: KeyboardEvent) => { if (event.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);

  const toggle = () => {
    setOpen((value) => {
      if (!value && CHANGELOG.length) {
        try { window.localStorage.setItem(SEEN_KEY, keyOf(CHANGELOG[0])); } catch { /* private mode */ }
        setUnread(0);
      }
      return !value;
    });
  };

  const label = navT(lang, "Notifications");
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={toggle}
        aria-label={unread ? `${label} (${unread})` : label}
        aria-expanded={open}
        aria-haspopup="dialog"
        className={`relative grid h-10 w-10 place-items-center rounded-lg transition ${
          open ? "bg-white/[0.06] text-text" : "text-muted hover:bg-white/[0.06] hover:text-text"}`}
      >
        <BellGlyph />
        {unread > 0 && (
          <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-accent ring-2 ring-bg" />
        )}
      </button>
      {open && (
        <div role="dialog" aria-label={label}
             className="fixed left-4 right-4 top-[4.5rem] z-[70] overflow-hidden rounded-2xl border border-line bg-surface-2 shadow-2xl md:absolute md:left-auto md:right-0 md:top-full md:mt-2 md:w-96">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <p className="text-[0.65rem] font-bold uppercase tracking-wide text-faint">{label}</p>
            {/* Browser alerts: the same news, pushed even when the site is closed. */}
            <Link href="/alerts" onClick={() => setOpen(false)}
                  className="rounded-md px-2 py-0.5 text-[0.7rem] font-semibold text-accent transition hover:bg-white/[0.06] hover:text-text">
              {navT(lang, "Turn on alerts")}
            </Link>
          </div>
          <ul className="max-h-[60vh] divide-y divide-line overflow-y-auto">
            {CHANGELOG.slice(0, SHOWN).map((entry) => (
              <li key={keyOf(entry)}>
                <Link href="/updates" onClick={() => setOpen(false)}
                      className="block px-4 py-3 transition hover:bg-white/[0.04]">
                  <span className="block text-[0.65rem] font-semibold text-faint">{entry.date}</span>
                  <span className="mt-0.5 block text-sm font-semibold leading-snug text-text">{entry.title}</span>
                  <span className="mt-1 block text-xs leading-relaxed text-muted">{preview(entry.body)}</span>
                </Link>
              </li>
            ))}
          </ul>
          <Link href="/updates" onClick={() => setOpen(false)}
                className="block border-t border-line px-4 py-2.5 text-center text-xs font-semibold text-accent transition hover:bg-white/[0.04]">
            {navT(lang, "See all updates")}
          </Link>
        </div>
      )}
    </div>
  );
}
