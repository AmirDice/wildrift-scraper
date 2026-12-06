"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useBuildToolsVisible } from "@/lib/use-build-tools";
import { DRAFT_TOOL_LIVE, BUILD_STUDIO_VERSION } from "@/lib/flags";
import { DISCORD_URL, DiscordIcon } from "@/components/discord";
import { LANGUAGE_LABEL, SUPPORTED, clientLanguage, isSiteLanguage, saveLanguage, type SiteLanguage } from "@/lib/preferred-language";
import { localizedNavHref, navT } from "@/lib/nav-i18n";
import { TIKTOK_URL, YOUTUBE_URL, TikTokIcon, YouTubeIcon } from "@/components/socials";
import { BUYMEACOFFEE_URL, CoffeeIcon } from "@/components/support";
import { NavNotifications } from "@/components/nav-notifications";
import { AccountMenu } from "@/components/account-menu";
import { ChampionCombobox, type ComboItem } from "@/components/champion-combobox";
import { CompactCollectionStatus } from "@/components/compact-collection-status";

type NavItem = { href: string; label: string; badge?: string; badges?: string[]; desc?: string };
/** `collapsed` folds the group on MOBILE only, behind a tap. Use it for
 *  browse-when-curious sections, never for ones people arrive looking for --
 *  a tap is a wall for anything that needs to be found. */
type NavGroup = { label: string; items: NavItem[]; collapsed?: boolean };
type NavEntry = NavItem | NavGroup;

const isGroup = (e: NavEntry): e is NavGroup => "items" in e;

// The Builds menu leads with the two flagship tools when they are live; until
// then it drops them so nothing points at a page the visitor would be bounced
// from. `live` is per-visitor, not just per-deploy: a beta invite opens the
// tools early, so the menu has to be built at render time rather than module
// scope.
const buildsEntry = (live: boolean): NavEntry => (live
  ? {
      label: "Builds",
      items: [
        { href: "/build", label: "Build Studio", badges: ["hot", BUILD_STUDIO_VERSION], desc: "Generate by playstyle or craft with live stats" },
        { href: "/build?tab=counter", label: "Build vs Enemy Team", badges: [BUILD_STUDIO_VERSION], desc: "The build that beats their exact five picks" },
        // held back while the draft flow is tested against real lobbies
        ...(DRAFT_TOOL_LIVE
          ? [{ href: "/draft", label: "Draft Assistant", badges: ["new"], desc: "Bans, picks and the counter build, live in lobby" }]
          : []),
        // Alpha through the Discord: the page is where people are pointed from
        // YouTube, and it hands them the invite that gets them the app.
        { href: "/overlay", label: "Draft Overlay", badges: ["alpha"], desc: "The draft assistant on top of the game, via our Discord" },
        { href: "/albums", label: "Build Albums", desc: "Save builds & blend with a friend" },
        { href: "/items", label: "Items", desc: "Stats, passives & costs" },
        { href: "/runes-spells", label: "Runes & Spells", desc: "Effects, trees, cooldowns & uses" },
      ],
    }
  : {
      label: "Builds",
      items: [
        // Alpha through the Discord: the page is where people are pointed from
        // YouTube, and it hands them the invite that gets them the app.
        { href: "/overlay", label: "Draft Overlay", badges: ["alpha"], desc: "The draft assistant on top of the game, via our Discord" },
        { href: "/items", label: "Items", desc: "Stats, passives & costs" },
        { href: "/runes-spells", label: "Runes & Spells", desc: "Effects, trees, cooldowns & uses" },
        { href: "/albums", label: "Build Albums", desc: "Save builds & blend with a friend" },
      ],
    });

