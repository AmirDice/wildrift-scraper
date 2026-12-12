"""Shared ability formula compilation for the website and both fight engines."""

from copy import deepcopy
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
SHADOW_ASSASSIN = "Kayn (Shadow Assassin)"
SCRIPTED_CASTS = {
    "Akali": "1234", "Darius": "124", "Diana": "1234", "Ekko": "1234",
    "Hwei": "1234", "Katarina": "1234", "Norra": "1234", "Wukong": "1234",
}
STANDARD_CAST_CATEGORIES = ("skillshot", "area", "targeted", "ally")


def ability_page_kit_name(champion: str) -> str:
    """Kayn's main ability card shows the Shadow Assassin tab."""
    return SHADOW_ASSASSIN if champion == "Kayn" else champion


def _load(name: str):
    path = DATA / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def apply_cooldown_corrections(formulas: dict) -> int:
    """Fold data/ability_cooldown_corrections.json into the formulas.

    The scrape got Kayn's cooldowns wrong in both forms, and wrong in
    DIFFERENT ways -- it produced two distinct sets where the game has one.
    Owner-verified values live in the overlay so a re-extraction cannot quietly
    put the wrong numbers back.
    """
    path = DATA / "ability_cooldown_corrections.json"
    if not path.exists():
        return 0
    overlay = json.loads(path.read_text(encoding="utf-8"))
    applied = 0
    for name, entry in (overlay.get("champions") or {}).items():
        record = formulas.get(name)
        if not record:
            continue
        for slot, fix in (entry.get("abilities") or {}).items():
            ability = (record.get("abilities") or {}).get(slot)
            if not ability or "cooldowns" not in fix:
                continue
            ability["cooldowns"] = [float(v) for v in fix["cooldowns"]]
            applied += 1
    return applied


def apply_auto_replacement(formulas: dict) -> int:
    """Fold data/auto_replacement.json into the formulas.

    Marks the per-auto components that REPLACE the basic attack rather than
    adding to it, and corrects one extracted ratio. See that file for the
    per-champion reasoning; the short version is that the engine was charging a
    normal 100% AD auto AND the kit's per-auto component on top, which on a
    champion whose passive IS the attack is a phantom extra swing every time.
    """
    path = DATA / "auto_replacement.json"
    if not path.exists():
        return 0
    overlay = json.loads(path.read_text(encoding="utf-8"))
    applied = 0
    for name, entry in (overlay.get("champions") or {}).items():
        record = formulas.get(name)
        if not record:
            continue
        # Champion-level: a fabricated mechanic to remove, and the auto-damage
        # model for a kit whose crit CHANCE is a damage stat (Ashe).
        drop = set(entry.get("dropMechanics") or [])
        if drop:
            record["mechanics"] = [m for m in (record.get("mechanics") or [])
                                   if m.get("kind") not in drop]
            applied += 1
        for mech in entry.get("addMechanics") or []:
            # Never duplicate a kind the extraction already produced: the
            # engines key mechanics by kind and the last one silently wins.
            if any(m.get("kind") == mech.get("kind")
                   for m in record.get("mechanics") or []):
                continue
            record.setdefault("mechanics", []).append(mech)
            applied += 1
        if entry.get("autoBonus"):
            record["autoBonus"] = entry["autoBonus"]
            applied += 1
        for slot, fix in (entry.get("abilities") or {}).items():
            ability = (record.get("abilities") or {}).get(slot)
            if not ability:
                continue
            if fix.get("empowerLimit") is not None:
                ability["empowerLimit"] = fix["empowerLimit"]
                applied += 1
            for comp in ability.get("damage") or []:
                spec = (fix.get("components") or {}).get(comp.get("name"))
                if not spec:
                    continue
                if "replacesAuto" in spec:
                    comp["replacesAuto"] = bool(spec["replacesAuto"])
                if spec.get("critVariantOf"):
                    comp["critVariantOf"] = spec["critVariantOf"]
                    # The crit variant is flagged alt by extraction, which keeps
                    # it out of the normal per-auto sum. It is consumed through
                    # its partner instead, so the flag stays.
                if spec.get("dropComponent"):
                    comp["dropped"] = True
                if spec.get("unsetAlt"):
                    # Reviving exactly one component of an ability whose
                    # components were ALL flagged alt, and which therefore
                    # scored zero. The rest stay alt so nothing doubles up.
                    comp.pop("alt", None)
                if spec.get("baseOverride") is not None:
                    comp["base"] = spec["baseOverride"]
                if spec.get("hitsOverride") is not None:
                    comp["hits"] = spec["hitsOverride"]
                if spec.get("ratioOverride") is not None:
                    for ratio in comp.get("ratios") or []:
                        # A list is a per-rank sequence, the shape every other
                        # rank-scaling ratio in the data already uses.
                        ratio["pct"] = spec["ratioOverride"]
                applied += 1
    return applied


