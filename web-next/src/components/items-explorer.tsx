"use client";

import { useMemo, useState } from "react";
import { ITEMS, ITEM_CATEGORIES, statLines, type Item } from "@/lib/items";
import { itemMatches } from "@/lib/item-search";
import { componentItems, recipeFor, type ComponentItem } from "@/lib/item-build-paths";

/* eslint-disable @next/next/no-img-element */

/** "Builds from": the components and the gold to combine them. */
function RecipeRow({ slug }: { slug: string }) {
  const recipe = recipeFor(slug);
  if (!recipe) return null;
  return (
    <div className="mt-3 border-t border-line/60 pt-3">
      <p className="text-[0.65rem] font-semibold uppercase tracking-wide text-faint">Builds from</p>
      <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-muted">
        {recipe.components.map((c, i) => (
          <span key={`${c.slug}-${i}`} className="flex items-center gap-1.5">
            {i > 0 && <span aria-hidden className="text-faint">+</span>}
            <span className="flex items-center gap-1 rounded-md bg-white/[0.05] py-0.5 pl-0.5 pr-1.5" title={`${c.name}, ${c.cost}g`}>
              {c.icon ? (
                <img src={c.icon} alt="" width={22} height={22} className="rounded" />
              ) : (
                <span aria-hidden className="h-[22px] w-[22px] rounded bg-white/[0.08]" />
              )}
              <span className="text-text">{c.name}</span>
              <span className="tabular-nums text-gold">{c.cost}</span>
            </span>
          </span>
        ))}
        {recipe.combineCost > 0 && (
          <span className="tabular-nums text-faint">+ {recipe.combineCost}g to combine</span>
        )}
      </div>
    </div>
  );
}

