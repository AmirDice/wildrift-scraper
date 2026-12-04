import Link from "next/link";
import { Card } from "@/components/ui";
import { T } from "@/components/t";
import type { Build, ChampionBuilds, Rune } from "@/lib/builds";
import { tc } from "@/lib/content-i18n";

/**
 * Launch builds: three builds from our own generator for a champion that is
 * live but has no ladder data yet (max damage, balanced, defensive), so the
 * page has something real to try on release day instead of an empty "stats
 * pending" card. Added for Rek'Sai, 2026-12-04 (scripts/add_reksai.py).
 *
 * Build Studio only lists champions whose kit the engine can simulate, so the
 * "Open in Build Studio" link is passed in only for those: a champion released
 * without published ability numbers would otherwise land on another one.
 */

const ORDER = ["damage", "standard", "tanky"];

export function LaunchBuilds({ name, builds, studioSlug, lang = "en" }: {
  name: string;
  lang?: string;
  builds: ChampionBuilds;
  /** Set only when Build Studio can open this champion (its kit simulates). */
  studioSlug?: string | null;
}) {
  if (!builds.launch) return null;
  const keys = [...builds.variants].sort((a, b) => ORDER.indexOf(a) - ORDER.indexOf(b));
  const date = new Date(`${builds.launch.generatedAt}T12:00:00Z`).toLocaleDateString(lang === "en" ? "en-GB" : lang, {
    day: "numeric", month: "long", year: "numeric", timeZone: "UTC",
  });
  return (
    <Card className="p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold"><T>{"Launch builds"}</T></h2>
        <span className="text-xs text-muted">
          <T vars={{ date }}>{"Generated {date}"}</T>
        </span>
      </div>
      <p className="mt-2 max-w-[68ch] text-sm leading-relaxed text-muted">
        <T vars={{ name }}>
          {"{name} has no ladder data yet, so our build generator made three builds to try: one for the most damage, one balanced, one that leans defensive. They are replaced by ladder builds once ranked games come in."}
        </T>
        {builds.launch.note ? <> {tc(lang, builds.launch.note)}</> : null}
      </p>
      <div className="mt-5 grid gap-4 md:grid-cols-3">
        {keys.map((key) => {
          const build = builds.builds[key];
          return build ? (
            <LaunchBuild key={key} build={build} lang={lang}
              studioHref={studioSlug ? `/build?champion=${studioSlug}&variant=${key}` : null} />
          ) : null;
        })}
      </div>
    </Card>
  );
}

function LaunchBuild({ build, studioHref, lang }: { build: Build; studioHref: string | null; lang: string }) {
  const runes = [build.runes.keystone, ...build.runes.treeMinors, build.runes.flexMinor]
    .filter((rune): rune is Rune => Boolean(rune));
  return (
    <section className="flex flex-col rounded-xl border border-line/70 bg-white/[0.03] p-4">
      <h3 className="text-sm font-semibold text-accent">{build.label ? tc(lang, build.label) : <T>{"Build"}</T>}</h3>

      <ol className="mt-3 flex flex-wrap gap-1.5" aria-label="Item order">
        {build.coreBuild.map((item, index) => (
          <li key={item.slug} className="relative" title={item.reason ? `${item.name}: ${tc(lang, item.reason)}` : item.name}>
            <img src={item.icon} alt={item.name} width={40} height={40} className="rounded-lg ring-1 ring-white/10" />
            <span className="absolute -left-1.5 -top-1.5 grid h-[17px] w-[17px] place-items-center rounded-full bg-[#0e1322] text-[0.58rem] font-bold text-accent ring-1 ring-line">
              {index + 1}
            </span>
          </li>
        ))}
      </ol>

      {build.boots && (
        <p className="mt-3 flex items-center gap-2 text-xs text-muted">
          {build.bootsEarly && (
            <>
              <img src={build.bootsEarly.icon} alt="" width={22} height={22} className="rounded" />
              <span>{build.bootsEarly.name}</span>
              <span aria-hidden>→</span>
            </>
          )}
          <img src={build.boots.icon} alt="" width={22} height={22} className="rounded" />
          <span className="text-text">{build.boots.name}</span>
        </p>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        {runes.map((rune, index) => (
          <img
            key={rune.slug}
            src={rune.icon}
            alt={rune.name}
            title={rune.reason ? `${rune.name}: ${tc(lang, rune.reason)}` : rune.name}
            width={index === 0 ? 32 : 24}
            height={index === 0 ? 32 : 24}
            className={index === 0 ? "rounded-full ring-1 ring-gold/50" : "rounded-full opacity-90"}
          />
        ))}
        <span className="ml-1 text-xs text-muted">{build.runes.keystone?.name}</span>
      </div>

      {build.summoners?.length ? (
        <p className="mt-2 text-xs text-muted">{build.summoners.map((spell) => spell.name).join(" + ")}</p>
      ) : null}

      {build.why?.length ? (
        <ul className="mt-3 space-y-1.5 border-t border-line/60 pt-3 text-xs leading-relaxed text-muted">
          {build.why.map((line) => (
            <li key={line}>{tc(lang, line)}</li>
          ))}
        </ul>
      ) : null}

      {studioHref && (
        <Link href={studioHref} className="mt-auto pt-3 text-xs font-semibold text-accent hover:underline">
          <T>{"Open in Build Studio"}</T> <span aria-hidden>→</span>
        </Link>
      )}
    </section>
  );
}
