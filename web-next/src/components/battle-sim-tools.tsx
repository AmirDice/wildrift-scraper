"use client";

/* eslint-disable @next/next/no-img-element */

import { useEffect, useMemo, useRef, useState } from "react";
import { dummyTarget, stationaryChampionTarget, type DuelTarget } from "@/lib/engine";
import { championAbilities } from "@/lib/customizer-data";
import { rosterList } from "@/lib/threat";
import engineData from "@/data/engine.json";
import ladderBuildsData from "@/data/ladder_builds.json";
import {
  COMBO_ACTION_SEC,
  COMBO_MAX_ACTIONS,
  comboBurst,
  headToHead,
  shortWindows,
  type FightBuild,
  type HeadToHead,
} from "@/lib/battle-sim";

type Choice = {
  id: string;
  label: string;
  itemSlugs: string[];
  runeNames?: string[];
};

const SLOT_LABEL: Record<string, string> = {
  "1": "Q",
  "2": "W",
  "3": "E",
  "4": "R",
  auto: "Attack",
};
const DUMMY_PRESETS = [
  { label: "Squishy", hp: 2000, armor: 60, mr: 50 },
  { label: "Bruiser", hp: 3400, armor: 130, mr: 85 },
  { label: "Tank", hp: 4500, armor: 200, mr: 150 },
];
const DATA = engineData as unknown as {
  formulas: Record<string, { combo?: string[] }>;
};
const LADDER = ladderBuildsData as unknown as Record<
  string,
  {
    items: { slug: string }[];
    keystones: { name: string }[];
    minors: { name: string }[];
    order?: string[];
  }
>;

/** What the champion's top ladder players actually run: the honest default
 *  opponent for a head-to-head, available for nearly every champion. */
function ladderChoice(name: string): Choice | null {
  const l = LADDER[name];
  if (!l) return null;
  const items = (l.order?.length ? l.order : l.items.map((i) => i.slug)).slice(
    0,
    6,
  );
  const runes = [
    l.keystones[0]?.name,
    ...l.minors.slice(0, 4).map((m) => m.name),
  ].filter(Boolean) as string[];
  return items.length
    ? {
        id: "ladder",
        label: "Top players' build",
        itemSlugs: items,
        runeNames: runes,
      }
    : null;
}

function Icon({
  champ,
  slot,
  size = 22,
}: {
  champ: string;
  slot: string;
  size?: number;
}) {
  if (slot === "auto") {
    return (
      <span
        className="grid shrink-0 place-items-center rounded-[5px] bg-white/[0.08] text-[0.6rem] font-bold text-muted"
        style={{ width: size, height: size }}
      >
        A
      </span>
    );
  }
  const ab = championAbilities(champ).find((a) => a.slot === slot);
  const icons = ab?.formIcons?.length
    ? ab.formIcons
    : ab?.icon
      ? [ab.icon]
      : [];
  return (
    <span className="inline-flex shrink-0 -space-x-1">
      {icons.map((src) => (
        <img
          key={src}
          src={src}
          alt=""
          className="rounded-[5px] ring-1 ring-black/40"
          style={{ width: size, height: size }}
        />
      ))}
    </span>
  );
}

function Section({
  title,
  sub,
  children,
}: {
  title: string;
  sub: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-2xl border border-white/[0.08] bg-black/15 p-4">
      <h3 className="text-sm font-bold text-text">{title}</h3>
      <p className="mt-0.5 text-xs leading-relaxed text-muted">{sub}</p>
      <div className="mt-3">{children}</div>
    </section>
  );
}

const fmt = (n: number | null | undefined) =>
  n == null ? "no kill" : `${n.toFixed(2)}s`;