def apply_formula_corrections(formulas: dict) -> int:
    """Fold data/formula_corrections.json into the formulas.

    Reviewed fixes to the LLM-estimated `knowledge` and `mechanics` blocks:
    wrong resource types (Graves flagged manaless while paying 65-80 per Q),
    and asEfficiency values stuck at the 0.2 caster floor on kits whose
    abilities explicitly count attacks (Twisted Fate, Nilah, Kennen). The
    advisor and the fight engine fold in the same file at load.
    """
    path = DATA / "formula_corrections.json"
    if not path.exists():
        return 0
    overlay = json.loads(path.read_text(encoding="utf-8"))
    applied = 0
    for name, entry in (overlay.get("champions") or {}).items():
        rec = formulas.get(name)
        if not rec:
            continue
        know = rec.setdefault("knowledge", {})
        for key, value in (entry.get("knowledge") or {}).items():
            know[key] = value
            applied += 1
        drop = set(entry.get("removeMechanics") or [])
        if drop:
            kept = [m for m in rec.get("mechanics") or [] if m.get("kind") not in drop]
            applied += len(rec.get("mechanics") or []) - len(kept)
            rec["mechanics"] = kept
        for mechanic in entry.get("addMechanics") or []:
            if not any(m.get("kind") == mechanic.get("kind")
                       for m in rec.get("mechanics") or []):
                rec.setdefault("mechanics", []).append(mechanic)
                applied += 1
        for kind, updates in (entry.get("mechanicUpdates") or {}).items():
            for mechanic in rec.get("mechanics") or []:
                if mechanic.get("kind") == kind:
                    mechanic.update(updates)
                    applied += 1
        for slot, notes in (entry.get("resolvedUnmodeled") or {}).items():
            ability = (rec.get("abilities") or {}).get(slot)
            if ability and notes:
                before = list(ability.get("unmodeled") or [])
                ability["unmodeled"] = [n for n in before if n not in notes]
                applied += len(before) - len(ability["unmodeled"])
        # Per-slot ability overrides: `damage` replaces the slot's damage list
        # wholesale. Added for Camille's Q, whose scraped text was missing the
        # recast sentence and with it the 40% true-damage conversion.
        for slot, patch in (entry.get("abilities") or {}).items():
            ability = (rec.get("abilities") or {}).get(slot)
            if ability is not None and "damage" in patch:
                ability["damage"] = patch["damage"]
                applied += 1
            if ability is not None and "empowerLimit" in patch:
                ability["empowerLimit"] = patch["empowerLimit"]
                applied += 1
            if ability is not None and "recastChain" in patch:
                ability["recastChain"] = bool(patch["recastChain"])
                applied += 1
            if ability is not None and "recastLockoutS" in patch:
                ability["recastLockoutS"] = patch["recastLockoutS"]
                applied += 1
            if ability is not None and "recastMultiplier" in patch:
                ability["recastMultiplier"] = patch["recastMultiplier"]
                applied += 1
            if ability is not None and "isolatedMultiplier" in patch:
                ability["isolatedMultiplier"] = patch["isolatedMultiplier"]
                applied += 1
            if ability is not None and "nextCastMultiplier" in patch:
                ability["nextCastMultiplier"] = patch["nextCastMultiplier"]
                applied += 1
            if ability is not None and "preferredAlt" in patch:
                ability["preferredAlt"] = patch["preferredAlt"]
                applied += 1
            if ability is not None and "stackGated" in patch:
                ability["stackGated"] = bool(patch["stackGated"])
                applied += 1
            if ability is not None and "statefulCombo" in patch:
                ability["statefulCombo"] = bool(patch["statefulCombo"])
                applied += 1
            if ability is not None and "tapCooldownRefundPct" in patch:
                ability["tapCooldownRefundPct"] = patch["tapCooldownRefundPct"]
                applied += 1
            if ability is not None and "steroids" in patch:
                ability["steroids"] = patch["steroids"]
                applied += 1
            if ability is not None and "defensive" in patch:
                # Heals and shields, replaced wholesale like steroids. Added
                # for Kai'Sa R, whose extraction kept the 7.3 shield's AD
                # ratio only as a note (2026-12-06).
                ability["defensive"] = patch["defensive"]
                applied += 1
            if ability is not None:
                for component in ability.get("damage") or []:
                    fix = (patch.get("components") or {}).get(component.get("name"))
                    if not fix:
                        continue
                    if "ratios" in fix:
                        component["ratios"] = fix["ratios"]
                    # Per-rank base from the game client's ability table (2026-12-07).
                    if "base" in fix:
                        component["base"] = fix["base"]
                    if "crossRatios" in fix:
                        component["crossRatios"] = fix["crossRatios"]
                    for key in ("baseAdd", "hits", "when", "recastIndex", "hitTimesS",
                                "empowerLimit", "mortalWill", "gritScale", "missingHealthAmp", "dropped", "oncePerFight",
                                "comboState", "preferredAlt", "critsWithAttack", "unmodeled"):
                        if key in fix:
                            component[key] = fix[key]
                    # Crit shapes 7.3 introduced. They live here rather than in
                    # ability_formulas.json so a re-extraction cannot drop them.
                    if "critScale" in fix:
                        component["critScale"] = fix["critScale"]
                    if "critAdBonus" in fix:
                        component["critAdBonus"] = fix["critAdBonus"]
                    if fix.get("unsetAlt"):
                        component.pop("alt", None)
                    applied += 1
                for component in patch.get("appendDamage") or []:
                    damage = ability.setdefault("damage", [])
                    if not any(existing.get("name") == component.get("name") for existing in damage):
                        damage.append(component)
                        applied += 1
    return applied


