"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { duel, mutualDuel, championTarget, dummyTarget, type DuelResult, type DuelTarget, type MutualDuelResult } from "@/lib/engine";
import { blockedItems, championAbilities, hasSimulatableKit } from "@/lib/customizer-data";
import { rosterList } from "@/lib/threat";
import engineData from "@/data/engine.json";
import buildsData from "@/data/builds.json";
import ladderBuildsData from "@/data/ladder_builds.json";
import { itemMatches } from "@/lib/item-search";

/* eslint-disable @next/next/no-img-element */

const DATA = engineData as {
  items?: Record<string, { name?: string; icon?: string; category?: string; removedIn?: string }>;
  runes?: Record<string, { icon?: string; type?: string | number }>;
  formulas?: Record<string, {
    abilities?: Record<string, { name?: string; icon?: string }>;
    mechanics?: { kind?: string }[];
  }>;
};

/** Every champion's own recommended build, so the opponent is a real loadout.
 *  A full tank build on Ekko is not a matchup anyone has ever played. */
const BUILDS = buildsData as Record<string, {
  builds?: Record<string, {
    coreBuild?: { slug: string }[];
    boots?: { slug?: string } | null;
    runes?: {
      keystone?: { name?: string } | null;
      treeMinors?: { name?: string }[];
      flexMinor?: { name?: string } | null;
    };
  }>;
}>;

/** What each champion's top-50 ladder players most commonly equip, trimmed by
 *  scripts/export_ladder_builds.py. The most honest "standard" opponent there
 *  is: not what we recommend, what the board actually runs. */
const LADDER = ladderBuildsData as Record<string, {
  items: { slug: string; count: number; of: number }[];
  keystones: { name: string; count: number }[];
  minors: { name: string; count: number }[];
  /** The six most-built in the order the top 50 BUY them, boots included
   *  where they are bought (scripts/ladder_item_order.py). */
  order?: string[];
}>;

const abilityName = (champ: string, slot: string): string =>
  DATA.formulas?.[champ]?.abilities?.[slot]?.name ?? slot;

/** The ability's icon(s): one, or one per form for free-switching kits
 *  (Nidalee "Javelin Toss / Takedown" shows both). */
function AbilityIcons({ champ, slot, size = 18 }: { champ: string; slot: string; size?: number }) {
  const ability = championAbilities(champ).find((a) => a.slot === slot);
  const icons = ability?.formIcons?.length ? ability.formIcons : ability?.icon ? [ability.icon] : [];
  if (!icons.length) return null;
  return (
    <span className="inline-flex shrink-0 -space-x-1">
      {icons.map((src) => (
        <img key={src} src={src} alt="" width={size} height={size}
             className="rounded-[4px] ring-1 ring-black/40" style={{ width: size, height: size }} />
      ))}
    </span>
  );
}

/** Slot letters as players say them, rather than the storage keys. */
const SLOT_LABEL: Record<string, string> = { P: "Passive", "1": "Q", "2": "W", "3": "E", "4": "R" };

/**
 * The opponent's own recommended build, plus their boots.
 *
 * Falls back to no items rather than to a stand-in kit: fighting a champion who
 * has bought nothing is at least a real, explainable scenario, whereas dressing
 * Ekko as a tank invents a matchup and then reports a confident number about it.
 */
function enemyVariants(name: string): string[] {
  return Object.keys(BUILDS[name]?.builds ?? {});
}

function variantBuild(name: string, variant?: string): string[] {
  const variants = BUILDS[name]?.builds ?? {};
  const chosen = (variant && variants[variant]) ?? variants["standard"] ?? Object.values(variants)[0];
  if (!chosen) return [];
  const items = (chosen.coreBuild ?? []).map((i) => i.slug).filter(Boolean);
  const boots = chosen.boots?.slug;
  return boots ? [...items, boots] : items;
}

function variantRunes(name: string, variant?: string): string[] {
  const variants = BUILDS[name]?.builds ?? {};
  const chosen = (variant && variants[variant]) || variants["standard"] || Object.values(variants)[0];
  if (!chosen?.runes) return [];
  const r = chosen.runes;
  return [r.keystone?.name, ...(r.treeMinors ?? []).map((m) => m.name), r.flexMinor?.name]
    .filter((n): n is string => Boolean(n));
}

/** The most common top-50 loadout: the five most-equipped non-boots items plus
 *  the most-equipped boots, in the order those players buy them.
 *
 *  Popularity is aggregated across DIFFERENT players' games, so the raw top 5
 *  can pair items no single game allows -- when half the ladder builds Lord
 *  Dominik's and half builds Mortal Reminder, both make the cut. Each pick is
 *  therefore checked against the exclusivity rules given what is already in
 *  the build, exactly as the Lab's item picker does.
 *
 *  The order is the board's recorded purchase order, the same one the
 *  Most-built panel numbers, so the two never show one build two ways. It only
 *  applies when it covers exactly the six picked here: an item the exclusivity
 *  check swapped in was never ordered, and guessing its place would be
 *  inventing a build order, so that loadout stays most-built first. */
