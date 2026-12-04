import { T } from "@/components/t";
import Link from "next/link";
import { BUILD_TOOLS_LIVE } from "@/lib/flags";
import { tk } from "@/lib/ui-i18n";

/**
 * A contextual "where to go next" strip.
 *
 * Traffic is lopsided: over a month the home page drew 690 visitors and the
 * tier list 498, while the Counter Builder saw 110 and the meta report 101 --
 * yet those two are what the site has that others do not. People land on a
 * ranking, read it, and leave, because nothing on the page tells them the
 * tools exist.
 *
 * So every high-traffic page ends by naming the next useful thing in the
 * language of what the reader just did ("you know who is strong, now build
 * one"), rather than a generic nav row. No popups: an interstitial on a stats
 * page is the fastest way to lose someone who came for a number.
 */

type Step = { href: string; title: string; body: string; cta: string; tone?: "accent" | "gold" };

const STEPS: Record<string, Step> = {
  build: {
    href: "/build",
    title: tk("Now build the champion"),
    body: tk("Generate a full item order, runes and summoners for your champion and playstyle, each choice explained."),
    cta: tk("Open Build Studio"),
    tone: "accent",
  },
  counter: {
    href: "/build?tab=counter",
    title: tk("Facing a hard matchup?"),
    body: tk("Enter the enemy team and get a build shaped to beat exactly who you are up against."),
    cta: tk("Build vs enemy team"),
    tone: "gold",
  },
  meta: {
    href: "/meta",
    title: tk("See the whole meta"),
    body: tk("Cross-server win rates, the China versus Europe gap, skill-bracket splits, and the runes and items high elo actually runs."),
    cta: tk("Open the meta overview"),
  },
  tierList: {
    href: "/tier-list",
    title: tk("Who is strong right now"),
    body: tk("Every champion ranked by the confidence-adjusted win rate of its best players."),
    cta: tk("See the tier list"),
  },
  leaderboard: {
    href: "/leaderboard",
    title: tk("Learn from the best players"),
    body: tk("The top players on every champion, with the builds, runes and per-queue stats they actually run."),
    cta: tk("Browse leaderboards"),
  },
  player: {
    href: "/player",
    title: tk("Look up a player"),
    body: tk("Search anyone on a champion board and see every champion they rank on, with their win rate on each."),
    cta: tk("Open player search"),
  },
  champions: {
    href: "/champions",
    title: tk("Dig into one champion"),
    body: tk("Abilities, scaling, matchups and how the top players play it."),
    cta: tk("Browse champions"),
  },
};

export function NextStep({ steps }: { steps: (keyof typeof STEPS)[] }) {
  // The build tools are the whole point of the site, but sending people to a
  // page that is still behind a flag would be worse than saying nothing.
  const picked = steps
    .map((k) => STEPS[k])
    .filter((s) => s && (BUILD_TOOLS_LIVE || (s.href !== "/build" && s.href !== "/counter")));
  if (!picked.length) return null;

  return (
    <section className="mt-12 border-t border-line/60 pt-8">
      <p className="text-xs font-semibold uppercase tracking-[0.2em] text-muted"><T>{"Where to next"}</T></p>
      <div className={`mt-4 grid gap-3 ${picked.length > 1 ? "sm:grid-cols-2" : ""}`}>
        {picked.map((s) => (
          <Link
            key={s.href}
            href={s.href}
            className="glass group flex flex-col rounded-2xl p-5 transition hover:border-accent/40"
          >
            <h3 className="font-semibold"><T>{s.title}</T></h3>
            <p className="mt-1 flex-1 text-sm text-muted"><T>{s.body}</T></p>
            <span
              className={`mt-3 text-sm font-bold ${s.tone === "gold" ? "text-gold" : "text-accent"}`}
            >
              <T>{s.cta}</T> <span aria-hidden className="inline-block transition group-hover:translate-x-0.5">→</span>
            </span>
          </Link>
        ))}
      </div>
    </section>
  );
}
