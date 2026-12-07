"use client";

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { DuelPanel } from "@/components/duel-panel";
import { BattleSimTools } from "@/components/battle-sim-tools";
import { visibleBuildVariants, type ChampionBuilds } from "@/lib/builds";
import {
  blockedItems,
  customBuildIssues,
  customizerItems,
  customizerRunes,
} from "@/lib/customizer-data";
import { Tip } from "@/components/build-view";
import {
  BuildStatsPanel,
  ChampionAbilitiesPanel,
  ItemDetail,
  RuneDetail,
} from "@/components/build-details";
import { BuildComparison, type ComparableBuild } from "@/components/build-comparison";
import { GlassSlider } from "@/components/glass-slider";
import { ShareBuildButton, track } from "@/components/share-build";
import { ShareSnapshotButton } from "@/components/share-snapshot";
import { useAccount } from "@/components/account-provider";
import { getChampions, pendingChampions } from "@/lib/data";
import { CURRENT_PATCH } from "@/lib/patch";
import engineData from "@/data/engine.json";
import { itemMatches } from "@/lib/item-search";
import { chinaSeed, useChinaRecommended } from "@/components/china-recommended";

/* eslint-disable @next/next/no-img-element */

type RunePick = { keystone: string; tree: string; minors: [string, string, string]; flex: string };
export type CustomBuildState = { items: string[]; boots: string; runes: RunePick };
type SavedCustomBuild = {
  id: string;
  name: string;
  state: CustomBuildState;
  level: number;
  savedAt: number;
};


const EMPTY_STATE: CustomBuildState = { items: [], boots: "", runes: { keystone: "", tree: "Precision", minors: ["", "", ""], flex: "" } };

/** Rebuild a Lab seed from the flat item slugs and rune names an album build
 *  stores. The Lab wants structure (boots slot, rune tree, keystone vs minor);
 *  the album deliberately stores the flat truth, so the structure is
 *  reconstructed here from the engine's own item and rune metadata. */