function ladderBuild(name: string): string[] {
  const rec = LADDER[name];
  if (!rec) return [];
  const isBoots = (slug: string) => DATA.items?.[slug]?.category === "Boots";
  const items: string[] = [];
  for (const i of rec.items) {
    if (items.length >= 5) break;
    if (isBoots(i.slug) || blockedItems(items)[i.slug]) continue;
    items.push(i.slug);
  }
  const boots = rec.items.find((i) => isBoots(i.slug))?.slug;
  const picked = boots ? [...items, boots] : items;
  const order = rec.order ?? [];
  return order.length === picked.length && picked.every((slug) => order.includes(slug))
    ? order : picked;
}

function ladderRunes(name: string): string[] {
  const rec = LADDER[name];
  if (!rec) return [];
  return [rec.keystones[0]?.name, ...rec.minors.slice(0, 4).map((m) => m.name)]
    .filter((n): n is string => Boolean(n));
}

/** Why the fight is unavailable for a champion, in the player's terms. */
function lockReason(name: string): string | null {
  if (!hasSimulatableKit(name)) {
    return `${name} is not in the game yet, so there are no real ability numbers to fight with.`;
  }
  const transforms = (DATA.formulas?.[name]?.mechanics ?? []).some((m) => m.kind === "transform");
  if (transforms) {
    return `${name} changes form mid-fight and only the base form is modelled, so a result `
      + `here would quietly ignore half the kit. Switched off until the transformed state `
      + `is simulated too.`;
  }
  return null;
}

type Phase = "idle" | "fighting" | "done";
type Mode = "champion" | "dummy";
/** Who opens the fight. The engager's rotation starts this much earlier. */
type Engage = "same" | "you" | "them";
const ENGAGE_HEAD_START = 0.5;

