"""Probe which champion rules actually affect the two simulator engines.

Run from the repository root with Node and TypeScript available:
    python -m scripts.audit_combat_usage --output ../battle-sim-audit
"""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import subprocess
import sys

from scripts.audit_ability_alignment import (
    PENDING_COMBAT_EFFECTS, SLOTS, WEB, check_alignment, read, timing_inventory,
)
from web import fight_engine as python_engine
from web.ability_data import DATA, ability_page_kit_name
from web.advisor.hardcc import hard_cc_abilities


ROOT = DATA.parent
FORMULAS = python_engine.FORMULAS
SCENARIOS = [
    {"level": 5, "items": [], "target": {"hp": 1078, "armor": 50, "mr": 45, "bonusHp": 0}},
    {
        "level": 15,
        "items": ["infinity-edge", "lich-bane", "warmogs-armor", "mercurys-treads"],
        "target": {"hp": 5200, "armor": 140, "mr": 100, "bonusHp": 2500},
    },
]
STATS = (
    "hp", "armor", "mr", "dr", "basicAttackDr", "targetAsSlow", "bonusMs", "as", "ad",
    "ap", "crit", "pctPen", "mana", "ultOnHit", "stasisSec", "ultimateInvulnS",
)
HWEI_SLOTS = {**{code: code[0] for code in ("QQ", "QW", "QE", "WQ", "WW", "WE", "EQ", "EW", "EE")}, "R": "R"}
CLAIM_MARKERS = {
    "damage": r"\b(?:deal(?:s|ing)?|inflicts?)\b[^.!?;]{0,240}\b(?:physical|magic|true)\s+damage\b",
    "defense": r"\b(?:shield|absorbs?|aborbs?|damage reduction|reduced damage|block(?:s|ing)?)\b",
    "healing": r"\b(?:heals?|healing|restores?[^.!?;]{0,65}health|vamp\w*)\b",
    "control": r"\b(?:stun\w*|root\w*|knock\w*|airborne|suppress\w*|fear\w*|taunt\w*|silenc\w*|slow\w*|pull\w*)\b",
    "state and timing": r"\b(?:re-?cast\w*|reset\w*|cooldown\w*|wind-up|channels?|charge\w*|detonat\w*|\d+(?:\.\d+)?\s+seconds?)\b",
    "conditional or stacked": r"\b(?:if|when|while|unless|stacks?|threshold|missing health|marked)\b",
    "temporary target protection": r"\b(?:untargetable|invulnerab\w*|cannot be killed|cannot die|immortality|revives?)\b",
    "movement or positioning": r"\b(?:movement speed|dash\w*|blinks?|terrain|distance|range|edge|center|centre|behind)\b",
    "stats or resource": r"\b(?:armor pen\w*|attack speed|critical (?:strike|rate|chance)|attack damage|ability power|mana|energy|fury|haste)\b",
}


