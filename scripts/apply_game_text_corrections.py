"""Verified ability corrections from the game client's tooltip text (2026-12-07).

Every entry here was reconciled by hand (data/reports/game_text_reconciliation_2026-12-07.md):
text and table agree against our value, or the table's per-rank row is the
evidence. Per-rank rule: the game's ability table shows a ratio row only when
the ratio changes by rank, so a ratio the table does not list is constant and
the tooltip's rank-1 value holds at every rank.

Written to data/formula_corrections.json (components[name] / damage). Each
entry keeps the old value (_was), the evidence and the simulation logic it
touches; the changelog is generated from the same list so it cannot drift.

HELD, not applied (evidence inconclusive): Malphite E (colour only, AP/armor
possibly swapped), Smolder W (unclear "55% magic damage" text; ours consistent
with the readable part), Master Yi P (odd stored base), Miss Fortune P crit
part of the multiplier. Missing mechanics (Tibbers, Caitlyn trap bonus,
Swain recast, Mordekaiser isolation, Rek'Sai burrowed abilities, ...) are
NOT bolted on as ratios.

    python -m scripts.apply_game_text_corrections          # apply + write changelog
    python -m scripts.apply_game_text_corrections --dry
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FC = ROOT / "data" / "formula_corrections.json"
CHANGELOG = ROOT / "data" / "reports" / "ability_text_corrections_changelog_2026-12-07.md"
SOURCE = "Wild Rift client ability tooltip + table, 2026-12-07 (scripts/apply_game_text_corrections.py)"

# (champion, slot, component, new fields, evidence, logic affected)
CORRECTIONS = [
    ("Rek'Sai", "3", "Furious Bite", {"ratios": [{"stat": "bonusAd", "pct": 80}]},
     "Text: 80 (80 + 80% bonus AD). Table has no ratio row, so 80% at every rank.",
     "Furious Bite damage now scales with bonus AD (was base only)."),
    ("Rek'Sai", "4", "Void Rush", {"ratios": [{"stat": "bonusAd", "pct": 100}, {"stat": "targetMaxHp", "pct": [15, 17.5, 20]}]},
     "Text: 150 (150 + 100% bonus AD + 15% of the target's max Health). Table: Percent Health Damage 15/17.5/20.",
     "Void Rush scales on the target's MAX health (was missing health) and gains 100% bonus AD."),
    ("Kennen", "2", "Electrical Surge Passive", {"ratios": [{"stat": "bonusAd", "pct": [70, 80, 90, 100]}, {"stat": "ap", "pct": 30}]},
     "Table row 'BonusAD Ratio' 70/80/90/100; text rank 1: 55 + 70% bonus AD + 30% AP.",
     "Every-5th-attack passive bonus AD ratio by rank (was a flat 100%)."),
    ("Lucian", "1", "Piercing Light", {"ratios": [{"stat": "bonusAd", "pct": 120}]},
     "Text: 75 (75 + 120% bonus AD). Table has no ratio row: constant. Patch 7.3: 65-125% by rank -> flat 100% bonus AD; 7.3f: 100% -> 120%.",
     "Q scales on bonus AD 120% (was total AD 65-125%)."),
    ("Yone", "1", "Mortal Steel", {"ratios": [{"stat": "ad", "pct": 100}]},
     "Text: 30 + 100% AD. Table has no ratio row: constant.",
     "Q 100% AD (was 175%)."),
    ("Yone", "1", "Mortal Steel (Empowered)", {"ratios": [{"stat": "ad", "pct": 100}]},
     "Same tooltip as the unempowered cast (the empowered cast adds the dash and knock-up).",
     "Empowered variant follows the base cast."),
    ("Corki", "1", "Phosphorus Bomb", {"ratios": [{"stat": "bonusAd", "pct": 110}, {"stat": "ap", "pct": 100}]},
     "Text: 60 + 110% bonus AD + 100% AP. Table has no ratio row: constant. Patch 7.3: 125% bonus AD + 80% AP -> 110% bonus AD + 100% AP.",
     "Q bonus AD 110% (was 125%)."),
    ("Tristana", "3", "Explosive Charge (Active)", {"base": [80, 110, 140, 170], "ratios": [{"stat": "bonusAd", "pct": 120}, {"stat": "ap", "pct": 50}]},
     "Table: Active Damage 80/110/140/170. Text: 80 + 120% bonus AD + 50% AP; no ratio row: constant. Patch 7.3a changed the explosion to 80/110/...",
     "E active base and bonus AD ratio (was 80/100/120/140, 100%)."),
    ("Gwen", "4", "Needlework second cast", {"base": [105, 150, 195], "ratios": [{"stat": "ap", "pct": 30}]},
     "Text: second cast fires 3 needles for a total of 105 (105 + 30% AP). Per needle = first cast (table 35/50/65), so 3 x 35/50/65.",
     "Second recast damage (was 90/135/180 + 24%)."),
    ("Gwen", "4", "Needlework third cast", {"base": [175, 250, 325], "ratios": [{"stat": "ap", "pct": 50}]},
     "Text: third cast fires 5 needles for a total of 175 (175 + 50% AP); 5 x 35/50/65.",
     "Third recast damage (was 150/225/300 + 40%)."),
    ("Varus", "4", "Chain of Corruption", {"ratios": [{"stat": "ap", "pct": 80}]},
     "Text: 150 + 80% AP. Table has no ratio row: constant.",
     "R 80% AP (was 85%)."),
    ("Jinx", "4", "Super Mega Death Rocket!", {"ratios": [{"stat": "bonusAd", "pct": 120}, {"stat": "targetMissingHp", "pct": [25, 30, 35]}]},
     "Text: 25-250 (25 + 12% bonus AD to 250 + 120% bonus AD) plus 25% missing Health. We model the maximum: base 250/350/450 (table Max Damage) with its 120% bonus AD. Patch 7.3 moved the minimum to 12% bonus AD.",
     "R scales on bonus AD 120% (was total AD 150%)."),
    ("Mel", "1", "Radiant Volley total", {"ratios": [{"stat": "ap", "pct": [42, 48, 54, 60]}]},
     "Text: each explosion 11 + 6% AP, total 77 + 42% at rank 1. Table: Explosion Count 7/8/9/10, Detonation damage 77/112/153/200. Total = 6% x count. Patch 7.1d: 11/14/17/20 + 6% AP per explosion.",
     "Q total AP ratio by rank (was a flat 49%)."),
    ("Aurelion Sol", "4", "The Skies Descend Main", {"ratios": [{"stat": "ap", "pct": 82}]},
     "Text: The Skies Descend 188 + 82% AP (table second base row 188/313/438). Falling Star keeps 65%.",
     "Upgraded R variant 82% AP (was 65%)."),
    ("Fiddlesticks", "4", "Crowstorm", {"ratios": [{"stat": "ap", "pct": 200}]},
     "Text: 30 + 10% AP every 0.25 s for 5 s = 20 ticks; 'maximum of 600'. Total 20 x 10% = 200% AP. Base 600/1000/1400 already = 20 x 30/50/70. Patch 7.0d: 30/50/70 + 10% AP per 0.25 s.",
     "Crowstorm total AP ratio (was 400%, double)."),
    ("Lee Sin", "1", "Sonic Wave", {"ratios": [{"stat": "bonusAd", "pct": 90}]},
     "Text: 60 + 90% bonus AD. Patch 7.2: 100% -> 90% bonus AD.",
     "Q1 scales on bonus AD (was total AD)."),
    ("Lee Sin", "1", "Resonating Strike", {"ratios": [{"stat": "bonusAd", "pct": 90}],
                                           "missingHealthAmp": {"maxAmp": 1.0, "capMissing": 1.0, "expectedMissing": 0.3}},
     "Text: 60 to 120 (60 + 90% bonus AD to 120 + 180% bonus AD) based on missing Health: up to 2x. Linear to 100% missing assumed (the conservative cap).",
     "Q2 bonus AD and missing-health amplification (engine assumes 30% missing: x1.3)."),
    ("Kayn", "4", "Umbral Trespass", {"ratios": [{"stat": "bonusAd", "pct": 165}]},
     "Text: 200 (200 + 165% bonus AD).",
     "Shadow Assassin R scales on bonus AD (was total AD)."),
    ("Kayn (Rhaast)", "4", "Umbral Trespass (Rhaast)", {"ratios": [{"stat": "targetMaxHp", "pct": 15}],
                                                       "crossRatios": [{"target": "targetMaxHp", "stat": "bonusAd", "pctPerStat": 0.13}]},
     "Text (Darkin Slayer): 15% max Health (15% + 0.13% per bonus AD). The old 36% was an assumed total at one bonus AD value; the 0.13% was marked unmodeled.",
     "Rhaast R: 15% of target max health plus 0.13% per point of bonus AD."),
    ("Akshan", "4", "Comeuppance", {"hits": [5, 6, 7], "missingHealthAmp": {"maxAmp": 2.0, "capMissing": 1.0, "expectedMissing": 0.3}},
     "Table: Bullets 5/6/7. Text: 25 + 15% AD per bullet, up to 75 + 45% (3x) by missing Health; linear to 100% missing assumed. Patch 7.3: per bullet 25/35/45 + 15% AD to 75/105/135 + 45% AD.",
     "R fires every bullet (was one) with missing-health amplification (x1.6 at the engine's 30% missing)."),
    ("Cho'Gath", "4", "Feast", {"base": [300, 450, 600]},
     "Table: Base Damage 300/450/600. Text rank 1: 300 true damage (300 + 50% AP + 10% bonus Health) to champions.",
     "Feast base damage by rank (was a flat 300)."),
    ("Nunu & Willump", "4", "Absolute Zero (full channel)", {"base": [915, 1245, 1575]},
     "Table: Max. Damage 915/1,245/1,575 (thousands commas). Text: 180 - 915 (180 + 50% AP - 915 + 275% AP).",
     "Full-channel damage by rank (was a flat 915)."),
    ("Nunu & Willump", "4", "Absolute Zero (instant)", {"base": [180, 240, 300]},
     "Table: Min. Damage 180/240/300.",
     "Instant-release damage by rank (was a flat 180)."),
    ("Miss Fortune", "P", "Love Tap (third attack)", {"ratios": [{"stat": "bonusAd", "pct": 50}]},
     "Text: (15 + 50% bonus AD) x (60% + crit part) at 3 stacks. Patch 7.3d: bonus AD 40% -> 50%; 7.3 set the multiplier to (0.6 + crit x 0.4), as stored.",
     "Love Tap bonus AD 50% (was 40%); multiplier unchanged."),
]

# Whole-slot damage lists (an ability with no damage component at all).
DAMAGE_LISTS = [
    ("Volibear", "4", [{"name": "Stormbringer landing", "type": "physical", "base": [300, 500, 700],
                        "ratios": [{"stat": "ap", "pct": 100}, {"stat": "bonusAd", "pct": 210}],
                        "hits": 1, "when": "per cast"}],
     "Text: enemies directly underneath take 300 (300 + 100% AP + 210% bonus AD) physical damage. Table base 300/500/700; no ratio row: constant.",
     "R landing damage, previously not modelled at all (R only granted health)."),
]


def main() -> int:
    dry = "--dry" in sys.argv
    import web.fight_engine as fe
    fc = json.loads(FC.read_text(encoding="utf-8"))
    champs = fc.setdefault("champions", {})
    log = []
    for champ, slot, comp, fields, evidence, logic in CORRECTIONS:
        ability = (fe.FORMULAS.get(champ) or {}).get("abilities", {}).get(slot) or {}
        current = next((c for c in ability.get("damage") or [] if c.get("name") == comp), None)
        if current is None:
            raise SystemExit(f"{champ} {slot}: no component named {comp!r}")
        entry = champs.setdefault(champ, {})
        entry.setdefault("reason", "Values from the Wild Rift client's ability table and tooltip (2026-12-07): the game is the reference.")
        fix = entry.setdefault("abilities", {}).setdefault(slot, {}).setdefault("components", {}).setdefault(comp, {})
        was = {k: copy.deepcopy(current.get(k)) for k in fields}
        if all(fix.get(k) == v for k, v in fields.items()):
            log.append((champ, slot, comp, fix.get("_was", was), fields, evidence, logic, "already"))
            continue
        fix.setdefault("_was", was)
        fix.update(copy.deepcopy(fields))
        fix["_source"] = SOURCE
        fix["_evidence"] = evidence
        log.append((champ, slot, comp, fix["_was"], fields, evidence, logic, "applied"))
    for champ, slot, damage, evidence, logic in DAMAGE_LISTS:
        entry = champs.setdefault(champ, {})
        entry.setdefault("reason", "Values from the Wild Rift client's ability table and tooltip (2026-12-07): the game is the reference.")
        patch = entry.setdefault("abilities", {}).setdefault(slot, {})
        was = copy.deepcopy((fe.FORMULAS[champ]["abilities"][slot]).get("damage"))
        state = "already" if patch.get("damage") == damage else "applied"
        patch.setdefault("_wasDamage", was)
        patch["damage"] = copy.deepcopy(damage)
        patch["_source"], patch["_evidence"] = SOURCE, evidence
        log.append((champ, slot, damage[0]["name"], {"damage": patch["_wasDamage"]}, {"damage": damage}, evidence, logic, state))

    for row in log:
        print(row[7], row[0], row[1], row[2])
    if dry:
        return 0
    FC.write_text(json.dumps(fc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    md = ["# Ability corrections from the game client's tooltips (2026-12-07)", "",
          f"Source: {SOURCE}. Backup of the data before this change: data/backups/2026-12-07-before-text-reconciliation/.", "",
          "| Champion | Ability part | Old | New | Evidence | Simulation logic affected |", "|---|---|---|---|---|---|"]
    for champ, slot, comp, was, new, evidence, logic, _ in log:
        fmt = lambda d: "; ".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items()).replace("|", "/")
        md.append(f"| {champ} | {'PQWER'[('P1234').index(slot)]} {comp} | {fmt(was)} | {fmt(new)} | {evidence} | {logic} |")
    md += ["", "## Unresolved, held on purpose", "",
           "- **Malphite E**: colours read 45% AP + 40% armor; we store 45% armor + 40% AP. Colour-only evidence: verify in practice mode (add only AP, then only armor, and measure E).",
           "- **Smolder W**: base and ratios match the readable text (65 + 60% bonus AD; Sneeze Blast 10 + 55% bonus AD + 80% AP); the trailing '55% magic damage' clause is garbled. Kept as is.",
           "- **Master Yi P**: Double Strike stores base 78 with 50% AD x2; the game's 150% is the normal attack plus a 50% strike. The stored base needs checking.",
           "- **Miss Fortune P**: the crit part of the x(60% + ...) multiplier is not readable; critScale left as stored.",
           "- **Akali R, Annie R second damage, Fiddlesticks W**: the game's per-rank rows do not pair cleanly with ours (Fiddlesticks W is exactly double); not changed.",
           "- **Colour band**: cyan/blue covers magic-damage text, mana and magic resist; spans there are now labelled magicManaOrMr, not mana.",
           "- **Lee Sin Q2, Akshan R**: endpoints verified; the curve between them (linear to 100% missing Health) is assumed.",
           "- **Rek'Sai E/R ratios, Lucian/Yone/Corki/Tristana/Varus/Jinx/Fiddlesticks ratios**: constant across ranks because the game's table lists no ratio row for them.",
           "", "## Missing mechanics, not added as ratios", "",
           "Hwei Q Molten Fissure explosion (20/35/50/65; ours stores only its damage over time), Ryze Q 2% bonus mana and passive (the engines have no bonus-mana stat), Annie R (Tibbers' attacks), Caitlyn W (trapped-target bonus), Swain R (recast), Mordekaiser Q (isolated x1.45: stored as an alt component the engine never uses), Rek'Sai burrowed Q/W, Samira P, Yuumi Q (ally on-hit), Sona Q (aura attacks), Sylas P (splash), Yunara W (lingering bead), Kai'Sa P (per-stack growth), Mel P/E (Overwhelm boost, Solar Snare zone), Heimerdinger R variants, Kayn Rhaast heal."]
    CHANGELOG.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("changelog:", CHANGELOG.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