// Flat links stay flat; the rest is grouped so every page has a home in the nav.
// The data pages that used to be orphaned -- Global, Consistency, News, Patch,
// Recap -- are all linked.
const navEntries = (buildToolsLive: boolean): NavEntry[] => [
  { href: "/tier-list", label: "Tier List", badges: ["hot"] },
  { href: "/champions", label: "Champions" },
  // PLAYERS is its own group, not a corner of Meta. Everything else on this
  // site is about champions; these three are about people, and they were
  // sitting at the bottom of a nine-item dropdown where nobody found them.
  // Filing them under Champions would have been a category error -- a player
  // is not a champion -- and Tier List is one ranking page, not a hub.
  {
    label: "Players",
    items: [
      { href: "/leaderboard", label: "Leaderboards", badges: ["hot"], desc: "The top players on every champion" },
      { href: "/player", label: "Player Search", desc: "Find a player and every champion they rank on" },
    ],
  },
  buildsEntry(buildToolsLive),
  {
    label: "Meta",
    items: [
      // Eight links became four on 2026-10-16: /global, /rising and /ranks
      // are sections of Regions & Brackets now, /consistency a section of
      // Meta Overview. Old URLs redirect (next.config.ts).
      { href: "/meta", label: "Meta Overview", desc: "Trends, consistency & one-trick picks" },
      { href: "/movers", label: "Patch Movers", desc: "Biggest winners & losers right now" },
      { href: "/regions", label: "Regions & Brackets", desc: "EU vs NA vs China, and by skill bracket" },
      { href: "/compare", label: "Compare Champions", desc: "Two champions side by side" },
    ],
  },
  {
    label: "Updates",
    collapsed: true,
    items: [
      { href: "/updates", label: "Site Updates", badges: ["new"], desc: "What patch the data is on, and email alerts" },
      { href: "/blog", label: "Guides", desc: "Best picks per role, climbing & meta reads" },
      { href: "/changes-report", label: "Balance Report", desc: "Most changed & never changed" },
    ],
  },
  // Methodology lives in the FOOTER, not here. It is a trust page rather than
  // a destination -- the people who open it are deciding whether to believe
  // the numbers, and they look for it at the bottom of the page, which is
  // where every site puts this. Keeping it out of the top bar buys a slot for
  // Players without costing a link (footer + sitemap still carry it).
];

function NavBadge({ text }: { text: string }) {
  // "hot" is a bare flame, no pill: a red box inside a nav label read as a
  // hover highlight that never went away (owner, 2026-11-28).
  if (text === "hot") {
    return <span aria-label="hot" title="Popular right now" className="text-[0.7rem] leading-none">🔥</span>;
  }
  const cls = text === "new"
    ? "bg-emerald-400/20 text-emerald-300"
    : text === "beta" || text === "alpha"
      ? "bg-gold/20 text-gold"
      : "bg-accent/20 text-accent";
  return (
    <span className={`rounded px-1 py-0.5 text-[0.55rem] font-bold uppercase leading-none tracking-wide ${cls}`}>
      {text}
    </span>
  );
}

function NavBadges({ item }: { item: NavItem }) {
  const badges = item.badges ?? (item.badge ? [item.badge] : []);
  return badges.map((badge) => <NavBadge key={badge} text={badge} />);
}

function SearchGlyph() {
  return (
    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
      <circle cx="11" cy="11" r="7" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  );
}

function NavSearch({ champions, lang }: { champions: ComboItem[]; lang: SiteLanguage }) {
  const router = useRouter();
  const ref = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-label={navT(lang, "Search champions")}
        aria-expanded={open}
        className={`grid h-10 w-10 place-items-center rounded-lg transition ${open ? "bg-white/[0.06] text-text" : "text-muted hover:bg-white/[0.06] hover:text-text"}`}
      >
        <SearchGlyph />
      </button>
      {open && (
        <div className="fixed left-4 right-4 top-[4.5rem] z-[70] rounded-2xl border border-line bg-surface-2 p-3 shadow-2xl md:absolute md:left-auto md:right-0 md:top-full md:mt-2 md:w-80">
          <ChampionCombobox
            champions={champions}
            placeholder={`${navT(lang, "Search champions")}…`}
            onSelect={(slug) => {
              setOpen(false);
              router.push(lang === "en" ? `/champions/${slug}` : `/${lang}/champions/${slug}`);
            }}
          />
        </div>
      )}
    </div>
  );
}

/** Seasonal navbar logo (owner picked the Santa hat, 2026-12-01). Set back to
 *  false after the holidays. Only the navbar swaps: share cards, the OG image
 *  and structured data keep public/logo.png. */
const CHRISTMAS_LOGO = true;