def probes():
    cases = []

    def add(name, slot, kind, path, value, label="", scope="formulas", choice=""):
        cases.append({
            "id": len(cases), "champion": name, "slot": slot, "kind": kind, "label": label,
            "scope": scope, "path": path, "value": value, "choice": choice,
        })

    for name, kit in sorted(FORMULAS.items()):
        timing = python_engine.COMBAT_TIMING.get(name, {})
        for slot, ability in kit["abilities"].items():
            path = ["abilities", slot]
            for kind in ("damage", "steroids", "defensive", "effects"):
                for index, value in enumerate(ability.get(kind, [])):
                    if value.get("dropped"):
                        continue
                    location = [*path, kind, index]
                    label = f"{index + 1}. {value.get('name') or value.get('stat') or value.get('kind') or value.get('type')}"
                    quiet = {**value}
                    for field in ("base", "pct", "flat", "baseAdd", "minDamage"):
                        if field in quiet:
                            quiet[field] = 0
                    for field, scaling in (("ratios", "pct"), ("crossRatios", "pctPerStat")):
                        if field in quiet:
                            quiet[field] = [{**ratio, scaling: 0} for ratio in value[field]]
                    if kind == "effects":
                        quiet["durationS"] = 0
                    add(name, slot, kind, location, quiet, label)
                    for field in ("ratios", "crossRatios"):
                        for i, ratio in enumerate(value.get(field, [])):
                            scaling = "pct" if field == "ratios" else "pctPerStat"
                            varied = {**ratio, scaling: 0}
                            add(name, slot, field, [*location, field, i], varied,
                                f"{kind} {label} / {ratio.get('stat')} {i + 1}")
                    if kind == "damage":
                        for flag in (
                            "comboState", "recastIndex", "durationS", "hitsByCrit", "mortalWill", "gritScale",
                            "missingHealthAmp", "hitTimesS", "critAdBonus", "lowHealthMultiplier",
                            "critsWithAttack", "critMultiplier", "critScale", "fightHitDelayS", "oncePerFight",
                        ):
                            if flag in value:
                                modified = {key: part for key, part in value.items() if key != flag}
                                if flag == "hitTimesS":
                                    modified[flag] = [time + 0.4 for time in value[flag]]
                                add(name, slot, "damage rule", location,
                                    modified, f"{label} / {flag}")
            if any(ability["cooldowns"]):
                add(name, slot, "cooldowns", [*path, "cooldowns"],
                    [0 if not seconds else 120 for seconds in ability["cooldowns"]])
            if "castTiming" in ability:
                add(name, slot, "castTiming", path,
                    {key: value for key, value in ability.items() if key != "castTiming"})
            for field in ("spells", "alternateSpells", "scaledSpells"):
                if slot in timing.get(field, {}):
                    add(name, slot, f"timing.{field}", [field],
                        {key: value for key, value in timing[field].items() if key != slot},
                        scope="combatTiming")
            for field in (
                "recastChain", "recastMultiplier", "preferredAlt", "statefulCombo", "stackGated",
                "nextCastMultiplier", "tapCooldownRefundPct", "recastLockoutS", "empowerLimit",
                "isolatedMultiplier",
            ):
                if field in ability:
                    add(name, slot, "ability rule", path,
                        {key: value for key, value in ability.items() if key != field}, field)
        for index, mechanic in enumerate(kit.get("mechanics", [])):
            updated = [value for i, value in enumerate(kit["mechanics"]) if i != index]
            add(name, "kit", "mechanic", ["mechanics"], updated, mechanic["kind"])
        if "autoBonus" in kit:
            add(name, "kit", "mechanic", ["autoBonus"], {}, "autoBonus")
        if "empoweredAttack" in timing:
            add(name, "P", "timing.empoweredAttack", ["empoweredAttack"],
                {}, scope="combatTiming")
        if name in python_engine.KIT_AMPS:
            add(name, "kit", "kit damage modifier", ["amps"], [], scope="kitAmps")
        if "hwei" in kit:
            hwei = kit["hwei"]
            passive = hwei["passive"]
            add(name, "P", "Hwei passive", ["hwei", "passive"], {**passive, "base": [0, 0], "ap": 0})
            for code, letter in HWEI_SLOTS.items():
                slot = str("QWER".index(letter) + 1)
                spell = hwei["spells"][code]
                quiet = {**spell, "base": [0, 0, 0, 0], "ap": 0}
                for field in (
                    "targetMaxHp", "maxBase", "manaRestore", "shieldBase", "maxShieldBase", "tickBase",
                    "moveSpeed", "fearSeconds", "rootSeconds",
                ):
                    if isinstance(spell.get(field), list):
                        quiet[field] = [0] * len(spell[field])
                for field in ("maxAp", "shieldAp", "maxShieldAp", "tickAp", "moveSpeedAp"):
                    if field in spell:
                        quiet[field] = 0
                add(name, slot, "Hwei spell", ["hwei", "spells", code], quiet, code, choice=code)
                for field in ("moveSpeed", "fearSeconds", "rootSeconds", "slow", "slowPerStack"):
                    if field in spell:
                        value = spell[field]
                        add(name, slot, "Hwei condition", ["hwei", "spells", code, field],
                            [0] * len(value) if isinstance(value, list) else 0,
                            f"{code} / {field}", choice=code)
    return cases


def clean(value):
    """Keep enough precision to detect small ratios while ignoring float noise."""
    if isinstance(value, float):
        return round(value, 7)
    if isinstance(value, dict):
        return {key: clean(child) for key, child in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(child) for child in value]
    return value


