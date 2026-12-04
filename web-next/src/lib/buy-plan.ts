import buildPathData from "@/data/item_build_paths.json";
import { ITEMS } from "@/lib/items";

/**
 * The counter build as a shopping list, for the recall prompt: "1,803g buys
 * Caulfield's Warhammer + Long Sword toward Black Cleaver".
 *
 * The build's items are expanded into the order a player buys them, using
 * the recipes in item_build_paths.json: each component first (recursively),
 * then the combine, priced at what it costs on top of its components. Boots
 * go after the first item.
 *
 * Nothing reads the inventory, so the plan follows the GOLD: when gold drops
 * by 150 or more (only buying lowers it), the steps that drop paid for are
 * marked bought. Drops in the first 75 seconds are the starting items and
 * are ignored. A player who buys off-plan drifts the pointer; it is a
 * reminder, not a ledger.
 *
 * The same rules as the overlay's BuyPlan.java.
 */

interface PathEntry { name: string; cost: number; from: string[] }
const PATHS = (buildPathData as unknown as { items: Record<string, PathEntry> }).items;
const CATALOGUE = new Map(ITEMS.map((it) => [it.slug, it]));

function entry(slug: string): PathEntry | null {
  const p = PATHS[slug];
  if (p) return p;
  const it = CATALOGUE.get(slug);
  return it ? { name: it.name, cost: it.cost, from: [] } : null;
}

export interface BuyStep { slug: string; name: string; price: number; owner: string }
export interface BuyAdvice { text: string; key: string; total: number }

function expand(slug: string, owner: string, out: BuyStep[], depth = 0) {
  const e = entry(slug);
  if (!e || depth > 4) return;
  let parts = 0;
  for (const child of e.from) {
    const c = entry(child);
    if (!c) continue;
    expand(child, owner, out, depth + 1);
    parts += c.cost;
  }
  out.push({ slug, name: e.name, price: Math.max(0, e.cost - parts), owner });
}

/** Buy order: the first item, then boots, then the rest. */
export function buySteps(items: string[], boots: string | null): BuyStep[] {
  const order = items.length ? [items[0], ...(boots ? [boots] : []), ...items.slice(1)] : boots ? [boots] : [];
  const out: BuyStep[] = [];
  for (const slug of order) expand(slug, slug, out);
  return out;
}

export class BuyPlan {
  private pos = 0;
  private lastGold = -1;
  constructor(readonly steps: BuyStep[]) {}

  /** Feed each steady gold read with the match second it was read at. */
  onGold(gold: number, secs: number) {
    if (gold < 0) return;
    if (this.lastGold >= 0 && secs >= 75 && this.lastGold - gold >= 150) {
      let spent = this.lastGold - gold;
      while (this.pos < this.steps.length && this.steps[this.pos].price <= spent + 60) {
        spent -= this.steps[this.pos].price;
        this.pos++;
      }
    }
    this.lastGold = gold;
  }

  /** The next step still to buy, or null when the build is done. */
  get nextStep(): BuyStep | null { return this.steps[this.pos] ?? null; }

  /** What this much gold buys next, or null when it buys nothing worth a
   *  trip back: under 700g that does not finish an item. */
  advice(gold: number): BuyAdvice | null {
    if (gold < 0) return null;
    const buys: BuyStep[] = [];
    let total = 0;
    for (let k = this.pos; k < this.steps.length && total + this.steps[k].price <= gold; k++) {
      buys.push(this.steps[k]);
      total += this.steps[k].price;
    }
    if (!buys.length) return null;
    const finished = buys.filter((b) => b.slug === b.owner);
    if (!finished.length && total < 700) return null;
    const key = `${this.pos}:${buys.length}`;
    if (finished.length) {
      const last = finished[finished.length - 1];
      return { text: `Recall: ${gold.toLocaleString("en-US")}g finishes ${last.name}`, key, total };
    }
    const names = buys.slice(0, 3).map((b) => b.name).join(" + ") + (buys.length > 3 ? " + more" : "");
    const owner = entry(buys[buys.length - 1].owner)?.name ?? "";
    return { text: `Recall: ${gold.toLocaleString("en-US")}g buys ${names} toward ${owner}`, key, total };
  }
}