export function DuelPanel({ name, itemSlugs, runeNames, level, scaled = false }: {
  name: string;
  itemSlugs: string[];
  runeNames: string[];
  level: number;
  /** Mirrors the stat panel's Guaranteed / Fully scaled switch. */
  scaled?: boolean;
}) {
  const [mode, setMode] = useState<Mode>("champion");
  const [enemy, setEnemy] = useState("Garen");
  const [dummyHp, setDummyHp] = useState(4000);
  const [engage, setEngage] = useState<Engage>("same");
  const [hweiChoices, setHweiChoices] = useState<Record<string, string>>({"1":"QQ","2":"WE","3":"EQ"});
  // What the opponent stands on: "ladder" (their top-50 players' most common
  // loadout, the default), "variant:<name>" (one of our recommended builds),
  // or "custom" (the player picks every item and rune themselves).
  const [enemySource, setEnemySource] = useState("ladder");
  const [customItems, setCustomItems] = useState<string[]>([]);
  const [customRunes, setCustomRunes] = useState<string[]>([]);
  const [phase, setPhase] = useState<Phase>("idle");
  const [shown, setShown] = useState<DuelResult | null>(null);
  const [shownMutual, setShownMutual] = useState<MutualDuelResult | null>(null);
  const timers = useRef<number[]>([]);

  const roster = useMemo(() => rosterList(), []);
  const iconOf = useMemo(
    () => Object.fromEntries(roster.map((c) => [c.name, c.icon])) as Record<string, string>,
    [roster]);

  const variants = useMemo(() => enemyVariants(enemy), [enemy]);
  const hasLadder = Boolean(LADDER[enemy]);
  // An unavailable source falls back rather than erroring: no ladder record ->
  // the standard recommended build; a variant the new enemy lacks -> ladder.
  const activeSource = enemySource === "ladder"
    ? (hasLadder ? "ladder" : `variant:${variants.includes("standard") ? "standard" : variants[0] ?? "standard"}`)
    : enemySource === "custom"
      ? "custom"
      : variants.includes(enemySource.replace("variant:", ""))
        ? enemySource
        : hasLadder ? "ladder" : `variant:${variants[0] ?? "standard"}`;

  // Switching enemies reseeds the custom loadout from the new enemy's ladder
  // standard: a hand-picked Jinx loadout on Amumu is nobody's intention.
  const [customFor, setCustomFor] = useState(enemy);
  if (customFor !== enemy) {
    setCustomFor(enemy);
    setCustomItems(ladderBuild(enemy).length ? ladderBuild(enemy) : variantBuild(enemy));
    setCustomRunes(ladderRunes(enemy).length ? ladderRunes(enemy) : variantRunes(enemy));
  }

  const enemyItems = useMemo(() => (
    activeSource === "ladder" ? ladderBuild(enemy)
    : activeSource === "custom" ? customItems
    : variantBuild(enemy, activeSource.replace("variant:", ""))
  ), [activeSource, enemy, customItems]);
  const enemyRunes = useMemo(() => (
    activeSource === "ladder" ? ladderRunes(enemy)
    : activeSource === "custom" ? customRunes
    : variantRunes(enemy, activeSource.replace("variant:", ""))
  ), [activeSource, enemy, customRunes]);

  const target: DuelTarget | null = useMemo(
    () => (mode === "dummy"
      ? dummyTarget(dummyHp)
      : championTarget(enemy, level, enemyItems, enemyRunes) ?? dummyTarget(dummyHp)),
    [mode, dummyHp, enemy, level, enemyItems, enemyRunes]);

  const result = useMemo(() => {
    if (!target || !itemSlugs.length) return null;
    return duel(name, itemSlugs, runeNames, target, level, 20, scaled, hweiChoices);
  }, [name, itemSlugs, runeNames, target, level, scaled, hweiChoices]);

  // The enemy fights back only when their kit is actually simulatable. A
  // form-swapper or an unreleased champion would "fight back" with zero
  // damage, and an uncontested win against a silent opponent is a lie with
  // extra steps, so those matchups stay one-sided and say why.
  const enemyLocked = mode === "champion" ? lockReason(enemy) : null;
  const mutual = useMemo(() => {
    if (mode !== "champion" || enemyLocked || !itemSlugs.length) return null;
    const head = engage === "you" ? ENGAGE_HEAD_START : engage === "them" ? -ENGAGE_HEAD_START : 0;
    return mutualDuel(name, itemSlugs, runeNames, enemy, enemyItems, enemyRunes,
                      level, 20, scaled, head, hweiChoices);
  }, [mode, enemyLocked, name, itemSlugs, runeNames, enemy, level, scaled, engage, enemyItems, enemyRunes, hweiChoices]);

  // Any change to the build, level, scaling or opponent invalidates the last
  // fight, so the numbers on screen always belong to the setup above them.
  // Tracked as derived state rather than an effect: setting state inside an
  // effect just to follow a prop causes a second render pass for something the
  // current render already knows.
  const setupKey = [name, mode, enemy, dummyHp, level, scaled, engage, activeSource,
                    enemyItems.join(","), enemyRunes.join(","),
                    itemSlugs.join(","), runeNames.join(","), JSON.stringify(hweiChoices)].join("|");
  const [lastSetup, setLastSetup] = useState(setupKey);
  if (lastSetup !== setupKey) {
    setLastSetup(setupKey);
    setPhase("idle");
    setShown(null);
    setShownMutual(null);
  }

  // A pending fight belongs to the setup that started it. Rather than cancel
  // timers when the setup changes -- which would mean touching a ref during
  // render -- the callback checks whether its own setup is still the current
  // one and drops itself if not.
  const currentSetup = useRef(setupKey);
  useEffect(() => { currentSetup.current = setupKey; }, [setupKey]);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  const locked = lockReason(name);

  function fight() {
    if (!result || phase === "fighting") return;
    setPhase("fighting");
    setShown(null);
    const startedWith = setupKey;
    // The maths is instant. The pause is for the player: a number that appears
    // the very instant you click reads as a lookup rather than a fight.
    timers.current.push(window.setTimeout(() => {
      if (currentSetup.current !== startedWith) return;
      setShown(result);
      setShownMutual(mutual);
      setPhase("done");
    }, 1100));
  }

  if (locked) {
    return (
      <div className="glass mt-4 rounded-2xl p-4">
        <Heading />
        <div className="mt-3 flex items-start gap-3 rounded-xl border border-line bg-white/[0.02] p-3">
          <LockGlyph />
          <div>
            <p className="text-sm font-semibold text-text">Locked for {name}</p>
            <p className="mt-1 text-sm leading-relaxed text-muted">{locked}</p>
          </div>
        </div>
      </div>
    );
  }

  // Collapsible, open by default. The enemy picker, the HP slider and Fight all
  // live in the body rather than the summary: a control inside <summary> folds
  // the panel on every click.
  return (
    <details open className="glass group mt-4 overflow-hidden rounded-2xl">
      <summary className="flex cursor-pointer list-none items-center gap-3 p-4 pb-0">
        <span className="min-w-0 flex-1"><Heading /></span>
        <span aria-hidden className="shrink-0 text-accent transition group-open:rotate-180">⌄</span>
      </summary>
      <div className="p-4">
        {name === "Hwei" && (
          <div className="mt-3 rounded-lg border border-white/10 p-3">
            <p className="text-sm font-semibold">Hwei’s spell choices</p>
            <div className="mt-2 grid gap-2 sm:grid-cols-3">
              {([['1','Disaster',['QQ','QW','QE']],['2','Serenity',['WQ','WW','WE']],['3','Torment',['EQ','EW','EE']]] as const).map(([slot,label,choices]) => (
                <label key={slot} className="text-xs text-muted">{label}
                  <select aria-label={`Hwei ${label}`} value={hweiChoices[slot]}
                    onChange={e=>setHweiChoices({...hweiChoices,[slot]:e.target.value})}
                    className="mt-1 block w-full rounded bg-bg p-2 text-text">
                    {choices.map(choice=><option key={choice} value={choice}>{choice}</option>)}
                  </select>
                </label>
              ))}
            </div>
            <p className="mt-2 text-xs text-muted">These choices apply to this fight. WW trades empowered hits for shielding. R’s explosion is delayed; QW’s execute curve and spell timing are estimates. Movement and vision are not simulated.</p>
          </div>
        )}

        <div className="relative mt-4 grid grid-cols-[1fr_auto_1fr] items-center gap-3">
          <div className={phase === "fighting" ? "motion-safe:animate-[duelLungeL_.55s_ease-in-out_infinite]" : ""}>
            <Fighter name={name} icon={iconOf[name]} level={level} mine />
          </div>
          <div className="relative">
            <VersusMark active={phase === "fighting"} />
            {phase === "fighting" && <ClashSpark />}
          </div>
          <div className={phase === "fighting" ? "motion-safe:animate-[duelLungeR_.55s_ease-in-out_infinite_.12s]" : ""}>
            {mode === "dummy" ? (
              <DummyFighter hp={target?.hp ?? dummyHp} />
            ) : (
              <Fighter name={enemy} icon={iconOf[enemy]} level={level}
                       hp={target?.hp} armor={target?.armor} mr={target?.mr} />
            )}
          </div>
          {phase === "done" && (
            <VerdictStamp mutual={shownMutual} killed={shown?.ttk != null} dummy={mode === "dummy"} />
          )}
        </div>
        <DuelTheatreStyles />

        <div className="mt-3 flex justify-center gap-1.5">
          <ModeToggle active={mode === "champion"} onClick={() => setMode("champion")}>
            A champion
          </ModeToggle>
          <ModeToggle active={mode === "dummy"} onClick={() => setMode("dummy")}>
            Practice dummy
          </ModeToggle>
        </div>

        {mode === "champion" ? (
          <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
            <label htmlFor="duel-enemy" className="text-xs uppercase tracking-wide text-faint">
              Opponent
            </label>
            <select
              id="duel-enemy" value={enemy} onChange={(e) => setEnemy(e.target.value)}
              className="rounded-lg border border-line bg-[#0e1322] px-3 py-1.5 text-sm text-text"
            >
              {roster.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}
            </select>
            <span className="text-xs text-faint">on their</span>
            <select
              value={activeSource}
              onChange={(e) => {
                // Entering custom with nothing picked seeds from the loadout
                // on screen, so "custom" means "tweak this", not "start from
                // an empty shop". Later edits survive source round-trips.
                if (e.target.value === "custom" && customItems.length === 0 && customRunes.length === 0) {
                  setCustomItems(enemyItems);
                  setCustomRunes(enemyRunes);
                }
                setEnemySource(e.target.value);
              }}
              aria-label="Enemy build source"
              className="rounded-lg border border-line bg-[#0e1322] px-2 py-1.5 text-xs text-text"
            >
              {hasLadder && <option value="ladder">most common (top board)</option>}
              {variants.map((v) => <option key={v} value={`variant:${v}`}>recommended: {v}</option>)}
              <option value="custom">custom…</option>
            </select>
            <span className="text-xs text-faint">build</span>
            {activeSource === "custom" ? (
              <div className="flex w-full flex-col gap-2 pt-2 sm:flex-row">
                <LoadoutEditor
                  label="Their items (up to 6)"
                  picked={customItems}
                  max={6}
                  onChange={setCustomItems}
                  options={itemOptions()}
                  isBlocked={(owned, key) => Boolean(blockedItems(owned)[key])}
                />
                <LoadoutEditor
                  label="Their runes (up to 5)"
                  picked={customRunes}
                  max={5}
                  onChange={setCustomRunes}
                  options={runeOptions()}
                  round
                />
              </div>
            ) : (
              (enemyItems.length > 0 || enemyRunes.length > 0) && (
                <div className="flex w-full flex-wrap items-center justify-center gap-1 pt-1.5">
                  {enemyItems.map((slug, i) => (
                    <img key={`${slug}-${i}`} src={DATA.items?.[slug]?.icon ?? `/items/${slug}.webp`}
                         alt={DATA.items?.[slug]?.name ?? slug} title={DATA.items?.[slug]?.name ?? slug}
                         width={22} height={22} className="rounded ring-1 ring-white/15" />
                  ))}
                  {enemyRunes.length > 0 && <span className="mx-1 h-4 w-px bg-line" />}
                  {enemyRunes.map((rn) => (
                    DATA.runes?.[rn]?.icon
                      ? <img key={rn} src={DATA.runes[rn].icon!} alt={rn} title={rn}
                             width={20} height={20} className="rounded-full" />
                      : <span key={rn} title={rn} className="rounded bg-white/[0.06] px-1 text-[0.6rem] text-muted">{rn}</span>
                  ))}
                </div>
              )
            )}
            {!enemyLocked && (
              <div className="flex w-full flex-wrap items-center justify-center gap-1.5 pt-1">
                <span className="text-xs uppercase tracking-wide text-faint">Who engages</span>
                <ModeToggle active={engage === "you"} onClick={() => setEngage("you")}>You first</ModeToggle>
                <ModeToggle active={engage === "same"} onClick={() => setEngage("same")}>Same time</ModeToggle>
                <ModeToggle active={engage === "them"} onClick={() => setEngage("them")}>They first</ModeToggle>
              </div>
            )}
          </div>
        ) : (
          <div className="mt-3 flex items-center gap-3">
            <label htmlFor="dummy-hp" className="shrink-0 text-xs uppercase tracking-wide text-faint">
              Dummy health
            </label>
            <input
              id="dummy-hp" type="range" min={1000} max={10000} step={250}
              value={dummyHp} onChange={(e) => setDummyHp(Number(e.target.value))}
              className="h-1.5 flex-1 cursor-pointer accent-[var(--color-accent)]"
            />
            <span className="w-16 shrink-0 text-right text-sm font-bold tabular-nums text-accent">
              {dummyHp.toLocaleString()}
            </span>
          </div>
        )}

        <div className="mt-4 flex justify-center">
          <button
            onClick={fight}
            disabled={!result || phase === "fighting"}
            data-tour="lab-fight"
            className={`rounded-xl px-8 py-3 text-sm font-bold uppercase tracking-wide transition ${
              !result ? "cursor-not-allowed border border-line text-faint"
                : phase === "fighting" ? "bg-accent/40 text-black"
                : "bg-accent text-black hover:brightness-110 active:scale-[0.98]"}`}
          >
            {!result ? "Add an item first"
              : phase === "fighting" ? "Fighting…"
              : phase === "done" ? "Fight again" : "Fight"}
          </button>
        </div>
      </div>

      {phase !== "idle" && (
        <div className="border-t border-line/60 bg-black/20 p-4">
          {phase === "fighting" ? <FightingBar /> : shown && (
            <Results result={shown} attacker={name}
                     enemy={mode === "dummy" ? "The dummy" : enemy}
                     dummy={mode === "dummy"} scaled={scaled}
                     mutual={shownMutual} enemyLocked={enemyLocked} />
          )}
        </div>
      )}
    </details>
  );
}

