"use client";

import styles from "./battle-studio.module.css";
import { duelSummary } from "@/lib/duel-summary";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  duel,
  mutualDuel,
  championTarget,
  dummyTarget,
  type DuelResult,
  type DuelTarget,
  type MutualDuelResult,
} from "@/lib/engine";
import {
  blockedItems,
  championAbilities,
  hasSimulatableKit,
} from "@/lib/customizer-data";
import { rosterList } from "@/lib/threat";
import engineData from "@/data/engine.json";
import buildsData from "@/data/builds.json";
import ladderBuildsData from "@/data/ladder_builds.json";
import { itemMatches } from "@/lib/item-search";

/* eslint-disable @next/next/no-img-element */

const DATA = engineData as {
  items?: Record<
    string,
    { name?: string; icon?: string; category?: string; removedIn?: string }
  >;
  runes?: Record<string, { icon?: string; type?: string | number }>;
  formulas?: Record<
    string,
    {
      abilities?: Record<string, { name?: string; icon?: string }>;
      mechanics?: { kind?: string }[];
    }
  >;
};

/** Every champion's own recommended build, so the opponent is a real loadout.
 *  A full tank build on Ekko is not a matchup anyone has ever played. */
const BUILDS = buildsData as Record<
  string,
  {
    builds?: Record<
      string,
      {
        coreBuild?: { slug: string }[];
        boots?: { slug?: string } | null;
        runes?: {
          keystone?: { name?: string } | null;
          treeMinors?: { name?: string }[];
          flexMinor?: { name?: string } | null;
        };
      }
    >;
  }
>;

/** What each champion's top-50 ladder players most commonly equip, trimmed by
 *  scripts/export_ladder_builds.py. The most honest "standard" opponent there
 *  is: not what we recommend, what the board actually runs. */
const LADDER = ladderBuildsData as Record<
  string,
  {
    items: { slug: string; count: number; of: number }[];
    keystones: { name: string; count: number }[];
    minors: { name: string; count: number }[];
    /** The six most-built in the order the top 50 BUY them, boots included
     *  where they are bought (scripts/ladder_item_order.py). */
    order?: string[];
  }
>;

const abilityName = (champ: string, slot: string): string =>
  DATA.formulas?.[champ]?.abilities?.[slot]?.name ?? slot;

/** The ability's icon(s): one, or one per form for free-switching kits
 *  (Nidalee "Javelin Toss / Takedown" shows both). */
function AbilityIcons({
  champ,
  slot,
  size = 18,
}: {
  champ: string;
  slot: string;
  size?: number;
}) {
  const ability = championAbilities(champ).find((a) => a.slot === slot);
  const icons = ability?.formIcons?.length
    ? ability.formIcons
    : ability?.icon
      ? [ability.icon]
      : [];
  if (!icons.length) return null;
  return (
    <span className="inline-flex shrink-0 -space-x-1">
      {icons.map((src) => (
        <img
          key={src}
          src={src}
          alt=""
          width={size}
          height={size}
          className="rounded-[4px] ring-1 ring-black/40"
          style={{ width: size, height: size }}
        />
      ))}
    </span>
  );
}

/** Slot letters as players say them, rather than the storage keys. */
const SLOT_LABEL: Record<string, string> = {
  P: "Passive",
  "1": "Q",
  "2": "W",
  "3": "E",
  "4": "R",
};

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
  const chosen =
    (variant && variants[variant]) ??
    variants["standard"] ??
    Object.values(variants)[0];
  if (!chosen) return [];
  const items = (chosen.coreBuild ?? []).map((i) => i.slug).filter(Boolean);
  const boots = chosen.boots?.slug;
  return boots ? [...items, boots] : items;
}

function variantRunes(name: string, variant?: string): string[] {
  const variants = BUILDS[name]?.builds ?? {};
  const chosen =
    (variant && variants[variant]) ||
    variants["standard"] ||
    Object.values(variants)[0];
  if (!chosen?.runes) return [];
  const r = chosen.runes;
  return [
    r.keystone?.name,
    ...(r.treeMinors ?? []).map((m) => m.name),
    r.flexMinor?.name,
  ].filter((n): n is string => Boolean(n));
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
  return order.length === picked.length &&
    picked.every((slug) => order.includes(slug))
    ? order
    : picked;
}