def snapshot(name, slot, choice):
    output = defaultdict(list)
    for scenario in SCENARIOS:
        level, items, target = (scenario[field] for field in ("level", "items", "target"))
        stats = python_engine.resolve_stats(name, level, items, [])
        if not stats:
            raise ValueError(f"{name} did not resolve")
        clock = dict(stats, fightClock=True)
        if choice and choice != "R":
            clock["hweiChoices"] = {slot: choice}

        def attack(result):
            return (result["total"], result["nAutos"], result["byType"], result["bySlot"],
                    {key: cast["casts"] for key, cast in result["castLog"].items()})

        output["stats"].append([stats.get(key) for key in STATS])
        for window in (0.25, 0.6, 1.5, 4, 8, 24):
            result = python_engine.rotation(name, clock, target, window, level)
            output["default rotation"].append(attack(result))
        if slot in "1234" and name != "Hwei":
            force = dict(clock, comboOverride=[slot, "auto", slot, "auto", slot])
            for window in (0.6, 1.5, 8, 24):
                output["forced opener"].append(attack(python_engine.rotation(name, force, target, window, level)))
        output["duel opponent"].append(python_engine.champion_target(name, level, items))
        ref = python_engine.rotation(name, clock, target, 8, level)
        for who in ("self", "ally"):
            for kind in ("heal", "shield"):
                output[f"{who} {kind} helper"].append(python_engine.kit_heal(
                    name, clock, level, 8, who, ref["bySlot"], ref["total"], target, kind))
        if name == "Hwei":
            from web.hwei import timeline

            hwei = timeline(FORMULAS[name]["hwei"], clock, target, 8, level)
            output["Hwei timeline"].append({key: value for key, value in hwei.items() if key != "events"})
    return clean(output)


def python_results(cases):
    cache, results = {}, []
    books = {"formulas": FORMULAS, "combatTiming": python_engine.COMBAT_TIMING,
             "kitAmps": python_engine.KIT_AMPS}
    for count, case in enumerate(cases, 1):
        if count % 250 == 1:
            print(f"Python probe {count}/{len(cases)} ({case['champion']})", file=sys.stderr, flush=True)
        name, slot, choice = (case[field] for field in ("champion", "slot", "choice"))
        try:
            key = (name, slot, choice)
            if key not in cache:
                cache[key] = snapshot(*key)
            baseline = cache[key]
            target = books[case["scope"]][name]
            *parents, field = case["path"]
            for parent in parents:
                target = target[parent]
            original = target[field]
            target[field] = case["value"]
            try:
                modified = snapshot(*key)
            finally:
                target[field] = original
            results.append({"changed": [key for key, values in baseline.items() if values != modified[key]]})
        except (IndexError, KeyError, TypeError, ValueError, ZeroDivisionError, AttributeError) as error:
            results.append({"changed": [], "error": f"{type(error).__name__}: {error}"})
    return results


def outcome(result):
    if result.get("error"):
        return "probe error"
    return "observed" if result["changed"] else "no change observed"


def damage_declared(text):
    return bool(re.search(CLAIM_MARKERS["damage"], text, re.I))


def inventory(engine, details, results):
    by_slot = defaultdict(list)
    for row in results:
        by_slot[row["champion"], row["raw_slot"]].append(row)
    detail_lookup = {ability_page_kit_name(champ["name"]): (slug, champ) for slug, champ in details.items()}
    timing = timing_inventory(FORMULAS, engine["combatTiming"], details)
    for row in timing:
        name, slot = row["champion"], next(key for key, label in SLOTS.items() if label == row["slot"])
        slug, card = detail_lookup[ability_page_kit_name(name)]
        cc = hard_cc_abilities(card["abilities"], name)
        rule = FORMULAS[name]["abilities"][slot]
        evidence = by_slot[name, slot]
        row["ability_page_slug"] = slug
        row["ability_page_status"] = "page shows Shadow Assassin" if name == "Kayn" else "engine kit has an ability card"
        row["card_ability"] = next(ability["name"] for ability in card["abilities"] if ability["slot"] == slot)
        row["ability_page_tooltip"] = next(ability["text"] for ability in card["abilities"] if ability["slot"] == slot)
        row["tooltip_states_damage"] = damage_declared(row["ability_page_tooltip"])
        row["non_disabled_damage_components"] = sum(not part.get("dropped") for part in rule.get("damage", []))
        row["steroid_components"] = len(rule.get("steroids", []))
        row["defensive_components"] = len(rule.get("defensive", []))
        row["hard_cc_counted_in_duel_estimate"] = any(entry in (slot, rule["name"], row["ability"]) for entry in cc)
        for platform in ("python", "browser"):
            row[f"{platform}_changes"] = " | ".join(sorted({
                change for item in evidence for change in item[f"{platform}_changes"].split(" | ") if change
            }))
            row[f"{platform}_unchanged_probes"] = sum(item[platform] == "no change observed" for item in evidence)
            row[f"{platform}_probe_errors"] = sum(item[platform] == "probe error" for item in evidence)
        row["kit_level_probes"] = " | ".join(item["label"] or item["kind"] for item in by_slot[name, "kit"])
        yield row


