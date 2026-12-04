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