function ladderRunes(name: string): string[] {
  const rec = LADDER[name];
  if (!rec) return [];
  return [
    rec.keystones[0]?.name,
    ...rec.minors.slice(0, 4).map((m) => m.name),
  ].filter((n): n is string => Boolean(n));
}

/** Why the fight is unavailable for a champion, in the player's terms. */
function lockReason(name: string): string | null {
  if (!hasSimulatableKit(name)) {
    return `${name} is not in the game yet, so there are no real ability numbers to fight with.`;
  }
  const transforms = (DATA.formulas?.[name]?.mechanics ?? []).some(
    (m) => m.kind === "transform",
  );
  if (transforms) {
    return (
      `${name} changes form mid-fight and only the base form is modelled, so a result ` +
      `here would quietly ignore half the kit. Switched off until the transformed state ` +
      `is simulated too.`
    );
  }
  return null;
}

type Phase = "idle" | "fighting" | "done";
type Mode = "champion" | "dummy";
/** Who opens the fight. The engager's rotation starts this much earlier. */
type Engage = "same" | "you" | "them";
const ENGAGE_HEAD_START = 0.5;

export function DuelPanel({
  name,
  itemSlugs,
  runeNames,
  level,
  scaled = false,
  partialBuild = false,
  onFinishBuild,
}: {
  name: string;
  itemSlugs: string[];
  runeNames: string[];
  level: number;
  /** Mirrors the stat panel's Guaranteed / Fully scaled switch. */
  scaled?: boolean;
  partialBuild?: boolean;
  onFinishBuild?: () => void;
}) {
  const [mode, setMode] = useState<Mode>("champion");
  const [enemy, setEnemy] = useState("Garen");
  const [dummyHp, setDummyHp] = useState(4000);
  const [engage, setEngage] = useState<Engage>("same");
  const [hweiChoices, setHweiChoices] = useState<Record<string, string>>({
    "1": "QQ",
    "2": "WE",
    "3": "EQ",
  });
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
  const outcomeRef = useRef<HTMLElement>(null);
  useEffect(() => {
    if (phase !== "done") return;
    const frame = window.requestAnimationFrame(() => {
      outcomeRef.current?.focus({ preventScroll: true });
      outcomeRef.current?.scrollIntoView({
        block: "start",
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "auto"
          : "smooth",
      });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [phase]);

  const roster = useMemo(() => rosterList(), []);
  const iconOf = useMemo(
    () =>
      Object.fromEntries(roster.map((c) => [c.name, c.icon])) as Record<
        string,
        string
      >,
    [roster],
  );

  const variants = useMemo(() => enemyVariants(enemy), [enemy]);
  const hasLadder = Boolean(LADDER[enemy]);
  // An unavailable source falls back rather than erroring: no ladder record ->
  // the standard recommended build; a variant the new enemy lacks -> ladder.
  const activeSource =
    enemySource === "ladder"
      ? hasLadder
        ? "ladder"
        : `variant:${variants.includes("standard") ? "standard" : (variants[0] ?? "standard")}`
      : enemySource === "custom"
        ? "custom"
        : variants.includes(enemySource.replace("variant:", ""))
          ? enemySource
          : hasLadder
            ? "ladder"
            : `variant:${variants[0] ?? "standard"}`;

  // Switching enemies reseeds the custom loadout from the new enemy's ladder
  // standard: a hand-picked Jinx loadout on Amumu is nobody's intention.
  const [customFor, setCustomFor] = useState(enemy);
  if (customFor !== enemy) {
    setCustomFor(enemy);
    setCustomItems(
      ladderBuild(enemy).length ? ladderBuild(enemy) : variantBuild(enemy),
    );
    setCustomRunes(
      ladderRunes(enemy).length ? ladderRunes(enemy) : variantRunes(enemy),
    );
  }

  const enemyItems = useMemo(
    () =>
      activeSource === "ladder"
        ? ladderBuild(enemy)
        : activeSource === "custom"
          ? customItems
          : variantBuild(enemy, activeSource.replace("variant:", "")),
    [activeSource, enemy, customItems],
  );
  const enemyRunes = useMemo(
    () =>
      activeSource === "ladder"
        ? ladderRunes(enemy)
        : activeSource === "custom"
          ? customRunes
          : variantRunes(enemy, activeSource.replace("variant:", "")),
    [activeSource, enemy, customRunes],
  );

  const target: DuelTarget | null = useMemo(
    () =>
      mode === "dummy"
        ? dummyTarget(dummyHp)
        : (championTarget(enemy, level, enemyItems, enemyRunes) ??
          dummyTarget(dummyHp)),
    [mode, dummyHp, enemy, level, enemyItems, enemyRunes],
  );

  const result = useMemo(() => {
    if (!target || !itemSlugs.length) return null;
    return duel(
      name,
      itemSlugs,
      runeNames,
      target,
      level,
      20,
      scaled,
      hweiChoices,
    );
  }, [name, itemSlugs, runeNames, target, level, scaled, hweiChoices]);

  // The enemy fights back only when their kit is actually simulatable. A
  // form-swapper or an unreleased champion would "fight back" with zero
  // damage, and an uncontested win against a silent opponent is a lie with
  // extra steps, so those matchups stay one-sided and say why.
  const enemyLocked = mode === "champion" ? lockReason(enemy) : null;
  const mutual = useMemo(() => {
    if (mode !== "champion" || enemyLocked || !itemSlugs.length) return null;
    const head =
      engage === "you"
        ? ENGAGE_HEAD_START
        : engage === "them"
          ? -ENGAGE_HEAD_START
          : 0;
    return mutualDuel(
      name,
      itemSlugs,
      runeNames,
      enemy,
      enemyItems,
      enemyRunes,
      level,
      20,
      scaled,
      head,
      hweiChoices,
    );
  }, [
    mode,
    enemyLocked,
    name,
    itemSlugs,
    runeNames,
    enemy,
    level,
    scaled,
    engage,
    enemyItems,
    enemyRunes,
    hweiChoices,
  ]);

  // Any change to the build, level, scaling or opponent invalidates the last
  // fight, so the numbers on screen always belong to the setup above them.
  // Tracked as derived state rather than an effect: setting state inside an
  // effect just to follow a prop causes a second render pass for something the
  // current render already knows.
  const setupKey = [
    name,
    mode,
    enemy,
    dummyHp,
    level,
    scaled,
    engage,
    activeSource,
    enemyItems.join(","),
    enemyRunes.join(","),
    itemSlugs.join(","),
    runeNames.join(","),
    JSON.stringify(hweiChoices),
  ].join("|");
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
  useEffect(() => {
    currentSetup.current = setupKey;
  }, [setupKey]);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);

  const locked = lockReason(name);

  function fight() {
    if (!result || phase === "fighting") return;
    setPhase("fighting");
    setShown(null);
    const startedWith = setupKey;
    // The maths is instant. The pause is for the player: a number that appears
    // the very instant you click reads as a lookup rather than a fight.
    timers.current.push(
      window.setTimeout(() => {
        if (currentSetup.current !== startedWith) return;
        setShown(result);
        setShownMutual(mutual);
        setPhase("done");
      }, 120),
    );
  }

  if (locked)
    return (
      <section className={styles.panel}>
        <h3>Champion duel</h3>
        <p className={styles.warning}>
          Unavailable for {name}: {locked}
        </p>
      </section>
    );
  const headStart =
    engage === "you"
      ? ENGAGE_HEAD_START
      : engage === "them"
        ? -ENGAGE_HEAD_START
        : 0;
  return (
    <div className={styles.duel} data-tour="lab-duel">
      <section className={styles.panel} aria-label="Duel setup">
        <div className={styles.matchup}>
          <div className={styles.fighter}>
            {iconOf[name] && (
              <img src={iconOf[name]} alt="" width={54} height={54} />
            )}
            <div>
              <strong>{name}</strong>
              <small>Your build · Level {level}</small>
            </div>
          </div>
          <span className={styles.vs}>VS</span>
          <div className={styles.fighter}>
            {mode === "champion" && iconOf[enemy] && (
              <img src={iconOf[enemy]} alt="" width={54} height={54} />
            )}
            <div>
              <strong>{mode === "dummy" ? "Practice dummy" : enemy}</strong>
              <small>
                {mode === "dummy" ? "Does not fight back" : "Level " + level}
              </small>
            </div>
          </div>
        </div>
        <div
          className={styles.initiative}
          role="group"
          aria-label="Duel target type"
        >
          <button
            type="button"
            aria-pressed={mode === "champion"}
            onClick={() => setMode("champion")}
          >
            Champion
          </button>
          <button
            type="button"
            aria-pressed={mode === "dummy"}
            onClick={() => setMode("dummy")}
          >
            Practice dummy
          </button>
        </div>
        {mode === "champion" ? (
          <>
            <div className={styles.fields}>
              <label>
                Opponent
                <select
                  value={enemy}
                  onChange={(e) => setEnemy(e.target.value)}
                >
                  {roster.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Opponent build
                <select
                  value={activeSource}
                  aria-label="Enemy build source"
                  onChange={(e) => {
                    if (
                      e.target.value === "custom" &&
                      !customItems.length &&
                      !customRunes.length
                    ) {
                      setCustomItems(enemyItems);
                      setCustomRunes(enemyRunes);
                    }
                    setEnemySource(e.target.value);
                  }}
                >
                  {hasLadder && (
                    <option value="ladder">Most common (top board)</option>
                  )}
                  {variants.map((v) => (
                    <option key={v} value={"variant:" + v}>
                      Recommended: {v}
                    </option>
                  ))}
                  <option value="custom">Custom loadout</option>
                </select>
              </label>
            </div>
            <p className={styles.sub + " mt-3"}>
              {target?.hp.toLocaleString()} health · {target?.armor} armor ·{" "}
              {target?.mr} magic resist
            </p>
            {activeSource === "custom" ? (
              <div className="mt-3 space-y-2">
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
              <details className={styles.disclosure}>
                <summary>
                  Inspect opponent loadout · {enemyItems.length} items
                </summary>
                <div className={styles.gear}>
                  {enemyItems.map((slug, i) => (
                    <img
                      key={slug + i}
                      src={
                        DATA.items?.[slug]?.icon ?? "/items/" + slug + ".webp"
                      }
                      alt={DATA.items?.[slug]?.name ?? slug}
                      title={DATA.items?.[slug]?.name ?? slug}
                      width={30}
                      height={30}
                    />
                  ))}
                </div>
                <p className={styles.sub + " mt-2"}>
                  {enemyItems
                    .map((slug) => DATA.items?.[slug]?.name ?? slug)
                    .join(" · ")}
                </p>
                <p className={styles.sub + " mt-2"}>{enemyRunes.join(" · ")}</p>
              </details>
            )}
            {!enemyLocked && (
              <div className="mt-4">
                <p className={styles.sub}>Who starts the fight?</p>
                <div
                  className={styles.initiative}
                  role="group"
                  aria-label="Who engages"
                >
                  {(
                    [
                      ["you", "You first"],
                      ["same", "Same time"],
                      ["them", "They first"],
                    ] as const
                  ).map(([id, label]) => (
                    <button
                      key={id}
                      type="button"
                      aria-pressed={engage === id}
                      onClick={() => setEngage(id)}
                    >
                      {label}
                    </button>
                  ))}
                </div>
                <p className={styles.sub + " mt-2"}>
                  {engage === "same"
                    ? "Both rotations start together."
                    : "The first champion gets a 0.5-second head start."}
                </p>
              </div>
            )}
            {enemyLocked && (
              <p className={styles.warning}>
                {enemyLocked} This is a one-way damage test; the opponent does
                not fight back.
              </p>
            )}
          </>
        ) : (
          <label className={styles.sub + " mt-4 block"}>
            Dummy health
            <input
              type="number"
              min={1}
              max={100000}
              value={dummyHp}
              onChange={(e) =>
                setDummyHp(
                  Math.min(100000, Math.max(1, Number(e.target.value) || 1)),
                )
              }
              className="ml-3 w-28 rounded-lg border border-line bg-bg px-3 py-2 text-base text-text"
            />
            <span className="mt-2 block">0 armor · 0 magic resist</span>
          </label>
        )}
        {name === "Hwei" && (
          <details className={styles.disclosure}>
            <summary>Hwei spell choices</summary>
            <div className={styles.fields}>
              {(
                [
                  ["1", "Disaster", ["QQ", "QW", "QE"]],
                  ["2", "Serenity", ["WQ", "WW", "WE"]],
                  ["3", "Torment", ["EQ", "EW", "EE"]],
                ] as const
              ).map(([slot, label, choices]) => (
                <label key={slot}>
                  {label}
                  <select
                    aria-label={"Hwei " + label}
                    value={hweiChoices[slot]}
                    onChange={(e) =>
                      setHweiChoices({ ...hweiChoices, [slot]: e.target.value })
                    }
                  >
                    {choices.map((choice) => (
                      <option key={choice}>{choice}</option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            <p className={styles.sub}>
              Spell timing and QW&rsquo;s execute curve are estimates. Movement
              and vision are not simulated.
            </p>
          </details>
        )}
        <div className={styles.run}>
          <p className={styles.sub}>
            {mode === "dummy" || enemyLocked
              ? "One-way damage check."
              : "Both champions fight back."}
            <br />
            {scaled ? "Fully scaled stats." : "Guaranteed stats."}
          </p>
          <button
            className={styles.primary}
            onClick={fight}
            disabled={!result || phase === "fighting"}
            data-tour="lab-fight"
          >
            {!result
              ? "Add an item first"
              : phase === "fighting"
                ? "Calculating…"
                : phase === "done"
                  ? "Run duel again"
                  : "Run duel"}
          </button>
        </div>
      </section>
      {phase === "idle" && (
        <p className={styles.sub + " mt-4"}>
          Choose a loadout and run the test. Changing the setup clears the
          previous result.
        </p>
      )}
      {phase === "fighting" && (
        <p className={styles.sub + " mt-4"} role="status">
          Calculating this matchup…
        </p>
      )}
      {phase === "done" && shown && (
        <section
          ref={outcomeRef}
          tabIndex={-1}
          className={styles.outcome}
          data-verdict={shownMutual?.verdict}
          aria-label="Duel outcome"
          aria-live="polite"
        >
          <p className={styles.eyebrow}>Duel outcome</p>
          {shownMutual ? (
            <Outcome
              fight={shownMutual}
              you={name}
              them={enemy}
              headStart={headStart}
            />
          ) : (
            <>
              <p className={styles.winner}>
                {shown.ttk == null
                  ? "Target survives"
                  : (mode === "dummy" ? "Dummy" : enemy) + " defeated"}
              </p>
              <p className={styles.time}>
                {shown.ttk == null ? "20s" : shown.ttk.toFixed(2) + "s"}
                <small>
                  {shown.ttk == null ? "test window" : "time to kill"}
                </small>
              </p>
            </>
          )}
          {partialBuild && onFinishBuild && (
            <div className={styles.next}>
              <h3 className="text-sm font-semibold">A useful next test</h3>
              <p className={styles.sub}>
                Your loadout has empty slots. This outcome tests these exact
                builds, rather than equal completed loadouts.
              </p>
              <button type="button" onClick={onFinishBuild}>
                Fill the next empty slot →
              </button>
            </div>
          )}
          <details className={styles.projection}>
            <summary>Full rotation projections &amp; damage</summary>
            <p className={styles.sub}>
              Each projection runs until its own kill or a 20-second cap. It can
              extend beyond the actual duel&rsquo;s end; these totals are not
              damage dealt before death.
            </p>
            <Projection result={shown} champion={name} />
            {shownMutual && (
              <Projection result={shownMutual.them} champion={enemy} />
            )}
          </details>
        </section>
      )}
      <p className={styles.sub + " mt-4"}>
        Stationary rotations; modeled sustain, shields and crowd control are
        included. No movement, dodging or manual cooldown decisions. A damage
        check, not a match win prediction.
      </p>
    </div>
  );
}

/** Item / rune option lists for the custom opponent, built once per call from
 *  the engine catalogue -- the same source of truth every other picker uses. */
function itemOptions(): { key: string; name: string; icon?: string }[] {
  return (
    Object.entries(DATA.items ?? {})
      // An item removed from the game keeps its catalogue entry so old builds
      // can still be read, but nobody can equip it, so it is not offered.
      .filter(([, meta]) => !meta.removedIn)
      .map(([slug, meta]) => ({
        key: slug,
        name: meta.name ?? slug,
        icon: meta.icon ?? `/items/${slug}.webp`,
      }))
      .sort((a, b) => a.name.localeCompare(b.name))
  );
}

function runeOptions(): { key: string; name: string; icon?: string }[] {
  return Object.entries(DATA.runes ?? {})
    .map(([name, meta]) => ({ key: name, name, icon: meta.icon }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

/** A compact chip editor: current picks as removable chips, plus a search box
 *  that offers the catalogue. Small on purpose -- it lives inside the duel
 *  panel, not on its own page. */
function LoadoutEditor({
  label,
  picked,
  options,
  max,
  onChange,
  round = false,
  isBlocked,
}: {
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
  const byKey = useMemo(
    () => new Map(options.map((o) => [o.key, o])),
    [options],
  );
  const q = query.trim().toLowerCase();
  const matches = q
    ? options
        .filter(
          (o) =>
            !picked.includes(o.key) &&
            !isBlocked?.(picked, o.key) &&
            itemMatches({ slug: o.key, name: o.name }, q),
        )
        .slice(0, 8)
    : [];
  return (
    <div className="min-w-0 flex-1 rounded-xl border border-line/60 bg-white/[0.02] p-2 text-left">
      <p className="mb-1 text-[0.6rem] font-bold uppercase tracking-wide text-faint">
        {label}
      </p>
      <div className="flex flex-wrap items-center gap-1">
        {picked.map((key) => {
          const option = byKey.get(key);
          return (
            <button
              key={key}
              type="button"
              onClick={() => onChange(picked.filter((p) => p !== key))}
              title={`Remove ${option?.name ?? key}`}
              className="flex items-center gap-1 rounded-md bg-white/[0.06] px-1.5 py-0.5 text-xs text-text transition hover:bg-bad/20"
            >
              {option?.icon && (
                <img
                  src={option.icon}
                  alt=""
                  width={18}
                  height={18}
                  className={round ? "rounded-full" : "rounded"}
                />
              )}
              {option?.name ?? key}
              <span className="text-faint">×</span>
            </button>
          );
        })}
        {picked.length < max && (
          <div className="relative">
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="add…"
              aria-label={`${label} search`}
              className="w-24 rounded-md border border-line bg-[#0e1322] px-2 py-0.5 text-xs text-text outline-none focus:border-accent/50"
            />
            {matches.length > 0 && (
              <div className="absolute left-0 top-full z-30 mt-1 max-h-44 w-56 overflow-y-auto rounded-lg border border-line bg-[#0e1322] p-1 shadow-2xl">
                {matches.map((option) => (
                  <button
                    key={option.key}
                    type="button"
                    onClick={() => {
                      onChange([...picked, option.key]);
                      setQuery("");
                    }}
                    className="flex w-full items-center gap-2 rounded-md px-2 py-1 text-left text-xs text-muted transition hover:bg-white/[0.06] hover:text-text"
                  >
                    {option.icon && (
                      <img
                        src={option.icon}
                        alt=""
                        width={18}
                        height={18}
                        className={round ? "rounded-full" : "rounded"}
                      />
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

function Outcome({
  fight,
  you,
  them,
  headStart,
}: {
  fight: MutualDuelResult;
  you: string;
  them: string;
  headStart: number;
}) {
  const { duration } = duelSummary(fight, headStart);
  const winner = fight.verdict === "you" ? you : them;
  const loser = fight.verdict === "you" ? them : you;
  const hp =
    fight.survivorHp == null ? null : Math.round(fight.survivorHp * 100);
  if (fight.verdict === "stalemate")
    return (
      <>
        <p className={styles.winner}>Neither champion dies</p>
        <p className={styles.time}>
          20s<small>test window</small>
        </p>
      </>
    );
  if (fight.verdict === "trade")
    return (
      <>
        <p className={styles.winner}>Too close to call</p>
        <p className={styles.time}>{duration?.toFixed(2)}s</p>
        <p className={styles.sub}>
          Both kill clocks land within 0.25 seconds. The model cannot resolve a
          winner at that precision.
        </p>
      </>
    );
  return (
    <>
      <p className={styles.winner}>{winner} wins</p>
      <p className={styles.time}>
        {duration?.toFixed(2)}s<small>until {loser} dies</small>
      </p>
      <div className={styles.health}>
        <div className={styles.row}>
          <span>{loser}</span>
          <strong>Defeated</strong>
        </div>
        <div className={styles.track} />
      </div>
      {hp != null && (
        <div className={styles.health}>
          <div className={styles.row}>
            <span>{winner}</span>
            <strong>{hp}% health left</strong>
          </div>
          <div
            className={styles.track}
            role="img"
            aria-label={winner + " has " + hp + " percent health remaining"}
          >
            <span style={{ width: hp + "%" }} />
          </div>
        </div>
      )}
    </>
  );
}

function Projection({
  result,
  champion,
}: {
  result: DuelResult;
  champion: string;
}) {
  const window = result.ttk ?? 20;
  return (
    <div className="mt-4 border-t border-line pt-3">
      <h3 className="text-sm font-semibold">
        {champion} · {window.toFixed(2)}s projection
      </h3>
      <div className={styles.metrics}>
        <div>
          <span>Projected damage</span>
          <strong>{result.damage.toLocaleString()}</strong>
        </div>
        <div>
          <span>Average DPS over {window.toFixed(2)}s</span>
          <strong>{result.dps.toLocaleString()}</strong>
        </div>
        <div>
          <span>Attacks landed / available</span>
          <strong>
            {result.autos} / {result.autosIdeal}
          </strong>
        </div>
        <div>
          <span>Damage beyond target kill</span>
          <strong>{result.overkill.toLocaleString()}</strong>
        </div>
      </div>
      <p className={styles.sub + " mt-3"}>
        Physical {result.byType.physical.toLocaleString()} · Magic{" "}
        {result.byType.magic.toLocaleString()} · True{" "}
        {result.byType.true.toLocaleString()}
      </p>
      <div className="mt-3 flex flex-wrap gap-1">
        {result.combo.map((step, i) => (
          <span
            key={i}
            className="inline-flex items-center gap-1 rounded bg-accent/10 px-2 py-1 text-xs"
          >
            {step !== "auto" && <AbilityIcons champ={champion} slot={step} />}{" "}
            {step === "auto" ? "Attack" : (SLOT_LABEL[step] ?? step)}
          </span>
        ))}
      </div>
      <p className={styles.sub + " mt-3"}>
        {result.casts
          .map(
            (c) =>
              (SLOT_LABEL[c.slot] ?? c.slot) +
              " " +
              abilityName(champion, c.slot) +
              " × " +
              c.casts,
          )
          .join(" · ")}
      </p>
      {result.ttkNoCc != null && result.ttkNoCc !== result.ttk && (
        <p className={styles.sub + " mt-2"}>
          Without target crowd control: {result.ttkNoCc}s to kill.
        </p>
      )}
    </div>
  );
}