function Wordmark({ lang }: { lang: SiteLanguage }) {
  // No glass panel behind the logo (owner, 2026-11-28).
  const h = "clamp(19px, 4vw, 24px)";
  return (
    <Link href={localizedNavHref(lang, "/")} className="flex items-center rounded-xl px-1 py-2 transition hover:opacity-90" aria-label="WrTrueMeta home">
      {CHRISTMAS_LOGO ? (
        // The hat adds 42% above the letters: the image is drawn that much
        // taller and pulled up by the same amount, so the WR mark and the
        // wordmark sit exactly where the normal logo does and the nav keeps
        // its height.
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src="/logo-xmas.png"
          alt="WrTrueMeta"
          style={{ height: `calc(${h} * 1.42)`, width: "auto", maxWidth: "none", marginTop: `calc(${h} * -0.42)` }}
        />
      ) : (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src="/logo.png"
          alt="WrTrueMeta"
          style={{ height: h, width: "auto" }}
        />
      )}
    </Link>
  );
}

/** English path of the current page: the /<lang> prefix removed. */
function englishPath(pathname: string): string {
  const seg = pathname.split("/")[1];
  if (seg && seg !== "en" && isSiteLanguage(seg)) {
    const rest = pathname.slice(seg.length + 1);
    return rest || "/";
  }
  return pathname;
}

/** Pages that exist in every language (app/[lang]); lane, runes and counters
 *  pages are mirrored too, gated by the same data. */
function translatable(path: string): boolean {
  return path === "/" || path === "/tier-list" || path === "/champions" || /^\/champions\/[^/]+(\/[^/]+)?$/.test(path);
}

function switchLanguage(pathname: string, next: SiteLanguage) {
  saveLanguage(next);
  const path = englishPath(pathname);
  const target = next !== "en" && translatable(path) ? `/${next}${path === "/" ? "" : path}` : path;
  // A full load, so the proxy also stores the choice and never redirects
  // against it.
  window.location.assign(`${target}?setlang=${next}`);
}

function GlobeGlyph() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
      <circle cx="12" cy="12" r="9" />
      <path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" />
    </svg>
  );
}

