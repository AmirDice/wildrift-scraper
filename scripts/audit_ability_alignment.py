"""Verify the shipped ability data and inventory simulator timing coverage."""

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re

from web.ability_data import (
    DATA, SCRIPTED_CASTS, STANDARD_CAST_CATEGORIES, ability_page_kit_name, load_ability_formulas,
)

WEB = DATA.parent / "web-next" / "src" / "data"
SLOTS = {"P": "Passive", "1": "Q", "2": "W", "3": "E", "4": "R"}
SPELL_SETS = ("spells", "alternateSpells", "scaledSpells")
SHARED_RULES = {
    "combatTiming": ("combat_timing.json", None),
    "kitAmps": ("kit_amps.json", "champions"),
    "abilityAoe": ("ability_aoe.json", "champions"),
    "healTargets": ("heal_targets.json", "champions"),
}
CAST_REFERENCES = "ability_cast_times.json"
TIMING_FIELDS = (
    "castS", "minCastS", "channelS", "maxChannelS", "activationToReleaseS",
    "activationToEffectS", "tetherS", "candidateCastS", "minAlternateCastS", "castReductionSPerBonusAs",
)
ARMOR_PEN_TEXT = re.compile(r"\barmor\s+pen(?:etration)?\b", re.I)
PASSIVE_ARMOR_PEN = re.compile(r"\bpassive\s*:\s*gains?\s+([^.;]+?)\s+armor\s+pen(?:etration)?\b", re.I)
PENDING_COMBAT_EFFECTS = {
    ("K'Sante", "4", "tooltip"): "All Out grants bonus-armor penetration only during the transformation.",
    ("Talon", "1", "tooltip"): "Armor penetration changes the dash and cast speeds.",
    ("Tryndamere", "4", "invulnerability"): "Undying Rage prevents death in a duel while active.",
    ("Yasuo", "4", "armorPen"): "Last Breath grants bonus-armor penetration on critical strikes for 15 seconds.",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def object_nodes(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from object_nodes(child)
    elif isinstance(value, list):
        for child in value:
            yield from object_nodes(child)


def timing_issues(formulas, timing):
    issues = []
    for champion, model in timing.items():
        abilities = formulas.get(champion, {}).get("abilities", {})
        for variant in SPELL_SETS:
            for slot, spell in model.get(variant, {}).items():
                label = f"{champion} {variant} {slot}"
                if slot not in abilities:
                    issues.append(f"{label} has no ability formula")
                    continue
                components = abilities[slot].get("damage", [])
                names = {component.get("name") for component in components if not component.get("dropped")}
                for node in object_nodes(spell):
                    for field in ("parts", "markedParts"):
                        unknown = set(node.get(field, [])) - names
                        if unknown:
                            issues.append(f"{label} references unknown damage components {sorted(unknown)}")
                    if any(not isinstance(index, int) or index < 0 or index >= len(components)
                           for index in node.get("indices", [])):
                        issues.append(f"{label} has an invalid damage index")
                    for field in ("after", "lock", "spacing", "window", "every", "thirdAfter"):
                        value = node.get(field)
                        if value is not None and (not isinstance(value, (int, float))
                                                  or not math.isfinite(value) or value < 0):
                            issues.append(f"{label} has invalid {field} {value}")
        rider = model.get("empoweredAttack", {})
        passive = {component.get("name") for component in abilities.get("P", {}).get("damage", [])
                   if not component.get("dropped")}
        unknown = set(rider.get("parts", [])) - passive
        if unknown:
            issues.append(f"{champion} references unknown passive damage components {sorted(unknown)}")
    return issues


def cast_reference_issues(formulas, references):
    issues = []
    for champion, entry in references["champions"].items():
        abilities = formulas.get(champion, {}).get("abilities", {})
        for slot, profile in entry["slots"].items():
            label = f"{champion} timing reference {slot}"
            if slot == "P" or slot not in abilities:
                issues.append(f"{label} does not match an active ability")
            for key, value in profile.items():
                if key == "note":
                    continue
                if (key not in TIMING_FIELDS or type(value) not in (int, float)
                        or not math.isfinite(value) or value < 0):
                    issues.append(f"{label} has invalid {key} {value}")
            if max(profile.get("minCastS", 0), profile.get("minAlternateCastS", 0)) > profile.get("castS", 0):
                issues.append(f"{label} has a minimum cast longer than its base cast")
    for champion, groups in references.get("standardCasts", {}).items():
        abilities = formulas.get(champion, {}).get("abilities", {})
        seen = set()
        for category, slots in groups.items():
            if category not in STANDARD_CAST_CATEGORIES:
                issues.append(f"{champion} has unknown cast category {category}")
            for slot in slots:
                if slot not in abilities or slot == "P" or slot in seen:
                    issues.append(f"{champion} has invalid or duplicate standard cast slot {slot}")
                seen.add(slot)
    return issues


def check_alignment(formulas, engine, details, source):
    issues = []
    shipped = engine["formulas"]
    for name in sorted(set(formulas) | set(shipped)):
        if formulas.get(name) != shipped.get(name):
            issues.append(f"{name} has different compiled formulas in Python and the browser")
    for key, (filename, section) in SHARED_RULES.items():
        values = read(DATA / filename)
        if engine.get(key) != (values[section] if section else values):
            issues.append(f"Browser {key} differs from {filename}")

    source_by_slug = {record["slug"]: record for champion in source
                      for record in [champion, *champion.get("forms", [])]}
    for slug, champion in source_by_slug.items():
        page = details.get(slug, {})
        cards = {card["slot"]: card for card in page.get("abilities", [])}
        abilities = formulas.get(ability_page_kit_name(champion["name"]), {}).get("abilities", {})
        for source_card in champion["abilities"]:
            slot = source_card["slot"]
            card = cards.get(slot, {})
            formula = abilities.get(slot)
            label = f"{champion['name']} {SLOTS[slot]}"
            if not card or formula is None:
                issues.append(f"{label} is missing its ability card or formula")
                continue
            for field in ("text", "name", "damageTypes"):
                if card.get(field, []) != source_card.get(field, []):
                    issues.append(f"{label} has stale {field} on its ability card")
            cooldowns = formula.get("cooldowns") or source_card.get("cooldowns", [])
            expected = [f"{value:g}" if isinstance(value, (int, float)) else value for value in cooldowns]
            if card["cooldowns"] != expected:
                issues.append(f"{label} ability card cooldowns differ from the engine")
            text = source_card["text"]
            passive = PASSIVE_ARMOR_PEN.search(text)
            if passive:
                benefit = passive[1]
                rates = [float(pct) for pct in re.findall(r"(\d+(?:\.\d+)?)%", benefit)]
                from_stat = "crit" if "critical strike chance" in benefit.lower() else None
                expected_rate = rates[0] if len(rates) == 1 else rates
                if not rates or not any(steroid.get("stat") == "armorPen"
                                        and steroid.get("pct") == expected_rate
                                        and steroid.get("from") == from_stat
                                        and not steroid.get("durationS")
                                        for steroid in formula.get("steroids", [])):
                    issues.append(f"{label} passive armor penetration differs from the ability card")
            elif ARMOR_PEN_TEXT.search(text):
                has_effect = any(effect.get("kind") == "armorPen" for effect in formula.get("effects", []))
                if not has_effect and (champion["name"], slot, "tooltip") not in PENDING_COMBAT_EFFECTS:
                    issues.append(f"{label} has an unreviewed armor penetration rule")
    for name, record in formulas.items():
        for slot, ability in record.get("abilities", {}).items():
            for effect in ability.get("effects", []):
                kind = effect.get("kind")
                if (name, slot, kind) not in PENDING_COMBAT_EFFECTS:
                    issues.append(f"{name} {SLOTS[slot]} has an unreviewed combat effect {kind}")
    return (issues + timing_issues(formulas, engine.get("combatTiming", {}))
            + cast_reference_issues(formulas, read(DATA / CAST_REFERENCES)))


def timing_inventory(formulas, timing, details):
    card_text = {(ability_page_kit_name(champion["name"]), card["slot"]): card["text"]
                 for champion in details.values() for card in champion["abilities"]}
    references = read(DATA / CAST_REFERENCES)["champions"]
    rows = []
    for champion, record in sorted(formulas.items()):
        model = timing.get(champion, {})
        reference = references.get(champion, {})
        for slot, ability in sorted(record.get("abilities", {}).items()):
            profile = reference.get("slots", {}).get(slot, {})
            cast_timing = ability.get("castTiming", {})
            category = cast_timing.get("defaultCategory", "")
            variants = {key: model[key][slot] for key in SPELL_SETS if slot in model.get(key, {})}
            events = sorted({time for component in ability.get("damage", [])
                             for time in (component.get("hitTimesS") or [])})
            evidence = []
            if variants:
                evidence.append("shared timing rules")
            if events or any("fightHitDelayS" in comp for comp in ability.get("damage", [])):
                evidence.append("formula impact offsets")
            if slot in SCRIPTED_CASTS.get(champion, ""):
                evidence.append("champion-specific scheduler")
            if slot == "P":
                status = "trigger timing review" if ability.get("damage") else "no manual cast"
            elif evidence:
                status = "timing present, needs footage review"
            elif "castS" in profile:
                status = "cast reference found, impact timing pending"
            elif category:
                status = "standard cast estimate, impact timing pending"
            else:
                status = "needs timing source"
            notes = list(ability.get("unmodeled", []))
            for kind in ("damage", "defensive", "steroids"):
                notes.extend(component["unmodeled"] for component in ability.get(kind, [])
                             if component.get("unmodeled") and not component.get("dropped"))
            pending = [note for (name, pending_slot, _), note in PENDING_COMBAT_EFFECTS.items()
                       if name == champion and pending_slot == slot]
            rows.append({
                "champion": champion,
                "slot": SLOTS[slot],
                "ability": ability["name"],
                "status": status,
                "existing_source": ", ".join(evidence),
                "cast_reference_seconds": profile.get("castS", ""),
                "cast_reference_source": reference.get("source", "") if profile else "",
                "cast_estimate_seconds": cast_timing["castS"] if category else "",
                "cast_estimate_category": category,
                "other_timing_phases": ", ".join(
                    f"{key}={profile[key]:g}" for key in TIMING_FIELDS[1:] if key in profile),
                "cast_review_note": profile.get("note", ""),
                "component_impact_offsets_s": ", ".join(f"{time:g}" for time in events),
                "shared_timing_rules": json.dumps(variants, ensure_ascii=False) if variants else "",
                "mechanics_notes": " | ".join(str(note) for note in dict.fromkeys(notes)),
                "pending_combat_effects": " | ".join(pending),
                "ability_page_tooltip": card_text.get((champion, slot), ""),
            })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="write the timing inventory to this path")
    args = parser.parse_args()
    formulas = load_ability_formulas()
    engine, details = (read(WEB / name) for name in ("engine.json", "champion_details.json"))
    source = read(DATA / "champions_wr.json")
    issues = check_alignment(formulas, engine, details, source)
    rows = timing_inventory(formulas, engine["combatTiming"], details)
    if args.csv:
        with args.csv.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
    print(f"{len(source)} champions, {len(formulas)} engine kits, {len(rows)} ability slots")
    for status, count in sorted(Counter(row["status"] for row in rows).items()):
        print(f"{status}: {count}")
    for issue in issues:
        print(issue)
    for (name, slot, _), note in PENDING_COMBAT_EFFECTS.items():
        print(f"Pending combat effect for {name} {SLOTS[slot]}. {note}")
    print(f"{len(issues)} data alignment issues")
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