function ItemCard({ it }: { it: Item }) {
  const lines = statLines(it.stats);
  return (
    <div className="glass flex flex-col rounded-2xl p-4">
      <div className="flex items-start gap-3">
        {it.icon ? (
          <img src={it.icon} alt={it.name} width={52} height={52} className="rounded-lg ring-1 ring-white/10" />
        ) : (
          <span className="grid h-[52px] w-[52px] place-items-center rounded-lg bg-white/[0.06] text-xs text-faint">?</span>
        )}
        <div className="min-w-0 flex-1">
          <p className="font-semibold leading-tight">{it.name}</p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <span className="text-sm font-semibold text-gold">{it.cost.toLocaleString()}g</span>
            <span className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[0.6rem] uppercase tracking-wide text-muted">{it.category}</span>
            {it.addedIn && (
              <span className="rounded bg-emerald-400/15 px-1.5 py-0.5 text-[0.6rem] font-semibold uppercase tracking-wide text-emerald-300">
                New in {it.addedIn}
              </span>
            )}
            {it.removedIn && (
              <span className="rounded bg-rose-400/15 px-1.5 py-0.5 text-[0.6rem] font-semibold uppercase tracking-wide text-rose-300">
                Removed in {it.removedIn}
              </span>
            )}
          </div>
        </div>
      </div>

      {lines.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {lines.map((l) => (
            <span key={l.key} className="rounded-md bg-accent/10 px-2 py-0.5 text-xs font-medium text-accent">{l.text}</span>
          ))}
        </div>
      )}

      <RecipeRow slug={it.slug} />

      {it.passives.length > 0 && (
        <ul className="mt-3 space-y-1.5 border-t border-line/60 pt-3 text-sm text-muted">
          {it.passives.map((p, i) => {
            const [head, ...rest] = p.split(":");
            const hasLabel = rest.length > 0 && head.length < 24;
            return (
              <li key={i} className="leading-relaxed">
                {hasLabel ? (
                  <>
                    <span className="font-semibold text-text">{head.trim()}:</span> {rest.join(":").trim()}
                  </>
                ) : (
                  p
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

/** A basic or mid-tier component: stats, effect, recipe and what it goes into. */
function ComponentCard({ it }: { it: ComponentItem }) {
  const shownInto = it.into.slice(0, 10);
  return (
    <div className="glass flex flex-col rounded-2xl p-4">
      <div className="flex items-start gap-3">
        {it.icon ? (
          <img src={it.icon} alt={it.name} width={52} height={52} className="rounded-lg ring-1 ring-white/10" />
        ) : (
          <span className="grid h-[52px] w-[52px] place-items-center rounded-lg bg-white/[0.06] text-xs text-faint">?</span>
        )}
        <div className="min-w-0 flex-1">
          <p className="font-semibold leading-tight">{it.name}</p>
          <span className="mt-1 block text-sm font-semibold text-gold">{it.cost.toLocaleString()}g</span>
        </div>
      </div>
      {it.stats.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {it.stats.map((s) => (
            <span key={s} className="rounded-md bg-accent/10 px-2 py-0.5 text-xs font-medium text-accent">{s}</span>
          ))}
        </div>
      )}
      {it.effects.length > 0 && (
        <ul className="mt-3 space-y-1.5 border-t border-line/60 pt-3 text-sm text-muted">
          {it.effects.map((e) => <li key={e} className="leading-relaxed">{e}</li>)}
        </ul>
      )}
      <RecipeRow slug={it.slug} />
      {shownInto.length > 0 && (
        <div className="mt-3 border-t border-line/60 pt-3">
          <p className="text-[0.65rem] font-semibold uppercase tracking-wide text-faint">
            Builds into {it.into.length > 1 ? `(${it.into.length})` : ""}
          </p>
          <div className="mt-1.5 flex flex-wrap gap-1">
            {shownInto.map((x) => (
              x.icon
                ? <img key={x.slug} src={x.icon} alt={x.name} title={`${x.name}, ${x.cost}g`} width={28} height={28} className="rounded ring-1 ring-white/10" />
                : <span key={x.slug} className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[0.65rem] text-muted">{x.name}</span>
            ))}
            {it.into.length > shownInto.length && (
              <span className="self-center text-xs text-faint">+{it.into.length - shownInto.length} more</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

const TIERS = [
  { key: "finished", label: "Finished" },
  { key: "mid", label: "Mid tier" },
  { key: "basic", label: "Basic" },
] as const;
type Tier = (typeof TIERS)[number]["key"];

const CATALOGUE = new Set(ITEMS.map((it) => it.slug));

export function ItemsExplorer() {
  const [q, setQ] = useState("");
  const [cat, setCat] = useState<string>("All");
  const [tier, setTier] = useState<Tier>("finished");

  const components = useMemo(() => {
    if (tier === "finished") return [];
    const query = q.trim().toLowerCase();
    return componentItems(tier, CATALOGUE).filter((it) => !query
      || it.name.toLowerCase().includes(query)
      || it.stats.some((s) => s.toLowerCase().includes(query))
      || it.effects.some((e) => e.toLowerCase().includes(query))
      || it.into.some((x) => x.name.toLowerCase().includes(query)));
  }, [q, tier]);

  const filtered = useMemo(() => {
    const query = q.trim().toLowerCase();
    return ITEMS.filter((it) => {
      if (cat !== "All" && it.category !== cat) return false;
      // An item that is off the Rift is not part of the shop any more, so it
      // does not sit in the list; it is still here for the player who comes
      // looking for it after the patch, and says when it left.
      if (it.removedIn && !query) return false;
      if (!query) return true;
      return (
        itemMatches(it, query) ||
        it.passives.some((p) => p.toLowerCase().includes(query)) ||
        Object.keys(it.stats).some((k) => k.toLowerCase().includes(query))
      );
    });
  }, [q, cat]);

  const cats = ["All", ...ITEM_CATEGORIES];

  return (
    <div>
      <div role="tablist" aria-label="Item tier" className="mb-3 inline-flex rounded-xl border border-line bg-white/[0.03] p-1">
        {TIERS.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={tier === t.key}
            onClick={() => setTier(t.key)}
            className={`rounded-lg px-4 py-1.5 text-sm font-semibold transition ${
              tier === t.key ? "bg-accent/20 text-accent" : "text-muted hover:text-text"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search items, stats or passives…"
          className="w-full max-w-xs rounded-lg border border-line bg-white/[0.04] px-3 py-2 text-sm text-text outline-none focus:border-accent/50"
        />
        {tier === "finished" && <div className="flex flex-wrap gap-1.5">
          {cats.map((c) => (
            <button
              key={c}
              onClick={() => setCat(c)}
              className={`rounded-lg px-3 py-1.5 text-sm font-semibold transition ${
                c === cat ? "bg-accent/20 text-accent" : "bg-white/[0.04] text-muted hover:text-text"
              }`}
            >
              {c}
            </button>
          ))}
        </div>}
        <span className="ml-auto text-xs text-faint">{tier === "finished" ? filtered.length : components.length} items</span>
      </div>

      {tier !== "finished" && (
        <p className="mt-3 max-w-[68ch] text-xs leading-relaxed text-muted">
          {tier === "mid"
            ? "Mid-tier items are built from basics and go into finished items. Recipes from wildriftguides.com."
            : "Basic items combine from nothing: the first thing you buy toward a finished item."}
        </p>
      )}

      <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {tier === "finished"
          ? filtered.map((it) => <ItemCard key={it.slug} it={it} />)
          : components.map((it) => <ComponentCard key={it.slug} it={it} />)}
        {(tier === "finished" ? filtered.length : components.length) === 0 && <p className="py-8 text-sm text-faint">No items match.</p>}
      </div>
    </div>
  );
}
