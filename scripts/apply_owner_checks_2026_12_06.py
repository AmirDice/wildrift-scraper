"""Apply the owner's in-game tooltip checks of 2026-12-06.

The CN app's item and rune library disagreed with ours on these
(scripts/compare_items.py, data/reports/item_compare_2026-12-06.md); the
owner read each one off the live game. Where the game agreed with us
(Stridebreaker, Blackfire Torch, lifesteal and heal/shield power lines)
nothing changes. Several of these contradict the published patch notes, as
Blade of the Ruined King did (8% / 6% in game, 8.5% / 7% in the notes): the
game wins.

Idempotent: every edit checks the current value first and reports
"already" when it has been applied.

    python -m scripts.apply_owner_checks_2026_12_06
    python -m scripts.export_items
    python -m scripts.export_engine_data

Lord Dominik's Giant Slayer threshold (1200 bonus HP) lives in code, not
data: web/fight_engine.py and web-next/src/lib/engine.ts.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "owner, in game, 2026-12-06 (CN app library check)"

ITEM_STATS = [  # slug, field path, old, new
    ("shurelyas-battlesong", ("cost",), 2600, 2500),
    ("shurelyas-battlesong", ("stats", "ap", "value"), 35, 55),
    ("muramana", ("stats", "mana", "value"), 1000, 1200),
    ("seraphs-embrace", ("cost",), 2950, 3000),
    ("heartsteel", ("cost",), 3000, 2800),
    ("sundered-sky", ("cost",), 3000, 2900),
    ("force-of-nature", ("stats", "moveSpeed", "value"), 5, 4),
]

ITEM_TEXT = [  # slug, old, new
    ("zhonyas-hourglass", "(120s Cooldown)", "(90s Cooldown)"),
    ("lord-dominiks-regard", "At 1500 bonus Health, the bonus damage is increased up to 15%.",
     "At 1200 bonus Health, the bonus damage is increased up to 12%."),
    ("steraks-gage", "that decays over 3 seconds. (75s Cooldown)", "that decays over 5 seconds. (70s Cooldown)"),
    ("steraks-gage", "(except Airborne) for 4 seconds.", "(except Airborne) for 8 seconds."),
    ("seraphs-embrace", "consumes 16% of your current Mana to grant a shield, equal to that amount +100 for 2 seconds.",
     "grants a shield equal to 16% of your max Mana [mana] for 2 seconds."),
    ("statikk-shiv", "bounces to 3/4/5/6 targets (at levels 1/5/9/13)", "bounces to 4 - 7 targets (based on level)"),
    ("ludens-echo", "and up to 5 nearby enemies", "and up to 4 nearby enemies"),
    ("whispering-circlet", "Triggers up to 2 times every 10 seconds.", "Triggers up to 3 times every 10 seconds."),
    ("experimental-hexplate",
     "gain 40% Attack Speed (20% for ranged champions) and 20% Movement Speed (10% for ranged champions) for 8s.",
     "gain 40% Attack Speed and 20% Movement Speed for 8s."),
]

ITEM_FX = [  # slug, key, old, new, why
    ("lord-dominiks-regard", "giantSlayerPct", None, 12,
     "Giant Slayer is 12% at 1200 bonus Health in game, not 15% at 1500."),
    ("statikk-shiv", "aoeProcTargets", 5, 6,
     "Chain lightning hits 4 - 7 targets in game (was 3 - 6): six bounces beyond the first at level 15."),
    ("ludens-echo", "burstAoeTargets", 5, 4,
     "Echo reaches up to 4 nearby enemies in game, not 5."),
]

RUNE_TEXT = [  # rune name, old, new
    ("Lethal Tempo", "8% for melee and 6.4% for ranged", "6% for melee and 4.8% for ranged"),
    ("Lethal Tempo", "6 - 24 for ranged", "6 - 20 for ranged"),
    ("Lethal Tempo", "increases that damage by 1% for melee and 0.67% for ranged",
     "increases that damage by 0.5% for melee and 0.33% for ranged"),
    ("Grasp of the Undying", "all effects are reduced by 40%", "all effects are reduced by 60%"),
    ("Phase Rush", "abilities within 3 seconds", "abilities within 4 seconds"),
    ("Conqueror", "ranged champions for 6%.", "ranged champions for 5%."),
    ("Guardian", "take more than a certain amount of damage", "take more than 70 - 240 (based on level) damage"),
    ("Guardian", "Ability Power) for 2s,", "Ability Power) for 1.5s,"),
    ("Bone Plating", "Blocks damage from the next triggering champion attack and 2 more attacks.",
     "After taking damage from an enemy champion, the next 3 attacks or abilities from enemy champions "
     "within 1.5 seconds deal 30 - 60 (based on level) less damage. (40s Cooldown)"),
    ("Empowerment", "lasting until you exit combat with champions.",
     "lasting until you exit combat with champions. (4s Cooldown)"),
]

RUNE_CURATED = [  # section, rune, key, old, new
    ("keystones", "Lethal Tempo", "asPctPerStackMelee", 8, 6),
    ("keystones", "Lethal Tempo", "asPctPerStackRanged", 6.4, 4.8),
    ("keystones", "Lethal Tempo", "bulletBaseRangeRanged", [6, 24], [6, 20]),
    ("keystones", "Lethal Tempo", "bulletBonusAsScaleMelee", 1, 0.5),
    ("keystones", "Lethal Tempo", "bulletBonusAsScaleRanged", 0.67, 0.33),
    ("keystones", "Conqueror", "healPctRanged", 6, 5),
    ("keystones", "Grasp of the Undying", "rangedMultiplier", 0.6, 0.4),
]

RUNE_LLM = [("Lethal Tempo", "asPctPassive", 48, 36)]   # fallback path: 6% x 6 stacks (melee)


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def save(rel: str, data, indent=2) -> None:
    (ROOT / rel).write_text(json.dumps(data, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8")


def step(label: str, current, old, new) -> str:
    if current == new:
        return f"already  {label}"
    if old is not None and current != old:
        raise SystemExit(f"UNEXPECTED {label}: found {current!r}, expected {old!r}")
    return f"applied  {label}: {current!r} -> {new!r}"


def main() -> int:
    log = []
    items = load("data/items.json")
    by = {i["slug"]: i for i in items}
    for slug, path, old, new in ITEM_STATS:
        node = by[slug]
        for k in path[:-1]:
            node = node[k]
        log.append(step(f"{slug} {'.'.join(path)}", node[path[-1]], old, new))
        node[path[-1]] = new
    for slug, old, new in ITEM_TEXT:
        ps = by[slug]["passives"]
        hit = [i for i, p in enumerate(ps) if old in p]
        if any(new in p for p in ps):      # first: some new texts contain the old one
            log.append(f"already  {slug} text")
        elif hit:
            ps[hit[0]] = ps[hit[0]].replace(old, new)
            log.append(f"applied  {slug} text: {new[:60]}")
        else:
            raise SystemExit(f"UNEXPECTED {slug}: neither old nor new text found")
    save("data/items.json", items)

    ov = load("data/item_engine_overrides.json")
    base = load("data/item_engine.json")
    for slug, key, old, new, why in ITEM_FX:
        entry = ov.setdefault(slug, {})
        current = entry.get(key, (base.get(slug) or {}).get(key))
        log.append(step(f"{slug} fx {key}", current, old if old is not None else current, new))
        entry[key] = new
        entry[f"_why_{key}"] = f"{why} ({SOURCE})"
    save("data/item_engine_overrides.json", ov)

    runes = load("data/runes.json")
    rby = {r["name"]: r for r in runes}
    for name, old, new in RUNE_TEXT:
        d = rby[name]["description"]
        if new in d:                       # first: some new texts contain the old one
            log.append(f"already  {name} text")
        elif old in d:
            rby[name]["description"] = d.replace(old, new)
            log.append(f"applied  {name} text: {new[:60]}")
        else:
            raise SystemExit(f"UNEXPECTED {name}: neither old nor new text found")
    save("data/runes.json", runes)

    fx = load("data/rune_effects.json")
    for section, name, key, old, new in RUNE_CURATED:
        rec = fx[section][name]
        log.append(step(f"{name} {key}", rec.get(key), old, new))
        rec[key] = new
        rec.setdefault("_owner_checks", [])
        note = f"{key} {old} -> {new} ({SOURCE})"
        if note not in rec["_owner_checks"]:
            rec["_owner_checks"].append(note)
    save("data/rune_effects.json", fx)

    llm = load("data/rune_engine.json")
    for name, key, old, new in RUNE_LLM:
        log.append(step(f"{name} llm {key}", llm[name].get(key), old, new))
        llm[name][key] = new
        llm[name]["_why"] = ("6% per stack, six stacks, melee (owner in game 2026-12-06; the 7.3 notes said 8%). "
                             "Ranged is 4.8% (28.8%); the curated record in rune_effects.json carries both.")
    save("data/rune_engine.json", llm)

    print("\n".join(log))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