export function labSeedFromFlat(itemSlugs: string[], runeNames: string[]): CustomBuildState {
  const eng = engineData as unknown as {
    items?: Record<string, { category?: string }>;
    runes?: Record<string, { type?: string | number; tree?: string }>;
  };
  const boots = itemSlugs.find((slug) => eng.items?.[slug]?.category === "Boots") ?? "";
  const items = itemSlugs.filter((slug) => slug !== boots);
  const slugOf = (n: string) => n.toLowerCase().replace(/['’:.]/g, "").replace(/\s+/g, "-");
  // engine.json keys runes by display NAME ("Bone Plating"), with the slug
  // only as a field, so the name lookup comes first and the slug is a fallback.
  const entries = runeNames.map((n) => ({ name: n, meta: eng.runes?.[n] ?? eng.runes?.[slugOf(n)] }));
  const keystone = entries.find((e) => e.meta?.type === "Keystone")?.name ?? "";
  const minorsAll = entries.filter((e) => e.meta && e.meta.type !== "Keystone");
  const byTree: Record<string, string[]> = {};
  for (const e of minorsAll) (byTree[e.meta?.tree || "?"] ??= []).push(e.name);
  const primary = Object.entries(byTree).sort((a, b) => b[1].length - a[1].length)[0];
  const tree = primary && primary[0] !== "?" ? primary[0] : "Precision";
  const minors = (primary?.[1] ?? []).slice(0, 3);
  const flex = minorsAll.map((e) => e.name).find((n) => !minors.includes(n)) ?? "";
  return {
    items, boots,
    runes: { keystone, tree, minors: [minors[0] ?? "", minors[1] ?? "", minors[2] ?? ""], flex },
  };
}

type AlbumBuildRow = { key: string; champion: string; label: string; items: string[]; runes: string[] };

/** "Import from your albums", inside the Lab itself. Until now a saved album
 *  build reached the Lab only through the link on the album page, so standing
 *  IN the Lab there was no way to pull up something you had already saved.
 *  Signed out it renders nothing: albums do not exist without an account. */
function AlbumImportRow({ champion, onLoad }: {
  champion: string;
  onLoad: (items: string[], runes: string[]) => void;
}) {
  const { user } = useAccount();
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState<AlbumBuildRow[] | null>(null);

  useEffect(() => {
    if (!open || rows !== null || !user) return;
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch("/api/albums", { cache: "no-store" });
        if (!res.ok) throw new Error("albums unavailable");
        const { albums } = (await res.json()) as { albums: { id: string }[] };
        const perAlbum = await Promise.all(albums.slice(0, 8).map(async (entry) => {
          try {
            const detail = await fetch(`/api/albums/${entry.id}`, { cache: "no-store" });
            if (!detail.ok) return [] as AlbumBuildRow[];
            const { album } = (await detail.json()) as {
              album: { builds?: { id?: string; champion: string; source: string; variant?: string; bias?: string; items: string[]; runes: string[] }[] };
            };
            return (album.builds ?? []).map((build, index) => ({
              key: `${entry.id}:${build.id ?? index}`,
              champion: build.champion,
              label: `${build.champion} · ${build.variant || build.source}${
                build.bias ? ` · ${build.bias.replace(/_/g, " ")}` : ""}`,
              items: build.items,
              runes: build.runes,
            }));
          } catch {
            return [] as AlbumBuildRow[];
          }
        }));
        if (cancelled) return;
        const flat = perAlbum.flat();
        // This champion's saves first: a loadout is portable, its reasoning
        // is not, and the Lab is already standing on a champion.
        flat.sort((left, right) => Number(right.champion === champion) - Number(left.champion === champion));
        setRows(flat);
      } catch {
        if (!cancelled) setRows([]);
      }
    })();
    return () => { cancelled = true; };
  }, [open, rows, user, champion]);

  if (!user) return null;
  return (
    <div className="mt-2 border-t border-line/60 pt-2">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        title="Load a build you saved to an album into the Lab"
        className="text-xs font-semibold text-accent transition hover:opacity-80"
      >
        {open ? "Hide album builds" : "Import from your albums →"}
      </button>
      {open && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {rows === null && <p className="text-xs text-faint">Loading your albums…</p>}
          {rows?.length === 0 && (
            <p className="text-xs text-faint">No builds in your albums yet. Save one from the generator or a champion page first.</p>
          )}
          {rows?.map((row) => (
            <button
              key={row.key}
              type="button"
              onClick={() => onLoad(row.items, row.runes)}
              title={`Load ${row.label} into the Lab`}
              className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                row.champion === champion
                  ? "border-accent/40 bg-accent/[0.07] text-text"
                  : "border-line bg-white/[0.03] text-muted hover:text-text"}`}
            >
              {row.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
// Wild Rift minor-rune paths. Keystone is chosen independently of these.
const TREES = ["Domination", "Precision", "Resolve", "Sorcery"] as const;

function Tile({ icon, label, onClick, size = 40, round = false }: {
  icon?: string; label: string; onClick: () => void; size?: number; round?: boolean;
}) {
  return (
    <button
      onClick={onClick}
      title={label}
      className="flex flex-col items-center gap-1 rounded-lg p-1 transition hover:bg-white/[0.06]"
    >
      {icon ? (
        <img src={icon} alt={label} width={size} height={size}
             className={`${round ? "rounded-full" : "rounded-lg"} ring-1 ring-white/15`}
             style={{ width: size, height: size }} />
      ) : (
        <span className={`grid place-items-center ${round ? "rounded-full" : "rounded-lg"} bg-white/[0.06] text-faint`}
              style={{ width: size, height: size }}>+</span>
      )}
    </button>
  );
}
function EquippedTile({ icon, label, detail, onRemove, size = 40, round = false }: {
  icon: string;
  label: string;
  detail: ReactNode;
  onRemove: () => void;
  size?: number;
  round?: boolean;
}) {
  return (
    <span className="relative inline-flex">
      <Tip tip={detail} wide>
        <button type="button" title={`Inspect ${label}`} className="rounded-lg p-1 transition hover:bg-white/[0.06]">
          <img
            src={icon}
            alt={label}
            width={size}
            height={size}
            className={`${round ? "rounded-full" : "rounded-lg"} ring-1 ring-white/15`}
            style={{ width: size, height: size }}
          />
        </button>
      </Tip>
      <button
        type="button"
        onClick={onRemove}
        aria-label={`Remove ${label}`}
        title={`Remove ${label}`}
        className="absolute -right-1 -top-1 z-20 grid h-4 w-4 place-items-center rounded-full bg-[#0e1322] text-[0.65rem] font-bold leading-none text-bad ring-1 ring-bad/50 transition hover:bg-bad hover:text-white"
      >
        ×
      </button>
    </span>
  );
}

export function BuildCustomizer({ name, data, comparisonChoices, seed }: {
  name: string;
  data: ChampionBuilds;
  comparisonChoices: ComparableBuild[];
  /** A loadout to open with, sent here from a generated build so it can be run
   *  through the damage check. Consumed as the INITIAL state and nothing more:
   *  the studio remounts this component when a new one arrives, so seeding
   *  needs no effect and cannot fight the user's own edits afterwards. */
  seed?: CustomBuildState | null;
}) {
  const variants = visibleBuildVariants(data);
  // The first variant is only the BASELINE the per-item deltas are measured
  // against; it is never loaded into the editor. It used to be selectable via
  // "start from", which is what leaked the catalogue.
  const base = data.builds[variants[0]];
  // start EMPTY: the sandbox shows the champion's bare base stats, and every
  // item/rune the user adds shows its delta. "Start from" loads a variant.
  // The minor TREE is seeded from the current build, else the tree-minor slots
  // filter on tree === "" and show nothing (the reported bug). In Wild Rift the
  // keystone is independent of the minor path, so the tree is its own control.
  const [state, setState] = useState(() => seed ?? ({
    ...EMPTY_STATE,
    runes: { ...EMPTY_STATE.runes, tree: base?.runes.primaryTree || "Precision" },
  }));
  const [level, setLevel] = useState(15);
  // "Is the lab actually used?" is invisible server-side: everything here is
  // client state. One event on the FIRST edit per mount answers it without
  // logging every click. State identity changes on any edit, so comparing to
  // the mount-time object is the single choke point every handler flows into.
  const initialState = useRef(state);
  const editTracked = useRef(false);
  useEffect(() => {
    if (!editTracked.current && state !== initialState.current) {
      editTracked.current = true;
      track("custom_edited");
    }
  }, [state]);
  // Mirrors the stats panel's Guaranteed / Fully scaled switch so the fight
  // below it uses the same numbers the player is looking at.
  const [scaled, setScaled] = useState(false);
  const [picker, setPicker] = useState<{ kind: "item" | "boots" | "keystone" | "minor" | "flex"; idx?: number } | null>(null);
  // Why the last locked item was refused. Hover already says it; tapping has to
  // as well, because a touch device has no hover.
  const [blockedNote, setBlockedNote] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  // Item-type filter for the picker. "Active" is deliberately absent from
  // the chips: only two items carry it, so a chip that yields two results
  // costs more row than it saves.
  const [category, setCategory] = useState("All");
  const [savedBuilds, setSavedBuilds] = useState<SavedCustomBuild[]>([]);
  const [saveName, setSaveName] = useState("");
  const [loadedSavedId, setLoadedSavedId] = useState<string | null>(null);

  const championSlug = useMemo(
    () => [...getChampions(), ...pendingChampions()].find((entry) => entry.name === name)?.slug ?? "",
    [name],
  );
  // China's recommended loadout, for the "Start from" button.
  const chinaLane = useChinaRecommended(championSlug);
  const allItems = useMemo(() => customizerItems(), []);
  const allRunes = useMemo(() => customizerRunes(), []);
  const itemMeta = useMemo(() => new Map(allItems.map((i) => [i.slug, i])), [allItems]);
  const runeMeta = useMemo(() => new Map(allRunes.map((r) => [r.name, r])), [allRunes]);

  const allSlugs = [...state.items.filter(Boolean), ...(state.boots ? [state.boots] : [])];
  const runeNames = [state.runes.keystone, ...state.runes.minors, state.runes.flex].filter(Boolean);
  const edited = allSlugs.length > 0 || runeNames.length > 0;
  const totalGold = allSlugs.reduce((sum, slug) => sum + (itemMeta.get(slug)?.cost ?? 0), 0);
  const issues = [
    ...customBuildIssues(allSlugs),
    ...(new Set(runeNames).size !== runeNames.length ? ["duplicate rune"] : []),
  ];

  const storageKey = `wr_custom_builds_v1:${name}`;
  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        const parsed = JSON.parse(localStorage.getItem(storageKey) || "[]") as SavedCustomBuild[];
        setSavedBuilds(Array.isArray(parsed) ? parsed.slice(0, 20) : []);
      } catch {
        setSavedBuilds([]);
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [storageKey]);

  const persistSavedBuilds = (next: SavedCustomBuild[]) => {
    setSavedBuilds(next);
    try { localStorage.setItem(storageKey, JSON.stringify(next)); } catch { /* storage can be unavailable */ }
  };

  const saveCurrentBuild = () => {
    if (!allSlugs.length) return;
    const saved: SavedCustomBuild = {
      id: `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`,
      name: saveName.trim() || `${name} custom ${savedBuilds.length + 1}`,
      state: {
        items: [...state.items],
        boots: state.boots,
        runes: { ...state.runes, minors: [...state.runes.minors] as RunePick["minors"] },
      },
      level,
      savedAt: Date.now(),
    };
    persistSavedBuilds([saved, ...savedBuilds].slice(0, 20));
    setLoadedSavedId(saved.id);
    setSaveName("");
    // Saving is the strongest signal that someone actually used the lab, as
    // opposed to browsing the tier list. Counted server-side, no payload.
    track("build_saved");
  };

  const loadSavedBuild = (saved: SavedCustomBuild) => {
    setState({
      items: [...saved.state.items],
      boots: saved.state.boots,
      runes: { ...saved.state.runes, minors: [...saved.state.runes.minors] as RunePick["minors"] },
    });
    setLevel(saved.level);
    setLoadedSavedId(saved.id);
    setPicker(null);
  };

  const deleteSavedBuild = (id: string) => {
    persistSavedBuilds(savedBuilds.filter((saved) => saved.id !== id));
    if (loadedSavedId === id) setLoadedSavedId(null);
  };

  const savedChoices: ComparableBuild[] = savedBuilds.map((saved) => ({
    id: `saved:${saved.id}`,
    label: saved.name,
    itemSlugs: [...saved.state.items, ...(saved.state.boots ? [saved.state.boots] : [])],
    runeNames: [saved.state.runes.keystone, ...saved.state.runes.minors, saved.state.runes.flex].filter(Boolean),
  }));

  const pickItem = (slug: string) => {
    setLoadedSavedId(null);
    setState((s) => {
      if (picker?.kind === "boots") return { ...s, boots: slug };
      const items = [...s.items];
      const idx = picker?.idx ?? 0;
      if (slug === "") items.splice(idx, 1);     // unequip: drop the slot
      else if (idx >= items.length) items.push(slug); // add a new item
      else items[idx] = slug;
      return { ...s, items };
    });
    setPicker(null);
    setQuery("");
  };
  const pickRune = (rn: string) => {
    setLoadedSavedId(null);
    setState((s) => {
      const r = { ...s.runes };
      if (picker?.kind === "keystone") {
        // WR keystones are NOT tied to a tree (the scrape tags them all
        // "Keystone"), so picking one must not touch the minor path.
        r.keystone = rn;
      } else if (picker?.kind === "flex") r.flex = rn;
      else if (picker?.kind === "minor") {
        const minors = [...r.minors] as RunePick["minors"];
        minors[picker.idx ?? 0] = rn;
        r.minors = minors;
      }
      return { ...s, runes: r };
    });
    setPicker(null);
    setQuery("");
  };
  const removeItem = (index: number) => {
    setLoadedSavedId(null);
    setState((current) => ({
      ...current,
      items: current.items.filter((_, itemIndex) => itemIndex !== index),
    }));
  };
  const removeBoots = () => {
    setLoadedSavedId(null);
    setState((current) => ({ ...current, boots: "" }));
  };
  const removeRune = (kind: "keystone" | "minor" | "flex", index = 0) => {
    setLoadedSavedId(null);
    setState((current) => {
      const runes = { ...current.runes };
      if (kind === "keystone") runes.keystone = "";
      else if (kind === "flex") runes.flex = "";
      else {
        const minors = [...runes.minors] as RunePick["minors"];
        minors[index] = "";
        runes.minors = minors;
      }
      return { ...current, runes };
    });
  };

  // What the CURRENT selection rules out, ignoring the slot being filled: an
  // item must not block its own replacement, and re-picking boots must not be
  // barred by the boots already there.
  const blocked = useMemo(() => {
    if (!picker) return {};
    const items = state.items.filter((slug, i) => Boolean(slug) && !(picker.kind === "item" && picker.idx === i));
    const boots = picker.kind === "boots" ? null : state.boots;
    return blockedItems([...items, ...(boots ? [boots] : [])]);
  }, [picker, state.items, state.boots]);

  const candidates = useMemo(() => {
    if (!picker) return [];
    const q = query.toLowerCase();
    if (picker.kind === "item" || picker.kind === "boots") {
      return allItems
        .filter((i) => (picker.kind === "boots" ? i.category === "Boots" : i.category !== "Boots"))
        // Category filter. The full item list is ~100 entries in a grid of
        // icons, so "find me a magic resist item" meant recognising every
        // icon or knowing the name already.
        .filter((i) => category === "All" || i.category === category)
        .filter((i) => itemMatches(i, q))
        .sort((a, b) => a.name.localeCompare(b.name));
    }
    if (picker.kind === "keystone")
      return allRunes.filter((r) => r.type === "Keystone" && r.name.toLowerCase().includes(q));
    // The flex is the one rune taken OUTSIDE the primary tree, so a Precision
    // page cannot flex into another Precision minor. The advisor's validator
    // has always enforced this; the picker was offering pages it would reject.
    if (picker.kind === "flex")
      return allRunes.filter(
        (r) => r.type === "Minor"
          && (!state.runes.tree || r.tree !== state.runes.tree)
          && r.name.toLowerCase().includes(q));
    // tree minor: correct slot, constrained to the chosen tree (all trees if
    // none set, so the picker is never empty).
    const slot = (picker.idx ?? 0) + 1;
    return allRunes.filter(
      (r) => r.type === "Minor" && r.slot === slot
        && (!state.runes.tree || r.tree === state.runes.tree)
        && r.name.toLowerCase().includes(q));
  }, [picker, query, category, allItems, allRunes, state.runes.tree]);

  return (
    <div className="glass rounded-2xl p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[0.65rem] font-bold uppercase tracking-wide text-faint">
          Customize <span className="normal-case text-faint/70">· build from scratch, watch every stat change</span>
        </p>
        {/* The "start from" dropdown is gone deliberately.
            It loaded a generated recommended build into the editor, which put
            the whole catalogue one click away on a page that is otherwise the
            player's own work -- including the builds still held back behind
            "coming soon" while they are being reviewed. Clearing to an empty
            board is still here; seeding from our catalogue is not. */}
        <div className="flex items-center gap-1.5">
          <button onClick={() => { setState(EMPTY_STATE); setPicker(null); setLoadedSavedId(null); }}
                  title="Remove every selected item and rune"
                  className="rounded-lg border border-line px-2 py-1 text-xs text-muted transition hover:text-text">
            clear
          </button>
        </div>
      </div>

      <div className="mt-3 rounded-xl border border-line/60 bg-white/[0.025] p-3" data-tour="lab-saved">
        <div className="flex flex-wrap items-center gap-2">
          <div className="mr-auto">
            <p className="text-xs font-bold text-text">Saved custom builds</p>
            <p className="text-[0.65rem] text-faint">Save up to 20 builds on this device. Load one, then compare it with another saved or recommended build.</p>
          </div>
          <input
            value={saveName}
            onChange={(event) => setSaveName(event.target.value)}
            placeholder={`${name} build name…`}
            aria-label="Custom build name"
            className="min-w-40 rounded-lg border border-line bg-[#0e1322] px-2.5 py-1.5 text-xs text-text outline-none focus:border-accent/60"
          />
          <button
            type="button"
            onClick={saveCurrentBuild}
            disabled={!allSlugs.length}
            title={allSlugs.length ? "Save this exact item, rune, and level setup" : "Add an item before saving"}
            className="rounded-lg bg-accent px-3 py-1.5 text-xs font-bold text-black transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Save build
          </button>
          <ShareBuildButton
            path={`/build?champion=${encodeURIComponent(championSlug)}`}
            title={`${name} custom build`}
            text={`${name} custom build on WrTrueMeta: ${allSlugs
              .map((slug) => itemMeta.get(slug)?.name ?? slug)
              .join(", ") || "work in progress"}.`}
            label="Share"
          />
          {state.items.filter(Boolean).length > 0 && (
            <ShareSnapshotButton
              align="left"
              build={{
                champion: name,
                championSlug: championSlug || name.toLowerCase().replace(/[^a-z0-9]+/g, "-"),
                playstyle: "custom",
                patch: CURRENT_PATCH,
                items: state.items.filter(Boolean),
                boots: state.boots || undefined,
                runes: runeNames,
              }}
            />
          )}
        </div>
        {savedBuilds.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {savedBuilds.map((saved) => (
              <span key={saved.id} className={`inline-flex items-center overflow-hidden rounded-lg border ${loadedSavedId === saved.id ? "border-accent/60 bg-accent/10" : "border-line bg-white/[0.03]"}`}>
                <button type="button" onClick={() => loadSavedBuild(saved)} title={`Load ${saved.name}`} className="px-2.5 py-1.5 text-xs font-medium text-muted transition hover:text-text">
                  {saved.name}
                </button>
                <button type="button" onClick={() => deleteSavedBuild(saved.id)} aria-label={`Delete ${saved.name}`} title={`Delete ${saved.name}`} className="border-l border-line px-2 py-1.5 text-xs text-faint transition hover:bg-bad/15 hover:text-bad">×</button>
              </span>
            ))}
          </div>
        )}
        {chinaLane && (() => {
          const seedFromChina = chinaSeed(chinaLane);
          if (!seedFromChina.items.length && !seedFromChina.runes.length) return null;
          return (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <button type="button"
                onClick={() => setState(labSeedFromFlat(seedFromChina.items, seedFromChina.runes))}
                title="Fills the slots with China's recommended core, boots and rune page: the best balance of win rate and pick rate in its Legendary queue"
                className="rounded-full border border-gold/35 bg-gold/[0.07] px-3 py-1.5 font-semibold text-gold transition hover:bg-gold/[0.14]">
                Start from China&rsquo;s recommended build
              </button>
              <span className="text-faint">
                {`${chinaLane.core ? `${chinaLane.core.winRate.toFixed(1)}% win rate over ${chinaLane.core.pickRate.toFixed(1)}% of games` : ""}. Fill in the last two items yourself.`}
              </span>
            </div>
          );
        })()}
        <AlbumImportRow
          champion={name}
          onLoad={(itemSlugs, importedRunes) => {
            setState(labSeedFromFlat(itemSlugs, importedRunes));
            setLoadedSavedId(null);
            setPicker(null);
          }}
        />
      </div>

      {/* level slider */}
      <div className="mt-3 flex items-center gap-3 rounded-xl bg-white/[0.03] px-3 py-2">
        <span className="shrink-0 text-[0.65rem] font-bold uppercase tracking-wide text-faint">Level</span>
        <GlassSlider
          min={1} max={15} value={level}
          onDrag={(v) => { setLoadedSavedId(null); setLevel(v); }}
          onCommit={(v) => { setLoadedSavedId(null); setLevel(v); }}
          ariaLabel="Champion level"
          ariaValueText={`Level ${level}`}
        />
        <span className="w-6 shrink-0 text-right text-sm font-bold text-accent">{level}</span>
      </div>

      {/* item slots */}
      <div className="mt-3 flex flex-wrap items-center gap-1.5" data-tour="lab-slots">
        {state.items.map((slug, i) => {
          const item = itemMeta.get(slug);
          return item ? (
            <EquippedTile key={`${slug}-${i}`} icon={item.icon} label={item.name}
              detail={<ItemDetail item={item} />} onRemove={() => removeItem(i)} />
          ) : null;
        })}
        {state.items.length < 5 && (
          <Tile label="add item"
                onClick={() => { setPicker({ kind: "item", idx: state.items.length }); setQuery(""); setCategory("All"); }} />
        )}
        <span className="text-faint">+</span>
        {state.boots && itemMeta.get(state.boots) ? (
          <EquippedTile icon={itemMeta.get(state.boots)!.icon} label={itemMeta.get(state.boots)!.name}
            detail={<ItemDetail item={itemMeta.get(state.boots)!} />} size={36} onRemove={removeBoots} />
        ) : (
          <Tile label="add boots" size={36} onClick={() => { setPicker({ kind: "boots" }); setQuery(""); setCategory("All"); }} />
        )}
        <span className="mx-1 h-8 w-px bg-line" />
        {state.runes.keystone && runeMeta.get(state.runes.keystone) ? (
          <EquippedTile icon={runeMeta.get(state.runes.keystone)!.icon} label={state.runes.keystone}
            detail={<RuneDetail rune={runeMeta.get(state.runes.keystone)!} />} size={40} round
            onRemove={() => removeRune("keystone")} />
        ) : (
          <Tile label="add keystone" size={40} round onClick={() => { setPicker({ kind: "keystone" }); setQuery(""); }} />
        )}
        {/* Minor path selector: switching resets the 3 minors. The open list is
            drawn by the OS and ignores a translucent background, so this needs an
            opaque fill and an explicit colour -- white/[0.04] rendered white
            options under white text and the list was unreadable. */}
        <select
          value={state.runes.tree}
          onChange={(e) => {
            setLoadedSavedId(null);
            setState((s) => {
              const tree = e.target.value;
              // Switching the primary tree clears the three minors, and also
              // the flex IF it now sits in that tree -- otherwise moving to
              // Precision while flexing a Precision rune leaves a page the
              // validator rejects and the game will not let you equip.
              const flexTree = runeMeta.get(s.runes.flex)?.tree;
              return {
                ...s,
                runes: {
                  ...s.runes,
                  tree,
                  minors: ["", "", ""],
                  flex: flexTree === tree ? "" : s.runes.flex,
                },
              };
            });
          }}
          className="rounded-lg border border-line bg-[#0e1322] px-1.5 py-1 text-xs text-text outline-none"
          title="Minor rune path"
        >
          {TREES.map((t) => (
            <option key={t} value={t} className="bg-[#0e1322] text-text">{t}</option>
          ))}
        </select>
        {state.runes.minors.map((runeName, i) => {
          const rune = runeMeta.get(runeName);
          return rune ? (
            <EquippedTile key={`${runeName}-${i}`} icon={rune.icon} label={rune.name}
              detail={<RuneDetail rune={rune} />} size={32} round onRemove={() => removeRune("minor", i)} />
          ) : (
            <Tile key={`empty-${i}`} label={`add slot ${i + 1}`} size={32} round
              onClick={() => { setPicker({ kind: "minor", idx: i }); setQuery(""); }} />
          );
        })}
        {state.runes.flex && runeMeta.get(state.runes.flex) ? (
          <EquippedTile icon={runeMeta.get(state.runes.flex)!.icon} label={state.runes.flex}
            detail={<RuneDetail rune={runeMeta.get(state.runes.flex)!} />} size={32} round
            onRemove={() => removeRune("flex")} />
        ) : (
          <Tile label="add flex rune" size={32} round onClick={() => { setPicker({ kind: "flex" }); setQuery(""); }} />
        )}
        <span className="ml-auto rounded-md bg-gold/10 px-2 py-1 text-xs font-semibold text-gold">
          ~{totalGold.toLocaleString()}g
        </span>
      </div>

      {/* picker */}
      {picker && (
        <div className="mt-3 rounded-xl border border-line bg-[#0d1220] p-3">
          <div className="flex items-center gap-2">
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={picker.kind === "minor" ? `${state.runes.tree} slot ${(picker.idx ?? 0) + 1}…` : "search…"}
              className="w-full rounded-lg border border-line bg-transparent px-2.5 py-1.5 text-sm outline-none"
            />
            <button onClick={() => setPicker(null)} className="text-xs text-muted hover:text-text">close</button>
          </div>
          {picker.kind === "item" && (
            <div className="mt-2 flex flex-wrap gap-1">
              {["All", "Physical", "Magic", "Defense", "Support"].map((c) => (
                <button
                  key={c}
                  onClick={() => setCategory(c)}
                  className={`rounded-md px-2 py-1 text-[0.7rem] font-semibold transition ${
                    category === c
                      ? "bg-accent/20 text-accent"
                      : "text-muted hover:bg-white/[0.05] hover:text-text"
                  }`}
                >
                  {c}
                </button>
              ))}
            </div>
          )}
          <div className="mt-2 grid max-h-44 grid-cols-6 gap-1 overflow-y-auto sm:grid-cols-10">
            {candidates.map((c) => {
              const slug = "slug" in c ? c.slug : "";
              const lockedWhy = "cost" in c ? blocked[slug] : undefined;
              return (
                <button
                  key={slug || c.name}
                  onClick={() => {
                    if (lockedWhy) { setBlockedNote(`${c.name}: ${lockedWhy}`); return; }
                    setBlockedNote(null);
                    return "cost" in c ? pickItem(c.slug) : pickRune(c.name);
                  }}
                  title={lockedWhy ? `${c.name}: ${lockedWhy}` : c.name}
                  aria-disabled={Boolean(lockedWhy)}
                  className={`relative rounded-lg p-1 transition ${lockedWhy ? "cursor-not-allowed" : "hover:bg-white/[0.08]"}`}
                >
                  <img src={c.icon} alt={c.name} width={34} height={34}
                       className={`${"cost" in c ? "rounded-lg" : "rounded-full"} ring-1 ring-white/10 ${lockedWhy ? "opacity-30 grayscale" : ""}`}
                       style={{ width: 34, height: 34 }} />
                  {lockedWhy && (
                    <span aria-hidden className="pointer-events-none absolute inset-0 grid place-items-center">
                      <svg viewBox="0 0 24 24" width="16" height="16" fill="none"
                           stroke="currentColor" strokeWidth="2.5" className="text-bad drop-shadow">
                        <rect x="4" y="10" width="16" height="10" rx="2" />
                        <path d="M8 10V7a4 4 0 0 1 8 0v3" />
                      </svg>
                    </span>
                  )}
                </button>
              );
            })}
          </div>
          {blockedNote && (
            <p className="mt-2 rounded-lg bg-bad/10 px-2.5 py-1.5 text-xs font-medium text-bad">
              {blockedNote}
            </p>
          )}
        </div>
      )}

      <BuildStatsPanel name={name} itemSlugs={allSlugs} runeNames={runeNames} level={level} embedded
                       onScaledChange={setScaled} />
      <DuelPanel name={name} itemSlugs={allSlugs} runeNames={runeNames} level={level}
                 scaled={scaled} />
      <BattleSimTools name={name} itemSlugs={allSlugs} runeNames={runeNames} level={level}
                      scaled={scaled} choices={[...savedChoices, ...comparisonChoices]} />
      <ChampionAbilitiesPanel
        name={name}
        itemSlugs={allSlugs}
        runeNames={runeNames}
        level={level}
        embedded
      />

      {edited && issues.length > 0 && (
        <p className="mt-3 border-t border-line/60 pt-3 text-center text-xs font-medium text-bad">
          ⚠ {issues.join(" · ")}
        </p>
      )}
      <div className="mt-4">
        <BuildComparison
          champion={name}
          current={{
            id: loadedSavedId ? `saved:${loadedSavedId}` : "custom",
            label: loadedSavedId ? savedBuilds.find((saved) => saved.id === loadedSavedId)?.name ?? "Custom build" : "Custom build",
            itemSlugs: allSlugs,
            runeNames,
          }}
          choices={[...savedChoices, ...comparisonChoices]}
          level={level}
        />
      </div>
    </div>
  );
}