/** Item / rune option lists for the custom opponent, built once per call from
 *  the engine catalogue -- the same source of truth every other picker uses. */
function itemOptions(): { key: string; name: string; icon?: string }[] {
  return Object.entries(DATA.items ?? {})
    // An item removed from the game keeps its catalogue entry so old builds
    // can still be read, but nobody can equip it, so it is not offered.
    .filter(([, meta]) => !meta.removedIn)
    .map(([slug, meta]) => ({ key: slug, name: meta.name ?? slug, icon: meta.icon ?? `/items/${slug}.webp` }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

function runeOptions(): { key: string; name: string; icon?: string }[] {
  return Object.entries(DATA.runes ?? {})
    .map(([name, meta]) => ({ key: name, name, icon: meta.icon }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

/** A compact chip editor: current picks as removable chips, plus a search box
 *  that offers the catalogue. Small on purpose -- it lives inside the duel
 *  panel, not on its own page. */
function LoadoutEditor({ label, picked, options, max, onChange, round = false, isBlocked }: {
  label: string;
  picked: string[];
  options: { key: string; name: string; icon?: string }[];
  max: number;
  onChange: (next: string[]) => void;
  round?: boolean;
  /** Legality gate given what is already picked -- the enemy obeys the same
   *  exclusivity rules the game enforces, or the fight is against a loadout
   *  no real opponent can hold. */
  isBlocked?: (picked: string[], key: string) => boolean;
}) {
  const [query, setQuery] = useState("");
  const byKey = useMemo(() => new Map(options.map((o) => [o.key, o])), [options]);
  const q = query.trim().toLowerCase();
  const matches = q
    ? options.filter((o) => !picked.includes(o.key) && !isBlocked?.(picked, o.key)
        && itemMatches({ slug: o.key, name: o.name }, q)).slice(0, 8)
    : [];
  return (
    <div className="min-w-0 flex-1 rounded-xl border border-line/60 bg-white/[0.02] p-2 text-left">
      <p className="mb-1 text-[0.6rem] font-bold uppercase tracking-wide text-faint">{label}</p>
      <div className="flex flex-wrap items-center gap-1">
        {picked.map((key) => {
          const option = byKey.get(key);
          return (
            <button key={key} type="button"
                    onClick={() => onChange(picked.filter((p) => p !== key))}
                    title={`Remove ${option?.name ?? key}`}
                    className="flex items-center gap-1 rounded-md bg-white/[0.06] px-1.5 py-0.5 text-xs text-text transition hover:bg-bad/20">
              {option?.icon && (
                <img src={option.icon} alt="" width={18} height={18}
                     className={round ? "rounded-full" : "rounded"} />
              )}
              {option?.name ?? key}
              <span className="text-faint">×</span>
            </button>
          );
        })}
        {picked.length < max && (
          <div className="relative">
            <input
              value={query} onChange={(e) => setQuery(e.target.value)}
              placeholder="add…" aria-label={`${label} search`}
              className="w-24 rounded-md border border-line bg-[#0e1322] px-2 py-0.5 text-xs text-text outline-none focus:border-accent/50"
            />
            {matches.length > 0 && (
              <div className="absolute left-0 top-full z-30 mt-1 max-h-44 w-56 overflow-y-auto rounded-lg border border-line bg-[#0e1322] p-1 shadow-2xl">
                {matches.map((option) => (
                  <button key={option.key} type="button"
                          onClick={() => { onChange([...picked, option.key]); setQuery(""); }}
                          className="flex w-full items-center gap-2 rounded-md px-2 py-1 text-left text-xs text-muted transition hover:bg-white/[0.06] hover:text-text">
                    {option.icon && (
                      <img src={option.icon} alt="" width={18} height={18}
                           className={round ? "rounded-full" : "rounded"} />
                    )}
                    {option.name}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function Heading() {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <p className="text-[0.65rem] font-bold uppercase tracking-wide text-faint">Test this build</p>
      <span className="text-[0.65rem] text-faint">damage check</span>
    </div>
  );
}

function LockGlyph() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
         strokeWidth="1.8" className="mt-0.5 shrink-0 text-faint" aria-hidden>
      <rect x="4" y="10" width="16" height="11" rx="2" />
      <path d="M8 10V7a4 4 0 0 1 8 0v3" />
    </svg>
  );
}

function Fighter({ name, icon, level, hp, armor, mr, mine = false }: {
  name: string; icon?: string; level: number;
  hp?: number; armor?: number; mr?: number; mine?: boolean;
}) {
  return (
    <div className="flex flex-col items-center gap-1.5">
      <div className={`relative rounded-full p-[2px] ${
        mine ? "bg-gradient-to-br from-accent to-accent/25"
             : "bg-gradient-to-br from-bad to-bad/25"}`}>
        {icon ? (
          <img src={icon} alt="" width={56} height={56}
               className="h-14 w-14 rounded-full object-cover" loading="lazy" />
        ) : (
          <span className="grid h-14 w-14 place-items-center rounded-full bg-surface text-lg font-bold">
            {name.slice(0, 1)}
          </span>
        )}
        <span className="absolute -bottom-1 left-1/2 -translate-x-1/2 rounded-full bg-[#0e1322] px-1.5 text-[0.6rem] font-bold text-muted">
          {level}
        </span>
      </div>
      <p className="max-w-[7rem] truncate text-center text-sm font-semibold">{name}</p>
      {hp != null ? (
        <p className="text-center text-[0.65rem] tabular-nums text-faint">
          {hp.toLocaleString()} hp · {armor} ar · {mr} mr
        </p>
      ) : (
        <p className="text-[0.65rem] uppercase tracking-wide text-accent">your build</p>
      )}
    </div>
  );
}

function ModeToggle({ active, onClick, children }: {
  active: boolean; onClick: () => void; children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      aria-pressed={active}
      className={`rounded-lg border px-3 py-1 text-xs font-semibold transition ${
        active ? "border-accent/60 bg-accent/15 text-accent"
               : "border-line text-muted hover:border-accent/40 hover:text-text"}`}
    >
      {children}
    </button>
  );
}

/** No portrait and no resistances: the point of the dummy is a clean read of
 *  raw output, with nothing in the way. */
function DummyFighter({ hp }: { hp: number }) {
  return (
    <div className="flex flex-col items-center gap-1.5">
      <div className="rounded-full bg-gradient-to-br from-muted to-muted/25 p-[2px]">
        <span className="grid h-14 w-14 place-items-center rounded-full bg-surface">
          <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               strokeWidth="1.6" className="text-muted" aria-hidden>
            <circle cx="12" cy="12" r="9" />
            <circle cx="12" cy="12" r="5" />
            <circle cx="12" cy="12" r="1.4" fill="currentColor" />
          </svg>
        </span>
      </div>
      <p className="text-sm font-semibold">Practice dummy</p>
      <p className="text-[0.65rem] tabular-nums text-faint">
        {hp.toLocaleString()} hp · no resistances
      </p>
    </div>
  );
}

/** The keyframes the fight theatre uses. Scoped here rather than globals.css
 *  because nothing outside this panel lunges, clashes or stamps. */
function DuelTheatreStyles() {
  return (
    <style>{`
      @keyframes duelLungeL { 0%,100% { transform: translateX(0) } 35% { transform: translateX(14px) rotate(2deg) } 45% { transform: translateX(10px) } }
      @keyframes duelLungeR { 0%,100% { transform: translateX(0) } 35% { transform: translateX(-14px) rotate(-2deg) } 45% { transform: translateX(-10px) } }
      @keyframes clashSpark { 0% { transform: scale(.4) rotate(0deg); opacity: 0 } 35% { transform: scale(1.25) rotate(18deg); opacity: 1 } 100% { transform: scale(.5) rotate(40deg); opacity: 0 } }
      @keyframes stampIn { 0% { transform: scale(2.4) rotate(-14deg); opacity: 0 } 55% { transform: scale(.92) rotate(-7deg); opacity: 1 } 75% { transform: scale(1.06) rotate(-8deg) } 100% { transform: scale(1) rotate(-8deg); opacity: 1 } }
    `}</style>
  );
}

/** The spark that flies where the two champions meet. */
function ClashSpark() {
  return (
    <svg width="46" height="46" viewBox="0 0 24 24" aria-hidden
         className="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 text-gold motion-safe:animate-[clashSpark_.55s_ease-out_infinite]">
      <path fill="currentColor" d="M12 0l2.4 7.2L22 6l-5.6 5L20 22l-8-4.8L4 22l3.6-11L2 6l7.6 1.2z" />
    </svg>
  );
}

/** The rubber stamp over the fighters when the fight resolves. Pure theatre:
 *  every word on it is derived from the same verdict the results below show. */
function VerdictStamp({ mutual, killed, dummy }: {
  mutual: MutualDuelResult | null; killed: boolean; dummy: boolean;
}) {
  const [text, tone] = mutual
    ? mutual.verdict === "you" ? ["VICTORY", "text-accent border-accent/70"]
      : mutual.verdict === "them" ? ["DEFEAT", "text-bad border-bad/70"]
      : mutual.verdict === "trade" ? ["DOUBLE KILL", "text-gold border-gold/70"]
      : ["STALEMATE", "text-muted border-line"]
    : killed ? [dummy ? "DUMMY DOWN" : "KILL", "text-accent border-accent/70"]
    : ["SURVIVED", "text-bad border-bad/70"];
  return (
    <div className="pointer-events-none absolute inset-0 grid place-items-center">
      <span className={`rounded-xl border-4 bg-black/55 px-5 py-1.5 text-2xl font-black tracking-[0.18em] backdrop-blur-sm motion-safe:animate-[stampIn_.5s_cubic-bezier(.2,1.6,.35,1)_both] ${tone}`}>
        {text}
      </span>
    </div>
  );
}

function VersusMark({ active }: { active: boolean }) {
  return (
    <span className={`text-2xl font-black italic tracking-tighter text-faint ${
      active ? "motion-safe:animate-pulse" : ""}`}>
      VS
    </span>
  );
}

function FightingBar() {
  return (
    <div>
      <p className="mb-2 text-center text-xs font-semibold uppercase tracking-wide text-accent">
        Trading blows…
      </p>
      <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
        <div className="h-full w-1/3 rounded-full bg-accent motion-safe:animate-[sheen_1.1s_ease-in-out_infinite]" />
      </div>
    </div>
  );
}

function Results({ result, attacker, enemy, scaled, dummy = false, mutual = null, enemyLocked = null }: {
  result: DuelResult; attacker: string; enemy: string; scaled: boolean; dummy?: boolean;
  mutual?: MutualDuelResult | null; enemyLocked?: string | null;
}) {
  const killed = result.ttk !== null;
  const casts = result.casts.reduce((n, c) => n + c.casts, 0);
  return (
    <div className="motion-safe:animate-[fadeUp_.35s_ease-out]">
      {mutual ? (
        <Verdict mutual={mutual} you={attacker} them={enemy} />
      ) : (
        <>
          <p className={`text-center text-lg font-black tracking-tight ${
            killed ? "text-accent" : "text-bad"}`}>
            {killed ? `${enemy} down in ${result.ttk}s` : `${enemy} survives`}
          </p>
          <p className="mt-0.5 text-center text-xs text-faint">
            {killed
              ? `${result.autos} attacks and ${casts} abilities`
              : `not enough damage inside 20 seconds`}
            {scaled ? " · fully scaled" : ""}
          </p>
        </>
      )}
      {/* Shown for the one-sided and the mutual fight alike: the headline
          counts the target's hard CC as time you cannot act, a practice-tool
          bot never casts it, and in-game timings match this second number. */}
      {result.ttkNoCc != null && result.ttkNoCc !== result.ttk && (
        <p className="mt-1 text-center text-xs text-muted">
          {`Your kill: ${result.ttk != null ? `${result.ttk}s` : "none inside 20 seconds"}, or ${result.ttkNoCc}s if ${enemy}'s crowd control never lands (as in practice mode)`}
        </p>
      )}

      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label="Time to kill" value={killed ? `${result.ttk}s` : "—"} accent={killed} />
        <Stat label="Damage per second" value={result.dps.toLocaleString()} />
        <Stat label="Attacks landed" value={`${result.autos} of ${result.autosIdeal}`} />
        <Stat label="Overkill" value={result.overkill.toLocaleString()} />
      </div>

      {result.combo.length > 0 && (
        <div className="mt-3">
          <p className="mb-1.5 text-[0.6rem] font-bold uppercase tracking-wide text-faint">
            The combo
          </p>
          <div className="flex flex-wrap items-center gap-1">
            {result.combo.map((step, i) => (
              <span key={i}
                    className="flex items-center gap-1 motion-safe:animate-[fadeUp_.3s_ease-out_both]"
                    style={{ animationDelay: `${i * 45}ms` }}>
                {i > 0 && <span className="text-faint">›</span>}
                <span className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-bold ${
                  step === "auto" ? "bg-white/[0.06] text-muted" : "bg-accent/15 text-accent"}`}>
                  {step !== "auto" && <AbilityIcons champ={attacker} slot={step} size={16} />}
                  {step === "auto" ? "attack" : SLOT_LABEL[step] ?? step}
                </span>
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="mt-3">
        <p className="mb-1.5 text-[0.6rem] font-bold uppercase tracking-wide text-faint">
          Abilities used over the fight
        </p>
        <div className="flex flex-wrap gap-1.5">
          {result.casts.length === 0 && <span className="text-sm text-muted">Attacks only.</span>}
          {result.casts.map((c) => (
            <span key={c.slot}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-white/[0.04] px-2 py-1 text-xs">
              <AbilityIcons champ={attacker} slot={c.slot} size={20} />
              <span className="font-bold text-accent">{SLOT_LABEL[c.slot] ?? c.slot}</span>{" "}
              {abilityName(attacker, c.slot)}
              <span className="ml-1.5 font-bold tabular-nums text-muted">&times;{c.casts}</span>
            </span>
          ))}
        </div>
      </div>

      <DamageSplit split={result.byType} total={result.damage} />

      {mutual && (
        <div className="mt-3 rounded-xl border border-bad/25 bg-bad/[0.05] p-3">
          <p className="mb-1.5 text-[0.6rem] font-bold uppercase tracking-wide text-bad/90">
            {enemy} fights back
          </p>
          <p className="text-xs leading-relaxed text-muted">
            {mutual.them.ttk != null
              ? <>Their combo kills you in <span className="font-bold text-text">{mutual.them.ttk}s</span> at {mutual.them.dps.toLocaleString()} damage per second.</>
              : <>Their combo cannot kill you inside 20 seconds ({mutual.them.dps.toLocaleString()} damage per second).</>}
          </p>
          {mutual.them.combo.length > 0 && (
            <div className="mt-2 flex flex-wrap items-center gap-1">
              {mutual.them.combo.map((step, i) => (
                <span key={i} className="flex items-center gap-1">
                  {i > 0 && <span className="text-faint">›</span>}
                  <span className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-bold ${
                    step === "auto" ? "bg-white/[0.06] text-muted" : "bg-bad/15 text-bad"}`}>
                    {step !== "auto" && <AbilityIcons champ={enemy} slot={step} size={16} />}
                    {step === "auto" ? "attack" : SLOT_LABEL[step] ?? step}
                  </span>
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      <p className="mt-3 border-t border-line/60 pt-2.5 text-[0.7rem] leading-relaxed text-faint">
        {dummy
          ? "A bare target with no armor or magic resist, so this is the build's raw output."
          : mutual
            ? `Both champions stand still and run their full rotation. Nobody dodges, heals, repositions or holds a cooldown.`
            : enemyLocked
              ? `${enemy} cannot fight back here: ${enemyLocked}`
              : `${enemy} stands still on the selected build and does not dodge, heal or fight back.`}
        {" "}A damage check, not a prediction of a real fight.
      </p>
    </div>
  );
}

/** The headline of a two-sided fight, in the model's own terms. */
function Verdict({ mutual, you, them }: { mutual: MutualDuelResult; you: string; them: string }) {
  const { verdict, margin, survivorHp } = mutual;
  const hpPct = survivorHp != null ? Math.round(survivorHp * 100) : null;
  if (verdict === "you") {
    return (
      <>
        <p className="text-center text-lg font-black tracking-tight text-accent">
          {them} dies first · {mutual.you.ttk}s
        </p>
        <p className="mt-0.5 text-center text-xs text-faint">
          {mutual.them.ttk != null
            ? `their kill needed ${mutual.them.ttk}s, ${margin}s too slow`
            : "their combo never gets there"}
          {hpPct != null ? ` · you walk away at ${hpPct}% health` : ""}
        </p>
      </>
    );
  }
  if (verdict === "them") {
    return (
      <>
        <p className="text-center text-lg font-black tracking-tight text-bad">
          {you} dies first · {mutual.them.ttk}s
        </p>
        <p className="mt-0.5 text-center text-xs text-faint">
          {mutual.you.ttk != null
            ? `your kill needed ${mutual.you.ttk}s, ${margin}s too slow`
            : "your combo never gets there"}
          {hpPct != null ? ` · they walk away at ${hpPct}% health` : ""}
        </p>
      </>
    );
  }
  if (verdict === "trade") {
    return (
      <>
        <p className="text-center text-lg font-black tracking-tight text-gold">
          Double kill · both inside {Math.max(mutual.you.ttk ?? 0, mutual.them.ttk ?? 0)}s
        </p>
        <p className="mt-0.5 text-center text-xs text-faint">
          the two kill clocks land within a quarter second, so whoever actually engages first wins this one
        </p>
      </>
    );
  }
  return (
    <>
      <p className="text-center text-lg font-black tracking-tight text-muted">
        Nobody dies
      </p>
      <p className="mt-0.5 text-center text-xs text-faint">
        neither combo reaches a kill inside 20 seconds
      </p>
    </>
  );
}

function Stat({ label, value, accent = false }: {
  label: string; value: string; accent?: boolean;
}) {
  return (
    <div className="rounded-xl border border-line bg-white/[0.03] px-3 py-2">
      <p className="text-[0.6rem] uppercase tracking-wide text-faint">{label}</p>
      <p className={`text-lg font-bold tabular-nums ${accent ? "text-accent" : "text-text"}`}>
        {value}
      </p>
    </div>
  );
}

function DamageSplit({ split, total }: {
  split: { physical: number; magic: number; true: number }; total: number;
}) {
  const rows = [
    { key: "physical", label: "Physical", value: split.physical, cls: "bg-[#ff9d5c]" },
    { key: "magic", label: "Magic", value: split.magic, cls: "bg-[#5cc8ff]" },
    { key: "true", label: "True", value: split.true, cls: "bg-[#e6e6e6]" },
  ].filter((r) => r.value > 0);
  if (!rows.length || total <= 0) return null;

  return (
    <div className="mt-3">
      <p className="mb-1.5 text-[0.6rem] font-bold uppercase tracking-wide text-faint">
        Damage dealt
      </p>
      <div className="flex h-2 overflow-hidden rounded-full bg-white/[0.06]">
        {rows.map((r) => (
          <div key={r.key} className={r.cls}
               style={{ width: `${Math.max(1, (r.value / total) * 100)}%` }} />
        ))}
      </div>
      <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {rows.map((r) => (
          <span key={r.key} className="flex items-center gap-1.5">
            <span className={`h-2 w-2 rounded-full ${r.cls}`} />
            {r.label}
            <span className="font-bold tabular-nums text-text">{r.value.toLocaleString()}</span>
          </span>
        ))}
      </div>
    </div>
  );
}
