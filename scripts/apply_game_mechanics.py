"""Combat mechanics the game's tooltips describe and the engine was missing.

Separate from scripts/apply_game_text_corrections.py on purpose (owner,
2026-12-07): a missing mechanic gets its own damage event or engine rule, not
a ratio bolted onto an existing component. Every entry cites the game text
and table it comes from; anything whose numbers cannot be read from the game
(Tibbers' attack rate, Caitlyn's trap uptime, Rek'Sai's form switching) is
listed as unresolved instead of guessed.

Engine support added alongside (both engines, parity-checked):
- isolatedMultiplier (ability, per rank): "damage is increased by X% if it hits
  only a single enemy"; applied when the fight has no secondary targets.
- bonusMana ratio stat: total mana minus the champion's base pool.
- overlay can set a component's `dropped` flag.

    python -m scripts.apply_game_mechanics
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FC = ROOT / "data" / "formula_corrections.json"
SOURCE = "Wild Rift client ability tooltip + table, 2026-12-07 (scripts/apply_game_mechanics.py)"
REASON = "Values from the Wild Rift client's ability table and tooltip (2026-12-07): the game is the reference."

# (champion, slot, ability-level fields, {component: fields}, evidence)
MECHANICS = [
    ("Mordekaiser", "1",
     {"isolatedMultiplier": [1.45, 1.5, 1.55, 1.6]},
     {"Obliterate": {"baseAdd": {"lvlRange": [4, 70]}},
      "Obliterate Single-Target Bonus": {"dropped": True}},
     "Text: 'Damage is increased by 45% ... if it hits only a single enemy'; the table row the "
     "extraction read as 'Bonus AD Ratio' 45/50/55/60 is this increase by rank. Text base '80 + (4-70)': "
     "4-70 more by champion level. The old 'Single-Target Bonus' component (bonus AD 45-60%) was that "
     "row misread and is dropped."),
    ("Ryze", "1",
     {},
     {"Overload": {"ratios": [{"stat": "ap", "pct": 45}, {"stat": "bonusMana", "pct": 2}]},
      "Overload vs Flux": {"ratios": [{"stat": "ap", "pct": 56.25}, {"stat": "bonusMana", "pct": 2.5}]}},
     "Text: 70 + 45% AP + 2% bonus Mana; Flux adds 25% (so 2.5%). No ratio row in the table: constant."),
]

# Whole damage lists for abilities gaining a new damage event.
REKSAI_ENGAGE = ("Rek'Sai opens burrowed: Prey Seeker, then Un-burrow (eruption + knock-up), then fights "
                 "unburrowed. Both burrowed hits are oncePerFight: re-burrowing mid-fight to repeat them is a "
                 "play pattern the game gives no number for, so they are counted once, at the engage.")
DAMAGE_LISTS = [
    ("Rek'Sai", "1", [
        {"name": "Queen's Wrath empowered attack", "type": "physical", "base": [25, 25, 25, 25],
         "ratios": [{"stat": "ad", "pct": [40, 45, 50, 55]}], "hits": 3, "when": "per cast"},
        {"name": "Prey Seeker (burrowed)", "type": "magic", "base": [55, 90, 125, 160],
         "ratios": [{"stat": "bonusAd", "pct": 25}, {"stat": "ap", "pct": 70}], "hits": 1,
         "when": "per cast", "oncePerFight": True},
    ], "Table (burrowed Q): Prey Seeker Damage 55/90/125/160. Text: 55 magic damage (25% bonus AD + 70% AP). "
       "No ratio row: constant. Queen's Wrath kept as stored (table AD 40/45/50/55, 3 empowered attacks). " + REKSAI_ENGAGE),
    ("Rek'Sai", "2", [
        {"name": "Un-burrow eruption", "type": "magic", "base": [35, 65, 95, 125],
         "ratios": [{"stat": "ap", "pct": 80}], "hits": 1, "when": "per cast", "oncePerFight": True},
    ], "Table (burrowed W): Unburrow Damage 35/65/95/125, Knock Up Immunity 10/9/8/7 s. Text: 35 (35 + 80% AP) "
       "and a 1 s knock-up. No ratio row: constant. " + REKSAI_ENGAGE),

    ("Swain", "4", [
        {"name": "Demonic Ascension", "type": "magic", "base": [15, 25, 35],
         "ratios": [{"stat": "ap", "pct": 6}], "when": "dot total"},
        {"name": "Demonflare (recast)", "type": "magic", "base": [150, 150, 150],
         "ratios": [{"stat": "ap", "pct": 45}], "hits": 1, "when": "per cast"},
    ], "Text: Recast deals 150 (150 + 45% AP). The table lists per-rank rows only for values that change "
       "(the damage over time 15/25/35, the heal); it has no recast row, so 150 at every rank. FLAG: "
       "that rule is well established for ratios, less so for base damage."),
]


def main() -> int:
    import web.fight_engine as fe
    fc = json.loads(FC.read_text(encoding="utf-8"))
    champs = fc.setdefault("champions", {})
    for champ, slot, ability_fields, comps, evidence in MECHANICS:
        entry = champs.setdefault(champ, {})
        entry.setdefault("reason", REASON)
        patch = entry.setdefault("abilities", {}).setdefault(slot, {})
        ability = fe.FORMULAS[champ]["abilities"][slot]
        for k, v in ability_fields.items():
            patch.setdefault(f"_was_{k}", copy.deepcopy(ability.get(k)))
            patch[k] = v
        for name, fields in comps.items():
            current = next((c for c in ability.get("damage") or [] if c.get("name") == name), None)
            if current is None:
                raise SystemExit(f"{champ} {slot}: no component {name!r}")
            fix = patch.setdefault("components", {}).setdefault(name, {})
            fix.setdefault("_was", {k: copy.deepcopy(current.get(k)) for k in fields})
            fix.update(copy.deepcopy(fields))
            fix["_source"] = SOURCE
        patch["_mechanicEvidence"] = evidence
        print("mechanic", champ, slot)
    for champ, slot, damage, evidence in DAMAGE_LISTS:
        entry = champs.setdefault(champ, {})
        entry.setdefault("reason", REASON)
        patch = entry.setdefault("abilities", {}).setdefault(slot, {})
        patch.setdefault("_wasDamage", copy.deepcopy(fe.FORMULAS[champ]["abilities"][slot].get("damage")))
        patch["damage"] = copy.deepcopy(damage)
        patch["_source"], patch["_mechanicEvidence"] = SOURCE, evidence
        print("damage event", champ, slot)
    FC.write_text(json.dumps(fc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
