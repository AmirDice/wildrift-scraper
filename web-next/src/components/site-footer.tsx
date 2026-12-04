import Link from "next/link";
import { site } from "@/lib/data";
import { DiscordButton } from "@/components/discord";
import { SupportButton } from "@/components/support";
import { TikTokButton, YouTubeButton } from "@/components/socials";
import { BUILD_TOOLS_LIVE } from "@/lib/flags";
import { T } from "@/components/t";
import { tk } from "@/lib/ui-i18n";

const FOOTER_LINKS = [
  { href: "/tier-list", label: tk("Tier List") },
  { href: "/regions", label: tk("Regions & Brackets") },
  { href: "/meta", label: tk("Meta") },
  { href: "/compare", label: tk("Compare") },
  // Dropped below while the build tools are held back: /build redirects home.
  { href: "/build", label: tk("Builds") },
  { href: "/items", label: tk("Items") },
  { href: "/runes-spells", label: tk("Runes & Spells") },
  { href: "/blog", label: tk("Guides") },
  { href: "/creators", label: tk("Creators") },
  { href: "/changes-report", label: tk("Balance Report") },
  { href: "/leaderboard", label: tk("Leaderboard") },
  { href: "/methodology", label: tk("Methodology") },
  { href: "/about", label: tk("About") },
  { href: "/wild-rift-op-gg-u-gg", label: tk("OP.GG & U.GG for Wild Rift") },
  { href: "/contact", label: tk("Contact") },
  { href: "/terms", label: tk("Terms") },
  { href: "/impressum", label: tk("Impressum") },
  { href: "/privacy", label: tk("Privacy & Ads") },
];

export function SiteFooter() {
  return (
    <footer className="glass-footer mt-24 border-t border-line">
      <div className="mx-auto max-w-6xl px-5 py-12 text-center text-sm leading-relaxed text-muted">
        <nav className="mb-6 flex flex-wrap items-center justify-center gap-x-5 gap-y-2">
          {FOOTER_LINKS.filter((l) => BUILD_TOOLS_LIVE || l.href !== "/build").map((l) => (
            <Link key={l.href} href={l.href} className="text-muted transition hover:text-text">
              <T>{l.label}</T>
            </Link>
          ))}
        </nav>
        <div className="mb-6 flex flex-wrap items-center justify-center gap-3">
          <DiscordButton><T>{"Join our Discord"}</T></DiscordButton>
          <TikTokButton>TikTok</TikTokButton>
          <YouTubeButton>YouTube</YouTubeButton>
          <SupportButton><T>{"Buy me a coffee"}</T></SupportButton>
        </div>
        <p>
          <T>{"Questions or feedback? Come say hi in the Discord, or DM"}</T>{" "}
          <span className="font-medium text-accent">@generalthr4gg</span>.
        </p>
        <p className="mt-1">
          <T>{"WrTrueMeta is free to use. Ads and coffees are what pay for the model calls behind the build generator and the servers the data runs on. If it helps you climb,"}</T>{" "}
          <a
            href="https://buymeacoffee.com/wrtruemeta"
            target="_blank"
            rel="noopener noreferrer"
            className="font-medium text-gold transition hover:opacity-80"
          >
            <T>{"buy me a coffee"}</T>
          </a>{" "}
          <T>{"to keep the servers running."}</T>
        </p>
        {site.collectedOn && (
          <p className="mt-1 text-faint"><T vars={{ date: site.collectedOn }}>{"Data collected {date}."}</T></p>
        )}
        <p className="mt-3 text-xs text-faint">
          <T>{"Not affiliated with Riot Games. League of Legends & Wild Rift are © Riot Games, Inc."}</T>
        </p>
      </div>
    </footer>
  );
}
