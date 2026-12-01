import { T } from "@/components/t";
import { getT } from "@/lib/ui-i18n";
import type { Metadata } from "next";
import { isPageLang, lp } from "@/lib/i18n";
import { notFound } from "next/navigation";
import { languageAlternates } from "@/lib/i18n";
import Link from "next/link";
import { site, getChampions, regionBoard } from "@/lib/data";
import { getCnChampions, cnRoles, CN_META, cnChampionsWithoutData, getGlobalChampions, globalRoles } from "@/lib/cn";
import rosterData from "@/data/roster.json";
import { AdSlot } from "@/components/ad-slot";
import { Container } from "@/components/ui";
import { ChampionsExplorer } from "@/components/champions-explorer";
import { NewChampions } from "@/components/new-champions";
import { NextStep } from "@/components/next-step";

export async function generateMetadata(props: PageProps<"/[lang]/champions">): Promise<Metadata> {
  const { lang } = await props.params;
  const t = getT(lang);
  return {
  title: t("Wild Rift Champions | Stats & Win Rates"),
  description:
    t("Every Wild Rift champion ranked by the real win rates of its top players on EU, NA and SEA. Search and filter by role, then open a champion for full stats and its best player."),
  alternates: { canonical: lp(lang, "/champions"), languages: languageAlternates("/champions") },
};
}

export default async function ChampionsPage(props: PageProps<"/[lang]/champions">) {
  const { lang } = await props.params;
  if (!isPageLang(lang)) notFound();
  const champions = getChampions();
  // Named per region so the explorer can say WHICH champions have no numbers,
  // rather than just listing fewer than the game has.
  const roster = Object.keys(rosterData);
  const euNames = new Set(champions.map((c) => c.name));
  const absent = {
    CN: cnChampionsWithoutData(),
    EU: roster.filter((name) => !euNames.has(name)).sort((a, b) => a.localeCompare(b)),
  };
  return (
    <section
      className="champions-revamp no-plate"
      style={{
        backgroundImage:
          "radial-gradient(55rem 28rem at 88% 2%, rgba(52,170,173,.16), transparent 70%), radial-gradient(42rem 28rem at 8% 18%, rgba(82,130,225,.15), transparent 72%), linear-gradient(180deg, rgba(8,19,33,.84), rgba(6,15,29,.91))",
      }}
    >
      <Container className="relative py-10 sm:py-14">
      <div className="flex flex-wrap items-end justify-between gap-5">
        <div className="max-w-2xl">
          <p className="mb-3 text-xs font-bold uppercase tracking-[0.2em] text-emerald-300"><T>{"Champion atlas"}</T></p>
          <h1 className="display-title text-6xl leading-[0.9] sm:text-7xl lg:text-[5.5rem]"><T>{"Champions"}</T></h1>
          <p className="mt-4 text-base text-muted sm:text-lg"><T>{"Find the right pick. See what matters."}</T></p>
        </div>
        <Link
          href="/compare"
          className="liquid-glass glass-hover inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-sm font-semibold text-text"
        >
          <T>{"Compare champions"}</T> <span aria-hidden>→</span>
        </Link>
      </div>
      <div className="mt-8">
        <ChampionsExplorer
          champions={champions}
          roles={site.roles}
          cnChampions={getCnChampions()}
          naChampions={regionBoard("NA").champions}
          naRoles={regionBoard("NA").roles}
          naUpdated={regionBoard("NA").collectedOn}
          seaChampions={regionBoard("SEA").champions}
          seaRoles={regionBoard("SEA").roles}
          seaUpdated={regionBoard("SEA").collectedOn}
          globalChampions={getGlobalChampions()}
          globalRoles={globalRoles()}
          cnRoles={cnRoles()}
          cnMeta={CN_META}
          euUpdated={site.collectedOn}
          absent={absent}
          rosterSize={roster.length}
        />
      </div>
      <AdSlot placement="inline" bare className="my-10" />
      {/* Champions who are live in the game but have no ranked sample yet.
          They cannot be placed in the explorer above without inventing a win
          rate, so they get their own section with the kit we do have. */}
      <div className="mt-14">
        <NewChampions />
      </div>
      <NextStep steps={["build", "tierList"]} />

      </Container>
    </section>
  );
}