def _apply_recovered_conditions(formulas: dict) -> int:
    """Fold data/ability_conditions.json into the formulas.

    Recovered conditions are written into the fields the engines already read
    -- durationS on a steroid, n on an everyNHit mechanic -- so nothing in
    either simulation changes. The extractor recorded that these effects were
    conditional and then dropped the numbers; this puts them back.
    """
    path = DATA / "ability_conditions.json"
    if not path.exists():
        return 0
    overlay = json.loads(path.read_text(encoding="utf-8"))
    applied = 0
    for name, entries in (overlay.get("durations") or {}).items():
        rec = formulas.get(name)
        if not rec:
            continue
        for key, value in entries.items():
            slot, _, idx = key.partition(":")
            steroids = ((rec.get("abilities") or {}).get(slot) or {}).get("steroids") or []
            if idx.isdigit() and int(idx) < len(steroids):
                steroids[int(idx)]["durationS"] = value["seconds"]
                applied += 1
    for name, entry in (overlay.get("everyN") or {}).items():
        for mech in (formulas.get(name) or {}).get("mechanics") or []:
            if mech.get("kind") == "everyNHit":
                mech["n"] = entry["n"]
                applied += 1
    return applied


def _apply_cast_times(formulas: dict) -> None:
    references = _load("ability_cast_times.json")
    for name, entry in references.get("champions", {}).items():
        abilities = formulas.get(name, {}).get("abilities", {})
        for slot, profile in entry["slots"].items():
            if slot not in abilities or "castS" not in profile:
                continue
            lock = max(profile["castS"], profile.get("channelS", 0), profile.get("maxChannelS", 0))
            impact = max(lock, profile.get("activationToReleaseS", 0), profile.get("activationToEffectS", 0))
            abilities[slot]["castTiming"] = {
                "castS": profile["castS"], "lockS": lock, "impactS": impact,
                **{field: profile[field] for field in ("minCastS", "minAlternateCastS", "castReductionSPerBonusAs")
                   if field in profile},
            }

    estimate = references.get("standardCastEstimateS")
    if estimate is None:
        return
    schedules = _load("combat_timing.json")
    for name, groups in references.get("standardCasts", {}).items():
        abilities = formulas.get(name, {}).get("abilities", {})
        authored = schedules.get(name, {})
        for category in STANDARD_CAST_CATEGORIES:
            for slot in groups.get(category, ""):
                if slot not in abilities:
                    continue
                ability = abilities[slot]
                if "castTiming" in ability:
                    if category == "ally":
                        ability["castTiming"]["allyCast"] = True
                    continue
                if (slot in SCRIPTED_CASTS.get(name, "")
                        or any(slot in authored.get(kind, {}) for kind in ("spells", "alternateSpells", "scaledSpells"))):
                    continue
                ability["castTiming"] = {
                    "castS": estimate, "lockS": estimate, "impactS": estimate, "defaultCategory": category,
                    **({"allyCast": True} if category == "ally" else {}),
                }


def load_ability_formulas(combos: dict | None = None) -> dict:
    """Load scraped values, client corrections, mechanics, and authored openers."""
    formulas = _load("ability_formulas.json")
    _apply_recovered_conditions(formulas)
    apply_cooldown_corrections(formulas)
    apply_auto_replacement(formulas)
    apply_formula_corrections(formulas)
    # The feed stores blue Kayn's numeric kit on its base record. Keep the two
    # records independent, since form-specific rules and openers can differ.
    if "Kayn" in formulas and SHADOW_ASSASSIN not in formulas:
        shadow = {SHADOW_ASSASSIN: deepcopy(formulas["Kayn"])}
        apply_cooldown_corrections(shadow)
        apply_formula_corrections(shadow)
        formulas.update(shadow)
        for ability in formulas["Kayn"]["abilities"].values():
            ability["name"] = ability["name"].removesuffix(": Shadow Assassin")
    if combos is None:
        combos = _load("champion_combos.json").get("champions", {})
    for name, entry in combos.items():
        if name in formulas and entry.get("combo"):
            formulas[name]["combo"] = entry["combo"]
    if SHADOW_ASSASSIN in formulas and SHADOW_ASSASSIN not in combos and combos.get("Kayn", {}).get("combo"):
        formulas[SHADOW_ASSASSIN]["combo"] = list(combos["Kayn"]["combo"])
    _apply_cast_times(formulas)
    return formulas