export function BattleSimTools({
  name,
  itemSlugs,
  runeNames,
  level,
  scaled,
  choices: given,
  view = "compare",
}: {
  name: string;
  itemSlugs: string[];
  runeNames: string[];
  level: number;
  scaled: boolean;
  choices: Choice[];
  view?: "compare" | "combo";
}) {
  const choices = useMemo(() => {
    const ladder = ladderChoice(name);
    return ladder ? [ladder, ...given] : given;
  }, [name, given]);
  const roster = useMemo(() => rosterList(), []);
  const [mode, setMode] = useState<"dummy" | "champion">("dummy");
  const [dummy, setDummy] = useState(DUMMY_PRESETS[1]);
  const [enemy, setEnemy] = useState(
    roster.find((c) => c.name !== name)?.name ?? "Garen",
  );
  const [enemyLevel, setEnemyLevel] = useState(level);
  const [otherId, setOtherId] = useState(choices[0]?.id ?? "");
  const [completed, setCompleted] = useState<{
    key: string;
    result: HeadToHead | null;
  } | null>(null);
  const [runningKey, setRunningKey] = useState<string | null>(null);
  const timer = useRef<number | null>(null);
  const [combo, setCombo] = useState<string[]>(() =>
    (DATA.formulas[name]?.combo ?? []).slice(0, COMBO_MAX_ACTIONS),
  );

  const target: DuelTarget | null = useMemo(
    () =>
      mode === "dummy"
        ? dummyTarget(dummy.hp, dummy.armor, dummy.mr)
        : stationaryChampionTarget(enemy, enemyLevel),
    [mode, dummy, enemy, enemyLevel],
  );
  const mine = useMemo<FightBuild>(
    () => ({ label: "Your build", items: itemSlugs, runes: runeNames }),
    [itemSlugs, runeNames],
  );
  const other = choices.find((c) => c.id === otherId) ?? choices[0];
  const setupKey = JSON.stringify([
    name,
    itemSlugs,
    runeNames,
    level,
    scaled,
    target,
    other,
  ]);
  const h2h = completed?.key === setupKey ? completed.result : null;
  const running = runningKey === setupKey;
  useEffect(
    () => () => {
      if (timer.current != null) window.clearTimeout(timer.current);
    },
    [setupKey],
  );

  const burst = useMemo(
    () =>
      view === "combo" && target
        ? comboBurst(name, mine, target, combo, level, scaled)
        : null,
    [view, name, mine, target, combo, level, scaled],
  );
  const windows = useMemo(
    () =>
      view === "combo" && target
        ? shortWindows(name, mine, target, level, scaled)
        : [],
    [view, name, mine, target, level, scaled],
  );

  const run = () => {
    if (!target || !other || !itemSlugs.length || running) return;
    setRunningKey(setupKey);
    // Let the button repaint before 400 rotations run on the main thread.
    timer.current = window.setTimeout(() => {
      setCompleted({
        key: setupKey,
        result: headToHead(
          name,
          mine,
          {
            label: other.label,
            items: other.itemSlugs,
            runes: other.runeNames ?? [],
          },
          target,
          level,
          scaled,
          200,
        ),
      });
      setRunningKey((key) => (key === setupKey ? null : key));
    }, 20);
  };

  const slots = ["1", "2", "3", "4", "auto"];
  return (
    <div className="space-y-3">
      <Section
        title="Stationary target"
        sub="Use a practice dummy or a champion’s base health, armor, and magic resist. The target stays still and casts no abilities."
      >
        <div className="flex flex-wrap gap-1.5">
          {(["dummy", "champion"] as const).map((m) => (
            <button
              key={m}
              onClick={() => {
                setMode(m);
                setCompleted(null);
              }}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${mode === m ? "bg-accent/20 text-[#a9caff] ring-1 ring-accent/30" : "bg-white/[0.04] text-muted hover:text-text"}`}
            >
              {m === "dummy" ? "Target dummy" : "Champion base stats"}
            </button>
          ))}
        </div>
        {mode === "dummy" ? (
          <div className="mt-3 flex flex-wrap items-end gap-2">
            {DUMMY_PRESETS.map((p) => (
              <button
                key={p.label}
                onClick={() => {
                  setDummy(p);
                  setCompleted(null);
                }}
                className={`rounded-lg border px-2.5 py-1.5 text-xs ${dummy.label === p.label ? "border-accent/40 text-text" : "border-white/[0.08] text-muted"}`}
              >
                {p.label}
              </button>
            ))}
            {(["hp", "armor", "mr"] as const).map((k) => (
              <label
                key={k}
                className="text-[0.65rem] font-semibold uppercase text-faint"
              >
                {k === "hp"
                  ? "Health"
                  : k === "armor"
                    ? "Armor"
                    : "Magic resist"}
                <input
                  type="number"
                  min={0}
                  value={dummy[k]}
                  onChange={(e) => {
                    setDummy({
                      ...dummy,
                      label: "Custom",
                      [k]: Math.max(0, Number(e.target.value) || 0),
                    });
                    setCompleted(null);
                  }}
                  className="mt-1 block w-24 rounded-lg border border-white/[0.09] bg-black/20 px-2 py-1.5 text-sm text-text"
                />
              </label>
            ))}
          </div>
        ) : (
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <label className="text-[0.65rem] font-semibold uppercase text-faint">
              Champion
              <select
                value={enemy}
                onChange={(e) => {
                  setEnemy(e.target.value);
                  setCompleted(null);
                }}
                className="mt-1 block rounded-lg border border-white/[0.09] bg-black/20 px-2 py-1.5 text-sm text-text"
              >
                {roster.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-[0.65rem] font-semibold uppercase text-faint">
              Level
              <input
                type="number"
                min={1}
                max={15}
                value={enemyLevel}
                onChange={(e) => {
                  setEnemyLevel(
                    Math.min(15, Math.max(1, Number(e.target.value) || 1)),
                  );
                  setCompleted(null);
                }}
                className="mt-1 block w-20 rounded-lg border border-white/[0.09] bg-black/20 px-2 py-1.5 text-sm text-text"
              />
            </label>
            {target && (
              <p className="pb-1.5 text-xs text-muted">
                {Math.round(target.hp)} health, {Math.round(target.armor)}{" "}
                armor, {Math.round(target.mr)} magic resist
              </p>
            )}
          </div>
        )}
      </Section>

      {view === "compare" && (
        <Section
          title="Which build kills the target faster?"
          sub="Your build against another, both on this target. The only randomness in a fight against a target that stands still is which attacks crit, so each fight rolls every attack's crit. Builds without crit chance give the same result every time, and say so."
        >
          {choices.length === 0 ? (
            <p className="text-xs text-faint">
              Save a build, or generate one, to have something to compare
              against.
            </p>
          ) : (
            <div className="flex flex-wrap items-end gap-2">
              <label className="text-[0.65rem] font-semibold uppercase text-faint">
                Against
                <select
                  value={other?.id ?? ""}
                  onChange={(e) => {
                    setOtherId(e.target.value);
                    setCompleted(null);
                  }}
                  className="mt-1 block max-w-xs rounded-lg border border-white/[0.09] bg-black/20 px-2 py-1.5 text-sm text-text"
                >
                  {choices.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </label>
              <button
                onClick={run}
                disabled={running || !target || !other || !itemSlugs.length}
                className="rounded-lg bg-accent px-3.5 py-2 text-xs font-bold text-bg disabled:opacity-60"
              >
                {!itemSlugs.length
                  ? "Add an item first"
                  : running
                    ? "Comparing…"
                    : "Compare 200 trials"}
              </button>
            </div>
          )}
          {h2h && itemSlugs.length === 0 && (
            <p className="mt-3 text-xs text-faint">
              Your build has no items yet: add some above, or load a build, then
              run the fights again.
            </p>
          )}
          {h2h && (
            <div className="mt-3 grid gap-2 sm:grid-cols-2" aria-live="polite">
              {[
                { s: h2h.a, wins: h2h.aWins },
                { s: h2h.b, wins: h2h.bWins },
              ].map(({ s, wins }, i) => {
                const best =
                  (i === 0 ? h2h.aWins : h2h.bWins) >
                  (i === 0 ? h2h.bWins : h2h.aWins);
                return (
                  <div
                    key={i}
                    className={`rounded-xl border p-3 ${best ? "border-good/40 bg-good/[0.05]" : "border-white/[0.08]"}`}
                  >
                    <p className="text-xs font-bold text-text">
                      {s.label}
                      {best && (
                        <span className="ml-1.5 text-good">kills first</span>
                      )}
                    </p>
                    <p className="mt-1 text-2xl font-extrabold tabular-nums text-text">
                      {fmt(s.median)}
                    </p>
                    <p className="text-[0.7rem] text-muted">
                      {s.deterministic
                        ? s.critChance >= 1
                          ? "Same every fight (every attack crits)"
                          : "Same every fight (no crit chance)"
                        : `Middle 80% of fights: ${fmt(s.p10)} to ${fmt(s.p90)}`}
                    </p>
                    <p className="mt-1.5 text-[0.7rem] text-muted">
                      Kills in {Math.round(s.killRate * 100)}% of fights ·{" "}
                      {s.dpsMedian ?? 0} DPS · first in {Math.round(wins / 2)}%
                      of pairings
                    </p>
                    <p className="mt-1 text-[0.65rem] text-faint">
                      Physical {s.byType.physical} · Magic {s.byType.magic} ·
                      True {s.byType.true}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </Section>
      )}

      {view === "combo" && (
        <>
          <Section
            title="Combo"
            sub={`Write your own opener, up to ${COMBO_MAX_ACTIONS} actions, ${COMBO_ACTION_SEC}s each. Abilities not learned yet at your level are skipped.`}
          >
            <div className="flex flex-wrap gap-1.5">
              {slots.map((s) => (
                <button
                  key={s}
                  disabled={combo.length >= COMBO_MAX_ACTIONS}
                  onClick={() =>
                    combo.length < COMBO_MAX_ACTIONS && setCombo([...combo, s])
                  }
                  className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.09] bg-white/[0.04] px-2 py-1.5 text-xs font-semibold text-text hover:border-accent/40"
                >
                  <Icon champ={name} slot={s} size={20} />
                  {SLOT_LABEL[s]}
                </button>
              ))}
              <button
                onClick={() => setCombo(combo.slice(0, -1))}
                className="rounded-lg px-2 py-1.5 text-xs text-muted hover:text-text"
              >
                Undo
              </button>
              <button
                onClick={() => setCombo([])}
                className="rounded-lg px-2 py-1.5 text-xs text-muted hover:text-text"
              >
                Clear
              </button>
              <button
                onClick={() =>
                  setCombo(
                    (DATA.formulas[name]?.combo ?? []).slice(
                      0,
                      COMBO_MAX_ACTIONS,
                    ),
                  )
                }
                className="rounded-lg px-2 py-1.5 text-xs text-muted hover:text-text"
              >
                Recommended
              </button>
            </div>
            <div className="mt-3 flex min-h-8 flex-wrap items-center gap-1">
              {combo.length === 0 && (
                <span className="text-xs text-faint">
                  Pick abilities and attacks above.
                </span>
              )}
              {combo.map((s, i) => (
                <span key={i} className="inline-flex items-center gap-1">
                  {i > 0 && <span className="text-faint">›</span>}
                  <span className="inline-flex items-center gap-1 rounded-md bg-accent/12 px-1.5 py-0.5 text-xs font-bold text-accent">
                    <Icon champ={name} slot={s} size={16} />
                    {SLOT_LABEL[s]}
                  </span>
                </span>
              ))}
            </div>
            {burst && target && (
              <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
                <Stat
                  label="Burst damage"
                  value={burst.damage.toLocaleString()}
                />
                <Stat label="Combo time" value={`${burst.seconds}s`} />
                <Stat
                  label="Of their health"
                  value={`${Math.round(burst.share * 100)}%`}
                />
                <Stat
                  label="Result"
                  value={
                    burst.kills
                      ? "Kills"
                      : `${Math.max(0, Math.round(target.hp - burst.damage)).toLocaleString()} left`
                  }
                  good={burst.kills}
                />
              </div>
            )}
          </Section>

          <Section
            title="Short fights and kill thresholds"
            sub="Damage in the first seconds of a fight using cooldowns as they come up, and the largest health bar with this target's armor and magic resist that it removes."
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs tabular-nums">
                <thead className="text-faint">
                  <tr>
                    <th className="py-1 font-semibold">Window</th>
                    <th className="font-semibold">Damage</th>
                    <th className="font-semibold">DPS</th>
                    <th className="font-semibold">Kills targets up to</th>
                  </tr>
                </thead>
                <tbody>
                  {windows.map((w) => (
                    <tr
                      key={w.seconds}
                      className="border-t border-white/[0.06] text-text"
                    >
                      <td className="py-1.5">{w.seconds}s</td>
                      <td>{w.damage.toLocaleString()}</td>
                      <td>{w.dps.toLocaleString()}</td>
                      <td
                        className={
                          target && w.killsUpTo >= target.hp ? "text-good" : ""
                        }
                      >
                        {w.killsUpTo.toLocaleString()} health
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>
        </>
      )}
    </div>
  );
}

function Stat({
  label,
  value,
  good = false,
}: {
  label: string;
  value: string;
  good?: boolean;
}) {
  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] px-3 py-2">
      <p className="text-[0.6rem] font-bold uppercase tracking-wide text-faint">
        {label}
      </p>
      <p
        className={`mt-0.5 text-lg font-extrabold ${good ? "text-good" : "text-text"}`}
      >
        {value}
      </p>
    </div>
  );
}