/** Desktop language picker: where the Discord icon used to be. */
function LanguagePicker({ lang, pathname }: { lang: SiteLanguage; pathname: string }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label={navT(lang, "Language")}
        className={`flex h-10 items-center gap-1 rounded-lg px-2 text-xs font-semibold uppercase transition ${open ? "bg-white/[0.06] text-text" : "text-muted hover:bg-white/[0.06] hover:text-text"}`}
      >
        <GlobeGlyph />
        {lang}
      </button>
      {open && (
        <div className="absolute right-0 top-full z-[70] mt-2 w-44">
          <div className="glass-menu rounded-xl p-1.5">
            {SUPPORTED.map((code) => (
              <button
                key={code}
                type="button"
                onClick={() => switchLanguage(pathname, code)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm transition hover:bg-white/[0.06] ${code === lang ? "font-semibold text-text" : "text-muted"}`}
              >
                {LANGUAGE_LABEL[code]}
                <span className="text-[0.65rem] uppercase text-faint">{code}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Caret({ open }: { open: boolean }) {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"
      strokeLinecap="round" strokeLinejoin="round"
      className={`transition-transform ${open ? "rotate-180" : ""}`}>
      <polyline points="6 9 12 15 18 9" />
    </svg>
  );
}

/** Desktop dropdown: opens on hover and on click, closes on leave / outside click. */
function DesktopGroup({ group, active }: { group: NavGroup; active: boolean }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, [open]);

  return (
    <div
      ref={ref}
      className="relative"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className={`flex items-center gap-1 whitespace-nowrap rounded-lg px-2.5 py-2 text-sm font-medium transition lg:px-3 ${
          active || open ? "text-text bg-white/[0.06]" : "text-muted hover:text-text hover:bg-white/[0.04]"
        }`}
      >
        {group.label}
        {/* A closed dropdown hides its items' badges, so a group holding a
            hot page shows the badge on its own label. */}
        {group.items.some((it) => (it.badges ?? []).includes("hot")) && <NavBadge text="hot" />}
        <Caret open={open} />
      </button>
      {open && (
        <div className="absolute right-0 top-full w-64 pt-2">
          <div className="glass-menu rounded-xl p-1.5">
            {group.items.map((it) => (
              <Link
                key={it.href}
                href={it.href}
                onClick={() => setOpen(false)}
                className="flex flex-col rounded-lg px-3 py-2 transition hover:bg-white/[0.06]"
              >
                <span className="flex items-center gap-1.5 text-sm font-medium text-text">
                  {it.label}
                  <NavBadges item={it} />
                </span>
                {it.desc && <span className="mt-0.5 text-[0.7rem] text-faint">{it.desc}</span>}
              </Link>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/* A group in the mobile drawer.
 *
 * Open by default, because the drawer's job is discovery and a tap is a wall:
 * anything folded away is effectively invisible to someone who does not
 * already know it exists. Only sections marked `collapsed` fold, and they
 * open anyway when the page you are on lives inside them, so the menu never
 * hides where you already are.
 */
function MobileGroup({
  group,
  isActive,
  onNavigate,
}: {
  group: NavGroup;
  isActive: (href: string) => boolean;
  onNavigate: () => void;
}) {
  const containsCurrent = group.items.some((it) => isActive(it.href));
  const [open, setOpen] = useState(!group.collapsed || containsCurrent);

  const links = group.items.map((it) => (
    <Link
      key={it.href}
      href={it.href}
      onClick={onNavigate}
      className={`flex items-center gap-1.5 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
        isActive(it.href) ? "text-accent bg-accent/10" : "text-muted hover:text-text hover:bg-white/[0.04]"
      }`}
    >
      {it.label}
      <NavBadges item={it} />
    </Link>
  ));

  if (!group.collapsed) {
    return (
      <div className="mt-1">
        <p className="px-3 pb-1 pt-2 text-[0.6rem] font-bold uppercase tracking-wide text-faint">
          {group.label}
        </p>
        {links}
      </div>
    );
  }

  return (
    <div className="mt-1">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left text-sm font-medium text-muted transition hover:bg-white/[0.04] hover:text-text"
      >
        <span className="text-[0.6rem] font-bold uppercase tracking-wide text-faint">
          {group.label}
        </span>
        <Caret open={open} />
      </button>
      {open && links}
    </div>
  );
}

export function SiteNav({ champions }: { champions: ComboItem[] }) {
  const pathname = usePathname();
  // Nav language (2026-11-28): a translated page's own language, known on the
  // server; on English pages, the visitor's saved or browser language, read
  // after mount.
  const prefix = pathname.split("/")[1];
  const pageLang: SiteLanguage | null = prefix && prefix !== "en" && isSiteLanguage(prefix) ? prefix : null;
  const [visitorLang, setVisitorLang] = useState<SiteLanguage>("en");
  useEffect(() => { setVisitorLang(clientLanguage()); }, []);
  const lang: SiteLanguage = pageLang ?? visitorLang;
  const t = (english: string) => navT(lang, english);
  const translateItem = (it: NavItem): NavItem => ({ ...it, label: t(it.label), desc: it.desc && t(it.desc), href: localizedNavHref(lang, it.href) });
  const NAV: NavEntry[] = navEntries(useBuildToolsVisible()).map((e) =>
    isGroup(e) ? { ...e, label: t(e.label), items: e.items.map(translateItem) } : translateItem(e));
  const [open, setOpen] = useState(false);

  const isActive = (href: string) => pathname === href || pathname.startsWith(href + "/");
  const groupActive = (g: NavGroup) => g.items.some((it) => isActive(it.href));

  return (
    <header className="glass-bar sticky top-0 z-50 border-b border-line">
      <nav className="mx-auto flex h-[4.25rem] max-w-6xl items-center justify-between px-5">
        <Wordmark lang={lang} />

        <div className="hidden items-center gap-1 md:flex">
          {NAV.map((e) =>
            isGroup(e) ? (
              <DesktopGroup key={e.label} group={e} active={groupActive(e)} />
            ) : (
              <Link
                key={e.href}
                href={e.href}
                className={`flex items-center gap-1.5 whitespace-nowrap rounded-lg px-2.5 py-2 text-sm font-medium transition lg:px-3 ${
                  isActive(e.href) ? "text-text bg-white/[0.06]" : "text-muted hover:text-text hover:bg-white/[0.04]"
                }`}
              >
                {e.label}
                <NavBadges item={e} />
              </Link>
            ),
          )}
          <CompactCollectionStatus />
          <NavSearch champions={champions} lang={lang} />
          <span className="mx-1 h-5 w-px bg-line" />
          <LanguagePicker lang={lang} pathname={pathname} />
          {/* Notifications took the coffee link's slot (owner, 2026-12-06);
              Buy Me a Coffee stays in the footer and the mobile drawer. */}
          <NavNotifications lang={lang} />
          <AccountMenu />
        </div>

        {/* mobile: the account control sits in the top bar, because signing in
            is what unlocks the extra daily generations and nobody finds an
            offer that only exists behind a hamburger. Discord gave up the slot
            for it and keeps its full entry in the drawer below. */}
        <div className="flex items-center gap-0.5 md:hidden">
          <NavSearch champions={champions} lang={lang} />
          <NavNotifications lang={lang} />
          <AccountMenu />
          <button
            onClick={() => setOpen((v) => !v)}
            className="grid h-10 w-10 place-items-center rounded-lg text-muted transition hover:bg-white/[0.06] hover:text-text"
            aria-label={t("Toggle menu")}
            aria-expanded={open}
          >
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
            {open ? (
              <>
                <line x1="6" y1="6" x2="18" y2="18" />
                <line x1="18" y1="6" x2="6" y2="18" />
              </>
            ) : (
              <>
                <line x1="3" y1="6" x2="21" y2="6" />
                <line x1="3" y1="12" x2="21" y2="12" />
                <line x1="3" y1="18" x2="21" y2="18" />
              </>
            )}
          </svg>
        </button>
        </div>
      </nav>

      {open && (
        <div className="glass-bar max-h-[75vh] overflow-y-auto border-t border-line px-4 py-3 md:hidden">
          <div className="flex flex-col gap-1">
            <CompactCollectionStatus variant="drawer" />
            {NAV.map((e) =>
              isGroup(e) ? (
                <MobileGroup
                  key={e.label}
                  group={e}
                  isActive={isActive}
                  onNavigate={() => setOpen(false)}
                />
              ) : (
                <Link
                  key={e.href}
                  href={e.href}
                  onClick={() => setOpen(false)}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    isActive(e.href) ? "text-accent bg-accent/10" : "text-muted hover:text-text hover:bg-white/[0.04]"
                  }`}
                >
                  {e.label}
                  <NavBadges item={e} />
                </Link>
              ),
            )}
            <Link
              href={DISCORD_URL}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setOpen(false)}
              className="mt-2 flex items-center gap-2 rounded-lg bg-[#5865F2]/15 px-3 py-2.5 text-sm font-semibold text-[#98a0ff] transition hover:bg-[#5865F2]/25"
            >
              <DiscordIcon className="h-5 w-5" />
              {t("Join our Discord")}
            </Link>
            <Link
              href={TIKTOK_URL}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setOpen(false)}
              className="mt-2 flex items-center gap-2 rounded-lg bg-white/[0.08] px-3 py-2.5 text-sm font-semibold text-text transition hover:bg-white/[0.14]"
            >
              <TikTokIcon className="h-5 w-5" />
              TikTok
            </Link>
            <Link
              href={YOUTUBE_URL}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setOpen(false)}
              className="mt-2 flex items-center gap-2 rounded-lg bg-[#FF0000]/15 px-3 py-2.5 text-sm font-semibold text-[#ff8a8a] transition hover:bg-[#FF0000]/25"
            >
              <YouTubeIcon className="h-5 w-5" />
              YouTube
            </Link>
            <Link
              href={BUYMEACOFFEE_URL}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => setOpen(false)}
              className="mt-2 flex items-center gap-2 rounded-lg bg-[#FFDD00]/15 px-3 py-2.5 text-sm font-semibold text-gold transition hover:bg-[#FFDD00]/25"
            >
              <CoffeeIcon className="h-5 w-5" />
              {t("Buy me a coffee")}
            </Link>
            <div className="mt-3 px-1">
              <p className="px-2 pb-1 text-[0.6rem] font-bold uppercase tracking-wide text-faint">{t("Language")}</p>
              <div className="flex flex-wrap gap-1.5">
                {SUPPORTED.map((code) => (
                  <button
                    key={code}
                    type="button"
                    onClick={() => switchLanguage(pathname, code)}
                    className={`rounded-full px-2.5 py-1 text-xs transition ${code === lang ? "bg-white/10 font-semibold text-text" : "text-muted hover:text-text"}`}
                  >
                    {LANGUAGE_LABEL[code]}
                  </button>
                ))}
              </div>
            </div>
            <div className="mt-2">
              <AccountMenu compact />
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
