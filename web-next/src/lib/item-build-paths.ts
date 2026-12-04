import buildPathData from "@/data/item_build_paths.json";

/**
 * Item recipes (build paths): which components each item combines from.
 *
 * Source: wildriftguides.com's per-item build path, crawled by
 * scripts/fetch_item_recipes.py into data/item_build_paths.json (full trees)
 * and this slim web copy (direct components only). Icons are our own copies
 * in /public/items, or null when we have none.
 *
 * Not the same file as data/item_recipes.json, which holds only the paths the
 * 7.3 patch notes printed and feeds the build generator.
 */

export interface BuildPathEntry {
  name: string;
  cost: number;
  category: string | null;
  from: string[];
  icon: string | null;
}

const ITEMS = (buildPathData as unknown as { items: Record<string, BuildPathEntry> }).items;

export interface Recipe {
  components: { slug: string; name: string; cost: number; icon: string | null }[];
  /** Gold paid on top of the components to combine them. */
  combineCost: number;
}

/** The direct recipe of one item, or null when it has no components or is unknown. */
export function recipeFor(slug: string): Recipe | null {
  const entry = ITEMS[slug];
  if (!entry || entry.from.length === 0) return null;
  const components = entry.from.map((child) => {
    const c = ITEMS[child];
    return { slug: child, name: c?.name ?? child, cost: c?.cost ?? 0, icon: c?.icon ?? null };
  });
  const combineCost = entry.cost - components.reduce((sum, c) => sum + c.cost, 0);
  return { components, combineCost };
}

/* ---------------------------------------------------------------- tiers */

export interface ComponentItem extends BuildPathEntry {
  slug: string;
  stats: string[];
  effects: string[];
  /** Items this one is a direct component of, cheapest first. */
  into: { slug: string; name: string; icon: string | null; cost: number }[];
}

/** Slugs the source names differently from our finished catalogue. */
const SAME_AS_CATALOGUE = new Set(["staff-of-flowing-waters"]);

/**
 * Components: every item the build paths know that is NOT in our finished
 * catalogue, split into BASIC (combines from nothing: Long Sword, Ruby
 * Crystal, Boots of Speed) and MID TIER (built from basics, used in other
 * recipes: Kindlegem, Phage, Sheen). The source site files both as "basic",
 * so the split is ours, from the recipes themselves.
 */
export function componentItems(tier: "mid" | "basic", catalogue: Set<string>): ComponentItem[] {
  const into = new Map<string, ComponentItem["into"]>();
  for (const [slug, entry] of Object.entries(ITEMS)) {
    for (const child of entry.from) {
      const list = into.get(child) ?? [];
      if (!list.some((x) => x.slug === slug)) list.push({ slug, name: entry.name, icon: entry.icon, cost: entry.cost });
      into.set(child, list);
    }
  }
  const out: ComponentItem[] = [];
  for (const [slug, entry] of Object.entries(ITEMS)) {
    if (catalogue.has(slug) || SAME_AS_CATALOGUE.has(slug)) continue;
    const isMid = entry.from.length > 0;
    if ((tier === "mid") !== isMid) continue;
    const e = entry as BuildPathEntry & { stats?: string[]; effects?: string[] };
    out.push({
      ...entry, slug, stats: e.stats ?? [], effects: e.effects ?? [],
      into: (into.get(slug) ?? []).sort((a, b) => a.cost - b.cost),
    });
  }
  return out.sort((a, b) => a.cost - b.cost || a.name.localeCompare(b.name));
}