def tooltip_claims(slots, probes):
    probes_by_slot = defaultdict(list)
    for probe in probes:
        probes_by_slot[probe["champion"], probe["slot"]].append(probe)
    for row in slots:
        text = row["ability_page_tooltip"]
        claims = re.split(
            r"(?<=[.!?;])\s+(?=[A-Z(])|\s+(?=(?:Passive|Active|Recast)\s*:)", text,
        )
        for index, claim in enumerate(claims, 1):
            signals = [kind for kind, pattern in CLAIM_MARKERS.items() if re.search(pattern, claim, re.I)]
            related = probes_by_slot[row["champion"], row["slot"]]
            yield {
                "champion": row["champion"], "slot": row["slot"], "ability": row["ability"],
                "claim_number": index, "ability_page_clause": claim,
                "mechanic_signals": " | ".join(signals),
                "slot_probe_ids": " ".join(str(entry["probe_id"]) for entry in related),
                "slot_documented_gaps": row["mechanics_notes"],
                "slot_pending_effects": row["pending_combat_effects"],
                "shared_form_tooltip": row["ability_page_status"] == "page shows Shadow Assassin",
            }


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--typescript", type=Path, default=ROOT / "web-next/node_modules/typescript")
    args = parser.parse_args()
    engine, details = (read(WEB / name) for name in ("engine.json", "champion_details.json"))
    issues = check_alignment(FORMULAS, engine, details, read(DATA / "champions_wr.json"))
    if issues:
        raise SystemExit("\n".join(issues))
    cases = probes()
    config = {"scenarios": SCENARIOS, "stats": STATS, "cases": cases}
    completed = subprocess.run(
        ["node", str(ROOT / "web-next/scripts/audit_combat_usage.cjs"), str(args.typescript.resolve())],
        cwd=ROOT, input=json.dumps(config), stdout=subprocess.PIPE, encoding="utf-8",
    )
    if completed.returncode:
        raise SystemExit(f"Browser audit exited with status {completed.returncode}")
    browser = json.loads(completed.stdout)
    python = python_results(cases)
    rows = []
    for case, py, js in zip(cases, python, browser, strict=True):
        rows.append({
            "probe_id": case["id"],
            "champion": case["champion"], "slot": SLOTS.get(case["slot"], "Kit"),
            "kind": case["kind"], "label": case["label"],
            "formula_path": ".".join(map(str, (case["scope"], *case["path"]))),
            "raw_slot": case["slot"],
            "python": outcome(py), "browser": outcome(js),
            "python_changes": " | ".join(py["changed"]), "browser_changes": " | ".join(js["changed"]),
            "python_error": py.get("error", ""), "browser_error": js.get("error", ""),
        })
    args.output.mkdir(parents=True, exist_ok=True)
    slots = list(inventory(engine, details, rows))
    write_csv(args.output / "abilities.csv", slots)
    write_csv(args.output / "engine-probes.csv", rows)
    claims = list(tooltip_claims(slots, rows))
    write_csv(args.output / "tooltip-claims.csv", claims)
    print(f"{len(details)} public kits, {len(FORMULAS)} engine kits, {len(slots)} ability slots")
    print(f"{len(rows)} mutation probes in each engine")
    print(f"{len(claims)} tooltip clauses linked to their slot-level probes")
    for mode in ("python", "browser"):
        print(mode, dict(Counter(row[mode] for row in rows)))
    print(f"{len(PENDING_COMBAT_EFFECTS)} flagged combat effects from the alignment audit")


if __name__ == "__main__":
    main()
