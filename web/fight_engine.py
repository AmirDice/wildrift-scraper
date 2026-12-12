"""Deterministic Wild Rift fight engine — generalized from the Graves PoC.

Given a champion, level, items and runes, simulates a rotation over a fight
window (abilities on cooldown + autos at attack speed, with penetration, crit,
spellblade, on-hits, procs and amps) against reference targets, and computes:

    burst3   damage in a 3s all-in vs a squishy
    dps8     sustained damage per second over 8s vs a bruiser
    ttk      seconds to kill the squishy (rotation solved iteratively)
    ehp      effective HP vs mixed damage (incl. lifeline shields and DR)
    sustain  self-healing over the 8s window (vamp etc.)
    score    variant-weighted fight value: kill fast AND live to kill more

Data in:  data/ability_formulas.json   (LLM-extracted, number-grounded)
          data/item_engine.json (+ overrides), data/items.json (stats)
          data/rune_effects.json, data/champions_wr.json (base stats)

No LLM at runtime — pure math on transcribed numbers.

    python -m web.fight_engine            # demo: score the generated builds
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from web.attack_patterns import (
    akali_actions, darius_hemorrhage, diana_actions, periodic_hits, resonance_procs, shunpo_times, spellblade_procs_on_hits,
    wukong_actions, yi_strikes,
)
from web.hwei import timeline as hwei_timeline

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str):
    p = ROOT / "data" / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _with_forms(champs: list[dict]) -> dict:
    """Champions by name, plus each transform form as a champion of its own.

    A form ("Kayn (Rhaast)") is a different kit on the same base stats, so it
    simulates as a separate champion. Keeping it nested inside the parent in
    champions_wr.json means the roster stays 141 -- only code that asks for
    forms sees them."""
    out = {}
    for c in champs:
        out[c["name"]] = c
        for form in c.get("forms") or []:
            out[form["name"]] = form
    return out


def _apply_stat_overrides(champs: dict) -> int:
    """Fold data/champion_stat_overrides.json into the champion base stats.

    Owner-verified values read from the game, applied by
    scripts/export_engine_data.py since they were added and by this engine
    never: there was no reference to the file here at all. Four champions
    carry one -- Pantheon, Lucian, and BOTH Kayn forms -- so the advisor has
    been simulating them on the scraped stats while the site used the
    corrected ones. Kayn's AD per level is 3.0 in the scrape and 4.0 in the
    override, which is 14 attack damage at level 15.

    Found by extending engine_parity to the damage path and adding a Kayn case:
    `bonusAd` matched and `ad` did not, because only the former was in FIELDS.
    """
    path = ROOT / "data" / "champion_stat_overrides.json"
    if not path.exists():
        return 0
    overlay = json.loads(path.read_text(encoding="utf-8"))
    applied = 0
    for name, override in (overlay.get("champions") or {}).items():
        champ = champs.get(name)
        if not champ:
            continue
        for stat, values in (override.get("baseStats") or {}).items():
            champ.setdefault("baseStats", {})[stat] = {
                k: v for k, v in values.items() if k in {"base", "perLevel", "lvl15"}
            }
            applied += 1
        if override.get("statRules"):
            champ["statRules"] = override["statRules"]
    return applied


CHAMPS = _with_forms(_load("champions_wr.json"))
# Applied AFTER the forms are split out, so an override keyed on a form name
# ("Kayn (Rhaast)") lands on that form and not on the base champion.
_apply_stat_overrides(CHAMPS)
FORMULAS = _load("ability_formulas.json")


def _apply_recovered_conditions(formulas: dict) -> int:
    """Fold data/ability_conditions.json into the formulas.

    Recovered conditions are written into the fields the engines already read
    -- durationS on a steroid, n on an everyNHit mechanic -- so nothing in
    either simulation changes. The extractor recorded that these effects were
    conditional and then dropped the numbers; this puts them back.
    """
    path = ROOT / "data" / "ability_conditions.json"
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


def _apply_cooldown_corrections(formulas: dict) -> int:
    """Fold data/ability_cooldown_corrections.json into the formulas.

    The overlay's own note says it is applied "by scripts/export_engine_data.py
    AND web/fight_engine.py". It was not: this engine had no reference to the
    file at all, so the owner-verified Kayn cooldowns read from the game on
    2026-07-29 reached the site bundle and never reached the advisor. The
    advisor was still running the pre-correction scrape, which is SHORTER
    across both forms -- Reaping Slash 3s against the real 5s at rank 3 -- so
    it credited Kayn four casts in an eight-second fight where the game allows
    three, and over-rated every Kayn build accordingly.

    Found by extending engine_parity to the damage path: the two engines
    disagreed by 8.5% on Kayn and by nothing at all on everyone else.
    """
    path = ROOT / "data" / "ability_cooldown_corrections.json"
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


def _apply_auto_replacement(formulas: dict) -> int:
    """Fold data/auto_replacement.json into the formulas.

    Marks the per-auto components that REPLACE the basic attack rather than
    adding to it, and corrects one extracted ratio. See that file for the
    per-champion reasoning; the short version is that the engine was charging a
    normal 100% AD auto AND the kit's per-auto component on top, which on a
    champion whose passive IS the attack is a phantom extra swing every time.
    """
    path = ROOT / "data" / "auto_replacement.json"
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


def _apply_formula_corrections(formulas: dict) -> int:
    """Fold data/formula_corrections.json into the formulas.

    Reviewed fixes to the LLM-estimated `knowledge` and `mechanics` blocks
    (wrong resource types, asEfficiency stuck at the caster floor for kits
    whose abilities count attacks). asEfficiency multiplies straight into
    attack speed below, so a wrong value here distorts every simulation.
    """
    path = ROOT / "data" / "formula_corrections.json"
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
                                "comboState", "preferredAlt", "critsWithAttack"):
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


_apply_recovered_conditions(FORMULAS)
# Before the formula corrections, matching the exporter's order.
_apply_cooldown_corrections(FORMULAS)
_apply_auto_replacement(FORMULAS)
_apply_formula_corrections(FORMULAS)
# The data feed has a named Rhaast form but stores Shadow Assassin as Kayn's
# base record.  The advisor uses an explicit form label so the final answer can
# say which transformation was measured; expose that label to the simulator as
# the same base/Shadow kit instead of raising KeyError halfway through a
# tournament.
if "Kayn" in CHAMPS:
    CHAMPS.setdefault("Kayn (Shadow Assassin)", CHAMPS["Kayn"])
if "Kayn" in FORMULAS:
    FORMULAS.setdefault("Kayn (Shadow Assassin)", FORMULAS["Kayn"])
# Combos are overlaid from champion_combos.json, the same source the exported
# engine.json uses, so the Python and browser engines open with the same
# sequence. The extraction's own combo answers a different question ("standard
# burst" rather than "highest damage") and is rewritten on every re-extraction.
for _name, _entry in ((_load("champion_combos.json") or {}).get("champions") or {}).items():
    if _name in FORMULAS and _entry.get("combo"):
        FORMULAS[_name]["combo"] = _entry["combo"]
ITEMS = {i["slug"]: i for i in _load("items.json")}
# Recipe data is optional because the current item scrape carries completed
# item stats but not Riot's shop graph.  When a refreshed scrape supplies
# `components`/`from` fields, or data/item_recipes.json is populated, every
# consumer can use the same recipe source without changing the fight math.
ITEM_RECIPES = _load("item_recipes.json") or {}
# The complete build paths (every item, crawled from wildriftguides.com by
# scripts/fetch_item_recipes.py, 2026-12-04). Preferred over the patch-note
# file above, which only holds the paths 7.3's notes happened to print.
ITEM_BUILD_PATHS = (_load("item_build_paths.json") or {}).get("items") or {}


def item_components(slug: str) -> list[str]:
    """Return the known recipe components for one item, if available.

    An empty list means “recipe data unavailable”, not “the item has no
    components”.  Keeping that distinction prevents the engine from inventing
    a shopping path from incomplete item stats.
    """
    item = ITEMS.get(slug) or {}
    raw = item.get("components") or item.get("from") or item.get("recipe")
    if raw is None and (ITEM_BUILD_PATHS.get(slug) or {}).get("from"):
        # Component NAMES, as every consumer of this function expects.
        raw = [(ITEM_BUILD_PATHS.get(c) or {}).get("name") or c for c in ITEM_BUILD_PATHS[slug]["from"]]
    if raw is None:
        raw = ITEM_RECIPES.get(slug)
    if isinstance(raw, dict):
        raw = raw.get("components") or raw.get("from") or raw.get("items")
    if not isinstance(raw, list):
        return []
    return [str(component) for component in raw if isinstance(component, str)]
ENGINE_FX = _load("item_engine.json")
for slug, fx in _load("item_engine_overrides.json").items():
    if isinstance(fx, dict):
        ENGINE_FX.setdefault(slug, {}).update({k: v for k, v in fx.items() if not k.startswith("_")})
KIT_AMPS = (_load("kit_amps.json") or {}).get("champions", {})
# Who a kit heal lands on, per champion and slot: "self", "ally" or "both".
# Everything the engine used to do assumed "ally", which is right for an
# enchanter and wrong for every bruiser who sustains through his own kit.
HEAL_TARGETS = (_load("heal_targets.json") or {}).get("champions", {})
# How hurt a champion is when a missing-health heal lands. Healing off missing
# health is worth nothing at full health and everything at death's door; this is
# the one number in the heal model that the tooltips cannot supply.
MISSING_HP_IN_FIGHT = 0.4


def heal_target(name: str, slot: str) -> str:
    """Hand-verified; anything unlisted keeps the historical ally-facing read."""
    return (HEAL_TARGETS.get(name) or {}).get(slot, "ally")


def kit_heal(name: str, st: dict, level: int, window: float, audience: str,
             dmg_by_slot: dict | None = None, dmg_total: float = 0.0,
             foe: dict | None = None, kind_filter: str | None = None) -> float:
    """Healing and shielding this kit produces for `audience` over a fight.

    Shared by the ally-value model and the champion's own sustain so the two
    read the same components and cannot disagree about what a kit does."""
    if name == "Hwei" and FORMULAS.get(name, {}).get("hwei"):
        result = hwei_timeline(FORMULAS[name]["hwei"], st, {"hp": (foe or {}).get("hp", 2600)}, window, level)
        return result["shield" if audience == "self" else "allyShield"] * (1 + st["healShieldAmp"])
    f = (FORMULAS.get(name, {}) or {}).get("abilities", {}) or {}
    amp = 1 + st["healShieldAmp"]
    haste_m = 100 / (100 + st["haste"])
    total = 0.0
    for slot, ab in f.items():
        target = heal_target(name, slot)
        if target != "both" and target != audience:
            continue
        comps = [c for c in (ab.get("defensive") or [])
                 if not c.get("alt") and c.get("kind") in ("heal", "shield")
                 and (kind_filter is None or c.get("kind") == kind_filter)]
        if not comps:
            continue
        cds = ab.get("cooldowns") or []
        cd = ((_rank_val(cds, 3) if cds else 8.0)
              * 100 / (100 + _slot_haste(st, slot)))
        casts = 1 if slot == "4" else max(1, casts_in_window(window, cd))
        for c in comps:
            v = _scale_val(c.get("base"), 3, level)
            for r in c.get("ratios") or []:
                pct = _scale_val(r.get("pct", 0), 3, level) / 100.0
                stat = r.get("stat")
                if stat == "damageDealt":
                    # Heals for a share of what THIS ability dealt in the
                    # simulated fight -- derived, not assumed. Deliberately the
                    # ability's own damage and not the champion's total: reading
                    # Warwick's passive percentage against everything he does
                    # gave him 4,759 healing over 8 seconds, more than his health
                    # bar. On-hit passives are not tracked per slot, so they
                    # contribute nothing here rather than something invented.
                    src = (dmg_by_slot or {}).get(slot, 0.0)
                elif stat == "ownMissingHp":
                    # Darius heals off MISSING health, which only exists once he
                    # has been hurt. MISSING_HP_IN_FIGHT is the one assumption
                    # here: a champion mid-fight, not one at full health.
                    src = st["hp"] * MISSING_HP_IN_FIGHT
                else:
                    # Nine components across eight champions used a stat this
                    # map did not carry, so they were silently worth their flat
                    # base and nothing more. targetMaxHp/targetMissingHp need a
                    # target, which callers that have one now pass.
                    # NOT resolved, on purpose: Yasuo's critChance, which reads
                    # "(+100% Critical Rate)" -- a multiplier on the shield, not
                    # an additive ratio the schema can express.
                    _t_hp = float((foe or {}).get("hp", 0.0) or 0.0)
                    src = {"ap": st["ap"], "ad": st["ad"], "bonusAd": st["bonusAd"],
                           "ownMaxHp": st["hp"], "ownBonusHp": st["bonusHp"],
                           "bonusHp": st["bonusHp"],
                           "missingHp": st["hp"] * MISSING_HP_IN_FIGHT,
                           "armor": st["armor"], "mr": st["mr"],
                           "targetMaxHp": _t_hp,
                           "targetMissingHp": _t_hp * MISSING_HP_IN_FIGHT,
                           }.get(stat, 0.0)
                v += pct * src
            if c.get("when") == "dot total" and c.get("durationS"):
                v *= float(c["durationS"])
            total += v * casts
    return total * amp


def _ally_trigger_events(name: str, st: dict, level: int,
                         window: float = 8.0) -> int:
    """Real ally heal/shield casts that can trigger support-item passives."""
    events = 0
    for slot, ab in ((FORMULAS.get(name, {}) or {}).get("abilities", {}) or {}).items():
        target = heal_target(name, slot)
        if target not in ("ally", "both"):
            continue
        if not any(not c.get("alt") and c.get("kind") in ("heal", "shield")
                   for c in (ab.get("defensive") or [])):
            continue
        cds = ab.get("cooldowns") or []
        cd = ((_rank_val(cds, 3) if cds else 8.0)
              * 100 / (100 + _slot_haste(st, slot)))
        events += 1 if slot == "4" else max(1, casts_in_window(window, cd))
    return events
# Ultimates that hit an area. Only Axiom Arcanist cares: it amplifies an ult by
# 10%, or by 5% when the damage is AoE.
AOE_ULTS = set((_load("ult_shape.json") or {}).get("aoeUlts", []))
ABILITY_AOE = (_load("ability_aoe.json") or {}).get("champions", {})

_BUILD_RELEVANT_MECHANIC = re.compile(
    r"damage|critical|crit\b|attack speed|armor|magic resist|penetration|"
    r"on[- ]hit|max(?:imum)? health|current health|missing health|execute|"
    r"cooldown|recast|additional hit|strikes?\b|stack", re.I)
_PVE_ONLY_MECHANIC = re.compile(r"\b(?:minions?|monsters?|structures?|turrets?)\b", re.I)
_MODELED_NOTE = re.compile(r"\bmodel(?:l)?ed (?:as|by|with)|use one .+ action", re.I)


def champion_mechanics_coverage(name: str) -> dict:
    """Disclose unresolved kit mechanics that can bias build comparison.

    Formula extraction keeps unsupported clauses in ``unmodeled``.  A simulator
    must never turn their absence into fake certainty, especially when comparing
    AP, crit and on-hit paths.  PvE-only clauses do not affect champion fights;
    explicit notes explaining an existing model are not gaps.
    """
    record = FORMULAS.get(name) or {}
    abilities = record.get("abilities") or {}
    relevant: list[dict] = []
    other = 0
    for slot, ability in abilities.items():
        for raw in ability.get("unmodeled") or []:
            note = str(raw).strip()
            if (not note or _MODELED_NOTE.search(note)
                    or (_PVE_ONLY_MECHANIC.search(note)
                        and not re.search(r"champion|target", note, re.I))):
                other += 1
                continue
            if _BUILD_RELEVANT_MECHANIC.search(note):
                relevant.append({"slot": str(slot),
                                 "ability": ability.get("name", str(slot)),
                                 "limitation": note[:360]})
            else:
                other += 1
    return {
        "status": "complete-for-build-comparison" if not relevant else "partial",
        "engineAuthoritative": not relevant,
        "modeledAbilities": len(abilities),
        "buildRelevantGapCount": len(relevant),
        "buildRelevantGaps": relevant[:12],
        "additionalUtilityOrPvEGaps": other + max(0, len(relevant) - 12),
        "policy": ("Do not use an engine score to eliminate a path whose defining "
                   "mechanic appears in buildRelevantGaps." if relevant else
                   "No unresolved build-relevant mechanic is recorded."),
    }


def ability_aoe_rule(name: str, slot: str, component: str) -> dict:
    """Target allocation for one ability damage component.

    Hand-curated component rules win. Other AoE-tagged ultimates use the
    conservative common shape: the same ult component may hit the two nearby
    enemies in the 1v3. Basic abilities stay single-target until curated.
    """
    rule = (((ABILITY_AOE.get(name) or {}).get(str(slot)) or {}).get(component))
    if rule is not None:
        return rule
    if str(slot) == "4" and name in AOE_ULTS:
        return {"primaryPct": 100, "secondaryPct": 100,
                "maxSecondaryTargets": 2}
    return {"primaryPct": 100, "secondaryPct": 0,
            "maxSecondaryTargets": 0}
RUNE_FX = _load("rune_effects.json")
RUNE_ENGINE = _load("rune_engine.json")  # LLM-extracted, used when not hand-curated
RUNE_COVERAGE = _load("rune_engine_coverage.json") or {}


def rune_mechanics_coverage(rune_names: list[str] | None) -> dict:
    """Disclose rune effects that the synthetic fight cannot fully observe.

    A partial rune is numerically useful, but it cannot support a deterministic
    engine-over-model verdict because its missing condition may be the reason a
    player selected it.  Explicitly excluded runes are safe: their effects do
    not occur in the engine's no-prior-takedown champion-fight contract.
    """
    partial = RUNE_COVERAGE.get("partial") or {}
    excluded = RUNE_COVERAGE.get("excluded") or {}
    ks = RUNE_FX.get("keystones", {})
    mn = RUNE_FX.get("minors", {})
    rows: list[dict] = []
    for name in dict.fromkeys(str(x) for x in (rune_names or []) if x):
        if name in excluded:
            rows.append({"rune": name, "status": "excluded",
                         "severity": "informational",
                         "limitation": str(excluded[name])})
            continue
        if name in partial:
            rows.append({"rune": name, "status": "partial",
                         "severity": "major",
                         "limitation": str(partial[name])})
            continue
        record = ks.get(name) or mn.get(name) or RUNE_ENGINE.get(name) or {}
        active = sorted(k for k, value in record.items()
                        if not k.startswith("_") and value not in (0, 0.0, None, {}, []))
        if not active:
            rows.append({"rune": name, "status": "unmodeled",
                         "severity": "major", "modeledChannels": [],
                         "limitation": "No numerical champion-fight channel is modeled."})
    major = [row for row in rows if row.get("severity") == "major"]
    return {"engineAuthoritative": not major, "majorGapCount": len(major),
            "gaps": rows, "majorGaps": major}
# Per-ability mana costs (wr-meta, patch 7.2). Read straight from the scrape
# rather than merged into champions_wr.json, which a re-scrape would overwrite.
WRMETA_CHAMPS = _load("wrmeta_champions.json")
GUIDE_META = _load("wrf_guide_meta.json")  # real skill orders from wildriftfire

_SITE_P = ROOT / "web-next" / "src" / "data" / "site.json"
_SITE = json.loads(_SITE_P.read_text(encoding="utf-8")) if _SITE_P.exists() else {}

# Patch 7.3 raised base critical strike damage from 175% to 200% across the
# board, which is the change the whole marksman item overhaul is built on.
BASE_CRIT_MULT = 2.0
# Font of Life states a 15-second cooldown. Keep the fallback cadence aligned
# with the curated tooltip data rather than paying its heal every few seconds.
FONT_PROC_EVERY = 15.0
RUNE_PROC_EVERY = 9.0   # assumed cadence for a rune that states none
AS_CAP = 3.0        # 2.5 before patch 7.3
SPELLBLADE_CD = 1.5
# A %CURRENT-health on-hit (Blade of the Ruined King's Ruined Strike) is charged
# against the target's STARTING health, so it needs a factor standing in for the
# decay as the target dies. A linear burn from full to zero averages 50% current
# health, and measurement says that is the case to model: all five reference
# profiles, tank included, lose their whole health pool inside the eight-second
# window. The value here was 0.7, which is what a target that only loses about
# 60% would average -- a fight the engine never actually runs. It made BotRK
# roughly 5% too strong against a bruiser and more against the squishier
# profiles. It remains slightly harsh for the three-second burst window, where a
# target survives and its current health really does stay higher.
CURRENT_HP_DECAY = 0.5

# How much of a fight a SECONDARY target is actually reachable.
#
# The multi-target panel used to charge every secondary effect at full rate for
# the whole window: Runaan's bolts fired at both secondaries on 100% of attacks,
# and each bolt carried the entire on-hit bundle. Measured on a two-item Caitlyn
# that is 13 primary applications of Blade of the Ruined King and 26 more
# through bolts, and the bolt damage on secondaries (2,810) came out level with
# the primary target's whole damage (2,847). That is why every engine challenger
# reached for BotRK plus Runaan's regardless of champion.
#
# Riot's own numbers are why a flat 100% is wrong: Runaan's bolts travel about
# 500 units and a marksman attacks from 575+, so a secondary is only struck while
# it happens to be near whatever you are currently shooting. A focused target is
# by definition in range; the others drift in and out as the fight moves.
#
# These are deliberately NOT one number. Enemies clump, so the nearest secondary
# is reachable much more often than the next one out, and a flat factor would
# either overpay the first or underpay it to punish the second.
SECONDARY_REACH = (0.65, 0.40)

# Context effects that cannot be inferred from an item/kit tuple are kept
# explicit rather than silently priced as guaranteed.  The numerical engine
# already discounts secondary reach and cooldown-gated procs; this contract
# tells the judge and the local debug panel which remaining variables are
# intentionally scenario assumptions, so a practical override has a grounded
# place to explain itself.
CONTEXT_ASSUMPTIONS = {
    "allyProximity": "not simulated; ally-only healing/buffs use the reference 8s support window",
    "takedownAvailability": "Triumph and Hubris activate only after a simulated first kill in the sequential 1v3; prior-match kills and later reset chains are not assumed",
    "positioning": "primary target is in range; secondary targets use the reach table and capped 1v3 panel",
    "enemyActions": "enemy damage, crowd control, target switching and peel are not simulated",
    "procOpportunities": "stated cooldowns, arming delays and hit-count gates are enforced; unstructured opportunities are conservative",
}


def secondary_reach(index: int) -> float:
    """Reach for the Nth secondary target, 0-based. Beyond the table, the tail."""
    if index < 0:
        return 0.0
    return SECONDARY_REACH[min(index, len(SECONDARY_REACH) - 1)]


def secondary_reach_total(targets: float) -> float:
    """Effective number of secondary targets, once reach is applied.

    Callers that multiply a per-target amount by a target COUNT multiply by this
    instead, so one change covers bolts, item AoE procs and ability area damage.
    """
    whole = int(targets)
    total = sum(secondary_reach(i) for i in range(whole))
    if targets > whole:  # a fractional target, kept for callers that pass one
        total += secondary_reach(whole) * (targets - whole)
    return total

# Reference targets. The squishy is a REAL champion with zero defensive tools
# in her kit (Ashe: no shields, heals, armor or damage reduction anywhere),
# computed from scraped base stats at the sim's level — a full-glass crit build
# adds ~no HP, so bonusHp stays 0 and giant-slayer effects correctly do nothing.
SQUISHY_REF = "Ashe"


#: Levels at which the ultimate gains a rank in Wild Rift.
ULT_LEVELS = (5, 9, 13)


def allocate_ability_points(priority: list[str], points: int) -> dict[str, int]:
    """Basic-ability points at a level when no guide skill order is known.

    One point in each ability first (what players take at levels 1-3), then
    the rest into the priority order, four ranks each. At level 13 (10 basic
    points) this is 4/4/2, the split the old heuristic used for every level.
    Mirrored by allocateAbilityPoints in web-next/src/lib/engine.ts."""
    pts = {s: 0 for s in priority}
    order = list(priority) + [s for s in priority for _ in range(3)]
    for s in order[:max(0, points)]:
        pts[s] = min(4, pts[s] + 1)
    return pts


def level_steps(level: float) -> float:
    """Levels of growth a champion has at `level`, on the game's curve.

    Wild Rift grows every base stat by perLevel x (0.7 + 0.04 x l) per level l
    gained -- the curve patch 7.3 published for attack speed, and the one the
    CN app's level 1-15 stat tables follow for health, mana, AD, armor and MR
    on all 138 champions measured (2026-12-06, scripts/compare_profiles.py).
    It totals exactly 14 at level 15, so level-15 stats are unchanged from the
    old straight line (perLevel x (level - 1)); levels between are lower, by
    up to 7% of the champion's total growth at level 8.

    Closed form of sum(0.7 + 0.04 * l for l in 1..level-1). Mirrored by
    levelSteps in web-next/src/lib/stat-growth.ts.
    """
    n = max(0.0, float(level) - 1.0)
    return 0.7 * n + 0.02 * n * (n + 1.0)


def target_squishy(level: int) -> dict:
    c = CHAMPS.get(SQUISHY_REF)
    if not c:
        return {"hp": 2200, "armor": 85, "mr": 45, "bonusHp": 0}
    bs = c["baseStats"]

    def v(k, d=0.0):
        s = bs.get(k)
        return (s["base"] + s["perLevel"] * level_steps(level)) if s else d

    return {"hp": v("hp", 2200), "armor": v("armor", 85), "mr": v("mr", 45), "bonusHp": 0}


TARGETS = {
    "squishy": target_squishy(13),  # kept for module-level compat
    # The attack-rate fields are used only by reactive mechanics (currently
    # Rammus W/Thornmail).  They describe how many basic attacks a champion
    # in this reference profile contributes while focused, not extra outgoing
    # damage for every other champion.
    "bruiser": {"hp": 3400, "armor": 130, "mr": 85, "bonusHp": 1700,
                "incomingAutoAttacksPerSec": 0.90},
}

# Named reference targets for multi-target TTK / target-type performance. The
# ADC is the real zero-defense champion (Ashe) computed at level; the rest are
# representative defensive blocks a build should be measured against.
def target_profiles(level: int) -> dict:
    adc = target_squishy(level)
    return {
        "adc": {**adc, "incomingAutoAttacksPerSec": 1.35},
        "mage": {"hp": 2400, "armor": 80, "mr": 80, "bonusHp": 500,
                 "incomingAutoAttacksPerSec": 0.35},
        "fighter": {"hp": 3000, "armor": 110, "mr": 70, "bonusHp": 1200,
                    "incomingAutoAttacksPerSec": 1.05},
        "bruiser": {"hp": 3400, "armor": 130, "mr": 85, "bonusHp": 1700,
                    "incomingAutoAttacksPerSec": 0.90},
        "tank": {"hp": 5000, "armor": 250, "mr": 180, "bonusHp": 3200,
                 "incomingAutoAttacksPerSec": 0.60},
    }

# offense/defense weights per build variant: the "kill fast vs live to kill
# more" dial. Tunable — this is the experiment knob.
VARIANT_WEIGHTS = {
    # Standard is the champion's best all-around build for a typical game: a
    # damage-leaning overall score (~45% damage, 30% survival, 25% utility/
    # mobility folded in) with NO forced offense/defense split, so it adapts to
    # the kit (glass for Zed, bruiser for Hecarim, tank for Ornn).
    "standard": (0.60, 0.40),
    "oneshot": (0.85, 0.15), "burst": (0.80, 0.20), "damage": (0.72, 0.28),
    "dps": (0.72, 0.28), "antitank": (0.70, 0.30), "crit": (0.70, 0.30),
    "poke": (0.70, 0.30), "sustained": (0.60, 0.40), "battlemage": (0.55, 0.45),
    "balanced": (0.55, 0.45), "survivability": (0.35, 0.65),
    "tanky": (0.30, 0.70), "utility": (0.25, 0.75),
}
# offense normalization: burst-flavoured variants score on the 3s all-in,
# sustained ones on 8s DPS.
BURSTY = {"oneshot", "burst", "poke", "crit"}
REF_BURST, REF_DPS, REF_DEF = 2400.0, 700.0, 7000.0

# Gold reality: WR games run 15-20 min, so a build's value is dominated by what
# you can actually afford at the mid-game fight. Role GPM assumptions (tunable;
# junglers farm fastest, supports least).
ROLE_GPM = {"Jungle": 850, "Mid": 750, "Dragon": 780, "Baron": 700, "Support": 550}
MID_MINUTE = 15          # the "most games are decided around here" checkpoint
MID_LEVEL, FULL_LEVEL = 13, 15
MID_WEIGHT, FULL_WEIGHT = 0.6, 0.4  # combined score favours the 15-min reality


def kit_adjust(name: str) -> float:
    """Champion-specific shift of weight toward offense (positive) or defense.

    A kit with escape tools (stealth/untargetability/dashes) or innate defenses
    (kit shields/heals, high HP growth) buys the right to build glassier —
    Kha'Zix/Evelynn style. Immobile kits shift the other way. Derived from
    scraped kit data, capped at +/-0.12.
    """
    c = CHAMPS.get(name)
    if not c:
        return 0.0
    full = " ".join((a.get("text") or "").lower() for a in c.get("abilities", []))
    mech = set(c.get("mechanics") or [])
    shift = 0.0
    if any(k in full for k in ("invisib", "camouflage", "stealth", "untargetable")):
        shift += 0.06
    if "dash" in mech:
        shift += 0.03
    if "shield" in mech or "heal" in mech:
        shift += 0.02
    if c.get("baseStats", {}).get("hp", {}).get("perLevel", 0) >= 125:
        shift += 0.02
    if "dash" not in mech and not any(k in full for k in ("invisib", "stealth", "untargetable")):
        shift -= 0.05
    return max(-0.12, min(0.12, shift))


def affordable(item_slugs: list[str], gold: float) -> list[str]:
    """Items actually buyable by ``gold``, in the caller's purchase order.

    Boots used to be moved to the second purchase here regardless of the
    engine's measured order. That made every boots recommendation look like a
    hidden rule and, worse, made a boots-last answer impossible to inspect.
    ``optimal_purchase_order`` now decides the timing; this helper must simply
    respect it when calculating what a player can afford at a checkpoint.
    """
    order = list(item_slugs)
    out, spent = [], 0.0
    for slug in order:
        cost = (ITEMS.get(slug) or {}).get("cost", 0) or 0
        if spent + cost > gold:
            break
        spent += cost
        out.append(slug)
    return out


def _lvl_range(v, level: int) -> float:
    if isinstance(v, dict) and "lvlRange" in v:
        lo, hi = v["lvlRange"]
        return lo + (hi - lo) * (level - 1) / 14.0
    return float(v)


def _rank_val(arr, rank: int) -> float:
    if isinstance(arr, (int, float)):
        return float(arr)
    if isinstance(arr, dict):
        # A per-level range read where no level is in scope (hit counts, cooldowns):
        # take the level-15 end rather than crashing on the dict.
        r = arr.get("lvlRange") or [0]
        return float(r[-1])
    if not arr:
        return 0.0
    return float(arr[min(rank, len(arr) - 1)])


def _scale_val(v, rank: int, level: int) -> float:
    """A formula number: flat, per-ability-rank, or per-CHAMPION-level.

    Extraction writes level-scaling values (Teemo's "8 - 36 bonus magic damage",
    Aatrox's "4% - 13% of maximum Health") as {"lvlRange":[lo,hi]}, the same
    shape items and runes already use. Everything else stays a rank lookup."""
    if isinstance(v, dict) and "lvlRange" in v:
        return _lvl_range(v, level)
    return _rank_val(v, rank)


def _prefers_ap(name: str) -> bool:
    """Which half of an Adaptive grant this champion takes. Deliberately cheap
    (no simulation): resolve_stats runs inside the marginal-value probe, so
    calling the probe from here would recurse."""
    rec = FORMULAS.get(name) or {}
    champ = CHAMPS.get(name) or {}
    prim = rec.get("primaryDamage") or champ.get("primaryDamage")
    if prim:
        return prim == "magic"
    scales = champ.get("scalesWith") or []
    return "ap" in scales and "ad" not in scales


def _apply_stat(st: dict, k: str, val: float, pct: bool = False) -> None:
    """Add one raw stat to a stat block. Shared by item stats and the synthetic
    probe in stat_marginal_value, so both go through identical handling."""
    if k == "ad":
        st["bonusAd"] += val
    elif k == "ap":
        st["ap"] += val
    elif k == "hp":
        st["hp"] += val; st["bonusHp"] += val
    elif k == "armor":
        st["armor"] += val
    elif k == "mr":
        st["mr"] += val
    elif k == "attackSpeed":
        st["baseAsPct"] += val
    elif k == "crit":
        st["crit"] += val / 100.0
    elif k == "abilityHaste":
        st["haste"] += val
    elif k == "mana":
        st["mana"] += val
    elif k == "magicPen":
        if pct:
            st["pctMagicPen"] = 1 - (1 - st["pctMagicPen"]) * (1 - val / 100.0)
        else:
            st["flatMagicPen"] += val
    elif k == "magicPenFlat":
        st["flatMagicPen"] += val
    elif k in ("physicalPen", "lethality"):
        # % armor pen is multiplicative against armor; flat pen subtracts. These
        # were both dumped into flatPen, so Dominik's 36% READ AS 36 FLAT.
        if pct:
            st["pctPenFactors"].append(val / 100.0)
        else:
            st["flatPen"] += val
    elif k == "physicalPenFlat":
        st["flatPen"] += val
    elif k == "moveSpeed":
        if pct:
            st["bonusMs"] += st["baseMs"] * val / 100.0
        else:
            st["bonusMs"] += val
    elif k == "healShieldPower":
        # Same channel the healShieldAmpPct item effect feeds. Was dropped
        # entirely, so "+10% Heal and Shield Strength" did nothing.
        st["healShieldAmp"] += val / 100.0
    elif k == "physicalVamp":
        # Physical vamp heals from all physical champion damage. It is neither
        # lifesteal (attacks/on-hits only) nor omnivamp (all damage types).
        st["physicalVampPct"] += val / 100.0
    elif k == "lifesteal":
        # New in 7.3. This heals from attacks and attack-tagged effects only.
        st["lifestealPct"] += val / 100.0
    elif k == "omnivamp":
        # Mirrors the omnivampPct item effect. The stat line is canonical: the
        # fx key duplicated it and on Gluttonous/Immortal Treads carried double
        # the real value, read off stale passive prose.
        st["omnivampPct"] += val / 100.0
    elif k == "tenacity":
        # Always a percentage, but the two items carrying it disagree on the
        # flag -- Mercury's Treads is percent:false and Chainlaced Crushers
        # percent:true, both meaning 30%. So the flag is ignored on purpose.
        st["tenacity"] = 1 - (1 - st["tenacity"]) * (1 - val / 100.0)


CONDITION_BANDS = ("floor", "expected", "ceiling")
CONDITION_SKILL_WEIGHTS = {
    "developing": {"floor": 0.50, "expected": 0.40, "ceiling": 0.10},
    "average": {"floor": 0.20, "expected": 0.60, "ceiling": 0.20},
    "high": {"floor": 0.10, "expected": 0.40, "ceiling": 0.50},
}


def resolve_stats(name: str, level: int, item_slugs: list[str],
                  rune_names: list[str] | None = None,
                  bonus: dict | None = None,
                  condition_band: str = "expected") -> dict:
    """Champion base stats + item stats + engine passives + kit steroids.

    `bonus` injects raw stats (the marginal-value probe) through the same
    derivation, so reload / fixed-AS / asEfficiency mechanics still apply."""
    condition_band = condition_band if condition_band in CONDITION_BANDS else "expected"
    bs = CHAMPS[name]["baseStats"]

    def base(k, default=0.0):
        s = bs.get(k)
        return (s["base"] + s["perLevel"] * level_steps(level)) if s else default

    st = {
        "baseAd": base("ad", 60), "bonusAd": 0.0, "ap": 0.0,
        "hp": base("hp", 1800), "bonusHp": 0.0,
        "armor": base("armor", 60), "baseArmor": base("armor", 60),
        "mr": base("mr", 45),
        "baseAsPct": 0.0,  # bonus attack speed %
        # The champion's OWN bonus attack speed at this level (7.3's published
        # model). Filled in when attack speed is resolved.
        "innateAsBonus": 0.0,
        "baseAs": attack_speed_ratio(
            name, bs.get("attackSpeed", {}).get("base", 0.75) or 0.75),
        "crit": 0.0, "critMult": BASE_CRIT_MULT, "critDamagePerExcessCrit": 0.0,
        "ultimateArmorPen": [],
        "ultimateInvulnS": 0.0,
        "critDisabled": 0.0,
        # Real per-champion mana, scraped at last. A manaless kit has no entry
        # and correctly starts at 0, so Muramana's "AD = % of max mana" grants
        # it nothing without any special-casing.
        "haste": 0.0, "basicHaste": 0.0, "ultimateHaste": 0.0,
        "mana": base("mana", 0.0),
        # Kept apart so "bonus mana" ratios (Ryze) can be told from the base pool.
        "baseMana": base("mana", 0.0),
        "flatPen": 0.0, "pctPenFactors": [], "flatMagicPen": 0.0, "pctMagicPen": 0.0,
        "tenacity": 0.0, "grievousWounds": 0.0, "shieldCut": 0.0,
        "ccRemoval": 0.0, "stasisSec": 0.0, "basicAttackDr": 0.0, "targetAsSlow": 0.0,
        "cloneAdPct": 0.0, "cloneAsFromCritPct": 0.0,
        "cloneLifetimeS": 0.0, "cloneMaxCount": 0.0,
        "baseMs": bs.get("moveSpeed", {}).get("base", 330) or 330, "bonusMs": 0.0,
        "baseMr": base("mr", 45),
        "abilityAmp": 0.0, "damageAmp": 0.0, "attackDamageAmp": 0.0,
        "conditionalEffects": [], "conditionBand": condition_band,
        "timedDamageAmps": [], "targetThresholdAmps": [],
        "rampDamageAmps": [], "rampOmnivamp": [],
        "attackArmedDamageAmps": [],
        "lethalTempo": None,
        "allyTriggeredSelfEffects": [],
        "giant": 0.0, "execute": 0.0,
        # Procs whose condition the rotation has to verify, and ult-only amp.
        "conditionalProcs": [], "ultAmp": 0.0,
        "spellbladeBaseAdPct": 0.0, "spellbladeBonusArmorPct": 0.0,
        "spellbladePctMaxHp": 0.0,
        "spellbladeHealPctMaxHp": 0.0,
        "spellbladeApPct": 0.0, "spellbladeCritFlatPerCrit": 0.0,
        "spellbladeCanCrit": 0.0, "spellbladeMagic": 0.0,
        "extraOnHitApplications": 0.0,
        "extraBolts": 0.0, "extraBoltAdPct": 0.0,
        "piercingBoltDurationS": 0.0,
        # Discrete damage on OTHER targets (Statikk chain lightning). Kept out
        # of single-target total just like Runaan's bolts.
        "aoeProcFlat": 0.0, "aoeProcCdSec": 0.0, "aoeProcTargets": 0.0,
        "aoeProcAppliesOnHit": 0.0,
        "burstAoeProcs": [],
        "targetSlow": 0.0, "targetSlowEffects": [],
        "itemHaste": 0.0, "autoBonusPct": 0.0,
        # What the OPPONENT's build does to my output. Both are 1.0 unless
        # a caller sets them on a copy: duel() and score_vs_comp() do, from
        # the target's Plated Steelcaps (basicAttackDr) and Frozen Heart
        # (asSlow). They live on the attacker because that is whose numbers
        # they change.
        "autoDamageMult": 1.0, "externalAsMult": 1.0,
        "drMagic": 0.0, "drPhys": 0.0,
        "critDamageReductionPct": 0.0,
        "onHitPhys": 0.0, "onHitMagic": 0.0, "onHitPctCurrentHp": 0.0, "onHitPctMaxHp": 0.0,
        "onHitPctMissingHp": 0.0,
        "procs": [], "procHealPctOfDamage": 0.0,
        # Post-proc effects that change max health are kept separate from the
        # baseline build stats.  Heartsteel earns this only after its charged
        # hit lands, so it must not be granted at t=0.
        "procMaxHealthGainByLabel": {},
        "dotDps": 0.0, "dotDpsBonusHpPct": 0.0, "dotPctMaxHp": 0.0,
        "dotDpsApPct": 0.0, "dotAoeTargets": 0.0,
        "ultGroundDots": [],
        # Reactive return damage is conditional on an enemy hitting us.  Keep
        # it separate from ordinary outgoing item procs so a Thornmail owner
        # is not credited for damage in a zero-contact duel.
        "thornmailReflect": 0.0,
        "armorShred": 0.0, "mrShred": 0.0, "mrShredFlat": 0.0,
        "apAmp": 0.0, "hastePct": 0.0, "cdRefundPctPerAuto": 0.0,
        "cleaveFlat": 0.0, "cleavePctBonusHp": 0.0,
        "vamp": 0.0, "healOnHit": 0.0,
        "conditionalOmnivampPct": 0.0,
        "activeHealAdPct": 0.0, "activeHealMissingHpPct": 0.0,
        "activeHealCdSec": 0.0,
        "shield": 0.0, "shieldPhysical": 0.0, "shieldMagic": 0.0,
        "shieldPctBonusHp": 0.0, "shieldPctMaxHp": 0.0,
        "shieldPhysicalPctMaxHp": 0.0, "shieldMagicPctMaxHp": 0.0,
        "shieldPctBonusAd": 0.0, "dr": 0.0,
        "overhealShieldCap": 0.0,
        "shieldPctMana": 0.0, "shieldManaRangedMult": 1.0,
        "shieldManaComponent": 0.0,
        "shieldManaNearbyMult": 1.0,
        "triggeredHp": 0.0, "triggeredHeal": 0.0,
        "triggeredHealBonusArmorPct": 0.0, "triggeredHealBonusMrPct": 0.0,
        "triggeredHealBonusHpPct": 0.0,
        "timedSteroids": [],
        "delayedStats": [], "attackRampDefenses": [],
        "damageDelayPct": 0.0, "damageDelayDurationS": 0.0,
        "abilityHitPctMana": 0.0, "onHitPctMana": 0.0,
        "abilityProcFlatPhys": 0.0,
        "onHitPctOwnMaxHp": 0.0,
        "cleaveSecondaryFlat": 0.0, "cleaveSecondaryPctBonusHp": 0.0,
        "cleaveRangedMult": 1.0,
        "attackRangeBonus": 0.0, "attackRangeBonusPct": 0.0,
        "ultAttackCount": 0.0, "ultAttackCritMultiplierPct": 0.0,
        "ultAttackTruePctIfCrit": 0.0, "ultAttackWindowS": 0.0,
        "ultAttackAsPct": 0.0, "ultAttackCooldownS": 0.0,
        "healShieldAmp": 0.0, "runeHealPerSec": 0.0, "runeAllyHealPerSec": 0.0,
        "takedownHealLostHpPct": 0.0,
        "takedownExpectedMissingHpPct": 0.0,
        "takedownResourceMaxPct": 0.0,
        "takedownMoveSpeedFlat": 0.0,
        "takedownMoveSpeedDurationSec": 0.0,
        "takedownAdaptiveForceBase": 0.0,
        "takedownAdaptiveForcePerKill": 0.0,
        "takedownDurationSec": 0.0,
        "conquerorHealPct": 0.0, "conquerorRampS": 3.0,
        "allyShield": 0.0,
        "graspPct": 0.0, "graspEvery": 5.0,
        "graspPctOwnHp": 0.0, "graspHealPctOwnHp": 0.0,
        "graspArmSec": 0.0,
        # component healing shares (for the breakdown; total still == "vamp")
        "lifestealPct": 0.0, "physicalVampPct": 0.0, "omnivampPct": 0.0,
        # Sundered Sky's first hit is a guaranteed 160% attack against each
        # target, separate from ordinary crit chance, and heals from base AD
        # plus missing health on the same per-target cooldown.
        "firstHitCritMult": 0.0, "firstHitCritCdSec": 0.0,
        "firstHitHealBaseAdPct": 0.0, "firstHitHealMissingHpPct": 0.0,
    }

    # AD/AP/HP-from-mana percentages, applied after runes (see below).
    mana_conv = {"ad": 0.0, "ap": 0.0, "hp": 0.0}
    bonus_hp_ad_pct = 0.0
    # Adaptive on-hits (Nashor's Gnaw): the amount scales with FINAL AD/AP, so
    # accumulation is deferred until every stat source (Overkill included) has
    # landed; the damage TYPE follows the kit like the adaptive stat grant.
    adaptive_onhit = {"flat": 0.0, "adPct": 0.0, "apPct": 0.0}
    # Crit-GATED increments (Last Whisper's "+6% Armor Penetration on Critical
    # Strike", Bloody's "+4% Physical Vamp on Critical Strike"). Deferred like
    # the adaptive on-hits, because crit is still accumulating inside the item
    # loop and pricing them inline would charge whatever crit happened to have
    # landed so far.
    on_crit = {"pctPen": 0.0, "physVampPct": 0.0}

    def add_proc(flat=0.0, adRatio=0.0, totalAdRatio=0.0, apRatio=0.0, pctMaxHp=0.0,
                 type="magic", cd=0.0, arm=0.0, label="", healPct=0.0,
                 aoeTargets=0.0):
        """A discrete proc. cd <= 0 means 'no repeat stated' -> once per fight."""
        if not (flat or adRatio or totalAdRatio or apRatio or pctMaxHp):
            return
        st["procs"].append({
            "flat": flat, "adRatio": adRatio, "totalAdRatio": totalAdRatio,
            "apRatio": apRatio,
            "pctMaxHp": pctMaxHp, "type": type, "arm": arm, "label": label,
            "healPct": healPct, "aoeTargets": aoeTargets,
            "cd": cd if cd and cd > 0 else float("inf"),
        })
    # Attack-rate estimate for stack ramp-up, from the build's own AS items.
    # Deliberately rough (ignores runes and AS passives): it only decides how
    # fast stacking items reach max, a second-order effect.
    _as_pct = sum((it["stats"].get("attackSpeed") or {}).get("value", 0)
                  for it in (ITEMS.get(s) for s in item_slugs) if it)
    _atk_rate = min(AS_CAP, (bs.get("attackSpeed", {}).get("base", 0.75) or 0.75)
                    * (1 + _as_pct / 100.0))
    # Build-stage simulations must not grant a fully stacked passive to a
    # first-item purchase.  This is intentionally a smooth expectation rather
    # than a hard item rule: a one-item Yun Tal has had fewer attacks to build
    # Practice Makes Perfect than a six-slot build, while a full build is
    # measured at its ordinary late-game value.
    _stack_progress = min(1.0, 0.20 + 0.16 * max(0, len(item_slugs) - 1))

    for slug in item_slugs:
        it = ITEMS.get(slug)
        if not it:
            continue
        if slug == "thornmail":
            # Thorns is not an outgoing proc: it only exists while an enemy
            # basic attack actually lands.  Mark the reactive mechanic here;
            # rotation() prices it against the incoming-auto profile only.
            st["thornmailReflect"] = 1.0
        for k, v in it["stats"].items():
            _apply_stat(st, k, v["value"], v["percent"])
        # Scoped haste is intentionally kept separate. Basic-ability haste may
        # increase Q/W/E casts; ultimate haste is reported but has no numeric
        # fight value because this engine's contract allows one ultimate per
        # fight, regardless of its between-fight cooldown.
        _scoped = it.get("scopedStats") or {}
        st["basicHaste"] += float(
            (_scoped.get("basicAbilityHaste") or {}).get("value", 0) or 0)
        st["ultimateHaste"] += float(
            (_scoped.get("ultimateAbilityHaste") or {}).get("value", 0) or 0)
        # synthetic stat probe (used by stat_marginal_value); goes through the
        # same path so mechanics like reload / asEfficiency still apply.
        fx = ENGINE_FX.get(slug) or {}
        # STACK RAMP-UP: attack-stacked effects were granted at max from second
        # zero of the fight, which is the convention that parked Terminus in 18
        # of 48 builds (its 33%/33% pen needs SIX alternating attacks to exist).
        # Scale the stack-built keys by the average stack fraction over the 8s
        # window at this build's attack rate. Always-on parts (Terminus' flat 35
        # on-hit, Guinsoo's adaptive) are untouched.
        if fx.get("rampAttacks"):
            _tau = float(fx["rampAttacks"]) / max(_atk_rate, 0.1)
            _ramp = max(0.35, min(1.0, 1 - _tau / 16.0 if _tau <= 8.0
                                  else 4.0 / _tau))
            fx = {**fx, **{k: (v * _ramp if isinstance(v, (int, float)) else
                               {"lvlRange": [x * _ramp for x in v["lvlRange"]]}
                               if isinstance(v, dict) and "lvlRange" in v else v)
                           for k, v in fx.items()
                           if k in ("pctPen", "mrShredPct", "armorShredPct",
                                    "asPctPassive")}}
        g = lambda k: _lvl_range(fx[k], level) if k in fx else 0.0  # noqa: E731
        st["flatPen"] += g("flatPen")
        if fx.get("pctPen"):
            st["pctPenFactors"].append(g("pctPen") / 100.0)
        on_crit["pctPen"] += g("pctPenOnCrit")
        on_crit["physVampPct"] += g("physVampPctOnCrit")
        st["armorShred"] = max(st["armorShred"], g("armorShredPct") / 100.0)
        st["critMult"] = max(st["critMult"], float(fx.get("critMult", 0)) or 0)
        if fx.get("disablesCrit"):
            st["critDisabled"] = 1.0
        st["abilityAmp"] += g("abilityAmpPct") / 100.0
        st["damageAmp"] += g("damageAmpPct") / 100.0
        if g("ccMarkSelfAmpPct") and "cc" in (CHAMPS.get(name, {}).get("mechanics") or []):
            st["timedDamageAmps"].append({
                "pct": g("ccMarkSelfAmpPct") / 100.0,
                "durationS": g("allyAmpDurationS") or 4.0,
                "source": slug,
            })
        if (g("selfTriggeredAsPct") or g("selfTriggeredOnHitMagic")
                or g("selfTriggeredApFlat") or g("selfTriggeredHasteFlat")):
            st["allyTriggeredSelfEffects"].append({
                "asPct": g("selfTriggeredAsPct"),
                "onHitMagic": g("selfTriggeredOnHitMagic"),
                "apFlat": g("selfTriggeredApFlat"),
                "hasteFlat": g("selfTriggeredHasteFlat"),
                "durationS": g("allyTriggerDurationS") or 6.0,
            })
        if g("rampDamageAmpPct") or g("rampAbilityAmpPct"):
            st["rampDamageAmps"].append({
                "damagePct": g("rampDamageAmpPct") / 100.0,
                "abilityPct": g("rampAbilityAmpPct") / 100.0,
                "stacks": int(g("rampDamageAmpStacks")
                              or g("rampAbilityAmpStacks") or 1),
                "secondsPerStack": (g("rampDamageAmpSecondsPerStack")
                                    or g("rampAbilityAmpSecondsPerStack") or 1),
                "source": slug,
            })
        if g("targetThresholdAmpPct") and g("targetThresholdBelowHpPct"):
            st["targetThresholdAmps"].append({
                "pct": g("targetThresholdAmpPct") / 100.0,
                "belowHpPct": g("targetThresholdBelowHpPct") / 100.0,
                "source": slug,
                "abilityOnly": 1.0,
            })
        # Bloodmail's Retribution is a missing-health amp, not an unconditional
        # 9% multiplier. Use the shared 40% missing-health reference assumption
        # so it cannot win every max-damage build from second zero.
        st["damageAmp"] += g("damageAmpMissingHpPct") / 100.0 * MISSING_HP_IN_FIGHT
        _conditional_attack = fx.get("conditionalAttackAmpPct")
        if isinstance(_conditional_attack, dict):
            _value = float(_conditional_attack.get(condition_band, 0) or 0)
            st["attackDamageAmp"] += _value / 100.0
            st["conditionalEffects"].append({
                "source": slug,
                "label": str(fx.get("conditionalLabel") or
                             "conditional attack damage"),
                "band": condition_band,
                "valuePct": _value,
                "floorPct": float(_conditional_attack.get("floor", 0) or 0),
                "expectedPct": float(_conditional_attack.get("expected", 0) or 0),
                "ceilingPct": float(_conditional_attack.get("ceiling", 0) or 0),
            })
        st["giant"] = max(st["giant"], g("giantSlayerPct") / 100.0)
        st["execute"] = max(st["execute"], g("executePct") / 100.0)
        st["spellbladeBaseAdPct"] = max(st["spellbladeBaseAdPct"], g("spellbladeBaseAdPct"))
        st["spellbladeBonusArmorPct"] = max(
            st["spellbladeBonusArmorPct"], g("spellbladeBonusArmorPct"))
        # Divine Sunderer pays ranged champions 7%, not the melee 10%.
        _sb_max = g("spellbladePctMaxHp")
        if (CHAMP_CLASS.get(name, "") in RANGED_CLASSES
                and fx.get("spellbladePctMaxHpRanged")):
            _sb_max = g("spellbladePctMaxHpRanged")
        st["spellbladePctMaxHp"] = max(st["spellbladePctMaxHp"], _sb_max)
        # Divine Sunderer's Spellblade heal uses the same proc cadence as its
        # damage and is also reduced for ranged champions.  Keeping it beside
        # the damage channel prevents the durability search from treating
        # Divine as a pure damage/HP stat stick.
        _sb_heal = g("spellbladeHealPctMaxHp")
        if (CHAMP_CLASS.get(name, "") in RANGED_CLASSES
                and fx.get("spellbladeHealPctMaxHpRanged")):
            _sb_heal = g("spellbladeHealPctMaxHpRanged")
        st["spellbladeHealPctMaxHp"] = max(
            st["spellbladeHealPctMaxHp"], _sb_heal)
        st["spellbladeApPct"] = max(st["spellbladeApPct"], g("spellbladeApPct"))
        st["spellbladeCritFlatPerCrit"] = max(
            st["spellbladeCritFlatPerCrit"], g("spellbladeCritFlatPerCrit"))
        st["spellbladeCanCrit"] = max(st["spellbladeCanCrit"], g("spellbladeCanCrit"))
        # Dusk and Dawn's second clause: "apply on-hits to the target 1
        # additional time", on the same spellblade proc. Worth more than its
        # small spellblade half to an on-hit build (Nashor's, Wit's End), and
        # invisible before this key existed.
        st["extraOnHitApplications"] = max(st["extraOnHitApplications"],
                                           g("extraOnHitOnSpellblade"))
        # Runaan's bolts. These land on OTHER enemies, so they must never enter
        # the single-target total -- they are reported separately as the AoE
        # axis instead. Recorded by extraction since the beginning and marked
        # INERT because the engine had nowhere to put them.
        # Rylai's: a slow on the target is relative move speed for the one
        # thing this engine models about positioning, a melee sticking to its
        # target. Damage is deliberately untouched.
        _slow_pct = g("targetSlowPct") / 100.0
        if _slow_pct and g("targetSlowDurationSec"):
            st["targetSlowEffects"].append({
                "pct": _slow_pct,
                "durationS": g("targetSlowDurationSec"),
                "cooldownS": g("targetSlowCdSec") or float("inf"),
                "armHits": g("targetSlowArmHits"),
            })
        else:
            st["targetSlow"] = max(
                st["targetSlow"],
                _slow_pct * (g("targetSlowUptime") or 100.0) / 100.0)
        # Ingenious Hunter: ITEM haste, expressible only now that item procs
        # carry real cooldowns. Stored, exported, and read by neither engine.
        st["itemHaste"] += g("itemHasteFlat")
        st["extraBolts"] = max(st["extraBolts"], g("extraBolts"))
        st["extraBoltAdPct"] = max(st["extraBoltAdPct"], g("extraBoltAdPct"))
        st["aoeProcFlat"] += g("aoeProcFlat")
        st["aoeProcCdSec"] = max(st["aoeProcCdSec"], g("aoeProcCdSec"))
        st["aoeProcTargets"] += g("aoeProcTargets")
        st["aoeProcAppliesOnHit"] = max(
            st["aoeProcAppliesOnHit"], g("aoeProcAppliesOnHit"))
        if (g("burstAoeFlat") or g("burstAoeApPct") or
                g("burstPrimaryMissingFlat") or g("burstPrimaryMissingApPct")):
            st["burstAoeProcs"].append({
                "flat": g("burstAoeFlat"),
                "apRatio": g("burstAoeApPct") / 100.0,
                "targets": g("burstAoeTargets"),
                "missingFlat": g("burstPrimaryMissingFlat"),
                "missingApRatio": g("burstPrimaryMissingApPct") / 100.0,
                "cd": g("burstProcAoeCdSec") or g("burstProcCdSec") or float("inf"),
                "type": fx.get("burstProcType", "magic"),
                "label": slug,
            })
        # Damage TYPE is read from the item's own text, not asked of the model: a
        # flag key would have to be grounded, and the literal "1" of a boolean
        # never appears in a tooltip, so it could never survive the filter.
        if fx.get("spellbladeBaseAdPct") or fx.get("spellbladeApPct"):
            _txt = " ".join((ITEMS.get(slug) or {}).get("passives") or []).lower()
            if "spellblade" in _txt and "magic damage" in _txt:
                st["spellbladeMagic"] = 1.0
        st["onHitPhys"] += g("onHitFlatPhys")
        st["onHitMagic"] += g("onHitFlatMagic")
        _rngd = CHAMP_CLASS.get(name, "") in RANGED_CLASSES
        st["onHitPctMana"] += g("onHitPctMana") / 100.0
        st["abilityHitPctMana"] += (
            g("abilityHitPctManaRanged") if _rngd
            else g("abilityHitPctManaMelee")) / 100.0
        # Wild Rift %HP on-hits pay ranged champions less (BotRK: 8.5% melee, 7%
        # ranged). Extraction stores the melee number in the base key; prefer the
        # "...Ranged" companion when this champion attacks from range.
        _ramp_omni = (g("rampOmnivampPctRanged") if _rngd
                      else g("rampOmnivampPctMelee"))
        if _ramp_omni:
            st["rampOmnivamp"].append({
                "pct": _ramp_omni / 100.0,
                "stacks": int(g("rampDamageAmpStacks") or 1),
                "secondsPerStack": g("rampDamageAmpSecondsPerStack") or 1,
            })
        for _base in ("onHitPctCurrentHp", "onHitPctMaxHp"):
            _k = _base + "Ranged" if (_rngd and (_base + "Ranged") in fx) else _base
            st[_base] += g(_k) / 100.0
        _proc_max = g("procMaxHpPct")
        if (_rngd and fx.get("procMaxHpPctRanged")):
            _proc_max = g("procMaxHpPctRanged")
        add_proc(pctMaxHp=_proc_max / 100.0, label=slug,
                 type=fx.get("procMaxHpType", "physical"),
                 cd=g("procMaxHpCdSec"), arm=g("procMaxHpArmSec"),
                 healPct=g("procHealPctOfDamage") / 100.0,
                 aoeTargets=g("procAoeTargets"))
        add_proc(flat=g("firstHit"), label=slug, type="physical",
                 cd=g("firstHitCdSec"), arm=g("firstHitArmSec"))
        # A burst proc that has to be delivered at melee range pays a ranged
        # champion less, the same way %HP on-hits already do. Goredrinker's
        # Thirsting Slash is the case that matters: it is a point-blank AoE
        # active, and charging a backline marksman its full 175% total AD is
        # what put it in three separate engine challengers for three ranged
        # champions. Nothing here changes a melee build.
        _burst = ("burstProcTotalAdRatioRanged"
                  if (_rngd and "burstProcTotalAdRatioRanged" in fx)
                  else "burstProcTotalAdRatio")
        add_proc(flat=g("burstProcFlat"),
                 adRatio=g("burstProcAdRatio") / 100.0,
                 totalAdRatio=g(_burst) / 100.0,
                 apRatio=g("burstProcApPct") / 100.0,
                 label=slug, type=fx.get("burstProcType", "magic"),
                 cd=g("burstProcCdSec"), arm=g("burstProcArmSec"),
                 aoeTargets=g("burstProcAoeTargets"))
        if g("hpFromProcDamagePct"):
            st["procMaxHealthGainByLabel"][slug] = g("hpFromProcDamagePct") / 100.0
        st["activeHealAdPct"] += g("healOnActiveAdPct") / 100.0
        st["activeHealMissingHpPct"] += g("healOnActiveMissingHpPct") / 100.0
        st["activeHealCdSec"] = max(st["activeHealCdSec"], g("healOnActiveCdSec") or g("burstProcCdSec"))
        st["dotDps"] += g("dotDps")
        st["dotDpsBonusHpPct"] = st.get("dotDpsBonusHpPct", 0.0) + g("dotDpsBonusHpPct")
        st["dotDpsApPct"] += g("dotDpsApPct") / 100.0
        st["dotAoeTargets"] = max(st["dotAoeTargets"], g("dotAoeTargets"))
        if g("ultGroundDotFlatPerSec") or g("ultGroundDotApPctPerSec"):
            st["ultGroundDots"].append({
                "flat": g("ultGroundDotFlatPerSec"),
                "apPct": g("ultGroundDotApPctPerSec") / 100.0,
                "durationS": g("ultGroundDotDurationS") or 3.0,
                "mrReduction": g("ultGroundMrReductionFlat"),
                "source": slug,
            })
        # %max-HP burns (Searing Crown) are target-scaled, so they are summed
        # here and priced at fight time. Ranged users pay the reduced rate.
        st["dotPctMaxHp"] += g("dotPctMaxHpPerSecRanged" if (_rngd and fx.get(
            "dotPctMaxHpPerSecRanged")) else "dotPctMaxHpPerSec") / 100.0
        if (fx.get("adaptiveOnHitFlat") or fx.get("adaptiveOnHitBonusAdPct")
                or fx.get("adaptiveOnHitApPct")):
            adaptive_onhit["flat"] += g("adaptiveOnHitFlat")
            adaptive_onhit["adPct"] += g("adaptiveOnHitBonusAdPct") / 100.0
            adaptive_onhit["apPct"] += g("adaptiveOnHitApPct") / 100.0
        st["physicalVampPct"] += g("physVampPct") / 100.0
        st["lifestealPct"] += g("lifestealPct") / 100.0
        st["omnivampPct"] += g("omnivampPct") / 100.0
        st["conditionalOmnivampPct"] += g("conditionalOmnivampPct") / 100.0
        st["healOnHit"] += g("healOnHitFlat")
        st["shield"] += (g("shieldFlatRanged") if (_rngd and fx.get("shieldFlatRanged"))
                          else g("shieldFlat"))
        st["shieldPhysical"] += g("shieldPhysicalFlat")
        st["shieldMagic"] += g("shieldMagicFlat")
        st["overhealShieldCap"] += g("overhealShieldCap")
        st["shieldPctMana"] += g("shieldPctMana") / 100.0
        if g("shieldManaRangedMult"):
            st["shieldManaRangedMult"] = min(
                st["shieldManaRangedMult"], g("shieldManaRangedMult"))
        if g("shieldManaNearbyMult"):
            st["shieldManaNearbyMult"] = max(
                st["shieldManaNearbyMult"], g("shieldManaNearbyMult"))
        st["shieldPctBonusHp"] += g("shieldPctBonusHp") / 100.0
        st["shieldPctMaxHp"] += g("shieldPctMaxHp") / 100.0
        st["shieldPhysicalPctMaxHp"] += g("shieldPhysicalPctMaxHp") / 100.0
        st["shieldMagicPctMaxHp"] += g("shieldMagicPctMaxHp") / 100.0
        _shield_ad = g("shieldPctBonusAd")
        if (_rngd and fx.get("shieldPctBonusAdRanged")):
            _shield_ad = g("shieldPctBonusAdRanged")
        st["shieldPctBonusAd"] += _shield_ad / 100.0
        st["firstHitCritMult"] = max(st["firstHitCritMult"], g("firstHitCritMult"))
        st["firstHitCritCdSec"] = max(st["firstHitCritCdSec"], g("firstHitCritCdSec"))
        st["firstHitHealBaseAdPct"] = max(
            st["firstHitHealBaseAdPct"], g("firstHitHealBaseAdPct"))
        st["firstHitHealMissingHpPct"] = max(
            st["firstHitHealMissingHpPct"], g("firstHitHealMissingHpPct"))
        st["triggeredHp"] += g("emergencyHpFlat")
        st["triggeredHeal"] += g("emergencyHealFlat")
        st["triggeredHealBonusArmorPct"] = st.get("triggeredHealBonusArmorPct", 0.0) + g("emergencyHealBonusArmorPct") / 100.0
        st["triggeredHealBonusMrPct"] = st.get("triggeredHealBonusMrPct", 0.0) + g("emergencyHealBonusMrPct") / 100.0
        st["triggeredHealBonusHpPct"] = st.get("triggeredHealBonusHpPct", 0.0) + g("emergencyHealBonusHpPct") / 100.0
        _range_cap = g("rangeBonusCap")
        if _range_cap:
            st["attackRangeBonus"] = max(st["attackRangeBonus"], _range_cap)
        else:
            st["attackRangeBonus"] += g("rangeBonusFlat")
        if g("rangeBonusPct"):
            st["attackRangeBonusPct"] = max(st.get("attackRangeBonusPct", 0.0), g("rangeBonusPct"))
        st["ultAttackCount"] = max(st["ultAttackCount"], g("ultAttackCount"))
        st["ultAttackCritMultiplierPct"] = max(st["ultAttackCritMultiplierPct"], g("ultAttackCritMultiplierPct"))
        st["ultAttackTruePctIfCrit"] = max(st["ultAttackTruePctIfCrit"], g("ultAttackTruePctIfCrit"))
        st["ultAttackWindowS"] = max(st["ultAttackWindowS"], g("ultAttackWindowS"))
        st["ultAttackAsPct"] = max(st["ultAttackAsPct"], g("ultAttackAsPct"))
        st["ultAttackCooldownS"] = max(st["ultAttackCooldownS"], g("ultAttackCooldownS"))
        # A revive is, for EHP purposes, a shield worth X% of max HP: they have
        # to kill you twice. Conservative -- ignores the stasis window, during
        # which the enemy often disengages entirely.
        st["shieldPctMaxHp"] += g("reviveHpPct") / 100.0
        # Attack speed granted by a PASSIVE rather than the stat line. There was
        # no key for this at all, so Guinsoo's 32% and Youmuu's 25% were lost.
        st["baseAsPct"] += g("asPctPassive") * _stack_progress
        # Critical rate granted by a PASSIVE, the same idea. Yun Tal Wildarrows
        # (7.3) prints 0% crit and earns 25% by attacking, so its stat line says
        # nothing about the one stat it exists for, and a crit item read as
        # having no crit loses every comparison it should win.
        st["crit"] += g("critPctPassive") / 100.0 * _stack_progress
        st["critDamagePerExcessCrit"] += g("critDamagePerExcessCrit")
        # "Every Nth attack deals ..." (Hullbreaker's Skipper). Emphatically NOT
        # a spellblade and NOT an on-hit: it fires once per N autos, so only 1/N
        # of attacks carry it. Modelled as an averaged on-hit, scaled by the
        # ranged multiplier where the item has one.
        _n = g("everyNthAttack")
        if _n >= 2:
            _mult = (g("everyNthRangedMult") / 100.0
                     if (_rngd and fx.get("everyNthRangedMult")) else 1.0)
            st["onHitPhys"] += g("everyNthBaseAdPct") / 100.0 * st["baseAd"] * _mult / _n
            st["onHitPctMaxHp"] += g("everyNthPctMaxHp") / 100.0 * _mult / _n
            st["onHitPctOwnMaxHp"] += (
                g("everyNthPctOwnMaxHp") / 100.0 * _mult / _n)
            # Flat every-Nth damage (Kraken Slayer's "Every third attack") is
            # averaged across autos. Its missing-health multiplier is averaged
            # over the same fight-wide target-health decay used for BORK.
            st["onHitPhys"] += (g("everyNthRangedFlat") if (_rngd and fx.get("everyNthRangedFlat"))
                                else g("everyNthFlat")) / _n
            st["onHitPctMissingHp"] += g("everyNthMissingHpPct") / 100.0 / _n
        # "Gain 25 Attack Damage OR 50 Ability Power (Adaptive)" grants exactly
        # ONE. Storing both as adFlatPassive+apFlatPassive handed Lucian 25 AD
        # AND 50 AP off Nashor's. Pick by the kit's primary damage type; using
        # the marginal-value probe here would recurse (it calls resolve_stats).
        if fx.get("adaptiveAdFlat") or fx.get("adaptiveApFlat"):
            if _prefers_ap(name):
                st["ap"] += g("adaptiveApFlat")
            else:
                st["bonusAd"] += g("adaptiveAdFlat")
        _dr_key = "drPctRanged" if _rngd and fx.get("drPctRanged") else (
            "drPctMelee" if fx.get("drPctMelee") else "drPct")
        st["dr"] = max(st["dr"], g(_dr_key) / 100.0)
        _delay_key = ("damageDelayPctRanged" if _rngd
                      else "damageDelayPctMelee")
        st["damageDelayPct"] = max(
            st["damageDelayPct"], g(_delay_key) / 100.0)
        st["damageDelayDurationS"] = max(
            st["damageDelayDurationS"], g("damageDelayDurationS"))
        # TYPED damage reduction. Force of Nature reduces incoming MAGIC
        # damage only; charging it through the all-damage channel would
        # roughly double its worth against a mixed enemy team.
        st["drMagic"] = max(st["drMagic"], g("drMagicPct") / 100.0)
        st["critDamageReductionPct"] = max(
            st.get("critDamageReductionPct", 0.0),
            g("critDamageReductionPct") / 100.0)
        st["drPhys"] = max(st["drPhys"], g("drPhysPct") / 100.0)
        st["adFlatPassive"] = g("adFlatPassive")
        st["bonusAd"] += g("adFlatPassive")
        st["bonusAd"] += st["baseAd"] * g("adBasePctPassive") / 100.0
        bonus_hp_ad_pct += g("adFromBonusHpPct") / 100.0
        st["ap"] += g("apFlatPassive")
        st["haste"] += g("hasteFlatPassive")
        st["basicHaste"] += g("basicHasteFlatPassive")
        st["ultimateHaste"] += g("ultimateHasteFlatPassive")
        st["mana"] += g("manaFlatPassive")
        st["hp"] += g("hpFlatPassive"); st["bonusHp"] += g("hpFlatPassive")
        st["bonusMs"] += g("msFlat") + st["baseMs"] * g("msPct") / 100.0
        # Mana conversions are DEFERRED, not applied here: runes add mana after
        # this loop (Manaflow Band grants 300), and a resourceless kit zeroes it
        # later still. Converting now used the wrong mana and needed the total
        # subtracting back out again for noResource champions.
        mana_conv["ad"] += g("adFromManaPct")
        mana_conv["ap"] += g("apFromManaPct")
        mana_conv["hp"] += g("hpFromManaPct")
        st["ap"] += g("apFromBonusHpPct") / 100.0 * st["bonusHp"]
        st["mrShred"] = max(st["mrShred"], g("mrShredPct") / 100.0)
        st["mrShredFlat"] += g("mrShredFlat")
        # Percent resists from a PASSIVE (Amaranth's Endurance at average
        # in-combat stacks; the override stores the pre-averaged value).
        st["armor"] *= 1 + g("armorPctPassive") / 100.0
        st["mr"] *= 1 + g("mrPctPassive") / 100.0
        st["apAmp"] += g("apAmpPct") / 100.0
        st["hastePct"] += g("hastePctPassive") / 100.0
        st["cdRefundPctPerAuto"] += g("cdRefundPctPerAuto")
        st["cleaveFlat"] += g("cleaveFlat")
        st["cleavePctBonusHp"] += g("cleavePctBonusHp") / 100.0
        st["cleaveSecondaryFlat"] += g("cleaveSecondaryFlat")
        st["cleaveSecondaryPctBonusHp"] += g("cleaveSecondaryPctBonusHp") / 100.0
        if g("cleaveRangedMult"):
            st["cleaveRangedMult"] = g("cleaveRangedMult") / 100.0
        st["healShieldAmp"] += g("healShieldAmpPct") / 100.0
        # Target-side and CC channels. None of these had a reader in either
        # engine; grievousWoundsPct in particular has been exported on five
        # items since anti-heal went in and was consumed by nothing.
        st["grievousWounds"] = max(st["grievousWounds"], g("grievousWoundsPct") / 100.0)
        st["shieldCut"] = max(st["shieldCut"], g("shieldCutPct") / 100.0)
        st["basicAttackDr"] = max(st["basicAttackDr"], g("basicAttackDrPct") / 100.0)
        st["targetAsSlow"] = max(st["targetAsSlow"], g("targetAsSlowPct") / 100.0)
        # Cleanses and spell shields DO stack: two shields block two abilities.
        st["ccRemoval"] += g("ccRemoval")
        st["stasisSec"] = max(st["stasisSec"], g("stasisSec"))
        st["cloneAdPct"] = max(st["cloneAdPct"], g("cloneAdPct"))
        st["cloneAsFromCritPct"] = max(st["cloneAsFromCritPct"], g("cloneAsFromCritPct"))
        st["cloneLifetimeS"] = max(st["cloneLifetimeS"], g("cloneLifetimeS"))
        st["cloneMaxCount"] = max(st["cloneMaxCount"], g("cloneMaxCount"))  # e.g. Harmonic Echo
        if g("timedArmorPct") or g("timedMrPct"):
            st["timedSteroids"].append({
                "stat": "item-resist",
                "asPct": 0.0, "adFlat": 0.0, "armorFlat": 0.0,
                "mrFlat": 0.0,
                "armorPct": g("timedArmorPct") / 100.0,
                "mrPct": g("timedMrPct") / 100.0,
                "drPct": 0.0,
                "durationS": g("timedResistDurationS") or 3.0,
                "cooldownS": g("timedResistCooldownS") or 3.0,
            })
        if (g("delayedMrFlat") or g("delayedArmorFlat")
                or g("delayedBonusArmorPct") or g("delayedBonusMrPct")):
            st["delayedStats"].append({
                "armorFlat": g("delayedArmorFlat"),
                "mrFlat": g("delayedMrFlat"),
                "bonusArmorPct": g("delayedBonusArmorPct") / 100.0,
                "bonusMrPct": g("delayedBonusMrPct") / 100.0,
                "tenacityPct": g("delayedTenacityPct") / 100.0,
                "msPct": g("delayedMsPct") / 100.0,
                "activationS": g("delayedActivationS"),
            })
        if g("rampDefenseAttacks"):
            st["attackRampDefenses"].append({
                "attacks": int(g("rampDefenseAttacks")),
                "armorFlat": g("rampArmorFlat"),
                "mrFlat": g("rampMrFlat"),
            })

    # Bloodmail's Tyranny scales from the completed build's total bonus Health,
    # so defer it until every item and rune stat has been collected.
    if bonus_hp_ad_pct:
        st["bonusAd"] += bonus_hp_ad_pct * st["bonusHp"]

    for _k, _v in (bonus or {}).items():  # marginal-value probe
        _apply_stat(st, _k, _v)

    # runes (numeric models: bonus AD, on-hit, procs, amp, move speed, haste)
    ragg = {"bonusAd": 0.0, "bonusAp": 0.0,
            "onHitFlat": 0.0, "onHitAdRatio": 0.0,
            "onHitApRatio": 0.0, "ampPct": 0.0}
    rune_hp_pct = 0.0
    ms_amp = 0.0
    _champ = CHAMPS.get(name) or {}
    auto_centric = (CHAMP_CLASS.get(name) == "Marksman"
                    or "onHit" in (_champ.get("mechanics") or []))
    ks, mn = RUNE_FX.get("keystones", {}), RUNE_FX.get("minors", {})
    for rn in rune_names or []:
        if rn == "Sudden Impact" and not can_trigger_sudden_impact(name):
            # Flash is not a repeatable kit trigger.
            continue
        r = ks.get(rn) or mn.get(rn)
        if not r:
            # fall back to the LLM-extracted numeric model
            fx = RUNE_ENGINE.get(rn) or {}
            g = lambda k: _lvl_range(fx[k], level) if k in fx else 0.0  # noqa: E731
            # Ally-gated runes (Guardian, Font of Life) only pay out with an
            # ally in range. Applied here, before any key is read, so every part
            # of the rune is discounted together.
            if rn in ALLY_GATED_RUNES:
                _up = _ally_uptime(name)
                fx = {k: ({"lvlRange": [x * _up for x in v["lvlRange"]]}
                          if isinstance(v, dict) and "lvlRange" in v
                          else (v * _up if isinstance(v, (int, float)) else v))
                      for k, v in fx.items()}
                g = lambda k: _lvl_range(fx[k], level) if k in fx else 0.0  # noqa: E731
            # Auto-gated runes (Empowerment: "3 consecutive attacks") only reach
            # full value on auto-centric kits; casters proc them unreliably.
            if rn in AUTO_GATED_RUNES:
                champ = CHAMPS.get(name) or {}
                auto_centric = (CHAMP_CLASS.get(name) == "Marksman"
                                or "onHit" in (champ.get("mechanics") or []))
                if not auto_centric:
                    scaled = {}
                    for k, v in fx.items():
                        if isinstance(v, dict) and "lvlRange" in v:
                            scaled[k] = {"lvlRange": [x * 0.45 for x in v["lvlRange"]]}
                        elif isinstance(v, (int, float)):
                            scaled[k] = v * 0.45
                        else:
                            scaled[k] = v
                    fx = scaled
                    g = lambda k: _lvl_range(fx[k], level) if k in fx else 0.0  # noqa: E731
            if g("requiresChampionCc") and _cc_depth(name) <= 0:
                continue
            adaptive_ad, adaptive_ap = g("adaptiveAd"), g("adaptiveAp")
            if adaptive_ad or adaptive_ap:  # adaptive: follow the build's dominant stat
                if st["ap"] >= st["bonusAd"]:
                    st["ap"] += adaptive_ap
                else:
                    st["bonusAd"] += adaptive_ad
            st["bonusAd"] += g("bonusAd")
            st["ap"] += g("bonusAp")
            st["haste"] += g("hasteFlat")
            st["hp"] += g("hpFlat"); st["bonusHp"] += g("hpFlat")
            # Mana is not a dead stat: it feeds the AD/AP-from-mana conversions
            # (Muramana, Archangel's). Manaflow Band's 300 was being dropped.
            st["mana"] += g("manaFlat")
            st["armor"] += g("armorFlat")
            st["mr"] += g("mrFlat")
            # Legend: Tenacity shipped as an empty {} in rune_engine.json, so
            # the exporter dropped it and the rune the advisor picks against
            # heavy-CC comps never reached the bundle at all.
            st["tenacity"] = 1 - (1 - st["tenacity"]) * (1 - g("tenacityPct") / 100.0)
            st["armor"] *= 1 + g("armorPct") / 100.0
            st["mr"] *= 1 + g("mrPct") / 100.0
            if g("conditionalArmorFlat") or g("conditionalMrFlat"):
                st["timedSteroids"].append({
                    "asPct": 0.0, "adFlat": 0.0,
                    "armorFlat": g("conditionalArmorFlat"),
                    "mrFlat": g("conditionalMrFlat"),
                    "armorPct": 0.0, "mrPct": 0.0, "drPct": 0.0,
                    "durationS": g("conditionalResistDurationSec") or 1.5,
                    "cooldownS": float("inf"),
                })
            if g("timedResistFlat") or g("timedBonusArmorRatio") or g("timedBonusMrRatio"):
                st["timedSteroids"].append({
                    "asPct": 0.0, "adFlat": 0.0,
                    "armorFlat": g("timedResistFlat"),
                    "mrFlat": g("timedResistFlat"),
                    "armorPct": 0.0, "mrPct": 0.0,
                    "bonusArmorPct": g("timedBonusArmorRatio") / 100.0,
                    "bonusMrPct": g("timedBonusMrRatio") / 100.0,
                    "drPct": 0.0,
                    "durationS": g("timedResistDurationSec") or 2.5,
                    "cooldownS": float("inf"),
                })
            # Font of Life: a self+ally heal. The ally half is priced by
            # support_value via runeAllyHealPerSec.
            _heal = g("healPctMaxHp") / 100.0 * st["hp"] + g("healApRatio") / 100.0 * st["ap"]
            # Ingenious Hunter is a RUNE, so its item haste is read here. It
            # was first written into the item loop, which never sees it.
            st["itemHaste"] += g("itemHasteFlat")
            st["runeHealPerSec"] += _heal / FONT_PROC_EVERY
            # Fleet Footwork. Assumed once per 9 seconds, the same convention
            # the curated healPerProc key uses; the rune states no cadence.
            st["runeHealPerSec"] += g("healFlat") / RUNE_PROC_EVERY
            # Takedown runes stay inert in every ordinary 1v1. Their values are
            # carried to damage_scenarios(), which alone has an explicit
            # sequential-kill gate and can therefore activate them honestly.
            for _key in (
                "takedownHealLostHpPct", "takedownExpectedMissingHpPct",
                "takedownResourceMaxPct", "takedownMoveSpeedFlat",
                "takedownMoveSpeedDurationSec", "takedownAdaptiveForceBase",
                "takedownAdaptiveForcePerKill", "takedownDurationSec",
            ):
                st[_key] = max(st.get(_key, 0.0), g(_key))
            st["runeAllyHealPerSec"] += (g("allyHealPctMaxHp") / 100.0 * st["hp"]
                                         + g("healApRatio") / 100.0 * st["ap"]) / FONT_PROC_EVERY
            # Guardian: shields YOU and the ally. Neither half was applied at
            # all -- the keystone's entire effect was being dropped. Note bonus
            # HP and max HP are different scalings: Guardian reads "+ 6% bonus
            # Health", and charging it off MAX HP nearly doubled the shield.
            _sh = (g("shieldFlat")
                   + g("shieldPctMaxHp") / 100.0 * st["hp"]
                   + g("shieldPctBonusHp") / 100.0 * st["bonusHp"]
                   + g("shieldBonusAdRatio") / 100.0 * st["bonusAd"]
                   + g("shieldApRatio") / 100.0 * st["ap"])
            aery_shield_share = (0.65 if (rn == "Aery" and
                (CHAMP_CLASS.get(name) == "Enchanter" or _champ.get("role") == "Support"))
                else 0.25 if rn == "Aery" else 0.0)
            if rn == "Aery":
                st["allyShield"] += _sh * aery_shield_share
            else:
                st["shield"] += _sh
                st["allyShield"] += g("allyShieldFlat") + (_sh - g("shieldFlat")
                                                           if g("allyShieldFlat") else 0.0)
            ragg["onHitFlat"] += g("onHitFlat")
            # Brutal reads "5 (+6% Bonus Attack Damage + 3% Ability Power)".
            # Both engines charged the flat 5 and dropped both ratios.
            ragg["onHitAdRatio"] += g("onHitAdRatio") / 100.0
            ragg["onHitApRatio"] += g("onHitApRatio") / 100.0
            ragg["ampPct"] += g("ampPct") / 100.0
            if g("rampAbilityAmpPct"):
                st["rampDamageAmps"].append({
                    "damagePct": 0.0,
                    "abilityPct": g("rampAbilityAmpPct") / 100.0,
                    "stacks": max(1, int(g("rampAbilityAmpStacks") or 1)),
                    "secondsPerStack": g("rampAbilityAmpSecondsPerStack") or 1.0,
                    "source": rn,
                })
            if g("postAttackAmpPct") and g("postAttackArmHits"):
                st["attackArmedDamageAmps"].append({
                    "pct": g("postAttackAmpPct") / 100.0,
                    "hits": max(1, int(g("postAttackArmHits"))),
                    "source": rn,
                })
            if g("targetAboveAmpPct") and g("targetAboveHpPct"):
                st["targetThresholdAmps"].append({
                    "pct": g("targetAboveAmpPct") / 100.0,
                    "aboveHpPct": g("targetAboveHpPct") / 100.0,
                    "source": rn,
                })
            # Ability amplification from a RUNE. The same key was read for
            # items but never here, so Battle Zeal's ramping ability damage
            # ("up to a maximum of 6%") was extracted, stored, and dropped.
            st["abilityAmp"] += g("abilityAmpPct") / 100.0
            st["ultAmp"] += (g("ultAmpPctAoe") if name in AOE_ULTS
                             else g("ultAmpPct")) / 100.0
            proc_hits = max(1, int(g("burstProcHits") or 1))
            proc_mult = (g("rangedDamageMultiplier") / 100.0
                         if g("rangedDamageMultiplier")
                         and CHAMP_CLASS.get(name, "") in RANGED_CLASSES else 1.0)
            proc_mult *= 1.0 - aery_shield_share
            proc_flat = (g("burstProcFlat")
                         + g("burstProcBonusHpRatio") / 100.0 * st["bonusHp"]) * proc_mult
            proc_condition = fx.get("burstProcCondition")
            if proc_condition == "targetBelowHalfInWindow":
                st["conditionalProcs"].append({
                    "need": 0.5, "flat": proc_flat * proc_hits,
                    "adRatio": g("burstProcAdRatio") * proc_hits * proc_mult,
                    "apRatio": g("burstProcApRatio") * proc_hits * proc_mult,
                    "type": fx.get("burstProcType", "magic"),
                    "cd": g("burstProcCdSec") or float("inf"),
                    "arm": g("burstProcArmSec"), "label": rn,
                })
            else:
                add_proc(flat=proc_flat * proc_hits,
                     adRatio=g("burstProcAdRatio") / 100.0 * proc_hits * proc_mult,
                     # burstProcApRatio was read by neither engine, so every AP
                     # build undervalued Aery, Arcane Comet, Tyrant and Chain
                     # Assault by their entire AP half.
                     apRatio=g("burstProcApRatio") / 100.0 * proc_hits * proc_mult,
                     type=fx.get("burstProcType", "magic"), label=rn,
                     cd=g("burstProcCdSec"), arm=g("burstProcArmSec"))
            continue
        gate = 0.45 if (rn in AUTO_GATED_RUNES and not auto_centric) else 1.0
        st["bonusMs"] += st["baseMs"] * r.get("msPctAvg", 0) / 100.0
        st["haste"] += r.get("hasteFlat", 0)
        ms_amp += r.get("msAmpPct", 0) / 100.0
        st["baseAsPct"] += r.get("asPctAvg", 0) * gate
        if rn == "Lethal Tempo" and r.get("fullStacks"):
            ranged = CHAMP_CLASS.get(name, "") in RANGED_CLASSES
            attack_gate = 1.0 if name == "Master Yi" else gate
            st["lethalTempo"] = {
                "asPctPerStack": float(r.get("asPctPerStackRanged" if ranged
                                              else "asPctPerStackMelee", 0)) * attack_gate,
                "fullStacks": int(r.get("fullStacks", 6)),
                "bulletBase": (lambda pair: float(pair[0])
                    + (float(pair[-1]) - float(pair[0])) * (level - 1) / 14.0)(
                        r.get("bulletBaseRangeRanged" if ranged else
                              "bulletBaseRangeMelee", [0, 0])) * attack_gate,
                "bulletBonusAsScale": float(r.get(
                    "bulletBonusAsScaleRanged" if ranged else
                    "bulletBonusAsScaleMelee", 0)) * attack_gate,
            }
        st["hp"] += r.get("hpFlat", 0)
        st["bonusHp"] += r.get("hpFlat", 0)
        rune_hp_pct += float(r.get("hpPct", 0) or 0) / 100.0
        st["dr"] = max(st["dr"], r.get("drPct", 0) / 100.0)
        st["healShieldAmp"] += r.get("healShieldAmpPct", 0) / 100.0
        st["runeHealPerSec"] += r.get("healPerSec", 0) + r.get("healPerProc", 0) / 9.0
        if r.get("healPctMelee") or r.get("healPctRanged"):
            heal_pct = (r.get("healPctRanged", r.get("healPctMelee", 0))
                        if CHAMP_CLASS.get(name, "") in RANGED_CLASSES
                        else r.get("healPctMelee", r.get("healPctRanged", 0)))
            st["conquerorHealPct"] = max(st["conquerorHealPct"], heal_pct / 100.0)
            st["conquerorRampS"] = max(st["conquerorRampS"],
                                       float(r.get("stackRampSec", 3) or 3))
        if r.get("healPctMaxHp") or r.get("allyHealPctMaxHp") or r.get("healApRatio"):
            # Font of Life has an explicit 15s cooldown and 130% melee
            # effectiveness. Its ally gate is handled as a single uptime
            # factor so the self and ally halves cannot be paid separately.
            up = _ally_uptime(name) if rn in ALLY_GATED_RUNES else 1.0
            melee_mult = (float(r.get("meleeMultiplier", 1.0) or 1.0)
                          if CHAMP_CLASS.get(name, "") not in RANGED_CLASSES else 1.0)
            period = float(r.get("procEverySec", FONT_PROC_EVERY) or FONT_PROC_EVERY)
            self_heal = (float(r.get("healPctMaxHp", 0) or 0) / 100.0 * st["hp"]
                         + float(r.get("healApRatio", 0) or 0) / 100.0 * st["ap"])
            ally_heal = (float(r.get("allyHealPctMaxHp", 0) or 0) / 100.0 * st["hp"]
                         + float(r.get("healApRatio", 0) or 0) / 100.0 * st["ap"])
            st["runeHealPerSec"] += self_heal * up * melee_mult / period
            st["runeAllyHealPerSec"] += ally_heal * up * melee_mult / period
        # Vamp from a rune. Only items and the LLM rune path fed these, so a
        # curated rune granting omnivamp or lifesteal healed for nothing.
        st["omnivampPct"] += r.get("omnivampPct", 0) / 100.0
        st["lifestealPct"] += r.get("lifestealPct", 0) / 100.0
        st["physicalVampPct"] += r.get("physVampPct", 0) / 100.0
        if r.get("procOwnMaxHpPct"):
            ranged_mult = (r.get("rangedMultiplier", 1.0)
                           if CHAMP_CLASS.get(name, "") in RANGED_CLASSES else 1.0)
            st["graspPctOwnHp"] += float(r["procOwnMaxHpPct"]) * ranged_mult
            st["graspHealPctOwnHp"] += float(r.get("healOwnMaxHpPct", 0)) * ranged_mult
            st["graspEvery"] = r.get("procEverySec", 5)
            st["graspArmSec"] = r.get("firstProcArmSec", 3)
        if "bonusAdPerStackRange" in r:
            lo, hi = r["bonusAdPerStackRange"]
            per_stack = lo + (hi - lo) * (level - 1) / 14.0
            amount = per_stack * r.get("burstStacks", 6)
            if name == "Darius" and rn == "Conqueror":
                st["conquerorAdPerStack"] = per_stack
            elif r.get("adaptive") and st["ap"] >= st["bonusAd"]:
                ap_lo, ap_hi = r.get("bonusApPerStackRange", [lo, hi])
                ragg["bonusAp"] += (ap_lo + (ap_hi - ap_lo)
                                     * (level - 1) / 14.0) * r.get("burstStacks", 6)
            else:
                ragg["bonusAd"] += amount
        ragg["bonusAd"] += r.get("bonusAdAtStacks", 0)
        if "bonusAdRange" in r:
            lo, hi = r["bonusAdRange"]
            ragg["bonusAd"] += lo + (hi - lo) * (level - 1) / 14.0
        if "onHit" in r:
            ragg["onHitFlat"] += r["onHit"].get("flat", 0)
            ragg["onHitAdRatio"] += r["onHit"].get("adRatio", 0)
        if "burstProc" in r:
            p = r["burstProc"]
            cond = p.get("condition")
            if cond == "targetBelowHalfInWindow":
                # Checked later against the simulated rotation rather than
                # assumed: the proc is earned only if this champion's damage
                # actually takes the target below half health.
                _soul_bands = p.get("assumedSoulsByBand")
                _souls = p.get("assumedSouls", 0)
                if isinstance(_soul_bands, dict):
                    _souls = float(_soul_bands.get(condition_band, _souls) or 0)
                    st["conditionalEffects"].append({
                        "source": rn,
                        "label": "Dark Harvest souls (16 is a strong-game scenario, not a cap)",
                        "band": condition_band,
                        "value": _souls,
                        "floor": float(_soul_bands.get("floor", 0) or 0),
                        "expected": float(_soul_bands.get("expected", 0) or 0),
                        "ceiling": float(_soul_bands.get("ceiling", 0) or 0),
                    })
                flat = p.get("flat", 0) + p.get("perSoul", 0) * _souls
                st["conditionalProcs"].append(
                    {"need": 0.5, "flat": flat, "adRatio": p.get("adRatio", 0),
                     "apRatio": p.get("apRatio", 0), "type": p.get("type", "magic"),
                     "cd": _lvl_range(p.get("cdSec") or 0, level) or float("inf"),
                     "arm": _lvl_range(p.get("armSec") or 0, level)})
            elif cond != "targetBelow50":
                lo, hi = p.get("baseRange", [p.get("flat", 0)] * 2)
                add_proc(flat=lo + (hi - lo) * (level - 1) / 14.0,
                         # PERCENT, divided once here. This file used to store
                         # Electrocute as a fraction (0.1) and Dark Harvest as a
                         # percent (10) for the same 10%; each engine was right
                         # about one of them and wrong about the other.
                         adRatio=p.get("adRatio", 0) / 100.0,
                         apRatio=p.get("apRatio", 0) / 100.0,
                         type=p.get("type", "physical"), label=rn,
                         cd=_lvl_range(p.get("cdSec") or 0, level),
                         arm=_lvl_range(p.get("armSec") or 0, level))
        _amp = r.get("ampPct", 0)
        if rn == "First Strike" and _amp:
            st["timedDamageAmps"].append({"pct": _amp, "durationS": 3.0,
                                           "source": rn})
        elif rn == "Coup de Grace" and _amp:
            st["targetThresholdAmps"].append({"pct": _amp,
                                               "belowHpPct": 0.40,
                                               "source": rn})
        else:
            ragg["ampPct"] += _amp
        if r.get("ampSelfLowPct"):
            ragg["ampPct"] += (float(r.get("ampSelfLowPct", 0) or 0)
                                * float(r.get("expectedLowHealthUptime", 0) or 0))
        if r.get("healPerProcRange"):
            lo, hi = r["healPerProcRange"]
            base_heal = lo + (hi - lo) * (level - 1) / 14.0
            heal = (base_heal
                    + float(r.get("healBonusAdRatio", 0) or 0) / 100.0 * st["bonusAd"]
                    + float(r.get("healApRatio", 0) or 0) / 100.0 * st["ap"])
            st["runeHealPerSec"] += heal / float(r.get("procEverySec", 9) or 9)
        if r.get("healFlatPerTrigger") or r.get("healMissingHpPct"):
            missing = st["hp"] * float(r.get("expectedMissingHpPct", 40) or 40) / 100.0
            heal = (float(r.get("healFlatPerTrigger", 0) or 0)
                    + float(r.get("healMissingHpPct", 0) or 0) / 100.0 * missing)
            if CHAMP_CLASS.get(name, "") not in RANGED_CLASSES:
                heal *= float(r.get("meleeMultiplier", 1) or 1)
            st["runeHealPerSec"] += heal / float(r.get("healDurationSec", 5) or 5)
    st["bonusAd"] += ragg["bonusAd"]
    st["ap"] += ragg["bonusAp"]
    if rune_hp_pct:
        gain = st["hp"] * rune_hp_pct
        st["hp"] += gain
        st["bonusHp"] += gain
    st["runeOnHitFlat"] = (ragg["onHitFlat"]
                           + ragg["onHitAdRatio"] * st["bonusAd"]
                           + ragg["onHitApRatio"] * st["ap"])
    st["damageAmp"] += ragg["ampPct"]
    st["bonusMs"] *= 1 + ms_amp  # Celerity amplifies all MS bonuses

    # kit steroids (max rank), incl. conversions like Warpath bonusMS -> AD
    f = FORMULAS.get(name, {}).get("abilities", {})
    st["timedSteroids"] = list(st.get("timedSteroids") or [])
    for _ab_slot, ab in f.items():
        rank = (sum(unlock <= level for unlock in ULT_LEVELS) - 1
                if name == "Master Yi" and _ab_slot == "4" else 3)
        if rank < 0:
            continue
        for effect in ab.get("effects") or []:
            if _ab_slot == "4" and effect.get("kind") == "armorPen":
                st["ultimateArmorPen"].append({
                    "pct": _scale_val(effect.get("pct"), 3, level) / 100.0,
                    "durationS": float(effect.get("durationS") or 0.0),
                })
            elif _ab_slot == "4" and effect.get("kind") == "invulnerability":
                st["ultimateInvulnS"] = max(
                    st.get("ultimateInvulnS", 0.0),
                    float(effect.get("durationS") or 0.0))
        for s in ab.get("steroids") or []:
            stat = s.get("stat")
            if stat == "armorPen":
                order = (GUIDE_META.get(name) or {}).get("skillOrder") or {}
                points = sum(unlock <= level for unlock in order.get(_ab_slot, []))
                if points:
                    st["pctPenFactors"].append(_scale_val(s.get("pct"), points - 1, level) / 100)
                continue
            # Rockets use the Fishbones damage component. Pow-Pow's speed
            # belongs to the minigun, and Get Excited needs a prior takedown.
            if name == "Jinx" and (_ab_slot == "P" or (_ab_slot == "1" and stat == "attackSpeed")):
                continue
            pct = _scale_val(s.get("pct"), rank, level) if s.get("pct") is not None else 0.0
            if s.get("from") == "bonusMs" and stat == "ad" and pct:
                continue  # applied after MS totals below
            # Ability buffs were applied permanently. Xin Zhao's E gives +67.5%
            # attack speed for FIVE seconds and the sim used it for the whole
            # fight. Duration is structured on nine steroids and stated in prose
            # on forty-two more, so both are read; anything with neither stays
            # permanent, which is right for passives.
            # Scrapes alternate between "0.75s" and "5 seconds"; both are
            # duration evidence, and missing the abbreviated form turns
            # Fiora's Riposte peak into permanent 100% damage reduction.
            note_s = re.search(r"(\d+(?:\.\d+)?)\s*(?:seconds?|s)\b",
                               str(s.get("note") or ""), re.I)
            duration = (s.get("durationS") if isinstance(s.get("durationS"), (int, float))
                        else float(note_s.group(1)) if note_s else None)
            if duration and duration > 0:
                cds = ab.get("cooldowns") or []
                st["timedSteroids"].append({
                    "stat": stat,
                    "slot": _ab_slot,
                    "asPct": (pct or _scale_val(s.get("flat"), 3, level)) if stat == "attackSpeed" else 0.0,
                    "adFlat": _scale_val(s["flat"], 3, level) if stat == "ad" and s.get("flat") else 0.0,
                    "armorFlat": _scale_val(s["flat"], 3, level) if stat == "armor" and s.get("flat") else 0.0,
                    "mrFlat": _scale_val(s["flat"], 3, level) if stat == "mr" and s.get("flat") else 0.0,
                    "armorPct": (pct / 100.0) if stat == "armor" and s.get("pct") is not None else 0.0,
                    "mrPct": (pct / 100.0) if stat == "mr" and s.get("pct") is not None else 0.0,
                    "drPct": (pct / 100.0) if stat == "damageReduction" else 0.0,
                    "durationS": float(duration),
                    "cooldownS": _scale_val(cds, 3, level) if cds else 12.0,
                })
            # Defensive timed steroids are averaged in _for_window. Applying
            # them here as permanent stats would make a six-second Ball Curl
            # active for the entire fight and inflate both armor-scaling damage
            # and effective health in short/long windows alike.
            if duration and duration > 0 and stat in ("armor", "mr"):
                continue
            if stat == "attackSpeed":
                st["baseAsPct"] += pct or _scale_val(s.get("flat"), 3, level)
            elif stat == "ad" and s.get("flat"):
                st["bonusAd"] += _scale_val(s["flat"], 3, level)
            elif stat == "moveSpeed" and pct:
                st["bonusMs"] += st["baseMs"] * pct / 100.0 * 0.5  # avg uptime
            elif stat in ("armor", "mr") and s.get("flat"):
                st[stat] += _scale_val(s["flat"], 3, level)
                if s.get("from") == "ap" and pct:
                    st[stat] += st["ap"] * pct / 100.0
                elif s.get("pct") is not None:
                    st[stat] *= 1.0 + pct / 100.0
            elif stat in ("armor", "mr") and s.get("from") == "ap" and pct:
                st[stat] += st["ap"] * pct / 100.0
            elif stat in ("armor", "mr") and s.get("pct") is not None:
                st[stat] *= 1.0 + pct / 100.0
            elif stat == "damageReduction":
                # Flat damage reduction from a kit (Alistar's ultimate). Takes
                # the strongest source, mirroring how the rune path treats
                # drPct. A duration-bound parry (Fiora) is not a permanent
                # 100% reduction: it is averaged by _for_window just like an
                # attack-speed steroid. Only passive/permanent reductions land
                # directly in the displayed stat block.
                if not duration or duration <= 0:
                    st["dr"] = max(st["dr"], _scale_val(s.get("pct"), 3, level) / 100.0)
            elif stat == "hp":
                # Transform ultimates grant flat Health (Shyvana, Nasus,
                # Volibear). It is bonus HP, so shield/HP-scaling effects see it.
                _hp = _scale_val(s.get("flat"), 3, level)
                if not _hp and s.get("pct"):
                    _hp = st["hp"] * _scale_val(s["pct"], 3, level) / 100.0
                st["hp"] += _hp
                st["bonusHp"] += _hp
    # Zeri's Lightning Crash is refreshed by attacks. Crit-heavy builds keep
    # the overdrive online longer, so a fixed five-second uptime would under-
    # value the exact builds the ultimate is designed around.
    if name == "Zeri" and st.get("timedSteroids"):
        for _steroid in st["timedSteroids"]:
            _steroid["durationS"] = max(
                _steroid["durationS"],
                5.0 + (3.0 if st.get("crit", 0.0) >= 0.5 else 1.0))

    for ab in f.values():  # conversions last, after all MS sources counted
        for s in ab.get("steroids") or []:
            if s.get("from") == "bonusMs" and s.get("stat") == "ad" and s.get("pct") is not None:
                st["bonusAd"] += st["bonusMs"] * _scale_val(s["pct"], 3, level) / 100.0

    # Percent CDR (Ionian) is not flat haste: X% CDR == haste of 100X/(100-X).
    if st["hastePct"]:
        p = min(st["hastePct"], 0.9)
        st["haste"] += 100.0 * p / (1.0 - p)
    # Navori: each auto cuts remaining cooldowns, which is haste-equivalent
    # uptime. Approximated as haste; a real model needs per-cast cooldown state.
    if st["cdRefundPctPerAuto"]:
        st["haste"] += st["cdRefundPctPerAuto"] * 2.0

    # Guinsoo's Wrath: "Attacks ... no longer Critical Strike". The converted
    # magic damage is already in the item's onHitFlatMagic, so leaving crit
    # standing paid for the same conversion twice.
    if st.get("critDisabled"):
        st["crit"] = 0.0
        st["critMult"] = BASE_CRIT_MULT
        st["critDamagePerExcessCrit"] = 0.0

    # Infinity Edge "Limit Break": crit rate past 100% is wasted, so it converts
    # to crit DAMAGE. Runs here, once every crit source (items, runes) is summed.
    if st["critDamagePerExcessCrit"] and st["crit"] > 1.0:
        excess_pct = (st["crit"] - 1.0) * 100.0
        st["critMult"] += st["critDamagePerExcessCrit"] * excess_pct / 100.0
    st["crit"] = min(st["crit"], 1.0)

    # Crit is final, so the crit-gated increments can be paid at the rate this
    # build actually crits. The fx values they replaced folded them in at 100%.
    if on_crit["pctPen"]:
        st["pctPenFactors"].append(on_crit["pctPen"] / 100.0 * st["crit"])
    if on_crit["physVampPct"]:
        _v = on_crit["physVampPct"] / 100.0 * st["crit"]
        st["physicalVampPct"] += _v

    # Kit mechanics (extracted with evidence grounding) that change item math:
    #   fixedAttackSpeed — AS items don't speed this champion's attacks
    #   noResource       — mana items give nothing (Manamune conversion dies)
    #   doubleShot       — autos fire an extra partial shot (Lucian)
    #   reload           — magazine system throttles auto throughput (Graves)
    mech = {m.get("kind"): m for m in FORMULAS.get(name, {}).get("mechanics") or []}
    know = FORMULAS.get(name, {}).get("knowledge") or {}
    # knowledge may confirm resourcelessness even when the tooltip never says it
    if "noResource" not in mech and know.get("resource") in ("energy", "none"):
        mech["noResource"] = {"kind": "noResource", "evidence": "llm-knowledge"}
    if "noResource" in mech:
        st["mana"] = 0.0
    # Mana conversions land HERE: after items, after runes (Manaflow Band's 300),
    # and after a resourceless kit has zeroed mana -- so Manamune simply grants
    # nothing on Katarina rather than being granted and subtracted back.
    if mana_conv["ad"]:
        st["bonusAd"] += mana_conv["ad"] / 100.0 * st["mana"]
    if mana_conv["ap"]:
        st["ap"] += mana_conv["ap"] / 100.0 * st["mana"]
    if mana_conv["hp"]:
        _hp_mana = mana_conv["hp"] / 100.0 * st["mana"]
        st["hp"] += _hp_mana
        st["bonusHp"] += _hp_mana
    st["onHitPhys"] += st.get("onHitPctMana", 0.0) * st["mana"]
    st["onHitPhys"] += st.get("onHitPctOwnMaxHp", 0.0) * st["hp"]
    st["abilityProcFlatPhys"] = st.get("abilityHitPctMana", 0.0) * st["mana"]
    if st.get("allyTriggeredSelfEffects"):
        _events = _ally_trigger_events(name, st, level, SUPPORT_WINDOW)
        if st.get("runeAllyHealPerSec") or st.get("allyShield"):
            _events += 1
        for _effect in st["allyTriggeredSelfEffects"]:
            _uptime = min(1.0, (_events * _effect["durationS"])
                          / SUPPORT_WINDOW) if _events else 0.0
            st["baseAsPct"] += _effect["asPct"] * _uptime
            st["onHitMagic"] += _effect["onHitMagic"] * _uptime
            st["ap"] += _effect["apFlat"] * _uptime
            st["haste"] += _effect["hasteFlat"] * _uptime
    # Effects whose value depends on the completed build must be resolved only
    # after mana conversions and rune stats have landed.  This is the point at
    # which Sunfire sees all bonus health and Fimbulwinter sees final mana.
    if st.get("dotDpsBonusHpPct"):
        st["dotDps"] += st["dotDpsBonusHpPct"] / 100.0 * st["bonusHp"]
    if st.get("shieldPctMana"):
        _mana_mult = (st.get("shieldManaRangedMult", 1.0)
                      if CHAMP_CLASS.get(name, "") in RANGED_CLASSES else 1.0)
        _mana_shield = st["shieldPctMana"] * st["mana"] * _mana_mult
        st["shield"] += _mana_shield
        st["shieldManaComponent"] = _mana_shield
    if st.get("triggeredHealBonusArmorPct") or st.get("triggeredHealBonusMrPct") \
            or st.get("triggeredHealBonusHpPct"):
        st["triggeredHeal"] += (
            st.get("triggeredHealBonusArmorPct", 0.0) * max(0.0, st["armor"] - base("armor", 60))
            + st.get("triggeredHealBonusMrPct", 0.0) * max(0.0, st["mr"] - base("mr", 45))
            + st.get("triggeredHealBonusHpPct", 0.0) * st["bonusHp"])
    # Rabadon's "Overkill" multiplies TOTAL AP, so it must land after every AP
    # source above (items, runes, adaptive grants, Archangel's mana conversion).
    # It used to run BEFORE the mana conversions, contradicting this very
    # comment: Seraph's AP-from-mana escaped the 30% on every Deathcap build.
    if st["apAmp"]:
        st["ap"] *= 1 + st["apAmp"]
    # Adaptive on-hit (Gnaw) lands with FINAL stats. The old model paid the
    # flat 15 twice (once physical, once magic) and dropped the scaling half
    # entirely, which on an AP on-hit champion is most of the item.
    if adaptive_onhit["flat"] or adaptive_onhit["adPct"] or adaptive_onhit["apPct"]:
        _dmg = (adaptive_onhit["flat"] + adaptive_onhit["adPct"] * st["bonusAd"]
                + adaptive_onhit["apPct"] * st["ap"])
        if _prefers_ap(name):
            st["onHitMagic"] += _dmg
        else:
            st["onHitPhys"] += _dmg
    st["doubleShotMult"] = 1.0
    if "doubleShot" in mech:
        shot = mech["doubleShot"]
        pct = shot.get("secondShotPct", 50)
        for min_level, value in sorted(shot.get("secondShotPctByLevel") or [],
                                        key=lambda x: x[0]):
            if level >= min_level:
                pct = value
        pct = float(pct)
        st["doubleShotMult"] = 1 + pct / 100.0 * 0.6  # post-ability uptime approx
    # multiShot: one attack fires N projectiles (Graves' shotgun). Each pellet
    # rolls crit and carries on-hit, so this scales the whole auto — without it
    # the sim thinks such champions barely auto-attack.
    if "multiShot" in mech:
        shots = float(mech["multiShot"].get("shots", 1) or 1)
        per = float(mech["multiShot"].get("damagePerShotPct", 100) or 100)
        if name == "Twitch":
            st["extraBolts"] = max(st.get("extraBolts", 0.0), shots - 1.0)
            st["extraBoltAdPct"] = max(st.get("extraBoltAdPct", 0.0), per)
            st["piercingBoltDurationS"] = 5.0
        else:
            st["doubleShotMult"] *= max(1.0, shots * per / 100.0)
    st["reloadMag"] = float(mech["reload"].get("magazine", 2)) if "reload" in mech else 0.0

    st["ad"] = st["baseAd"] + st["bonusAd"]
    if "fixedAttackSpeed" in mech:
        st["as"] = st["baseAs"]  # attack speed does nothing for this kit
    else:
        as_pct = st["baseAsPct"]
        # Tier-2 knowledge: AS efficiency for kits that undervalue attack speed
        # WITHOUT an explicit reload model (reload takes precedence; no double dip)
        if not st["reloadMag"]:
            as_pct *= know.get("asEfficiency", 1.0)
        # Attack speed GROWS with level, and the engine used to ignore that
        # entirely -- every champion fought at its level-1 rate. The bonus from
        # levels is innate, so asEfficiency (which discounts ITEM attack speed
        # on kits that convert it poorly) must not touch it.
        # Stored, not recomputed downstream: _for_window and the clone path
        # both rebuild attack speed from baseAs, and each place that forgets
        # this term fights at the champion's level-1 rate. It is also how the
        # TS engine carries it, so the two cannot drift.
        st["innateAsBonus"] = level_as_bonus(name, level)
        st["as"] = min(st["baseAs"] * (1 + st["innateAsBonus"] + as_pct / 100.0),
                       AS_CAP)
    if st["reloadMag"]:
        # magazine of M shots then reload: throughput = M / (M/AS + reload).
        # Reload seconds from Tier-2 knowledge when available (tooltips are
        # qualitative here), else a documented 1s assumption.
        reload_s = know.get("reloadSeconds", 1.0)
        st["as"] = st["reloadMag"] / (st["reloadMag"] / st["as"] + reload_s)
    st["crit"] = min(st["crit"], 1.0)

    # A kit whose CRIT CHANCE is a damage stat and whose critical strikes deal
    # no extra damage. Only Ashe: Frost Shot reads "bonus physical damage equal
    # to 10% (+0-75% based on critical strike chance) of the attack's damage"
    # and "critical strikes do not deal any additional damage". critMult is set
    # to 1 rather than zeroing crit, because her attacks really do critically
    # strike -- they just pay out as the bonus, and on-crit item clauses fire.
    _auto_bonus = (FORMULAS.get(name, {}) or {}).get("autoBonus")
    if _auto_bonus:
        _ie = _auto_bonus.get("ieBonusPct", 0) if "infinity-edge" in item_slugs else 0
        st["autoBonusPct"] = (_auto_bonus.get("basePct", 0)
                              + (_auto_bonus.get("perCritPct", 0) + _ie) * st["crit"])
        if _auto_bonus.get("critDealsNoBonus"):
            st["critMult"] = 1.0

    # Ingenious Hunter shortens ITEM cooldowns, and it is a RUNE, so it is only
    # known after the item loop that created these procs. Applied here, and only
    # to procs whose source is an item: a keystone's cooldown is not item
    # haste's business.
    if st["itemHaste"]:
        _m = 100.0 / (100.0 + st["itemHaste"])
        for _pr in st["procs"]:
            if _pr["cd"] != float("inf") and _pr.get("label") in ITEMS:
                _pr["cd"] *= _m

    # Soul Transfer's Shadow Dance: clones that attack alongside you. A real,
    # in-combat physical damage stream that nothing modelled at all.
    #
    # Crits per second is crit rate x attack rate, each clone lives 4 seconds
    # and at most two exist at once, so the population is spawn rate x lifetime,
    # capped. Their damage is folded into the on-hit bundle DIVIDED BY attack
    # speed, the same way Titanic Cleave converts a per-second effect into a
    # per-auto one: a faster attacker dilutes a time-based stream across more
    # autos rather than multiplying it.
    if st["cloneAdPct"]:
        _alive = min(st["cloneMaxCount"] or 1,
                     st["crit"] * st["as"] * st["cloneLifetimeS"])
        _clone_as = min(AS_CAP, st["baseAs"]
                        * (1 + st.get("innateAsBonus", 0.0)
                           + st["cloneAsFromCritPct"] / 100.0 * st["crit"]))
        _clone_dps = _alive * _clone_as * (st["cloneAdPct"] / 100.0) * st["ad"]
        st["onHitPhys"] += _clone_dps / max(st["as"], 0.1)

    pct_pen = 1.0
    for p in st["pctPenFactors"]:
        pct_pen *= (1 - p)
    st["pctPen"] = 1 - pct_pen
    return st


def _mults(st: dict, target: dict) -> tuple[float, float]:
    armor = target["armor"] * (1 - st["armorShred"])
    armor = armor * (1 - st["pctPen"]) - st["flatPen"]
    # MR shred mirrors armour shred (Abyssal Mask, Bloodletter's Curse). Only
    # armour had a shred channel, so magic shred items did nothing.
    mr = target["mr"] * (1 - st["mrShred"]) - st["mrShredFlat"]
    mr = mr * (1 - st["pctMagicPen"]) - st["flatMagicPen"]
    return 100 / (100 + max(armor, 0)), 100 / (100 + max(mr, 0))


# Sustained-window auto uptime by class: melee champions can't stick to a
# target for a whole fight (kiting, peel), so their auto count is discounted in
# long windows. Ranged classes keep full uptime. (Attack range isn't scraped,
# so class is the proxy.)
MELEE_AUTO_UPTIME = 0.75
# Titanic Hydra arms Cleave on a timer ("Every 1.75 second(s), your next attack
# deals..."), so the interval is a property of the item, not of the extraction.
CLEAVE_EVERY = 1.75
RANGED_CLASSES = {"Marksman", "Mage", "Enchanter"}
# Runes whose trigger requires sustained basic attacking; casters get 45% value.
AUTO_GATED_RUNES = {"Empowerment", "Lethal Tempo"}


def can_trigger_sudden_impact(name: str) -> bool:
    """Whether the kit itself has a Sudden Impact trigger (Flash excluded).

    The raw mechanics tag is too noisy: Jinx is tagged `dash` because Chompers
    *interrupt enemy dashes*. Read the ability sentences instead, after
    removing enemy-dash references that describe crowd control rather than the
    champion moving.
    """
    text = " ".join(str(a.get("text") or "")
                    for a in (CHAMPS.get(name) or {}).get("abilities", []))
    text = re.sub(r"interrupt\w*\s+(?:their\s+|enemy\s+)?dashes?", "", text,
                  flags=re.I)
    return bool(re.search(
        r"\b(?:dash(?:es|ed|ing)?|blink(?:s|ed|ing)?|warp(?:s|ed|ing)?|"
        r"teleport(?:s|ed|ing)?|camouflag(?:e|ed|es|ing)|invisib(?:le|ility)|"
        r"stealth)\b", text, re.I))

# Runes whose value REQUIRES an ally beside you. Guardian only shields while
# "guarding allies within 350 units"; Font of Life heals "the lowest Health
# allied champion nearby". The engine simulates a 1v1, so it cannot see that
# condition and read them as a free shield/heal -- which is how a support
# keystone won the rune search on a solo jungler. Scaled by how much of a fight
# that role realistically spends next to an ally.
ALLY_GATED_RUNES = {"Guardian", "Font of Life"}
ALLY_UPTIME_BY_ROLE = {
    "Support": 0.90,   # glued to the carry: this is what the rune is designed for
    "Dragon": 0.75,    # botlane carry, usually with the support
    "Jungle": 0.30,    # alone in the jungle; only ganks and objectives
    "Baron": 0.25,     # solo lane
    "Mid": 0.30,
}


def _ally_uptime(name: str) -> float:
    return ALLY_UPTIME_BY_ROLE.get(CHAMP_ROLE.get(name, ""), 0.35)
CHAMP_CLASS: dict[str, str] = {c["name"]: c.get("class", "")
                               for c in _SITE.get("champions", [])}
CHAMP_ROLE: dict[str, str] = {c["name"]: c.get("role", "")
                              for c in _SITE.get("champions", [])}


for _c in CHAMPS.values():
    if _c.get("class"):
        CHAMP_CLASS.setdefault(_c["name"], _c["class"])
    if _c.get("role"):
        CHAMP_ROLE.setdefault(_c["name"], _c["role"])


def _mobility_profile(name: str) -> tuple[bool, bool]:
    """(needs_mobility, has_dash). A champion is mobility-reliant when it must
    fight at short / committed range with no safe poke: any melee, plus
    auto-attack marksmen (Graves, Lucian) who must stay in attack range. Ranged
    casters (mages, enchanters) keep their distance, so they value it less."""
    champ = CHAMPS.get(name, {})
    mechs = set(champ.get("mechanics") or [])
    cls = CHAMP_CLASS.get(name, "")
    melee = cls not in RANGED_CLASSES
    auto_marksman = cls == "Marksman" or "onHit" in mechs or "attackSpeed" in (champ.get("scalesWith") or [])
    ranged_caster = cls in ("Mage", "Enchanter")
    needs_mobility = (melee or auto_marksman) and not ranged_caster
    return needs_mobility, "dash" in mechs


def _auto_uptime(name: str, window: float, st: dict | None = None) -> float:
    if window <= 4.0:  # a burst combo happens at point blank either way
        return 1.0
    cls = CHAMP_CLASS.get(name, "")
    if cls in RANGED_CLASSES:
        return 1.0
    up = MELEE_AUTO_UPTIME
    # move speed lets a melee stick to its target -> more attacks land, and a
    # slow on the target closes distance exactly as your own speed does, so it
    # rides the same term. 330 is a champion's base move speed.
    if st is not None:
        relative_ms = st.get("bonusMs", 0.0) + st.get("targetSlow", 0.0) * 330.0
        up = min(0.93, up + relative_ms * 0.0016)
    return up


_ORDINALS = {"second": 2, "other": 2, "two": 2, "third": 3, "three": 3,
             "fourth": 4, "four": 4, "fifth": 5, "five": 5, "sixth": 6, "six": 6}


def charges_spellblade(ability: dict) -> bool:
    """Whether activating this ability should charge a Spellblade proc.

    Almost every ability does.  The exception is an ability whose damage is
    delivered ENTIRELY through basic attacks *and* whose stored cooldown is the
    placeholder 1.0 -- three abilities on the whole roster, and all three are
    misrepresented by that number:

      Jinx     Switcheroo!             a weapon stance swap
      Vi       Excessive Force         2 charges, one every 8-11s (its own note)
      Heimerdinger  H-28G Turret       a turret placement, up to 3 held

    Read as a real one-second cooldown, each of these is 8 or 9 casts in an
    eight-second window, which saturates Spellblade at its maximum 6 procs for
    free.  On Jinx that made Dusk and Dawn -- a 60 AP spellblade item on a
    champion with no AP scaling -- score as her best fifth item, because every
    proc also re-applied Blade of the Ruined King and Kraken on-hits: 1,704 of
    her 8-second damage came from `extra on-hit x6` that a weapon swap paid for.

    Abilities that empower an attack on a REAL cooldown (Gwen's Skip 'n Slash,
    Garen's Q, Camille's Q, 43 others) are unaffected and still charge it.
    """
    components = ability.get("damage") or []
    if not components:
        return True
    if not all((c.get("when") or "") == "per auto" for c in components):
        return True
    cooldowns = ability.get("cooldowns") or []
    return not (cooldowns and all(float(c) == 1.0 for c in cooldowns))


def every_n_share(name: str) -> tuple[float, bool]:
    """How often an everyNHit passive fires, and whether abilities feed it.

    Per-auto components were added to EVERY attack, including passives whose own
    evidence says "Every third attack deals an additional 13 (22% AD)" -- three
    times too much damage from a condition the extractor had already recorded
    and nothing read. Twelve champions state N; two more state it only in the
    prose, which is parsed here; six state neither and fall back to three, which
    is an assumption rather than a reading.
    """
    mech = next((m for m in FORMULAS.get(name, {}).get("mechanics") or []
                 if m.get("kind") == "everyNHit"), None)
    if not mech:
        return 1.0, False
    ev = str(mech.get("evidence") or "").lower()
    abilities_stack = "abilit" in ev
    n = mech.get("n")
    if isinstance(n, (int, float)) and n > 1:
        return 1.0 / n, abilities_stack
    for word, value in _ORDINALS.items():
        if f"every {word}" in ev:
            return 1.0 / value, abilities_stack
    digits = re.search(r"every\s+(\d+)", ev) or re.search(
        r"(\d+)\s+(?:consecutive\s+)?(?:attacks|hits|stacks)", ev)
    if digits and 1 < int(digits.group(1)) <= 10:
        return 1.0 / int(digits.group(1)), abilities_stack
    return 1.0 / 3.0, abilities_stack


def empower_limits(name: str) -> dict[str, int]:
    """Abilities that empower a LIMITED number of following attacks.

    Xin Zhao's Q empowers three and was applied to every auto of the fight. The
    count sits in the prose the extractor could not model, so it is read from
    there rather than curated per champion.
    """
    out: dict[str, int] = {}
    for slot, ab in (FORMULAS.get(name, {}).get("abilities") or {}).items():
        # An explicit limit from the corrections overlay wins outright: when a
        # correction rewrites the damage list, the empowerment sentence leaves
        # the unmodeled prose and the regex below has nothing to read --
        # Camille's Q then rode EVERY auto of the window.
        if ab.get("empowerLimit"):
            out[slot] = int(ab["empowerLimit"])
            continue
        for u in ab.get("unmodeled") or []:
            m = re.search(r"empower\w*\s+(?:the\s+|his\s+|her\s+|their\s+)?next\s+"
                          r"(\w+)\s+(?:basic\s+)?attack", str(u), re.I)
            if not m:
                continue
            word = m.group(1).lower()
            out[slot] = max(1, _ORDINALS.get(word, 0) or (int(word) if word.isdigit() else 1))
    return out


def cooldown_relief(name: str) -> tuple[float, str]:
    """Seconds shaved off OTHER cooldowns per empowered hit, and the source slot.

    Xin Zhao's Q: "each attack reduces other ability cooldowns by 1s". Three
    empowered attacks per cast is three seconds off W, E and R every cycle.
    """
    for slot, ab in (FORMULAS.get(name, {}).get("abilities") or {}).items():
        for u in ab.get("unmodeled") or []:
            m = re.search(r"reduc\w*\s+(?:all\s+|his\s+|her\s+|their\s+)?other\s+"
                          r"(?:ability\s+)?cooldowns?\s+by\s+([\d.]+)\s*s", str(u), re.I)
            if m:
                return float(m.group(1)), slot
    return 0.0, ""


def _mixed_taken(st: dict) -> float:
    """Share of incoming damage that gets through, against a 50/50 enemy split.

    Typed damage reduction is applied to its OWN half: Force of Nature cuts
    magic damage by 20% and nothing else, so folding it into the all-damage
    term would price it against physical damage it cannot touch.
    """
    phys = 100.0 / (100.0 + st["armor"]) * (1 - st.get("drPhys", 0.0))
    magic = 100.0 / (100.0 + st["mr"]) * (1 - st.get("drMagic", 0.0))
    return 0.5 * phys + 0.5 * magic


def _damage_delay_unpaid(st: dict, window: float) -> float:
    """Temporary incoming-damage fraction still unpaid when the fight ends.

    Death's Dance does not delete stored damage. For a steady incoming stream,
    the outstanding triangular area is D/(2T) once the fight outlasts the
    delay. This gives Cauterize short-fight value without calling it permanent
    damage reduction.
    """
    pct = max(0.0, min(0.99, float(st.get("damageDelayPct", 0.0) or 0.0)))
    duration = max(0.0, float(st.get("damageDelayDurationS", 0.0) or 0.0))
    if not pct or not duration or window <= 0:
        return 0.0
    return pct * min(1.0, duration / (2.0 * window))


def _effective_dr(st: dict, window: float = 8.0) -> float:
    """Permanent reduction combined with temporary delayed-damage value."""
    permanent = max(0.0, min(0.99, float(st.get("dr", 0.0) or 0.0)))
    delayed = _damage_delay_unpaid(st, window)
    return 1.0 - (1.0 - permanent) * (1.0 - delayed)


def _shield_pools(st: dict, detail: dict | None = None) -> tuple[float, float, float]:
    """Return amplified (universal, physical-only, magic-only) shield pools."""
    universal = (st.get("shield", 0.0)
                 + st.get("shieldPctBonusHp", 0.0) * st.get("bonusHp", 0.0)
                 + st.get("shieldPctBonusAd", 0.0) * st.get("bonusAd", 0.0)
                 + st.get("shieldPctMaxHp", 0.0) * st.get("hp", 0.0)
                 + st.get("triggeredHp", 0.0))
    if detail is not None:
        universal += _overheal_shield(st, detail)
    physical = (st.get("shieldPhysical", 0.0)
                + st.get("shieldPhysicalPctMaxHp", 0.0) * st.get("hp", 0.0))
    magic = (st.get("shieldMagic", 0.0)
             + st.get("shieldMagicPctMaxHp", 0.0) * st.get("hp", 0.0))
    amp = 1 + st.get("healShieldAmp", 0.0)
    return universal * amp, physical * amp, magic * amp


def effective_shield_for_damage_mix(st: dict, physical_share: float = 0.5,
                                    detail: dict | None = None) -> float:
    """Shield value for a known physical/magic incoming-damage mix.

    Typed shields contribute only to the damage type they can actually block.
    The default 50/50 score is the expected value across that mixed profile;
    a pure physical profile gets zero value from a magic-only shield.
    """
    physical_share = max(0.0, min(1.0, physical_share))
    universal, physical, magic = _shield_pools(st, detail)
    return universal + physical * physical_share + magic * (1 - physical_share)


def _vamp_healing(st: dict, detail: dict, window: float = 8.0) -> float:
    """Healing from lifesteal, physical vamp and omnivamp by eligible damage."""
    total = float(detail.get("total", 0.0) or 0.0)
    physical = float((detail.get("byType") or {}).get("physical", 0.0) or 0.0)
    attack = float(detail.get("autoDmg", 0.0) or 0.0)
    conditional = st.get("conditionalOmnivampPct", 0.0) * 0.35
    ramped = 0.0
    for effect in st.get("rampOmnivamp", []):
        activation = (max(1, int(effect.get("stacks", 1)))
                      * max(0.0, float(effect.get("secondsPerStack", 1.0))))
        uptime = max(0.0, window - activation) / max(window, 1e-9)
        ramped += float(effect.get("pct", 0.0)) * min(1.0, uptime)
    return (st.get("lifestealPct", 0.0) * attack
            + st.get("physicalVampPct", 0.0) * physical
            + (st.get("omnivampPct", 0.0) + conditional + ramped) * total)


def _active_item_heal(st: dict, window: float) -> float:
    """Healing from a cooldown-gated item active in the reference fight."""
    if not (st.get("activeHealAdPct") or st.get("activeHealMissingHpPct")):
        return 0.0
    cd = st.get("activeHealCdSec") or float("inf")
    times = _proc_activations(window, cd)
    return times * (st.get("activeHealAdPct", 0.0) * st.get("ad", 0.0)
                    + st.get("activeHealMissingHpPct", 0.0)
                    * st.get("hp", 0.0) * MISSING_HP_IN_FIGHT)


def _conqueror_heal(st: dict, damage: float, window: float) -> float:
    """Expected healing after Conqueror reaches its six-stack ramp."""
    pct = st.get("conquerorHealPct", 0.0) or 0.0
    if not pct or window <= 0:
        return 0.0
    active = max(0.0, min(1.0,
                           (window - (st.get("conquerorRampS", 3.0) or 3.0))
                           / window))
    return pct * damage * active


def _spellblade_heal(st: dict, rotation_result: dict, target: dict) -> float:
    """Healing paid by Divine Sunderer Spellblade procs in this rotation."""
    pct = float(st.get("spellbladeHealPctMaxHp", 0.0) or 0.0)
    procs = int(rotation_result.get("spellbladeProcs", 0) or 0)
    return pct / 100.0 * float(target.get("hp", 0.0) or 0.0) * procs


def _overheal_shield(st: dict, detail: dict) -> float:
    """Bloodthirster's Ichorshield, charged by lifesteal healing only."""
    cap = st.get("overhealShieldCap", 0.0)
    if not cap:
        return 0.0
    lifesteal = st.get("lifestealPct", 0.0) * detail.get("autoDmg", 0.0)
    return min(cap, max(0.0, lifesteal))


def _auto_split(st, target, phys_m, magic_m, giant, crit_ev, per_auto_comps,
                comp_dmg, rank_of, per_auto_share=None, name=""):
    """One auto-attack's damage, split by type (physical / magic / true).

    Pre-doubleShot, pre-count: the caller scales by uptime and multiplies. Kept
    in one place so both rotation paths decompose autos identically.
    """
    # How much of the normal attack is REPLACED by a kit component rather than
    # added to. Graves' shotgun IS his attack, so charging a 100% AD auto and
    # then his 144% AD passive on top was a phantom extra swing on every hit:
    # 2.44x AD measured where the tooltip says 1.44x. Scaled by the share and
    # not dropped outright, because Nocturne replaces one auto every twelve
    # seconds and Renekton one per cast, not all of them.
    _replaced = 0.0
    for _c, _s in per_auto_comps:
        if _c.get("replacesAuto"):
            _replaced += per_auto_share(_s, _c) if per_auto_share is not None else 1.0
    _replaced = min(1.0, _replaced)
    # Frost Shot's bonus is a share OF THE ATTACK, so it multiplies the auto
    # rather than adding a flat AD term. 0 for every champion but Ashe.
    a_phys = (st["ad"] * crit_ev * phys_m * giant * (1 - _replaced)
              * (1 + st.get("autoBonusPct", 0.0) / 100.0))
    a_phys += st["onHitPhys"] * phys_m
    a_phys += (st["onHitPctCurrentHp"] * target["hp"] * CURRENT_HP_DECAY
               + st["onHitPctMaxHp"] * target["hp"]
               + st["onHitPctMissingHp"] * target["hp"] * CURRENT_HP_DECAY) * phys_m
    a_phys += st["runeOnHitFlat"] * phys_m
    # Titanic Cleave arms every CLEAVE_EVERY seconds, not every auto, so only a
    # fraction of attacks carry it: faster attacks dilute it rather than scale it.
    if st["cleaveFlat"] or st["cleavePctBonusHp"]:
        cleave = st["cleaveFlat"] + st["cleavePctBonusHp"] * st["bonusHp"]
        a_phys += cleave * min(1.0, (1.0 / CLEAVE_EVERY) / max(st["as"], 0.1)) * phys_m
    a_magic = st["onHitMagic"] * magic_m
    k_phys, k_magic, k_true = _kit_per_auto(st, per_auto_comps, comp_dmg, rank_of,
                                            per_auto_share, name)
    return a_phys + k_phys, a_magic + k_magic, k_true


def _ult_attack_window_delta(st: dict, cast_log: dict, n_autos: int,
                             window: float, phys_m: float, giant: float,
                             per_auto_comps, per_auto_share=None) -> tuple[float, float]:
    """Extra physical/true damage from Fiendhunter's post-ultimate window.

    The item changes only the attack's crit outcome, not on-hit payloads. A
    naturally critting attack receives the stated 15% bonus true damage; a
    non-crit is forced to 80% of normal critical damage. The three-hit cap is
    applied before the ordinary auto stream is multiplied.
    """
    count = int(st.get("ultAttackCount", 0) or 0)
    if not count or not cast_log.get("4", {}).get("casts") or not n_autos:
        return 0.0, 0.0
    duration = st.get("ultAttackWindowS", 0.0) or window
    eligible = n_autos if window <= duration else int(n_autos * duration / window)
    count = min(count, max(1, eligible), n_autos)
    replaced = 0.0
    for comp, slot in per_auto_comps:
        if comp.get("replacesAuto"):
            replaced += per_auto_share(slot, comp) if per_auto_share is not None else 1.0
    replaced = min(1.0, replaced)
    base = (st["ad"] * giant * (1 - replaced)
            * (1 + st.get("autoBonusPct", 0.0) / 100.0))
    crit = min(1.0, st.get("crit", 0.0))
    normal_mult = 1 + crit * (st.get("critMult", BASE_CRIT_MULT) - 1)
    forced_pct = (st.get("ultAttackCritMultiplierPct", 80.0) or 80.0) / 100.0
    forced_mult = ((1 - crit) * forced_pct * st.get("critMult", BASE_CRIT_MULT)
                   + crit * st.get("critMult", BASE_CRIT_MULT))
    d_phys = (forced_mult - normal_mult) * base * phys_m * count
    d_true = (crit * st.get("ultAttackTruePctIfCrit", 0.0) / 100.0
              * base * count)
    return d_phys, d_true


_REPEAT_ON_HIT_CACHE: dict[str, bool] = {}


def repeats_on_hit(name: str) -> bool:
    """Whether this kit's on-hit component fires on EVERY attack.

    The distinction matters for anything that re-applies on-hits. Gwen's
    Thousand Cuts is on every auto, so re-applying it is real damage. Lux's
    Illumination is a MARK consumed by one attack and Diana's Moonsilver is
    every third, so re-applying those would invent damage the game does not
    give. `repeatedOnHitReliance` already draws exactly this line ("applies an
    on-hit effect ONCE" versus "over and over"), so it is reused rather than
    curated again here.
    """
    if name not in _REPEAT_ON_HIT_CACHE:
        value = False
        try:
            from web.advisor import profiles as _profiles
            value = _profiles.combat_profile(name).get("repeatedOnHitReliance") == "high"
        except Exception:
            value = False
        _REPEAT_ON_HIT_CACHE[name] = value
    return _REPEAT_ON_HIT_CACHE[name]


#: Verified attack speed ratios and per-level growth (data/champion_attack_speed.json).
#: A champion absent from here keeps the old behaviour: no level scaling at all.
AS_CURVE = (_load("champion_attack_speed.json") or {}).get("champions", {})


def attack_speed_ratio(name: str, fallback: float) -> float:
    """The champion's attack speed RATIO -- the number percentage bonuses
    multiply. Falls back to the scraped level-1 value, which is the same thing
    for any champion with no starting bonus attack speed."""
    entry = AS_CURVE.get(name) or {}
    value = entry.get("attackSpeedRatio")
    return float(value) if value else fallback


def level_as_bonus(name: str, level: int) -> float:
    """The champion's OWN bonus attack speed at this level, as a fraction.

    Patch 7.3 published the model for the whole roster:

        bonus = baseBonusAttackSpeed + perLevel * sum(0.7 + 0.04 * l)

    summed over the levels gained, which comes to exactly 14 * perLevel at
    level 15. The base bonus is part of it -- it is attack speed a champion has
    standing still at level 1, on top of the ratio -- so this is no longer
    "from levels" alone.

    Before 7.3 this was League's own curve applied to the eight champions the
    owner had measured, and zero for everyone else. Returns 0 for a champion
    the table does not carry (a new release), which keeps that old behaviour.
    """
    entry = AS_CURVE.get(name) or {}
    base_bonus = float(entry.get("baseBonusAttackSpeed") or 0.0)
    per_level = float(entry.get("attackSpeedPerLevel") or 0.0)
    if not per_level and not base_bonus:
        # Pre-7.3 measurement, kept so a champion measured by hand and not yet
        # in the published table still scales.
        growth = float(entry.get("attackSpeedGrowth") or 0.0)
        if not growth or level <= 1:
            return 0.0
        return growth * (level - 1) * (0.7025 + 0.0175 * (level - 1))
    return base_bonus + per_level * sum(0.7 + 0.04 * l for l in range(1, max(1, level)))


_METRIC_CACHE: dict[str, str] = {}


def damage_metric(name: str) -> str:
    """Which axis this champion is actually judged on: burst, sustained, or
    durability.

    Everything used to be ranked on 8-second sustained damage, which is the
    wrong yardstick for half the roster and quietly favours attack-speed and
    on-hit items on champions who never fight that long. Measured on the right
    axis the engine already knows better: on BURST it prefers Luden's Echo over
    Nashor's Tooth for Ekko, Diana and Fiddlesticks, and only on SUSTAINED does
    that invert.

    Class decides, because that is what the axis means -- a mage or assassin
    wins by removing someone inside a few seconds, a bruiser or marksman by
    still swinging at second eight. The attack pattern overrides it for the
    on-hit casters (Teemo, Kennen) whose damage genuinely is repeated attacks.
    """
    if name not in _METRIC_CACHE:
        cls = CHAMP_CLASS.get(name, "")
        pattern = ""
        try:
            from web.advisor import profiles as _profiles
            pattern = _profiles.combat_profile(name).get("basicAttackPattern") or ""
        except Exception:
            pattern = ""
        if cls == "Tank":
            metric = "durability"
        elif pattern in ("basic-attack-carry", "repeated-attacks"):
            metric = "sustained"
        elif cls in ("Mage", "Assassin"):
            metric = "burst"
        else:
            metric = "sustained"
        _METRIC_CACHE[name] = metric
    return _METRIC_CACHE[name]


def _kit_per_auto(st, per_auto_comps, comp_dmg, rank_of, per_auto_share=None, name=""):
    """The KIT's own on-hit components, split by type.

    Gwen's Thousand Cuts and Skip 'n Slash are on-hit effects the champion
    carries, not stats: an item that re-applies on-hits re-applies these too.
    Factored out of _auto_split so the extra-application path can charge the
    same damage without restating the loop.
    """
    p = m = t = 0.0
    for comp, _slot in per_auto_comps:  # empowered-auto kit components
        if name in ("Master Yi", "Darius") and _slot == "P":
            continue  # Resolved on the champion's timeline.
        # A multiShot kit's shotgun is already modelled by doubleShotMult, which
        # scales the WHOLE auto (so pellets crit and carry on-hit -- the better
        # model). The passive tooltip describes the same pellets as a per-auto
        # AD ratio, so once extraction recovers it the shotgun counts TWICE:
        # Graves' bare kit jumped to 3629 damage. Prefer the mechanic; skip the
        # passive's redundant pure-AD restatement of it.
        if (st.get("doubleShotMult", 1.0) > 1.0 and _slot == "P"
                and all(r.get("stat") in ("ad", "bonusAd")
                        for r in comp.get("ratios") or [])):
            continue
        rank = rank_of.get(_slot)
        if rank is None:
            rank = 3  # Unranked passives use the level-scaled formula.

        def _per_hit(c):
            return comp_dmg(c, rank) / max(int(_rank_val(c.get("hits", 1), rank) or 1), 1)

        cd = _per_hit(comp)
        # A component with a CRIT VARIANT is charged at the build's crit rate
        # against its non-critical partner. Graves is the only kit in the
        # roster shaped this way: his shotgun fires 4 bullets for 144% AD
        # normally and 6 for 280% on a crit, and the crit line is flagged alt,
        # so it was filtered out and crit never touched his real attack.
        if name:
            _sibs = ((FORMULAS.get(name, {}) or {}).get("abilities", {})
                     .get(_slot, {}) or {}).get("damage") or []
            _cv = next((x for x in _sibs
                        if x.get("critVariantOf") == comp.get("name")), None)
            if _cv is not None:
                cd = (1 - st["crit"]) * cd + st["crit"] * _per_hit(_cv)
            elif comp.get("critsWithAttack"):
                cd *= 1 + st["crit"] * (st["critMult"] - 1)
        if per_auto_share is not None:
            cd *= per_auto_share(_slot, comp)
        typ = comp["type"]
        if typ == "magic":
            m += cd
        elif typ == "true":
            t += cd
        else:
            p += cd
    return p, m, t


def timed_component_hits(component: dict, elapsed: float) -> int:
    times = component.get("hitTimesS")
    return 1 if times is None else sum(time <= elapsed + 1e-9 for time in times)


def casts_in_window(window: float, cooldown: float) -> int:
    """How many casts fit in `window`, counting the one at t=0.

    This exists because Python's `//` and JavaScript's `Math.floor(a / b)` are
    NOT the same operation on floats, and both engines had one of each. Darius'
    Decimate at 20 haste is a 4.166666666666667s cooldown, and in a 12.5s window
    `12.5 // 4.166666666666667` is 2.0 while `floor(12.5 / 4.166666666666667)`
    is 3 -- the two disagree inside Python alone, because floor division
    corrects for the quotient not being exactly representable and plain
    division rounds to exactly 3.0. That was a whole extra Decimate, worth 2.6%
    of an Essence Reaver build's damage, and it moved a time-to-kill by a
    quarter second. Only an exhaustive per-item sweep across both engines found
    it; the 75-case battery never hit the boundary.

    The epsilon makes an exact boundary deterministic and identical on both
    sides: if the cooldown divides the window exactly, that cast counts.
    """
    cd = max(float(cooldown or 0.0), 0.75)
    return 1 + int(window / cd + 1e-9)


def _proc_activations(window: float, cooldown: float = float("inf"),
                      arm: float = 0.0) -> int:
    """How many times an initially-ready proc can fire inside a window."""
    if window + 1e-9 < arm:
        return 0
    if cooldown == float("inf") or cooldown <= 0:
        return 1
    return 1 + int((window - arm) // cooldown)


def time_ramp_average(window: float, seconds_per_stack: float,
                      max_stacks: int, start_stacks: int = 0) -> float:
    """Average fraction of a time-stacked effect available during a fight.

    Stacks are earned at the end of each interval, so a five-stack item that
    gains one stack per second has zero value during the first second and only
    reaches full value after five seconds. This integrates that step timeline
    instead of pretending the item starts fully stacked.
    """
    if window <= 0 or seconds_per_stack <= 0 or max_stacks <= 0:
        return 0.0
    stacks = max(0, min(max_stacks, int(start_stacks)))
    elapsed = 0.0
    area = 0.0
    while elapsed < window:
        next_tick = min(window, elapsed + seconds_per_stack)
        area += (next_tick - elapsed) * stacks / max_stacks
        elapsed = next_tick
        if elapsed < window + 1e-9:
            stacks = min(max_stacks, stacks + 1)
    return max(0.0, min(1.0, area / window))


def attack_ramp_average(window: float, attacks_per_second: float,
                        max_stacks: int, stacks_per_attack: int = 1) -> float:
    """Average stack fraction for an effect earned by basic attacks."""
    if attacks_per_second <= 0:
        return 0.0
    return time_ramp_average(
        window, 1.0 / attacks_per_second,
        max_stacks, 0) if stacks_per_attack == 1 else time_ramp_average(
            window, 1.0 / attacks_per_second,
            max(1, (max_stacks + stacks_per_attack - 1) // stacks_per_attack), 0)


def _slot_haste(st: dict, slot: str) -> float:
    """Haste that applies to one ability slot under the one-ult contract."""
    if slot == "4":
        # Ultimate haste is intentionally irrelevant inside one fight: the
        # simulator permits one ultimate maximum.
        return float(st.get("haste", 0.0) or 0.0)
    return (float(st.get("haste", 0.0) or 0.0)
            + float(st.get("basicHaste", 0.0) or 0.0))


def _proc_split(st, target, phys_m, magic_m, window):
    """Discrete procs, charged at the rate their own descriptions state.

    Every one of these used to be charged EXACTLY ONCE per fight however long
    the fight ran, so Aery (2s cooldown) was worth the same as Dark Harvest
    (20s) and a 20-second fight paid for neither more than a 2-second one.
    `cd` is Infinity when the effect's text states no repeat, which keeps the
    old behaviour for anything with no evidence either way.

    Returns (physical, magic, true, healing, max-health gain).
    """
    once_p = once_m = once_t = proc_heal = proc_hp_gain = 0.0
    for pr in st["procs"]:
        arm = pr.get("arm", 0.0)
        cd = pr.get("cd") or float("inf")
        times = _proc_activations(window, cd, arm)
        if not times:
            continue
        dtype = pr.get("type", "magic")
        if dtype == "adaptive":
            dtype = "magic" if st["ap"] >= st["bonusAd"] else "physical"
        val = (pr.get("flat", 0.0)
               + pr.get("adRatio", 0.0) * st["bonusAd"]
               + pr.get("totalAdRatio", 0.0) * st["ad"]
               + pr.get("apRatio", 0.0) * st["ap"]
               + pr.get("pctMaxHp", 0.0) * target["hp"]) * times
        # Everything used to be charged as PHYSICAL through phys_m, so magic
        # procs were mitigated by armour and true procs were mitigated at all.
        if dtype == "magic":
            dealt = val * magic_m
            once_m += dealt
        elif dtype == "true":
            dealt = val
            once_t += dealt
        else:
            dealt = val * phys_m
            once_p += dealt
        proc_heal += dealt * pr.get("healPct", 0.0)
        proc_hp_gain += dealt * st.get("procMaxHealthGainByLabel", {}).get(
            pr.get("label", ""), 0.0)
    return once_p, once_m, once_t, proc_heal, proc_hp_gain


def _first_hit_procs(st: dict, n_autos: int, window: float) -> int:
    """How many per-target Sundered Sky strikes can land in this window."""
    cd = float(st.get("firstHitCritCdSec", 0.0) or 0.0)
    if not st.get("firstHitCritMult") or not n_autos:
        return 0
    if cd > 0 and st.get("itemHaste"):
        cd *= 100.0 / (100.0 + st["itemHaste"])
    return min(n_autos, _proc_activations(window, cd or float("inf")))


def _first_hit_heal(st: dict, rotation_result: dict) -> float:
    """Sundered Sky's Lightshield Strike healing over one rotation."""
    procs = int(rotation_result.get("firstHitProcs", 0) or 0)
    if not procs:
        return 0.0
    base_ad = st.get("baseAd", 0.0)
    missing_hp = st.get("hp", 0.0) * MISSING_HP_IN_FIGHT
    return procs * (
        float(st.get("firstHitHealBaseAdPct", 0.0) or 0.0) / 100.0 * base_ad
        + float(st.get("firstHitHealMissingHpPct", 0.0) or 0.0) / 100.0 * missing_hp
    )


def _first_hit_delta(st: dict, n_autos: int, window: float, giant: float,
                     phys_m: float, auto_mult: float) -> tuple[float, int]:
    """Replace the normal expected first auto with Sundered Sky's 160% hit."""
    procs = _first_hit_procs(st, n_autos, window)
    forced = float(st.get("firstHitCritMult", 0.0) or 0.0)
    if not procs or not forced:
        return 0.0, 0
    normal = 1.0 + min(1.0, st.get("crit", 0.0)) * (
        st.get("critMult", BASE_CRIT_MULT) - 1.0)
    base = st["ad"] * giant * phys_m * auto_mult
    return (forced - normal) * base * procs, procs


def _aoe_proc_damage(st: dict, magic_m: float, window: float,
                     secondary_targets: int | None = None,
                     target: dict | None = None, phys_m: float = 1.0,
                     kit=None) -> float:
    """Damage a discrete item proc deals to enemies beyond the main target."""
    flat = st.get("aoeProcFlat", 0.0)
    targets = st.get("aoeProcTargets", 0.0)
    if secondary_targets is not None:
        targets = min(targets, max(0, secondary_targets))
    damage = 0.0
    if flat and targets:
        targets = secondary_reach_total(targets)
        cd = st.get("aoeProcCdSec", 0.0) or float("inf")
        if cd != float("inf"):
            cd *= 100.0 / (100.0 + st.get("itemHaste", 0.0))
        times = _proc_activations(window, cd)
        damage += flat * targets * magic_m * times
        # Statikk Shiv explicitly applies on-hit effects to its bounce targets.
        # The primary energized attack already goes through _auto_split; only
        # the secondary targets need the extra bundle here.
        if st.get("aoeProcAppliesOnHit") and target is not None:
            _p, _m, _t = _on_hit_bundle(st, target, phys_m, magic_m, kit)
            damage += (_p + _m + _t) * targets * times
    # Proc entries already price their primary hit. Add only their explicitly
    # stated nearby copies here so single-target damage is never doubled.
    if target is not None:
        for proc in st.get("procs", []):
            nearby = float(proc.get("aoeTargets", 0.0) or 0.0)
            if secondary_targets is not None:
                nearby = min(nearby, max(0, secondary_targets))
            if not nearby:
                continue
            times = _proc_activations(
                window, proc.get("cd") or float("inf"), proc.get("arm", 0.0))
            raw = (proc.get("flat", 0.0)
                   + proc.get("adRatio", 0.0) * st.get("bonusAd", 0.0)
                   + proc.get("totalAdRatio", 0.0) * st.get("ad", 0.0)
                   + proc.get("apRatio", 0.0) * st.get("ap", 0.0)
                   + proc.get("pctMaxHp", 0.0) * target.get("hp", 0.0))
            dtype = proc.get("type", "magic")
            mult = 1.0 if dtype == "true" else (
                magic_m if dtype == "magic" else phys_m)
            damage += raw * mult * times * secondary_reach_total(nearby)
    return damage


def _secondary_dot_cleave_damage(st: dict, target: dict, phys_m: float,
                                 magic_m: float, window: float, n_autos: int,
                                 secondary_targets: int | None) -> float:
    """Secondary-only aura and Titanic cone damage for the 1v3 axis."""
    damage = 0.0
    dot_targets = float(st.get("dotAoeTargets", 0.0) or 0.0)
    if secondary_targets is not None:
        dot_targets = min(dot_targets, max(0, secondary_targets))
    dot = (st.get("dotDps", 0.0)
           + st.get("dotDpsApPct", 0.0) * st.get("ap", 0.0)
           + st.get("dotPctMaxHp", 0.0) * target.get("hp", 0.0))
    if dot and dot_targets:
        damage += dot * window * magic_m * secondary_reach_total(dot_targets)

    cleave_targets = 2.0
    if secondary_targets is not None:
        cleave_targets = min(cleave_targets, max(0, secondary_targets))
    cleave = (st.get("cleaveSecondaryFlat", 0.0)
              + st.get("cleaveSecondaryPctBonusHp", 0.0)
              * st.get("bonusHp", 0.0))
    if cleave and cleave_targets and n_autos:
        times = min(n_autos, _proc_activations(window, CLEAVE_EVERY))
        damage += (cleave * st.get("cleaveRangedMult", 1.0) * phys_m
                   * times * secondary_reach_total(cleave_targets))
    return damage


def _burst_aoe_damage(st: dict, target: dict, magic_m: float, window: float,
                      secondary_targets: int | None = None) -> tuple[float, float]:
    """Return (primary top-up, nearby damage) for multi-target burst procs.

    Luden's Echo deals its base hit to the primary and up to five nearby
    enemies. Empty nearby slots are converted into extra primary-target damage.
    Keeping this separate from the one-target proc channel means 1v1, 1v2 and
    1v3 simulations all use the same cooldown and do not double-count the
    primary hit.
    """
    primary = secondary = 0.0
    for proc in st.get("burstAoeProcs") or []:
        targets = max(0.0, proc.get("targets", 0.0))
        nearby = (0.0 if secondary_targets is None else
                  min(targets, max(0, secondary_targets)))
        cd = proc.get("cd") or float("inf")
        times = _proc_activations(window, cd)
        base = proc.get("flat", 0.0) + proc.get("apRatio", 0.0) * st.get("ap", 0.0)
        missing = (proc.get("missingFlat", 0.0)
                   + proc.get("missingApRatio", 0.0) * st.get("ap", 0.0))
        primary += missing * max(0.0, targets - nearby) * magic_m * times
        secondary += base * nearby * magic_m * times
    return primary, secondary


def _on_hit_bundle(st, target, phys_m, magic_m, kit=None):
    """One application of everything that fires ON HIT, by damage type.

    The attack itself is deliberately excluded: an effect that re-applies
    on-hits (Dusk and Dawn) repeats Nashor's, Wit's End and the %HP on-hits,
    not the auto-attack's own AD.

    `kit` carries the champion's OWN on-hit components (Gwen's Thousand Cuts,
    Skip 'n Slash). In game "apply on-hits" includes those, and excluding them
    was the conservative first cut: on an on-hit caster they are most of what
    a re-application is worth.
    """
    on_p = (st["onHitPhys"] + st["runeOnHitFlat"]
            + st["onHitPctCurrentHp"] * target["hp"] * CURRENT_HP_DECAY
            + st["onHitPctMaxHp"] * target["hp"]
            + st["onHitPctMissingHp"] * target["hp"] * CURRENT_HP_DECAY) * phys_m
    on_m = st["onHitMagic"] * magic_m
    on_t = 0.0
    if kit:
        on_p += kit[0]
        on_m += kit[1]
        on_t += kit[2]
    return on_p, on_m, on_t


def _for_window(name: str, st: dict, window: float) -> dict:
    """The stat block as it averages over a fight of this length.

    A buff is up for its duration once per cooldown, so across a window it is
    worth its uptime rather than its peak. The DISPLAYED stat block is left
    alone -- the player really does have that attack speed while it runs -- and
    only the simulation averages.
    """
    timed = st.get("timedSteroids") or []
    slows = st.get("targetSlowEffects") or []
    delayed = st.get("delayedStats") or []
    attack_ramps = st.get("attackRampDefenses") or []
    if (not timed and not slows and not delayed and not attack_ramps
            and not st.get("ultimateArmorPen")
            and not st.get("lethalTempo")) or window <= 0:
        return st
    haste_m = 100 / (100 + st["haste"])
    as_lost = ad_lost = 0.0
    armor_gain = mr_gain = 0.0
    timed_dr = 0.0
    for s in timed:
        cd = max(0.5, (s["cooldownS"] or 12) * haste_m)
        casts = 1 + int(window / cd)
        uptime = min(1.0, (s["durationS"] * casts) / window)
        as_lost += s["asPct"] * (1 - uptime)
        ad_lost += s["adFlat"] * (1 - uptime)
        if s.get("armorFlat") or s.get("armorPct"):
            armor_gain += uptime * (s.get("armorFlat", 0.0)
                                    + (st.get("armor", 0.0)
                                       + s.get("armorFlat", 0.0))
                                    * s.get("armorPct", 0.0))
        if s.get("bonusArmorPct"):
            armor_gain += uptime * max(
                0.0, st.get("armor", 0.0) - st.get("baseArmor", 0.0)) \
                * s.get("bonusArmorPct", 0.0)
        if s.get("mrFlat") or s.get("mrPct"):
            mr_gain += uptime * (s.get("mrFlat", 0.0)
                                 + (st.get("mr", 0.0)
                                    + s.get("mrFlat", 0.0))
                                 * s.get("mrPct", 0.0))
        if s.get("bonusMrPct"):
            mr_gain += uptime * max(
                0.0, st.get("mr", 0.0) - st.get("baseMr", 0.0)) \
                * s.get("bonusMrPct", 0.0)
        if s.get("drPct"):
            timed_dr = max(timed_dr, float(s["drPct"]) * uptime)
    delayed_ms = delayed_tenacity = 0.0
    for effect in delayed:
        activation = max(0.0, float(effect.get("activationS", 0.0) or 0.0))
        uptime = max(0.0, window - activation) / window
        armor_gain += uptime * (
            effect.get("armorFlat", 0.0)
            + max(0.0, st.get("armor", 0.0) - st.get("baseArmor", 0.0))
            * effect.get("bonusArmorPct", 0.0))
        mr_gain += uptime * (
            effect.get("mrFlat", 0.0)
            + max(0.0, st.get("mr", 0.0) - st.get("baseMr", 0.0))
            * effect.get("bonusMrPct", 0.0))
        delayed_ms += st.get("baseMs", 0.0) * effect.get("msPct", 0.0) * uptime
        delayed_tenacity = max(
            delayed_tenacity, effect.get("tenacityPct", 0.0) * uptime)
    for effect in attack_ramps:
        ramp = attack_ramp_average(
            window, max(0.0, st.get("as", 0.0)),
            max(1, int(effect.get("attacks", 1))))
        armor_gain += effect.get("armorFlat", 0.0) * ramp
        mr_gain += effect.get("mrFlat", 0.0) * ramp
    adj = dict(st)
    if armor_gain:
        adj["armor"] = st.get("armor", 0.0) + armor_gain
    if mr_gain:
        adj["mr"] = st.get("mr", 0.0) + mr_gain
    if timed_dr:
        adj["dr"] = max(float(st.get("dr", 0.0)), min(0.99, timed_dr))
    if delayed_ms:
        adj["bonusMs"] = st.get("bonusMs", 0.0) + delayed_ms
    if delayed_tenacity:
        adj["tenacity"] = 1 - ((1 - st.get("tenacity", 0.0))
                               * (1 - delayed_tenacity))
    if st.get("ultimateArmorPen"):
        pen_factors = list(st.get("pctPenFactors") or [])
        for effect in st["ultimateArmorPen"]:
            uptime = min(1.0, effect["durationS"] / window) if effect["durationS"] else 1.0
            if effect["pct"] and uptime:
                pen_factors.append(effect["pct"] * uptime)
        adj["pctPenFactors"] = pen_factors
    if slows:
        scheduled_slow = 0.0
        for effect in slows:
            # Drain arms after three hits. The first hit lands at time zero, so
            # N hits need N-1 attack intervals. Abilities can also stack it;
            # using attacks alone is the conservative deterministic estimate.
            arm_hits = max(0.0, effect.get("armHits", 0.0))
            arm = max(0.0, arm_hits - 1.0) / max(st.get("as", 0.1), 0.1)
            cd = effect.get("cooldownS") or float("inf")
            if cd != float("inf"):
                cd *= 100.0 / (100.0 + st.get("itemHaste", 0.0))
            active = 0.0
            activation = arm
            for _ in range(_proc_activations(window, cd, arm)):
                active += max(0.0, min(effect["durationS"], window - activation))
                activation += cd
            scheduled_slow = max(
                scheduled_slow, effect["pct"] * min(1.0, active / window))
        adj["targetSlow"] = max(st.get("targetSlow", 0.0), scheduled_slow)
    mechs = {m.get("kind"): m for m in FORMULAS.get(name, {}).get("mechanics") or []}
    know = FORMULAS.get(name, {}).get("knowledge") or {}
    if ad_lost:
        adj["bonusAd"] = max(0.0, st["bonusAd"] - ad_lost)
        adj["ad"] = adj["baseAd"] + adj["bonusAd"]
    lethal_tempo_as = 0.0
    if st.get("lethalTempo"):
        lt = dict(st["lethalTempo"])
        lt["averageStackFraction"] = attack_ramp_average(
            window, max(0.0, st.get("as", 0.0)),
            max(1, int(lt.get("fullStacks", 6))))
        lethal_tempo_as = (float(lt.get("asPctPerStack", 0.0))
                           * int(lt.get("fullStacks", 6))
                           * lt["averageStackFraction"])
        lt["bulletDamage"] = float(lt.get("bulletBase", 0.0)) * (
            1 + (float(st.get("baseAsPct", 0.0))
                 + float(lt.get("asPctPerStack", 0.0))
                 * int(lt.get("fullStacks", 6))) / 100.0
            * float(lt.get("bulletBonusAsScale", 0.0)))
        adj["lethalTempo"] = lt
    if (as_lost or lethal_tempo_as) and not mechs.get("fixedAttackSpeed"):
        # Mirrors the attack-speed maths in resolve_stats, so they cannot drift.
        as_pct = max(0.0, st["baseAsPct"] - as_lost + lethal_tempo_as)
        if not mechs.get("reload"):
            as_pct *= know.get("asEfficiency") or 1
        adj["as"] = min(adj["baseAs"] * (1 + st.get("innateAsBonus", 0.0)
                                        + as_pct / 100.0), AS_CAP)
        if mechs.get("reload"):
            mag = float(mechs["reload"].get("magazine") or 2)
            reload_s = float(know.get("reloadSeconds") or 1.0)
            adj["as"] = mag / (mag / adj["as"] + reload_s)
    return adj


def rotation(name: str, st: dict, target: dict, window: float, level: int = 13,
             secondary_targets: int | None = None) -> dict:
    """Damage dealt over `window` seconds: abilities on cooldown + autos."""
    starting_stats = st
    st = _for_window(name, st, window)
    # An enemy Frozen Heart's Chill is a real attack-speed cut and belongs
    # here, AFTER _for_window has finished deriving attack speed from the
    # steroids -- cutting it earlier would have the steroids scale the cut.
    if st.get("externalAsMult", 1.0) != 1.0:
        st = dict(st, **{"as": st["as"] * st["externalAsMult"]})
    f = FORMULAS.get(name, {}).get("abilities", {})
    _cdr_per_hit, _cdr_slot = cooldown_relief(name)
    _limits = empower_limits(name)
    phys_m, magic_m = _mults(st, target)
    hwei = (hwei_timeline(FORMULAS[name]["hwei"], st, dict(target, magicMultiplier=magic_m), window, level)
            if name == "Hwei" and FORMULAS.get(name, {}).get("hwei") else None)
    if hwei:
        f = {slot: {"name": FORMULAS[name]["abilities"][slot]["name"],
                    "damage": [{"type": "magic", "base": base, "when": "per cast"}]}
             for slot, base in hwei["damage"].items()}
    giant = 1 + st["giant"] * min(1.0, target["bonusHp"] / 1200)   # Giant Slayer peaks at 1200 bonus HP (owner, in game, 2026-12-06)
    crit_ev = 1 + st["crit"] * (st["critMult"] - 1)
    haste_m = 100 / (100 + st["haste"])
    ramp_damage_amp = 0.0
    ramp_ability_amp = 0.0
    for effect in st.get("rampDamageAmps", []):
        ramp = time_ramp_average(
            window, effect.get("secondsPerStack", 1.0),
            max(1, int(effect.get("stacks", 1))))
        ramp_damage_amp += effect.get("damagePct", 0.0) * ramp
        ramp_ability_amp += effect.get("abilityPct", 0.0) * ramp

    total = 0.0
    auto_dmg = 0.0  # damage gated by attacking: autos + on-hit + spellblade
    bolt_dmg = 0.0  # damage landing on OTHER targets (Runaan's), never in total
    ability_aoe_dmg = 0.0  # champion ability damage on OTHER targets
    by_type = {"physical": 0.0, "magic": 0.0, "true": 0.0}
    # Damage per ability slot, so an effect that amplifies ONE ability (Axiom
    # Arcanist's ultimate, Smolder's per-ability empowerments) has something to
    # amplify. by_type alone cannot answer "how much of this was the ult".
    by_slot_dmg: dict[str, float] = {}
    parts: list[tuple[str, float]] = []
    cast_log: dict[str, dict] = {}
    casts_total = 0

    def add_t(dtype: str, amt: float) -> None:
        by_type[dtype] = by_type.get(dtype, 0.0) + amt

    def lethal_tempo_damage(n_autos: int) -> float:
        """Adaptive max-stack bullets after the six-hit ramp completes."""
        lt = st.get("lethalTempo") or {}
        bullets = max(0, n_autos - int(lt.get("fullStacks", 6) or 6))
        raw = bullets * float(lt.get("bulletDamage", 0.0) or 0.0)
        if not raw:
            return 0.0
        dtype = "magic" if st["ap"] >= st["bonusAd"] else "physical"
        dealt = raw * (magic_m if dtype == "magic" else phys_m)
        parts.append((f"Lethal Tempo bullets x{bullets}", dealt))
        add_t(dtype, dealt)
        return dealt

    def grasp_damage_heal() -> tuple[float, float, int]:
        pct = float(st.get("graspPctOwnHp", 0.0) or 0.0) / 100.0
        if not pct:
            return 0.0, 0.0, 0
        procs = _proc_activations(
            window, float(st.get("graspEvery", 5.0) or 5.0),
            float(st.get("graspArmSec", 3.0) or 3.0))
        damage = pct * st["hp"] * magic_m * procs
        healing = (float(st.get("graspHealPctOwnHp", 0.0) or 0.0)
                   / 100.0 * st["hp"] * procs)
        if damage:
            parts.append((f"Grasp x{procs}", damage))
            add_t("magic", damage)
        return damage, healing, procs

    def kit_amps(total_now: float) -> float:
        """Kit amplification: a percentage bonus on damage already counted.

        No per-ability formula can express these -- Amumu's Cursed Touch turns
        his own magic damage into extra true damage, Shadow Assassin adds magic
        to everything he does for 3 seconds. Values and the assumptions behind
        them live in data/kit_amps.json. Called on BOTH rotation paths: the
        short-window combo path returns early, and that is exactly the window a
        3-second burst amp is worth the most in."""
        added = 0.0
        for entry in (KIT_AMPS.get(name) or {}).get("amps", []):
            pct = _lvl_range(entry.get("pct", 0), level) / 100.0
            if not pct:
                continue
            slot = entry.get("slot")
            if slot:                                   # amplifies ONE ability
                src = by_slot_dmg.get(slot, 0.0)
                # Some kit amps modify an empowered basic attack rather than
                # the cast's direct damage (Rammus W is the canonical case).
                # Per-auto components intentionally do not enter
                # ``by_slot_dmg`` because that breakdown is cast-oriented, so
                # opt into their measured contribution explicitly in data.
                if entry.get("perAuto"):
                    per_auto_src = 0.0
                    for comp, comp_slot in per_auto_comps:
                        if comp_slot != slot:
                            continue
                        rank = rank_of.get(slot)
                        per_auto_src += comp_dmg(comp, 3 if rank is None else rank, slot) * (
                            per_auto_share(comp_slot, comp)
                            if per_auto_share is not None else 1.0)
                    src += per_auto_src * n_autos
            elif entry.get("appliesTo") == "all":
                src = total_now
            else:
                src = by_type.get(entry.get("appliesTo", "magic"), 0.0)
            # A stated duration is a real limit, not a guess: a 3s effect inside
            # an 8s fight earns three eighths of it.
            dur = entry.get("durationS")
            if dur:
                src *= min(1.0, float(dur) / max(window, 1e-9))
            bonus = src * pct
            if bonus:
                parts.append((f"kit amp ({entry.get('appliesTo', slot)})", bonus))
                add_t(entry.get("dealtAs", "magic"), bonus)
                added += bonus
        # Ultimate-only amplification (Axiom Arcanist): the slot breakdown is
        # what makes this expressible at all.
        if st["ultAmp"] and by_slot_dmg.get("4"):
            bonus = by_slot_dmg["4"] * st["ultAmp"]
            parts.append(("ult amp", bonus))
            add_t("magic", bonus)
            added += bonus
        # Procs gated on a condition the SIMULATION can check. Dark Harvest only
        # fires on a target below half health, so it is earned when this
        # champion's own damage in this window gets them there -- and skipped
        # when it does not, which is the whole difference between a kit that
        # farms souls and one that cannot.
        for pr in st["conditionalProcs"]:
            # How reliably does THIS champion get the target into proc range in
            # THIS window? Full credit once its own damage covers the threshold,
            # tapering below it. A hard on/off would be a cliff: Zed at 48% of a
            # squishy's health would score zero and Jhin at 52% full value, so a
            # 4% damage change would flip a keystone on and the item search
            # would chase that discontinuity.
            reach = (total_now + added) / max(target["hp"] * pr["need"], 1e-9)
            reach = min(1.0, reach)
            if reach <= 0:
                continue
            dmg = (pr["flat"] + pr["adRatio"] / 100.0 * st["bonusAd"]
                   + pr["apRatio"] / 100.0 * st["ap"])
            # "Adaptive" follows the build's dominant stat, like every other
            # adaptive source: magic on an AP build, physical on an AD one.
            dtype = pr["type"]
            if dtype == "adaptive":
                dtype = "magic" if st["ap"] >= st["bonusAd"] else "physical"
            # Charged at its stated cooldown, like every other proc.
            _arm = pr.get("arm", 0.0)
            _cd = pr.get("cd") or float("inf")
            _times = _proc_activations(window, _cd, _arm)
            if not _times:
                continue
            dmg *= (magic_m if dtype == "magic" else phys_m) * reach * _times
            parts.append((str(pr.get("label") or "conditional proc"), dmg))
            add_t(dtype, dmg)
            added += dmg
        return added

    def threshold_amp_damage(total_now: float, ability_by_type: dict) -> float:
        """Damage earned only during the target's stated low-health slice."""
        added = 0.0
        rotation_by_type = dict(by_type)
        damage_types = ("physical", "magic", "true")
        ability_total = sum(ability_by_type[dtype] for dtype in damage_types)
        rotation_total = sum(by_type[dtype] for dtype in damage_types)
        for entry in st.get("targetThresholdAmps", []):
            threshold = float(entry.get("belowHpPct", 0) or 0)
            above = float(entry.get("aboveHpPct", 0) or 0)
            if threshold > 0:
                # Damage before the threshold does not receive the amp. Once
                # reached, at most that final health slice can.
                eligible = min(max(0.0, total_now - target["hp"] * (1 - threshold)),
                               target["hp"] * threshold)
                label = f"<{threshold:.0%}"
            elif above > 0:
                # An above-health amp owns only the opening slice from 100%
                # down to its threshold (Cut Down: first 40% of max Health).
                eligible = min(max(0.0, total_now), target["hp"] * (1 - above))
                label = f">{above:.0%}"
            else:
                continue
            if entry.get("abilityOnly"):
                eligible = min(eligible, max(0.0, total_now - auto_dmg))
            bonus = eligible * float(entry.get("pct", 0) or 0)
            if bonus:
                parts.append((f"{entry.get('source', 'threshold amp')} ({label})",
                              bonus))
                # Attribute the bonus by damage mix, as in engine.ts.
                use_ability_mix = entry.get("abilityOnly") and ability_total > 0
                mix = ability_by_type if use_ability_mix else rotation_by_type
                mix_total = ability_total if use_ability_mix else rotation_total
                for dtype in damage_types:
                    add_t(dtype, bonus * mix[dtype] / mix_total)
                added += bonus
        return added

    def whole_rotation_amp() -> float:
        timed = sum(float(entry.get("pct", 0) or 0)
                    * min(1.0, float(entry.get("durationS", 0) or 0)
                          / max(window, 1e-9))
                    for entry in st.get("timedDamageAmps", []))
        attack_armed = 0.0
        for entry in st.get("attackArmedDamageAmps", []):
            arm = max(0.0, float(entry.get("hits", 1) or 1) - 1.0) \
                / max(float(st.get("as", 0.1) or 0.1), 0.1)
            uptime = max(0.0, window - arm) / max(window, 1e-9)
            attack_armed += float(entry.get("pct", 0) or 0) * min(1.0, uptime)
        return 1 + st["damageAmp"] + ramp_damage_amp + timed + attack_armed

    def ult_ground_damage() -> float:
        """Ultimate-triggered ground effects, charged once per fight."""
        if not cast_log.get("4", {}).get("casts"):
            return 0.0
        dealt = 0.0
        for effect in st.get("ultGroundDots", []):
            mr = (target["mr"] * (1 - st.get("mrShred", 0.0))
                  - st.get("mrShredFlat", 0.0)
                  - effect.get("mrReduction", 0.0))
            mr = mr * (1 - st.get("pctMagicPen", 0.0)) - st.get("flatMagicPen", 0.0)
            effect_magic_m = 100.0 / (100.0 + max(0.0, mr))
            duration = min(window, float(effect.get("durationS", 0.0) or 0.0))
            dealt += (effect.get("flat", 0.0)
                      + effect.get("apPct", 0.0) * st.get("ap", 0.0)) \
                * duration * effect_magic_m
        if dealt:
            parts.append(("ultimate ground effect", dealt))
            add_t("magic", dealt)
        return dealt

    def comp_dmg(comp, rank, slot: str = "", secondary: bool = False, missing_health=None) -> float:
        base = _scale_val(comp.get("base"), rank, level)
        base += _scale_val(comp.get("baseAdd"), rank, level)
        if comp.get("when") == "dot total" and comp.get("durationS"):
            base *= float(comp["durationS"])
        val = base
        grit = comp.get("gritScale")
        if isinstance(grit, dict):
            expected = st["hp"] * float(grit.get("expectedGritPctMaxHp", 0.0) or 0.0)
            val += expected * (float(grit.get("base", 0.0) or 0.0)
                              + float(grit.get("perAd", 0.0) or 0.0) * st["ad"])
        for r in comp.get("ratios") or []:
            stat, pct = r.get("stat"), _scale_val(r.get("pct", 0), rank, level) / 100.0
            src = {"ad": st["ad"], "bonusAd": st["bonusAd"], "ap": st["ap"],
                   "targetMaxHp": target["hp"], "targetCurrentHp": target["hp"] * 0.7,
                   "targetMissingHp": target["hp"] * 0.3, "ownMaxHp": st["hp"],
                   "ownBonusHp": st["bonusHp"], "armor": st["armor"], "mr": st["mr"],
                   "bonusMs": st["bonusMs"], "bonusArmor": 0, "bonusMr": 0,
                   "bonusMana": max(0.0, st.get("mana", 0.0) - st.get("baseMana", 0.0))}.get(stat, 0)
            val += pct * src
        for r in comp.get("crossRatios") or []:
            left = {"targetMaxHp": target["hp"],
                    "targetCurrentHp": target["hp"] * 0.7,
                    "targetMissingHp": target["hp"] * 0.3}.get(r.get("target"), 0)
            right = {"ap": st["ap"], "ad": st["ad"],
                     "bonusAd": st["bonusAd"]}.get(r.get("stat"), 0)
            # pctPerStat is percentage points of the target quantity granted
            # by each point of the scaling stat (e.g. 0.012% max HP per AP).
            val += left * right * _scale_val(
                r.get("pctPerStat", 0), rank, level) / 100.0
        # Some percentage-health passives have a rank-based floor. Vayne's
        # Silver Bolts is the important build-comparison case: on a low-health
        # target the true-damage proc is still worth its minimum, then the
        # every-third-hit cadence is applied by the rotation below.
        if comp.get("minDamage") is not None:
            val = max(val, _scale_val(comp.get("minDamage"), rank, level))
        # Some champion damage scales with the build's current crit chance
        # without itself being a critical strike (Miss Fortune Love Tap 7.3).
        # Keeping this on the component avoids pretending it is a global auto
        # modifier or folding one assumed crit value into the base formula.
        if comp.get("critScale"):
            scale = comp["critScale"]
            # perCritDamage carries the 7.3 shape, where the multiplier follows
            # CRIT DAMAGE rather than crit chance: Miss Fortune's ultimate is
            # "130% + (Critical Damage - 2) x 0.3", and BASE_CRIT_MULT is that 2.
            val *= (float(scale.get("base", 1.0) or 0.0)
                    + float(scale.get("perCrit", 0.0) or 0.0) * st["crit"]
                    + float(scale.get("perCritDamage", 0.0) or 0.0)
                    * (st["critMult"] - BASE_CRIT_MULT))
        # Damage ADDED in proportion to crit rate, which is a different shape
        # from a multiplier and the one 7.3 gave Caitlyn: Headshot is
        # "(60-100%) x AD + Critical Rate x 100% + (Critical Damage - 2) x
        # Critical Rate x 100% x AD". A component like that is worth far more
        # in a finished crit build than its printed ratio suggests, and pricing
        # it at the printed ratio is a large part of why the engine ranked crit
        # items below on-hit for exactly these champions.
        if comp.get("critAdBonus"):
            bonus = comp["critAdBonus"]
            val += st["ad"] * st["crit"] * (
                float(bonus.get("perCritRate", 0.0) or 0.0)
                + float(bonus.get("perCritRatePerCritDamage", 0.0) or 0.0)
                * (st["critMult"] - BASE_CRIT_MULT))
        if comp.get("critMultiplier"):
            val *= st.get("critMult", BASE_CRIT_MULT)
        # Execute-style ultimates spend part of their rotation against a
        # wounded target.  Formula data can provide a conservative expected
        # missing-health ramp without pretending the engine knows the exact
        # cast order of a live team fight.
        mh = comp.get("missingHealthAmp")
        if isinstance(mh, dict):
            if missing_health is None:
                missing_health = float(mh.get("expectedMissing", 0.30) or 0.0)
            expected_missing = min(1.0, max(0.0, missing_health))
            cap = max(1e-6, float(mh.get("capMissing", 1.0) or 1.0))
            val *= 1.0 + min(1.0, expected_missing / cap) * float(mh.get("maxAmp", 0.0) or 0.0)
        low = comp.get("lowHealthMultiplier")
        if isinstance(low, dict):
            # Expected share of an 8-second rotation spent below the execute
            # threshold; this keeps the score useful for build comparison.
            val *= 1.0 + float(low.get("uptime", 0.35) or 0.0) * (
                float(low.get("multiplier", 1.0) or 1.0) - 1.0)
        hits_spec = comp.get("hitsByCrit")
        if isinstance(hits_spec, dict):
            hits = (float(hits_spec.get("base", 0) or 0)
                    + float(hits_spec.get("perCrit", 0) or 0) * st.get("crit", 0.0)
                    + float(hits_spec.get("perCritDamage", 0) or 0)
                    * st.get("crit", 0.0) * (st.get("critMult", BASE_CRIT_MULT) - BASE_CRIT_MULT))
        else:
            hits = _rank_val(comp.get("hits", 1), rank)
        val *= max(1, int(round(hits or 1)))
        m = {"physical": phys_m, "magic": magic_m, "true": 1.0}[comp["type"]]
        rule = ability_aoe_rule(name, slot, str(comp.get("name") or ""))
        share = rule.get("secondaryPct", 0) if secondary else rule.get("primaryPct", 100)
        return (val * m * (giant if comp["type"] == "physical" else 1.0)
                * float(share) / 100.0)

    def secondary_comp_dmg(comp, rank, slot: str) -> float:
        rule = ability_aoe_rule(name, slot, str(comp.get("name") or ""))
        cap = max(0, int(rule.get("maxSecondaryTargets", 0) or 0))
        targets = cap if secondary_targets is None else min(
            cap, max(0, int(secondary_targets)))
        return comp_dmg(comp, rank, slot, secondary=True) * secondary_reach_total(targets)

    per_auto_comps = []
    # Skill-order realism: prefer the REAL recommended order scraped from the
    # guide (which levels each ability gets points at); fall back to a damage-
    # priority heuristic (two maxed + one rank 2 at level 13).
    basic_slots = [s for s in ("1", "2", "3") if s in f]
    so = (GUIDE_META.get(name) or {}).get("skillOrder") or {}
    # Rank INDEX per slot (0 = rank 1), or None for an ability with no points
    # yet at this level. Until 2026-12-06 the ultimate was rank 2 at every
    # level below 13 -- so a level-4 fight cast an ultimate the champion does
    # not have yet -- an unlearned basic ability counted as rank 1, and the
    # opening combo below always used max ranks. Level 15 was right, which is
    # why nothing noticed; every earlier level was overstated. Found while
    # setting up an in-game time-to-kill check (Annie level 4 opened with R).
    r_points = sum(1 for lv in ULT_LEVELS if level >= lv)
    if so:
        points = {s: sum(1 for lv in so.get(s, []) if lv <= level) for s in basic_slots}
    else:
        def _max_rank_dmg(slot):
            comps = [c for c in f[slot].get("damage") or [] if not c.get("alt")]
            return sum(comp_dmg(c, 3, slot) for c in comps)
        prio = sorted(basic_slots, key=_max_rank_dmg, reverse=True)
        points = allocate_ability_points(prio, level - r_points)
    rank_of = {s: (min(4, p) - 1 if p > 0 else None) for s, p in points.items()}
    rank_of["4"] = r_points - 1 if r_points else None
    if name == "Vayne" and rank_of.get("2") is not None:
        # Silver Bolts stacks even without casting the attack-speed active.
        per_auto_comps.extend(
            (component, "2") for component in f.get("2", {}).get("damage", [])
            if component.get("when") == "per auto"
            and not component.get("alt") and not component.get("dropped")
        )

    def reactive_reflection_damage() -> float:
        """Return contact damage Rammus deals back to attackers.

        Rammus' Defensive Ball Curl is not just an armour steroid: every basic
        attack into him can trigger Spiked Shell, and Thornmail adds its own
        magic return hit.  A one-way duel has no enemy attack stream, which is
        why the old engine made Thornmail look like dead armour.  Reference
        target profiles now carry an expected basic-attack rate; use it only
        for this reactive mechanic.  The estimate is deliberately conservative
        and never invents reflected damage for other champions.
        """
        if name != "Rammus" or window <= 0:
            return 0.0
        incoming_rate = float(target.get("incomingAutoAttacksPerSec", 0.9) or 0.0)
        if incoming_rate <= 0:
            return 0.0
        incoming_hits = incoming_rate * window
        w_cd = max(0.5, 7.0 * haste_m)
        w_casts = 1 + int(window / w_cd)
        w_uptime = min(1.0, (6.0 * w_casts) / window)
        w_rank = rank_of.get("2", 2)
        shell = next((row for row in per_auto_comps
                      if row[1] == "2"), None)
        if shell and w_rank is not None:
            shell_base = comp_dmg(shell[0], w_rank, "2")
            # comp_dmg already applies target magic mitigation and includes the
            # armor ratio.  Add the W reflect amp only over its uptime.
            shell_return = shell_base * (1.0 + 0.40 * w_uptime)
        else:
            shell_return = 0.0
        thorn_return = 0.0
        if st.get("thornmailReflect"):
            bonus_armor = max(0.0, st.get("armor", 0.0)
                              - st.get("baseArmor", st.get("armor", 0.0)))
            thorn_raw = (20.0 + 0.06 * bonus_armor
                         + 0.01 * st.get("bonusHp", 0.0))
            thorn_return = thorn_raw * magic_m
        return (shell_return + thorn_return) * incoming_hits

    # Short windows follow the champion's actual all-in COMBO sequence when one
    # is authored (each action ~0.45s); longer windows use the cooldown rotation.
    combo_override = st.get("comboOverride")
    combo_seq = (FORMULAS.get(name, {}).get("combo") or []) if combo_override is None else combo_override
    stack_hits: list[float] = []
    darius_ult_time = None
    darius_auto_times = (periodic_hits(0.25, 1 / max(st["as"], 0.1), window)
                         if name == "Darius" and st.get("fightClock") else [])
    darius_q_times, darius_w_times = [], []

    def darius_damage():
        nonlocal auto_dmg
        ticks, ult, might_windows, might_ad = darius_hemorrhage(
            stack_hits, window, level, st.get("conquerorAdPerStack", 0), darius_ult_time)
        hemorrhage = f["P"]["damage"][0]
        bleed_base = _scale_val(hemorrhage["base"], 0, level)
        bleed_ratio = hemorrhage["ratios"][0]["pct"] / 100
        bleed = sum((bleed_base + bleed_ratio * (st["bonusAd"] + bonus_ad))
                    * stacks / 5 * phys_m * giant for stacks, bonus_ad in ticks)
        add_t("physical", bleed)
        if bleed:
            by_slot_dmg["P"] = bleed
            parts.append(("[P] Hemorrhage", bleed))
        follow_up = 0.0
        if st.get("fightClock"):
            def buffed(hits):
                return sum(any(start < time < end for start, end in might_windows) for time in hits)

            def ad_from(slot):
                return _rank_val(f[slot]["damage"][0]["ratios"][0]["pct"], rank_of.get(slot) or 0) / 100

            phys_per_ad = might_ad * phys_m * giant
            attack_scale = st.get("autoDamageMult", 1.0) * (1 + st.get("attackDamageAmp", 0.0))
            w_bonus = buffed(darius_w_times) * ad_from("2") * attack_scale * phys_per_ad
            q_bonus = buffed(darius_q_times) * ad_from("1") * (1 + st["abilityAmp"] + ramp_ability_amp) * phys_per_ad
            auto_bonus = buffed(darius_auto_times) * crit_ev * attack_scale * phys_per_ad
            if q_bonus:
                by_slot_dmg["1"] = by_slot_dmg.get("1", 0.0) + q_bonus
            follow_up = w_bonus + q_bonus + auto_bonus
            add_t("physical", follow_up)
            auto_dmg += w_bonus + auto_bonus
        if ult is None:
            return bleed + follow_up
        stacks, bonus_ad = ult
        rank = rank_of.get("4") or 0
        guillotine = f["4"]["damage"][0]
        base = _rank_val(guillotine["base"], rank)
        ratio = guillotine["ratios"][0]["pct"] / 100
        damage = ((base + ratio * (st["bonusAd"] + bonus_ad)) * (1 + 0.2 * stacks)
                  * (1 + st["abilityAmp"] + ramp_ability_amp))
        by_slot_dmg["4"] = damage
        parts.append(("[4] Noxian Guillotine", damage))
        add_t("true", damage)
        return bleed + damage + follow_up

    highlander_pct = next((buff["asPct"] for buff in starting_stats.get("timedSteroids", [])
                           if buff.get("slot") == "4" and buff.get("stat") == "attackSpeed"), 0.0)

    def yi_attack_hits():
        first = 0.45 if "1" in combo_seq and rank_of.get("1") is not None else 0.0
        return yi_strikes(window, starting_stats, highlander_pct, first,
                          bool(cast_log.get("4", {}).get("casts")))

    def silver_bolts_share(n_autos):
        if not n_autos:
            return 0.0
        condemn_hits = cast_log.get("3", {}).get("casts", 0)
        return ((n_autos + condemn_hits) // 3) / n_autos

    def primary_damage(n_autos, per_auto_share, multiplier, strikes):
        a_phys, a_magic, a_true = _auto_split(
            st, target, phys_m, magic_m, giant, crit_ev,
            per_auto_comps, comp_dmg, rank_of, per_auto_share, name)
        if strikes is None:
            return (a_phys * n_autos, a_magic * n_autos, a_true * n_autos)
        wuju = next((component for component, slot in per_auto_comps if slot == "3"), None)
        rank = rank_of.get("3") or 0
        wuju_damage = comp_dmg(wuju, rank, "3") if wuju else 0.0
        wuju_buff = next((buff.get("pct") for buff in f.get("3", {}).get("steroids", [])
                          if buff.get("stat") == "ad"), None)
        wuju_bonus_ad = (st["ad"] * _scale_val(wuju_buff, rank, level) / 100
                         if rank_of.get("3") is not None else 0)
        wuju_bonus_ratio = next((ratio["pct"] for ratio in (wuju or {}).get("ratios", [])
                                 if ratio["stat"] == "bonusAd"), 0)
        cds = f.get("3", {}).get("cooldowns") or 17
        wuju_cd = _rank_val(cds, rank) * 100 / (100 + _slot_haste(st, "3"))
        wuju_cast = bool(cast_log.get("3", {}).get("casts"))
        base = st["ad"] * crit_ev * phys_m * giant
        current_hp = st["onHitPctCurrentHp"]
        missing_hp = st["onHitPctMissingHp"]
        health_on_hit = (current_hp + missing_hp) * target["hp"] * CURRENT_HP_DECAY * phys_m
        regen = target.get("sustainPerSec", 0.0) * (1 - st.get("grievousWounds", 0.0))
        p = m = t = 0.0
        for time, attack_ratio in strikes:
            wuju_active = wuju_cast and time % wuju_cd < (wuju or {}).get("durationS", 5)
            extra_ad = wuju_bonus_ad if not wuju_cast or wuju_active else 0
            remaining = min(target["hp"], max(0.0, target["hp"] + time * regen
                            - total - (p + m + t) * multiplier))
            on_hit = (current_hp * remaining + missing_hp * (target["hp"] - remaining)) * phys_m
            p += (a_phys - base - health_on_hit
                  + (base + extra_ad * crit_ev * phys_m * giant) * attack_ratio + on_hit)
            m += a_magic
            if wuju_active:
                t += wuju_damage + extra_ad * wuju_bonus_ratio / 100
        return p, m, t

    fight_clock = st.get("fightClock", False)
    if not fight_clock and name != "Diana" and not hwei and window <= 4.0 and combo_seq and (name != "Darius" or combo_override is not None):
        budget = max(1, int(window / 0.45))
        seq = combo_seq[:budget]
        n_autos_seq = sum(1 for a in seq if a == "auto")
        combo_casts: dict[str, int] = {}
        for action_index, slot in enumerate(seq):
            if name == "Darius" and slot == "auto":
                stack_hits.append(action_index * 0.45)
            if slot == "auto" or slot not in f:
                continue
            if slot in rank_of and rank_of[slot] is None:
                continue          # not learned yet at this level
            # `dropped` HAS to be filtered here too. It was not, and this is
            # the one path where that was invisible: the parity harness only
            # ever ran an 8s window, and this branch is window <= 4. Ashe's
            # Volley carries three dropped per-hit variants (7, 9 and 11 hits)
            # on top of the real one, so a short-window Volley resolved 3910
            # damage against the long window's 146 -- a 27x over-count, live,
            # and exactly the window duel() and score_vs_comp() search for a
            # kill in. Mirrors the filter engine.ts has always had.
            cast_index = combo_casts.get(slot, 0)
            ability = f[slot]
            recast_lockout = ability.get("recastLockoutS")
            if recast_lockout and cast_index and (
                    cast_index > 1 or (action_index - seq.index(slot)) * 0.45 < recast_lockout):
                continue
            combo_casts[slot] = cast_index + 1
            cast_log[slot] = {"name": ability.get("name", slot),
                              "casts": cast_index + 1, "max": cast_index + 1}
            if name == "Darius" and slot == "4":
                if darius_ult_time is None:
                    darius_ult_time = action_index * 0.45
                    if charges_spellblade(ability):
                        casts_total += 1
                else:
                    cast_log[slot]["casts"] = 1
                continue
            raw_damage = ability.get("damage") or []
            # A recast chain stores one component per action. Sustained fights
            # still use the complete chain, but a short combo's repeated slot
            # actions are individual recasts (Gwen R and similar kits).
            if ability.get("recastChain") and any(
                    c.get("recastIndex") is not None for c in raw_damage):
                comps = [c for c in raw_damage
                         if c.get("recastIndex") == cast_index
                         and not c.get("dropped")
                         and c.get("when") != "per auto"]
            # Grand Starfall immediately readies Mortal Will. The first
            # Shield Vault after it is therefore the three-hit empowered
            # attack, not the ordinary one. Keep this deterministic in the
            # authored all-in combo; sustained rotation remains conservative.
            elif name == "Pantheon" and slot == "2" and "4" in seq[:action_index]:
                comps = [c for c in raw_damage
                         if c.get("mortalWill") and not c.get("dropped")
                         and c.get("when") != "per auto"]
                if not comps:
                    comps = [c for c in raw_damage
                             if not c.get("alt") and not c.get("dropped")
                             and c.get("when") != "per auto"]
            elif ability.get("statefulCombo"):
                state = "initial" if cast_index == 0 else "recast"
                comps = [c for c in raw_damage
                         if c.get("comboState") == state and not c.get("dropped")
                         and c.get("when") != "per auto"]
                if not comps:
                    comps = [c for c in raw_damage
                             if not c.get("alt") and not c.get("dropped")
                             and c.get("when") != "per auto"]
            elif ability.get("preferredAlt"):
                comps = [c for c in raw_damage
                         if c.get("name") == ability["preferredAlt"]
                         and not c.get("dropped") and c.get("when") != "per auto"]
            else:
                comps = [c for c in raw_damage
                         if not c.get("alt") and not c.get("dropped")
                         and c.get("when") != "per auto"]
            # oncePerFight: a hit the fight only gets once (Rek'Sai's burrowed
            # engage), so later casts of the slot leave it out.
            if cast_index > 0:
                comps = [c for c in comps if not c.get("oncePerFight")]
            if ability.get("stackGated"):
                attack_stacks = sum(1 for a in seq[:action_index] if a == "auto")
                if attack_stacks < 4:
                    comps = []
            per_auto_comps += [(c, slot) for c in raw_damage
                               if not c.get("alt") and c.get("when") == "per auto" and not c.get("dropped")
                               and (c, slot) not in per_auto_comps]
            rank = rank_of.get(slot, 3)
            amp_a = 1 + st["abilityAmp"] + ramp_ability_amp
            d = 0.0
            cast_multiplier = 1.0
            if ability.get("recastMultiplier"):
                multipliers = ability["recastMultiplier"]
                cast_multiplier = float(multipliers[min(cast_index, len(multipliers) - 1)])
            elif ability.get("nextCastMultiplier") and cast_index > 0:
                cast_multiplier = float(ability["nextCastMultiplier"])
            # "Damage is increased by X% if it hits only a single enemy"
            # (Mordekaiser Q). A fight with no secondary targets is isolated.
            if ability.get("isolatedMultiplier") and not secondary_targets:
                cast_multiplier *= float(_rank_val(ability["isolatedMultiplier"], rank) or 1.0)
            for c in comps:
                hits = timed_component_hits(c, window - action_index * 0.45)
                cd = comp_dmg(c, rank, slot) * hits * cast_multiplier * amp_a
                add_t(c["type"], cd)
                by_slot_dmg[slot] = by_slot_dmg.get(slot, 0.0) + cd
                d += cd
                secondary = secondary_comp_dmg(c, rank, slot) * hits * amp_a
                if slot == "4":
                    secondary *= 1 + st["ultAmp"]
                ability_aoe_dmg += secondary
            if d > 0 and st.get("abilityProcFlatPhys"):
                shock = st["abilityProcFlatPhys"] * phys_m
                d += shock
                add_t("physical", shock)
                by_slot_dmg[slot] = by_slot_dmg.get(slot, 0.0) + shock
            parts.append((f"[{slot}] {f[slot].get('name', slot)}", d))
            total += d
            if name == "Darius" and slot == "1" and d > 0:
                stack_hits.append(action_index * 0.45)
            if charges_spellblade(f[slot]):
                casts_total += 1
        if name == "Darius":
            total += darius_damage()
        total += ult_ground_damage()
        ability_by_type = dict(by_type) if st.get("targetThresholdAmps") else None
        n_autos = max(n_autos_seq, int(window * st["as"] * 0.5))
        if st.get("ultAttackAsPct") and cast_log.get("4", {}).get("casts"):
            uptime = min(1.0, (st.get("ultAttackWindowS") or window)
                         / max(window, 1e-9))
            n_autos = max(n_autos, int(n_autos
                                       * (1 + st["ultAttackAsPct"] / 100.0 * uptime)))
        strikes = yi_attack_hits() if name == "Master Yi" else None
        if strikes is not None:
            n_autos = sum(ratio == 1 for _, ratio in strikes)
        # Frequency of each per-auto component: a passive that fires every Nth
        # attack rides 1/N of them, and an ability that empowers N attacks per
        # cast rides N x its casts. Both were riding every attack.
        _share_p, _abilities_stack = every_n_share(name)
        _limits = empower_limits(name)

        def per_auto_share(slot, comp=None, _n=None):
            if name == "Vayne" and slot == "2":
                return silver_bolts_share(n_autos)
            if name == "Jax" and slot == "4":
                # Grandmaster-at-Arms is stored on the ultimate slot, not the
                # passive slot. During the one allowed ultimate its every-third
                # hit rider becomes every-second for eight seconds.
                active = min(1.0, 8.0 / max(window, 1e-9))
                return active * 0.5 + (1.0 - active) * (1.0 / 3.0)
            if slot == "P":
                if name == "Akali":
                    marks = sum(cast_log.get(key, {}).get("casts", 0) for key in ("1", "3", "4"))
                    return min(n_autos, marks) / n_autos if n_autos else 0.0
                if not _abilities_stack or not n_autos:
                    return _share_p
                hits = sum(v["casts"] for v in cast_log.values())
                return min(1.0, _share_p * ((n_autos + hits) / n_autos))
            limit = (comp or {}).get("empowerLimit") or _limits.get(slot)
            if limit and n_autos:
                casts = cast_log.get(slot, {}).get("casts", 0)
                if casts <= 0:
                    cds = (FORMULAS.get(name, {}).get("abilities", {})
                           .get(slot, {}).get("cooldowns") or 12)
                    cd = _rank_val(cds, rank_of.get(slot, 3)) or 12
                    casts = max(1, 1 + int(window / max(0.5, cd * haste_m)))
                return min(1.0, (limit * casts) / n_autos)
            return 1.0
        dsm = st.get("doubleShotMult", 1.0)
        # Plated Steelcaps' Block reduces BASIC ATTACK damage only, which is why
        # it rides here and not on st["dr"] (all damage). 1.0 with no Steelcaps.
        dsm *= st.get("autoDamageMult", 1.0)
        dsm *= 1.0 + st.get("attackDamageAmp", 0.0)
        a_phys, a_magic, a_true = primary_damage(n_autos, per_auto_share, dsm, strikes)
        auto = (a_phys + a_magic + a_true) * dsm
        add_t("physical", a_phys * dsm)
        add_t("magic", a_magic * dsm)
        add_t("true", a_true * dsm)
        _ult_p, _ult_t = _ult_attack_window_delta(
            st, cast_log, n_autos, window, phys_m, giant, per_auto_comps,
            per_auto_share)
        _ult_p *= dsm
        _ult_t *= dsm
        if _ult_p or _ult_t:
            auto += _ult_p + _ult_t
            add_t("physical", _ult_p)
            add_t("true", _ult_t)
        _first_d, _first_n = _first_hit_delta(
            st, n_autos, window, giant, phys_m,
            dsm * (1.0 + st.get("attackDamageAmp", 0.0)))
        if _first_d:
            auto += _first_d
            add_t("physical", _first_d)
        auto += lethal_tempo_damage(n_autos)
        total += auto
        auto_dmg += auto
        parts.append((f"autos x{n_autos}", auto))
        # Damage the bolts put on OTHER targets. Deliberately not added to
        # `total`: it is returned as bolt_dmg so callers can measure a
        # multi-target fight without corrupting the single-target one.
        if st["extraBolts"] and st["extraBoltAdPct"]:
            _kit_b = (_kit_per_auto(st, per_auto_comps, comp_dmg, rank_of, per_auto_share, name)
                      if repeats_on_hit(name) else None)
            _bp, _bm, _bt = _on_hit_bundle(st, target, phys_m, magic_m, _kit_b)
            _per_bolt = (st["extraBoltAdPct"] / 100.0 * st["ad"] * crit_ev * phys_m
                         + _bp + _bm + _bt)
            bolts = (st["extraBolts"] if secondary_targets is None
                     else min(st["extraBolts"], max(0, secondary_targets)))
            bolt_uptime = (min(1.0, st.get("piercingBoltDurationS", 0.0) / window)
                           if st.get("piercingBoltDurationS") else 1.0)
            bolt_dmg += _per_bolt * secondary_reach_total(bolts) * n_autos * bolt_uptime
        bolt_dmg += _aoe_proc_damage(st, magic_m, window, secondary_targets,
                                      target, phys_m)
        bolt_dmg += _secondary_dot_cleave_damage(
            st, target, phys_m, magic_m, window, n_autos, secondary_targets)
        _burst_primary, _burst_secondary = _burst_aoe_damage(
            st, target, magic_m, window, secondary_targets)
        bolt_dmg += _burst_secondary
        if _burst_primary:
            parts.append(("multi-target proc primary top-up", _burst_primary))
            add_t("magic", _burst_primary)
            total += _burst_primary
        if st["spellbladeBaseAdPct"] or st["spellbladePctMaxHp"] or st["spellbladeApPct"]:
            procs = min(casts_total, n_autos, 1 + int(window / SPELLBLADE_CD))
            # Lich Bane is "75% base AD + 45% AP" and deals MAGIC damage; there
            # was no AP key at all, so its AP half was lost and the whole hit was
            # charged against armour. Type follows the item.
            _magic = st["spellbladeMagic"] > 0
            _m = magic_m if _magic else phys_m
            _sb_raw = (st["spellbladeBaseAdPct"] / 100.0 * st["baseAd"]
                       + st.get("spellbladeBonusArmorPct", 0.0) / 100.0
                       * max(0.0, st.get("armor", 0.0) - st.get("baseArmor", 0.0))
                       + st["spellbladeApPct"] / 100.0 * st["ap"]
                       + st["spellbladePctMaxHp"] / 100.0 * target["hp"]
                       + st["spellbladeCritFlatPerCrit"] * st["crit"])
            if st["spellbladeCanCrit"]:
                _sb_raw *= crit_ev
            d = _sb_raw * _m * procs
            parts.append((f"spellblade x{procs}", d))
            add_t("magic" if _magic else "physical", d)
            total += d
            auto_dmg += d
            if st["extraOnHitApplications"]:
                _kit = (_kit_per_auto(st, per_auto_comps, comp_dmg, rank_of, per_auto_share, name)
                        if repeats_on_hit(name) else None)
                _ep, _em, _et = _on_hit_bundle(st, target, phys_m, magic_m, _kit)
                _mult = st["extraOnHitApplications"] * procs
                _extra = (_ep + _em + _et) * _mult
                parts.append((f"extra on-hit x{procs}", _extra))
                add_t("physical", _ep * _mult)
                add_t("magic", _em * _mult)
                add_t("true", _et * _mult)
                total += _extra
                auto_dmg += _extra
        once_p, once_m, once_t, proc_heal, proc_hp_gain = _proc_split(
            st, target, phys_m, magic_m, window)
        once = once_p + once_m + once_t
        if once:
            parts.append(("procs", once))
            add_t("physical", once_p)
            add_t("magic", once_m)
            add_t("true", once_t)
            total += once
        grasp_damage, grasp_heal, _ = grasp_damage_heal()
        total += grasp_damage
        proc_heal += grasp_heal
        if st["dotDps"] or st["dotDpsApPct"] or st["dotPctMaxHp"]:
            d = (st["dotDps"] + st["dotDpsApPct"] * st["ap"]
                 + st["dotPctMaxHp"] * target["hp"]) * window * magic_m
            add_t("magic", d)
            total += d
        total += kit_amps(total)
        if ability_by_type is not None:
            total += threshold_amp_damage(total, ability_by_type)
        reflected = reactive_reflection_damage()
        if reflected:
            parts.append(("reactive reflection", reflected))
            add_t("magic", reflected)
            total += reflected
        amp = whole_rotation_amp()
        return {"total": total * amp, "parts": parts, "nAutos": n_autos,
                "nAutosIdeal": max(n_autos, 1, int(window * st["as"])), "castLog": cast_log,
                "spellbladeProcs": (min(casts_total, n_autos,
                                         1 + int(window / SPELLBLADE_CD))
                                     if (st["spellbladeBaseAdPct"]
                                         or st["spellbladePctMaxHp"]
                                         or st["spellbladeApPct"]) else 0),
                "firstHitProcs": _first_n,
                "procHealing": proc_heal * amp,
                "procMaxHealthGain": proc_hp_gain * amp,
                "boltDmg": bolt_dmg * amp, "bySlot": dict(by_slot_dmg),
                "abilityAoeDmg": ability_aoe_dmg * amp,
                "autoDmg": auto_dmg * amp,
                "byType": {k: v * amp for k, v in by_type.items()}}

    # Casting takes time: budget total ability casts by a ~0.45s action time so a
    # "3s burst" is a real combo, not an infinite instantaneous rotation.
    cast_budget = max(1, int(window / 0.45))
    slots = sorted(f, key=lambda slot: slot != "4")
    first_casts: dict[str, float] = {}
    ekko_clock = fight_clock and name == "Ekko"
    ekko_spellblade_casts = []
    ekko_spell_hits = []
    if fight_clock and not hwei:
        priority = ["4", "2", "1"] if name == "Annie" else combo_seq
        actions = 0
        for slot in [*priority, *slots]:
            if slot == "auto":
                actions += 1
                continue
            if slot == "P" or slot not in f or slot in first_casts or (slot in rank_of and rank_of[slot] is None):
                continue
            if not any(not c.get("alt") and not c.get("dropped") for c in f[slot].get("damage") or []) \
                    and not (name == "Master Yi" and slot == "4"):
                continue
            first_casts[slot] = actions * 0.45
            actions += 1
    if ekko_clock and combo_override is None and "4" in first_casts:
        first_casts["4"] = max(first_casts["4"], 3.25)
    ekko_ult = first_casts.get("4")
    ekko_interval = 1 / max(st["as"], 0.1)
    ekko_attack_times = (periodic_hits(
        first_casts["3"] + 0.3 if "3" in first_casts else ekko_interval,
        ekko_interval, window, [(ekko_ult, ekko_ult + 0.5)] if ekko_ult is not None else []
    ) if ekko_clock else [])
    katarina_clock = fight_clock and name == "Katarina" and combo_override is None
    norra_clock = fight_clock and name == "Norra" and combo_override is None
    akali_clock = fight_clock and name == "Akali" and combo_override is None
    wukong_clock = fight_clock and name == "Wukong" and combo_override is None
    timed_fight = name == "Diana" or akali_clock or wukong_clock
    planned_casts = {}
    channel = None
    action_blocks = []

    def cooldown(slot):
        return _rank_val(f[slot]["cooldowns"], rank_of.get(slot) or 0) * 100 / (100 + _slot_haste(st, slot))

    timed_attacks = []
    timed_spellblade_casts = []

    def learned_cooldown(slot):
        return max(0.75, cooldown(slot)) if rank_of.get(slot) is not None else None

    def record_timed_damage(slot, is_cast, damage, damage_type=None):
        nonlocal total
        if is_cast:
            casts = cast_log.get(slot, {}).get("casts", 0) + 1
            cast_log[slot] = {"name": f[slot]["name"], "casts": casts, "max": casts}
        if not damage_type:
            return
        by_slot_dmg[slot] = by_slot_dmg.get(slot, 0) + damage
        total += damage
        add_t(damage_type, damage)
        if is_cast and damage > 0 and st.get("abilityProcFlatPhys"):
            shock = st["abilityProcFlatPhys"] * phys_m
            by_slot_dmg[slot] += shock
            total += shock
            add_t("physical", shock)

    if name == "Diana":
        cooldowns = {slot: cooldown(slot) for slot in ("1", "2", "3", "4") if rank_of.get(slot) is not None}
        # Moonsilver Blade grants 30–100% bonus attack speed for four seconds.
        bonus_as = (30 + (level - 1) * 5) / 100
        attack_speed = max(0.1, st["as"])
        slow = st.get("externalAsMult", 1.0)
        boosted_speed = max(0.1, min(AS_CAP * slow, attack_speed + st["baseAs"] * bonus_as * slow))
        actions = diana_actions(window, attack_speed, boosted_speed, cooldowns, combo_seq, combo_override is not None)
        amp = 1 + st["abilityAmp"] + ramp_ability_amp
        for slot, cast, hit in actions:
            if slot != "auto" and charges_spellblade(f[slot]):
                timed_spellblade_casts.append(cast)
            if hit > window + 1e-9:
                continue
            if slot == "auto":
                timed_attacks.append(hit)
                if len(timed_attacks) % 3:
                    continue
            source = "P" if slot == "auto" else slot
            rank = rank_of.get(source) or 0
            for component in f[source]["damage"]:
                if component.get("alt") or component.get("dropped"):
                    continue
                record_timed_damage(source, slot != "auto", comp_dmg(component, rank, source) * amp, component["type"])
                ability_aoe_dmg += (secondary_comp_dmg(component, rank, source) * amp
                                    * (1 + st["ultAmp"] if source == "4" else 1))

    if akali_clock:
        basic_cooldowns = [learned_cooldown(slot) for slot in ("1", "2", "3")]
        actions = akali_actions(window, st["as"], *basic_cooldowns,
                                has_ultimate=rank_of.get("4") is not None)
        amp = 1 + st["abilityAmp"] + ramp_ability_amp
        on_hit_damage = sum(_on_hit_bundle(st, target, phys_m, magic_m))
        attack_damage = ((st["ad"] * giant * crit_ev * phys_m + on_hit_damage)
                         * st.get("autoDamageMult", 1.0)
                         * (1 + st.get("attackDamageAmp", 0.0)))
        regen = target.get("sustainPerSec", 0) * (1 - st.get("grievousWounds", 0))
        marked_at = -float("inf")

        for time, slot, recast in actions:
            if slot == "auto":
                timed_attacks.append(time)
                if 0.6 <= time - marked_at < 4:
                    record_timed_damage("P", False, comp_dmg(f["P"]["damage"][0], 0, "P") * amp, "magic")
                    marked_at = -float("inf")
                continue
            ability = f[slot]
            if charges_spellblade(ability):
                timed_spellblade_casts.append(time)
            components = ability.get("damage") or []
            if not components:
                record_timed_damage(slot, True, 0)
                continue
            component = components[int(recast)]
            rank = rank_of.get(slot) or 0
            missing_health = ((total + len(timed_attacks) * attack_damage - regen * time
                               - target.get("shield", 0)) / max(1, target["hp"]))
            record_timed_damage(slot, True,
                                comp_dmg(component, rank, slot, missing_health=missing_health) * amp,
                                component["type"])
            if time - marked_at >= 4:
                marked_at = time
            secondary = secondary_comp_dmg(component, rank, slot) * amp
            ability_aoe_dmg += secondary * (1 + st["ultAmp"] if slot == "4" else 1)

    if wukong_clock:
        e_rank = rank_of.get("3")
        nimbus_growth = f["3"]["steroids"][0]["pct"]
        e_bonus = _rank_val(nimbus_growth, e_rank) if e_rank is not None else 0
        unbuffed_as_pct = starting_stats["baseAsPct"] - _rank_val(nimbus_growth, 3)

        def speed(pct):
            return max(0.1, min(AS_CAP, starting_stats["baseAs"]
                                * (1 + starting_stats["innateAsBonus"] + pct / 100))
                       * st.get("externalAsMult", 1.0))

        w_rank = rank_of.get("2") or 0
        actions = wukong_actions(
            window, speed(unbuffed_as_pct), speed(unbuffed_as_pct + e_bonus),
            learned_cooldown("1"), _rank_val([12, 10, 8, 6], rank_of.get("1") or 0),
            learned_cooldown("2"), _rank_val([3, 3.5, 4, 4.5], w_rank),
            _rank_val([0.2, 0.3, 0.4, 0.5], w_rank), learned_cooldown("3"),
            rank_of.get("4") is not None)
        amp = 1 + st["abilityAmp"] + ramp_ability_amp
        for time, slot, scale, cast, clone in actions:
            if not clone and slot in ("auto", "1"):
                timed_attacks.append(time)
            if slot == "auto":
                if clone:
                    damage = st["ad"] * giant * crit_ev * phys_m * scale
                    record_timed_damage("2", False, damage, "physical")
                continue
            if cast and charges_spellblade(f[slot]):
                timed_spellblade_casts.append(time)
            rank = rank_of.get(slot) or 0
            components = f[slot].get("damage") or []
            damage = sum(comp_dmg(c, rank, slot) for c in components) * scale * amp
            record_timed_damage(slot, cast, damage, components[0]["type"] if components else None)
            secondary = sum(secondary_comp_dmg(c, rank, slot) for c in components) * scale * amp
            ability_aoe_dmg += secondary * (1 + st["ultAmp"] if slot == "4" else 1)

    casts_total += len(timed_spellblade_casts)
    if timed_fight:
        parts.extend((f[slot]["name"], damage) for slot, damage in by_slot_dmg.items())

    if katarina_clock:
        if rank_of.get("4") is not None:
            channel = (1.65, 4.25)
            action_blocks.append(channel)
        if rank_of.get("1") is not None:
            planned_casts["1"] = periodic_hits(0, cooldown("1"), window, action_blocks)
        if rank_of.get("2") is not None:
            planned_casts["2"] = periodic_hits(1.05, cooldown("2"), window, action_blocks)
        daggers = sorted(t + 1.25 for slot in ("1", "2") for t in planned_casts.get(slot, [])
                         if t + 1.25 <= window + 1e-9)
        planned_casts["P"] = daggers
        if rank_of.get("3") is not None:
            planned_casts["3"] = shunpo_times(0.5, cooldown("3"), window, daggers, channel)
        if channel:
            planned_casts["4"] = [channel[0]] if channel[0] <= window else []
    if norra_clock:
        if rank_of.get("4") is not None:
            channel = (5.2, 10.7)
            action_blocks.append(channel)
        if rank_of.get("1") is not None:
            charge = 1.5
            if rank_of.get("2") is not None:
                start = 3.2
            else:
                start = 1.1 if rank_of.get("3") is not None else 0
            planned_casts["1"] = periodic_hits(start, cooldown("1") + charge, window, action_blocks)
            action_blocks.extend((t, t + charge) for t in planned_casts["1"])
        if rank_of.get("3") is not None:
            planned_casts["3"] = periodic_hits(0, cooldown("3"), window, action_blocks)
        if rank_of.get("2") is not None:
            start = 1.7 if rank_of.get("3") is not None else 0
            planned_casts["2"] = periodic_hits(start, cooldown("2"), window, action_blocks)
        if channel:
            planned_casts["4"] = [channel[0]] if channel[0] <= window else []
    for slot in (() if timed_fight else slots):
        if slot in rank_of and rank_of[slot] is None:
            continue              # not learned yet at this level
        if ekko_clock and slot == "P":
            continue
        ab = f[slot]
        comps = [c for c in ab.get("damage") or []
                 if not c.get("alt") and not c.get("dropped")]
        dmg_comps = [c for c in comps if c.get("when") != "per auto"]
        annie_q_delay = 0.45 if name == "Annie" and slot == "1" and rank_of.get("2") is not None else 0
        timeline = planned_casts.get(slot)
        if timeline == []:
            continue
        first_cast = timeline[0] if timeline else first_casts.get(slot, annie_q_delay)
        cast_window = window - first_cast
        if cast_window < 0:
            continue
        per_auto_comps += [(c, slot) for c in comps if c.get("when") == "per auto"
                           and not c.get("dropped") and (c, slot) not in per_auto_comps]
        # An ability whose damage is ALL per-auto still gets CAST -- that is
        # what empowers the attacks. Skipping it here left Xin Zhao's Q out of
        # the cast log entirely, and Ashe's Ranger's Focus after it, so the
        # combo said "press Q" and the fight reported the other abilities only.
        # It also under-counts spellblade, which is capped by the cast count.
        # engine.ts has carried this since the empowered-auto work; this half
        # never got it, and the two engines disagreed on Ashe by exactly one
        # spellblade proc once her Q became visible.
        # Slot P excluded: a passive is not cast.
        empowers_autos = slot != "P" and any(
            c.get("when") == "per auto" for c in comps)
        starts_highlander = fight_clock and name == "Master Yi" and slot == "4"
        if (not dmg_comps and not empowers_autos and not starts_highlander and not timeline) or (
                not fight_clock and not hwei and cast_budget <= 0):
            continue
        cds = ab.get("cooldowns") or []
        rank = rank_of.get(slot, 3)
        cd_idx = min(rank, len(cds) - 1) if cds else 0
        slot_haste_m = 100 / (100 + _slot_haste(st, slot))
        cd = (cds[cd_idx] if cds else 8.0) * slot_haste_m
        if ab.get("tapCooldownRefundPct"):
            cd *= max(0.05, 1.0 - float(ab["tapCooldownRefundPct"]))
        if _cdr_per_hit and slot != _cdr_slot and window > 0:
            # Seconds of cooldown removed across the window, spread evenly and
            # capped at halving, so a long fight cannot drive one to nothing.
            _empowered = _limits.get(_cdr_slot, 0)
            _src_cds = (f.get(_cdr_slot, {}) or {}).get("cooldowns") or 12
            _src_haste_m = 100 / (100 + _slot_haste(st, _cdr_slot))
            _src_cd = max(0.5, (_rank_val(_src_cds, 3) or 12) * _src_haste_m)
            _seconds = _cdr_per_hit * _empowered * (1 + int(window / _src_cd))
            cd = max(cd * 0.5, cd - _seconds / max(1.0, window / max(cd, 0.75)))
        casts = 1 if hwei else (casts_in_window(cast_window, cd) if cd else 1)
        if slot == "4" or (name == "Jinx" and slot == "1"):
            casts = 1  # one ult or switch to Fishbones per sustained fight
        if timeline:
            casts = len(timeline)
        max_casts = casts  # cd-allowed before action-time budget clamps it
        if not fight_clock and not hwei:
            casts = min(casts, cast_budget)
        cast_budget -= casts
        if charges_spellblade(ab):
            casts_total += hwei["casts"].get(slot, 0) if hwei else casts
            if ekko_clock:
                ekko_spellblade_casts.extend(first_cast + i * cd for i in range(casts))
        if not hwei or hwei["casts"].get(slot, 0):
            actual = hwei["casts"][slot] if hwei else casts
            cast_log[slot] = {"name": ab.get("name", slot), "casts": actual,
                              "max": actual if hwei else max_casts}
        if name == "Darius" and slot == "4":
            continue
        amp_a = 1 + st["abilityAmp"] + ramp_ability_amp
        cast_multiplier_sum = float(casts)
        if ab.get("nextCastMultiplier") and casts > 1:
            cast_multiplier_sum = 1.0 + (casts - 1) * float(ab["nextCastMultiplier"])
        if ab.get("isolatedMultiplier") and not secondary_targets:
            cast_multiplier_sum *= float(_rank_val(ab["isolatedMultiplier"], rank) or 1.0)
        damage_entries = [(c, cast_multiplier_sum) for c in dmg_comps]
        if ab.get("statefulCombo"):
            initial = [c for c in dmg_comps if c.get("comboState") == "initial"]
            recast = [c for c in dmg_comps if c.get("comboState") == "recast"]
            if initial or recast:
                damage_entries = ([(c, 1.0) for c in initial[:1]]
                                  + [(c, max(0.0, casts - 1.0)) for c in recast])
        elif ab.get("preferredAlt"):
            preferred = [c for c in (ab.get("damage") or [])
                         if c.get("name") == ab["preferredAlt"]
                         and not c.get("dropped") and c.get("when") != "per auto"]
            if preferred:
                damage_entries = [(c, cast_multiplier_sum) for c in preferred]
        damage_entries = [(c, min(1.0, n) if c.get("oncePerFight") else n) for c, n in damage_entries]
        d = 0.0
        for c, component_casts in damage_entries:
            recast_delay = c.get("fightHitDelayS") if norra_clock else None
            if recast_delay is None:
                recast_delay = (c.get("recastIndex") or 0) * ab.get("recastLockoutS", 0.45)
            if fight_clock and ab.get("recastChain") and recast_delay > cast_window + 1e-9:
                continue
            total_hits = timed_component_hits(c, cast_window if fight_clock else window) * component_casts
            if fight_clock and c.get("hitTimesS") and (ekko_clock or name == "Darius" or timeline):
                times = timeline or [first_cast + i * cd for i in range(casts)]
                if norra_clock and c.get("name") == "Threads Mark Bonus":
                    marks = []
                    for cast in planned_casts.get("3", []):
                        mark = cast + f["3"]["damage"][0]["hitTimesS"][0]
                        paused = any(mark <= banish < mark + 4 for banish in planned_casts.get("2", []))
                        marks.append((mark, mark + (5.5 if paused else 4)))
                    times = [t for t in times if any(start <= t + c["hitTimesS"][0] < end
                                                     for start, end in marks)]
                total_hits = sum(timed_component_hits(c, window - t) for t in times)
                if ekko_clock:
                    ekko_spell_hits.extend(t + delay for t in times for delay in c["hitTimesS"]
                                           if t + delay <= window + 1e-9)
            dealt = comp_dmg(c, rank, slot) * total_hits * amp_a
            add_t(c["type"], dealt)
            by_slot_dmg[slot] = by_slot_dmg.get(slot, 0.0) + dealt
            d += dealt
            secondary = secondary_comp_dmg(c, rank, slot) * total_hits * amp_a
            if slot == "4":
                secondary *= 1 + st["ultAmp"]
            ability_aoe_dmg += secondary
        actual_casts = hwei["casts"].get(slot, 0) if hwei else casts
        if d > 0 and st.get("abilityProcFlatPhys") and actual_casts:
            shock = st["abilityProcFlatPhys"] * phys_m * actual_casts
            d += shock
            add_t("physical", shock)
            by_slot_dmg[slot] = by_slot_dmg.get(slot, 0.0) + shock
        parts.append((f"[{slot}] {ab.get('name', slot)} x{casts}", d))
        total += d

    if name == "Darius":
        interval = 1 / max(st["as"], 0.1)
        stack_hits.extend(darius_auto_times if fight_clock else periodic_hits(0, interval, window))
        q_rank = rank_of.get("1")
        if q_rank is not None:
            q_cd = _rank_val(f["1"]["cooldowns"], q_rank) * 100 / (100 + _slot_haste(st, "1"))
            windup = (f["1"]["damage"][0].get("hitTimesS") or [0])[0] if fight_clock else 0
            darius_q_times.extend(periodic_hits(first_casts.get("1", 0.45) + windup, max(0.75, q_cd), window))
            stack_hits.extend(darius_q_times)
        w_rank = rank_of.get("2")
        if fight_clock and w_rank is not None:
            w_cd = _rank_val(f["2"]["cooldowns"], w_rank) * 100 / (100 + _slot_haste(st, "2"))
            for cast in periodic_hits(first_casts.get("2", 0), w_cd, window):
                hit = next((t for t in darius_auto_times if cast <= t < cast + 8), None)
                if hit is not None and hit not in darius_w_times:
                    darius_w_times.append(hit)
        stack_hits.sort()
        ready = stack_hits[4] + 0.45 if len(stack_hits) >= 5 else float("inf")
        if cast_log.get("4", {}).get("casts"):
            if ready <= window:
                darius_ult_time = ready
            else:
                cast_log["4"]["casts"] = 0
                if charges_spellblade(f["4"]):
                    casts_total -= 1
        total += darius_damage()
    total += ult_ground_damage()
    ability_by_type = dict(by_type) if st.get("targetThresholdAmps") else None

    # autos
    uptime = 1.0 if fight_clock else _auto_uptime(name, window, st)
    n_autos = hwei["autos"] if hwei else max(1, int(window * st["as"] * uptime))
    if timed_fight:
        n_autos = len(timed_attacks)
    if name == "Darius" and fight_clock:
        n_autos = len(darius_auto_times)
    if ekko_clock:
        n_autos = len(ekko_attack_times)
        procs = resonance_procs([*ekko_attack_times, *ekko_spell_hits])
        if procs:
            damage = comp_dmg(f["P"]["damage"][0], 0, "P") * procs * (1 + st["abilityAmp"] + ramp_ability_amp)
            cast_log["P"] = {"name": f["P"]["name"], "casts": procs, "max": procs}
            by_slot_dmg["P"] = damage
            total += damage
            add_t("magic", damage)
    if katarina_clock or norra_clock:
        interval = 1 / max(st["as"], 0.1)
        first = channel[1] + 0.25 if katarina_clock and channel else interval
        banishments = [(t + 0.35, t + 1.85) for t in planned_casts.get("2", [])] if norra_clock else []
        n_autos = len(periodic_hits(first, interval, window, [*action_blocks, *banishments]))
    if st.get("ultAttackAsPct") and cast_log.get("4", {}).get("casts"):
        uptime = min(1.0, (st.get("ultAttackWindowS") or window)
                     / max(window, 1e-9))
        n_autos = max(n_autos, int(n_autos
                                   * (1 + st["ultAttackAsPct"] / 100.0 * uptime)))
    strikes = yi_attack_hits() if name == "Master Yi" else None
    if strikes is not None:
        n_autos = sum(ratio == 1 for _, ratio in strikes)
    # Frequency of each per-auto component: a passive that fires every Nth
    # attack rides 1/N of them, and an ability that empowers N attacks per
    # cast rides N x its casts. Both were riding every attack.
    _share_p, _abilities_stack = every_n_share(name)
    _limits = empower_limits(name)

    def per_auto_share(slot, comp=None, _n=None):
        if name == "Vayne" and slot == "2":
            return silver_bolts_share(n_autos)
        if name == "Darius" and fight_clock and slot == "2":
            return len(darius_w_times) / n_autos if n_autos else 0.0
        if name == "Jax" and slot == "4":
            active = min(1.0, 8.0 / max(window, 1e-9))
            return active * 0.5 + (1.0 - active) * (1.0 / 3.0)
        if slot == "P":
            if name == "Akali":
                marks = sum(cast_log.get(key, {}).get("casts", 0) for key in ("1", "3", "4"))
                return min(n_autos, marks) / n_autos if n_autos else 0.0
            if not _abilities_stack or not n_autos:
                return _share_p
            hits = sum(v["casts"] for v in cast_log.values())
            return min(1.0, _share_p * ((n_autos + hits) / n_autos))
        limit = (comp or {}).get("empowerLimit") or _limits.get(slot)
        if limit and n_autos:
            casts = cast_log.get(slot, {}).get("casts", 0)
            if casts <= 0:
                cds = (FORMULAS.get(name, {}).get("abilities", {})
                       .get(slot, {}).get("cooldowns") or 12)
                cd = _rank_val(cds, rank_of.get(slot, 3)) or 12
                casts = max(1, 1 + int(window / max(0.5, cd * haste_m)))
            return min(1.0, (limit * casts) / n_autos)
        return 1.0
    dsm = st.get("doubleShotMult", 1.0)
    # See the combo path above: basic-attack-only reduction, not st["dr"].
    dsm *= st.get("autoDamageMult", 1.0)
    dsm *= 1.0 + st.get("attackDamageAmp", 0.0)
    a_phys, a_magic, a_true = primary_damage(n_autos, per_auto_share, dsm, strikes)
    d_autos = (a_phys + a_magic + a_true) * dsm
    add_t("physical", a_phys * dsm)
    add_t("magic", a_magic * dsm)
    add_t("true", a_true * dsm)
    _ult_p, _ult_t = _ult_attack_window_delta(
        st, cast_log, n_autos, window, phys_m, giant, per_auto_comps,
        per_auto_share)
    _ult_p *= dsm
    _ult_t *= dsm
    d_autos += _ult_p + _ult_t
    add_t("physical", _ult_p)
    add_t("true", _ult_t)
    _first_d, _first_n = _first_hit_delta(
        st, n_autos, window, giant, phys_m,
        dsm * (1.0 + st.get("attackDamageAmp", 0.0)))
    d_autos += _first_d
    if _first_d:
        add_t("physical", _first_d)
    d_autos += lethal_tempo_damage(n_autos)
    parts.append((f"autos x{n_autos}", d_autos))
    # Bolt damage on OTHER targets, mirroring the combo path above. Both paths
    # need it for the same reason spellblade lives in both: whichever one a
    # champion takes has to produce the same accounting.
    if st["extraBolts"] and st["extraBoltAdPct"]:
        _kit_b = (_kit_per_auto(st, per_auto_comps, comp_dmg, rank_of, per_auto_share, name)
                  if repeats_on_hit(name) else None)
        _bp, _bm, _bt = _on_hit_bundle(st, target, phys_m, magic_m, _kit_b)
        _per_bolt = (st["extraBoltAdPct"] / 100.0 * st["ad"] * crit_ev * phys_m
                     + _bp + _bm + _bt)
        bolts = (st["extraBolts"] if secondary_targets is None
                 else min(st["extraBolts"], max(0, secondary_targets)))
        bolt_dmg += _per_bolt * secondary_reach_total(bolts) * n_autos
    bolt_dmg += _aoe_proc_damage(st, magic_m, window, secondary_targets,
                                 target, phys_m)
    bolt_dmg += _secondary_dot_cleave_damage(
        st, target, phys_m, magic_m, window, n_autos, secondary_targets)
    _burst_primary, _burst_secondary = _burst_aoe_damage(
        st, target, magic_m, window, secondary_targets)
    bolt_dmg += _burst_secondary
    total += d_autos
    auto_dmg += d_autos

    # spellblade -- same maths as the rotation path above, which had gained the
    # AP half and the magic typing while this copy was left on the old model.
    if st["spellbladeBaseAdPct"] or st["spellbladePctMaxHp"] or st["spellbladeApPct"]:
        if ekko_clock:
            procs = spellblade_procs_on_hits(ekko_spellblade_casts, ekko_attack_times, SPELLBLADE_CD)
        elif timed_fight:
            procs = spellblade_procs_on_hits(timed_spellblade_casts, timed_attacks, SPELLBLADE_CD)
        else:
            procs = min(casts_total, n_autos, 1 + int(window / SPELLBLADE_CD))
        _magic = st["spellbladeMagic"] > 0
        _m = magic_m if _magic else phys_m
        _sb_raw = (st["spellbladeBaseAdPct"] / 100.0 * st["baseAd"]
                   + st.get("spellbladeBonusArmorPct", 0.0) / 100.0
                   * max(0.0, st.get("armor", 0.0) - st.get("baseArmor", 0.0))
                   + st["spellbladeApPct"] / 100.0 * st["ap"]
                   + st["spellbladePctMaxHp"] / 100.0 * target["hp"]
                   + st["spellbladeCritFlatPerCrit"] * st["crit"])
        if st["spellbladeCanCrit"]:
            _sb_raw *= crit_ev
        d = _sb_raw * _m * procs
        parts.append((f"spellblade x{procs}", d))
        add_t("magic" if _magic else "physical", d)
        total += d
        auto_dmg += d
        if st["extraOnHitApplications"]:
            _kit = (_kit_per_auto(st, per_auto_comps, comp_dmg, rank_of, per_auto_share, name)
                    if repeats_on_hit(name) else None)
            _ep, _em, _et = _on_hit_bundle(st, target, phys_m, magic_m, _kit)
            _mult = st["extraOnHitApplications"] * procs
            _extra = (_ep + _em + _et) * _mult
            parts.append((f"extra on-hit x{procs}", _extra))
            add_t("physical", _ep * _mult)
            add_t("magic", _em * _mult)
            add_t("true", _et * _mult)
            total += _extra
            auto_dmg += _extra

    # one-time procs + burn
    if name == "Diana" and total <= 0:
        once_p = once_m = once_t = proc_heal = proc_hp_gain = 0.0
    else:
        once_p, once_m, once_t, proc_heal, proc_hp_gain = _proc_split(
            st, target, phys_m, magic_m, window)
    once = once_p + once_m + once_t
    if once:
        parts.append(("procs", once))
        add_t("physical", once_p)
        add_t("magic", once_m)
        add_t("true", once_t)
        total += once
    grasp_damage, grasp_heal, _ = grasp_damage_heal()
    total += grasp_damage
    proc_heal += grasp_heal
    if _burst_primary:
        parts.append(("multi-target proc primary top-up", _burst_primary))
        add_t("magic", _burst_primary)
        total += _burst_primary
    if st["dotDps"] or st["dotDpsApPct"] or st["dotPctMaxHp"]:
        d = (st["dotDps"] + st["dotDpsApPct"] * st["ap"]
             + st["dotPctMaxHp"] * target["hp"]) * window * magic_m
        parts.append(("burn", d))
        add_t("magic", d)
        total += d
    total += kit_amps(total)
    if ability_by_type is not None:
        total += threshold_amp_damage(total, ability_by_type)
    reflected = reactive_reflection_damage()
    if reflected:
        parts.append(("reactive reflection", reflected))
        add_t("magic", reflected)
        total += reflected

    amp = whole_rotation_amp()
    total *= amp
    n_autos_ideal = max(n_autos, 1, int(window * st["as"]))  # no uptime discount
    return {"total": total, "parts": parts, "nAutos": n_autos,
            "spellbladeProcs": (min(casts_total, n_autos,
                                     1 + int(window / SPELLBLADE_CD))
                                 if (st["spellbladeBaseAdPct"]
                                     or st["spellbladePctMaxHp"]
                                     or st["spellbladeApPct"]) else 0),
            "firstHitProcs": _first_n,
            "procHealing": proc_heal,
            "procMaxHealthGain": proc_hp_gain,
            "nAutosIdeal": n_autos_ideal, "castLog": cast_log, "bySlot": dict(by_slot_dmg),
            "autoDmg": auto_dmg * amp, "boltDmg": bolt_dmg * amp,
            "abilityAoeDmg": ability_aoe_dmg * amp,
            "byType": {k: v * amp for k, v in by_type.items()}}


def attack_style(name: str, item_slugs: list[str] | None = None,
                 rune_names: list[str] | None = None, level: int = 15) -> dict:
    """Measure how a champion actually deals damage: autos vs abilities.

    Runs the sustained (8s) rotation and splits total damage into the part
    gated by attacking (autos + on-hit + spellblade) versus ability casts.
    Measured on a real build when given one (reflects the realized playstyle),
    else on the bare kit. Purely derived from the scraped formulas — no opinion.

    Returns autoShare in [0,1] and a style tag:
        basic-attack   autos carry the damage  -> wants AS / crit / on-hit
        ability-caster abilities carry it      -> wants haste / pen / AD-AP ratios
        hybrid         both matter             -> mix, order by what scales harder
    """
    if name not in FORMULAS or name not in CHAMPS:
        return {"autoShare": 0.5, "abilityShare": 0.5, "style": "hybrid"}
    st = resolve_stats(name, level, item_slugs or [], rune_names or [])
    r = rotation(name, st, TARGETS["bruiser"], 8.0, level)
    tot = r["total"] or 1.0
    share = max(0.0, min(1.0, r.get("autoDmg", 0.0) / tot))
    style = "basic-attack" if share >= 0.55 else "ability-caster" if share <= 0.30 else "hybrid"
    return {"autoShare": round(share, 3), "abilityShare": round(1 - share, 3), "style": style}


STYLE_HINT = {
    "basic-attack": "attack speed, crit, on-hit and lethality; autos carry the damage",
    "ability-caster": "ability haste, penetration and big AD/AP ratios; abilities carry the damage",
    "hybrid": "both matter: some attack speed alongside ability haste and penetration",
}


def attack_profile(name: str, item_slugs: list[str] | None = None,
                   rune_names: list[str] | None = None, level: int = 15) -> dict:
    """Robust auto-vs-ability classification, blending two grounded signals.

    1. measured  — auto-share from simulating the champion's real build
                   (`attack_style`); the truth when the kit is fully modeled.
    2. knowledge — the LLM `asEfficiency` scalar (0.2 pure caster .. 1.0 pure
                   auto-attacker), which never has extraction holes.

    The sim is trusted less when ability components are unmodeled (those under-
    count ability damage and inflate the auto-share), so a champion with many
    holes leans on the knowledge signal. Flags data quality when the two
    disagree sharply — a useful pointer at missing formulas.
    """
    base = attack_style(name, item_slugs, rune_names, level)
    fm = FORMULAS.get(name, {}) or {}
    know = fm.get("knowledge", {}) or {}
    ab = fm.get("abilities", {}) or {}
    unmodeled = sum(len(a.get("unmodeled") or []) for a in ab.values()) if isinstance(ab, dict) else 0
    measured = base["autoShare"]
    ase = know.get("asEfficiency")
    if ase is None:
        autoness, quality = measured, "measured-only"
    else:
        know_auto = max(0.0, min(1.0, (float(ase) - 0.2) / 0.8))
        w = 1.0 / (1.0 + unmodeled / 6.0)  # discount the sim as holes accumulate
        autoness = w * measured + (1.0 - w) * know_auto
        quality = "flagged" if abs(measured - know_auto) > 0.35 else "ok"
    style = ("basic-attack" if autoness >= 0.55
             else "ability-caster" if autoness <= 0.35 else "hybrid")
    return {"style": style, "autoness": round(autoness, 3),
            "measuredAutoShare": measured, "asEfficiency": ase,
            "unmodeled": unmodeled, "dataQuality": quality,
            "buildHint": STYLE_HINT[style]}


def behavior_derived(name: str) -> dict:
    """The champion-behaviour metrics the engine can compute from the kit itself
    (grounded, no game knowledge): how often the champion casts, and whether its
    damage is front-loaded burst or spread out. These feed the scaling engine
    (e.g. high cast rate -> Manamune/Shojin worth more)."""
    f = (FORMULAS.get(name, {}) or {}).get("abilities", {}) or {}
    # spell cast rate: shorter basic-ability cooldowns -> more casts. ~2s -> 1.0,
    # ~12s -> ~0.1.
    cds = []
    for slot in ("1", "2", "3"):
        c = (f.get(slot) or {}).get("cooldowns")
        if c:
            cds.append(_rank_val(c, 3))
    avg_cd = (sum(cds) / len(cds)) if cds else 8.0
    spell_cast_rate = max(0.1, min(1.0, (13.0 - avg_cd) / 11.0))
    # fight length: front-loaded burst (most damage in the first 3s) means short
    # fights; sustained damage over the window means long ones. Measured on the
    # bare kit so it reflects the champion, not the build.
    try:
        st = resolve_stats(name, 13, [], [])
        sq = target_squishy(13)
        b3 = rotation(name, st, sq, 3.0, 13)["total"]
        d8 = rotation(name, st, sq, 8.0, 13)["total"] or 1.0
        burst_share = max(0.0, min(1.0, b3 / d8))
    except Exception:
        burst_share = 0.5
    return {"spellCastRate": round(spell_cast_rate, 2),
            "avgFightLength": round(1.0 - burst_share, 2)}


# Reference ally assumptions, used to price support output over one 8s fight.
SUPPORT_WINDOW = 8.0
ALLY_AUTOS = 8            # buffed ally basic attacks in the window
ALLY_DAMAGE = 2500.0      # damage a buffed ally deals in the window
ALLY_INCOMING = 2500.0    # damage an ally takes in the window
ALLY_AUTO_DAMAGE_SHARE = 0.55
ALLY_POSITIONING_VALUE = 500.0  # full reference value of a 30% / 8s speed buff
AP_TO_ALLY_DAMAGE = 2.5   # damage an ally gains per point of AP granted
AD_TO_ALLY_DAMAGE = 4.0
REF_SUP = 4000.0          # reference support output, for normalising the score


def support_value(name: str, item_slugs: list[str], rune_names: list[str] | None = None,
                  level: int = 13) -> float:
    """Ally value a build provides over a fight: the healing/shielding it puts on
    allies, plus the damage and mitigation its items hand them.

    An enchanter's entire job lives here. Without it the engine scores Soraka on
    her own damage and survival and picks nonsense, because every support item
    looks like a weak stat stick."""
    try:
        st = resolve_stats(name, level, item_slugs, rune_names or [])
    except Exception:  # noqa: BLE001
        return 0.0
    amp = 1 + st["healShieldAmp"]
    kit_healing = kit_heal(
        name, st, level, SUPPORT_WINDOW, "ally", kind_filter="heal")
    kit_shielding = kit_heal(
        name, st, level, SUPPORT_WINDOW, "ally", kind_filter="shield")
    rune_healing = st["runeAllyHealPerSec"] * SUPPORT_WINDOW * amp
    rune_shielding = st["allyShield"] * amp
    base_healing = kit_healing + rune_healing
    base_shielding = kit_shielding + rune_shielding
    total = base_healing + base_shielding
    trigger_events = _ally_trigger_events(name, st, level, SUPPORT_WINDOW)
    if rune_healing or rune_shielding:
        trigger_events += 1
    has_cc = "cc" in (CHAMPS.get(name, {}).get("mechanics") or [])
    holder_is_ranged = CHAMP_CLASS.get(name, "") in RANGED_CLASSES
    own_damage = None

    # 1) heals and shields this kit puts on ALLIES. A self-heal is not ally
    #    value: counting Swain's Demonic Ascension here gave him 255 points of
    #    support he never provided, while his own sustain read zero.
    # 2) Item events and buffs. Every active/proc uses its real trigger or
    # cooldown; there is no generic "three casts" multiplier anymore.
    for slug in item_slugs:
        fx = ENGINE_FX.get(slug) or {}
        g = lambda k: _lvl_range(fx[k], level) if k in fx else 0.0  # noqa: E731
        if g("allyEffectRequiresTakedown"):
            activations = 0
        elif g("allyEffectCooldownS"):
            activations = _proc_activations(
                SUPPORT_WINDOW, g("allyEffectCooldownS"))
        else:
            activations = min(trigger_events, 1)
        if g("allyEffectRequiresUlt"):
            activations = (1 if (FORMULAS.get(name, {}).get("abilities") or {})
                           .get("4") else 0)
        ranged_mult = (g("allyEffectRangedMult") / 100.0
                       if holder_is_ranged and g("allyEffectRangedMult") else 1.0)
        total += ((g("allyHealFlat") + g("allyShieldFlat"))
                  * activations * amp * ranged_mult)
        total += (g("allyHealPctMaxHp") / 100.0 * st["hp"]
                  * activations * amp * ranged_mult)
        total += (g("allyHealPerSecPctMana") / 100.0 * st["mana"]
                  * SUPPORT_WINDOW * amp)

        if g("allyFragmentCap") and trigger_events:
            if own_damage is None:
                own_damage = rotation(
                    name, st, TARGETS["bruiser"], SUPPORT_WINDOW, level)["total"]
            total += min(g("allyFragmentCap") * trigger_events,
                         own_damage * g("allyHealFromDamagePct") / 100.0) * amp
        total += base_healing * g("allyForwardHealPct") / 100.0
        total += base_shielding * g("allyForwardShieldPct") / 100.0

        requires_cc = bool(g("allyBuffRequiresCc"))
        if requires_cc and not has_cc:
            buff_events = 0
        elif requires_cc:
            buff_events = 1
        else:
            buff_events = trigger_events
        duration = g("allyTriggerDurationS") or g("allyAmpDurationS")
        uptime = (min(1.0, buff_events * duration / SUPPORT_WINDOW)
                  if duration and buff_events else 0.0)
        total += g("allyOnHitFlatMagic") * ALLY_AUTOS * uptime
        total += (ALLY_DAMAGE * ALLY_AUTO_DAMAGE_SHARE
                  * g("allyAsPct") / 100.0 * uptime)
        total += g("allyApFlat") * AP_TO_ALLY_DAMAGE * uptime
        ally_haste = g("allyHasteFlat")
        total += (ALLY_DAMAGE * (1 - ALLY_AUTO_DAMAGE_SHARE)
                  * ally_haste / (100.0 + ally_haste) * uptime
                  if ally_haste else 0.0)
        total += g("allyAdFlat") * AD_TO_ALLY_DAMAGE * uptime
        total += ALLY_DAMAGE * g("allyAmpPct") / 100.0 * uptime
        total += ALLY_INCOMING * g("allyDrPct") / 100.0
        total += (ALLY_INCOMING * g("allyRedirectPct") / 100.0
                  * _ally_uptime(name))
        total += (ALLY_DAMAGE * g("holderHealPctAllyDamage") / 100.0
                  * _ally_uptime(name))
        if g("allyMsPct") and g("allyMsDurationS"):
            ms_uptime = min(1.0, activations * g("allyMsDurationS")
                            / SUPPORT_WINDOW)
            total += (ALLY_POSITIONING_VALUE * g("allyMsPct") / 30.0
                      * ms_uptime)
    return total


def metrics(name: str, item_slugs: list[str], rune_names: list[str] | None = None,
            level: int = 13, fast: bool = False) -> dict:
    st = resolve_stats(name, level, item_slugs, rune_names)
    squishy = target_squishy(level)
    burst3 = rotation(name, st, squishy, 3.0, level)["total"]
    dmg8 = rotation(name, st, TARGETS["bruiser"], 8.0, level)["total"]
    dps8 = dmg8 / 8.0

    # time-to-kill the squishy (accounting for Collector-style execute).
    # `fast` skips the iterative solve — fight_score doesn't use ttk, so search
    # loops don't need it.
    need = squishy["hp"] * (1 - st["execute"])
    ttk = None
    for t in ([] if fast else [x * 0.25 for x in range(1, 49)]):
        if rotation(name, st, squishy, t, level)["total"] >= need:
            ttk = t
            break

    r8 = rotation(name, st, TARGETS["bruiser"], 8.0, level)
    shield = effective_shield_for_damage_mix(st, 0.5, r8)
    mixed_taken = _mixed_taken(st)
    ehp = (st["hp"] + shield) / mixed_taken / (1 - _effective_dr(st, 8.0))
    # Kit self-healing counts toward staying alive, the same as lifesteal. It
    # used to be credited entirely as ally value, so a champion who sustains
    # through his own kit scored as though he had no sustain at all.
    sustain = (_vamp_healing(st, r8)
               + st["runeHealPerSec"] * 8.0 * (1 + st["healShieldAmp"])
               + kit_heal(name, st, level, 8.0, "self", r8["bySlot"], r8["total"])
               + st["healOnHit"] * r8["nAutos"]
               + _spellblade_heal(st, r8, TARGETS["bruiser"])
               + _first_hit_heal(st, r8)
               + r8.get("procHealing", 0.0)
               + _active_item_heal(st, 8.0) + _conqueror_heal(st, dmg8, 8.0)
               + st.get("triggeredHeal", 0.0))

    return {"burst3": round(burst3), "dps8": round(dps8), "ttk": ttk,
            # Damage the build puts on OTHER targets over the same 8s window
            # (Runaan's bolts). Reported separately, never folded into dps8:
            # a marksman buys Runaan's for the wave and the teamfight spread,
            # and a single-target number can only ever call that item weak.
            "aoe8": round(r8.get("boltDmg", 0.0)),
            "ehp": round(ehp), "sustain": round(sustain),
            "support": round(support_value(name, item_slugs, rune_names, level)),
            # Heartsteel's permanent health is earned after its charged proc;
            # expose it for the debug/build card without adding it to the
            # generic full-health score.
            "procMaxHealthGain": round(r8.get("procMaxHealthGain", 0.0)),
            "ad": round(st["ad"]), "ap": round(st["ap"]), "hp": round(st["hp"]),
            "armor": round(st["armor"]), "mr": round(st["mr"]),
            "moveSpeed": round(st["baseMs"] + st["bonusMs"]),
            "attackSpeed": round(st["as"], 2), "haste": round(st["haste"]),
            "crit": round(st["crit"] * 100), "mana": round(st["mana"]),
            "attackRangeBonus": round(st.get("attackRangeBonus", 0.0)),
            "attackRangeBonusPct": round(st.get("attackRangeBonusPct", 0.0)),
            "ultimateInvulnS": round(st.get("ultimateInvulnS", 0.0), 2)}


# How much of a build's worth is what it does for ALLIES. A protect enchanter is
# almost entirely this; a carry support partly; a solo-laner not at all.
def _support_weight(variant: str, name: str) -> float:
    cls = CHAMP_CLASS.get(name, "")
    if variant == "utility":
        return 0.65
    if cls == "Enchanter":
        return {"standard": 0.5, "survivability": 0.4, "poke": 0.15}.get(variant, 0.25)
    if CHAMP_ROLE.get(name, "") == "Support":
        return {"standard": 0.25, "survivability": 0.2}.get(variant, 0.0)
    return 0.0


# Effective health past which durability stops paying. Swept, not derived;
# see durability_term. Deliberately separate from REF_SURV, which is also
# the reference fight length for the "surv" scorecard row.
REF_DURABILITY_CUT = 14000.0

def durability_term(ehp: float, sustain: float) -> float:
    """Survivability, as a SATURATING term rather than a linear one.

    The problem this fixes was diagnosed in scripts/search_builds.py long before
    it was fixed: "fight_score is additive and EHP is linear in HP, which costs
    2.67 gold/point against AD's 35. So per gold, defense really does buy more
    score, and nothing in the model punishes dealing no damage ... Graves'
    standard build came out Divine Sunderer / Sunfire / Sterak's / Black Cleaver
    / Shojin: a tank build on a marksman." The workaround was hard per-class
    caps on defensive items, with a note to remove them "once fight_score is
    multiplicative rather than a weighted sum".

    An unbounded linear term means an optimiser can always buy more score with
    more health, so it does. The engine's best Malphite build was four lifeline
    shields stacked -- Guardian Angel, Gargoyle, Kaenic, Sterak's -- each of
    which is once per fight, several conditional, all of which the effective
    health number treats as permanently present and additive.

    What replaces it is minimum sufficient durability: stop paying for effective
    health beyond what the reference fight demands. Surviving the fight is worth
    everything; surviving it twice over is worth no more than surviving it once,
    so the remaining score has to be won with damage or utility.

    WHERE THE CUT SITS, and why it is not REF_SURV.

    The first version expressed the cut as REF_SURV seconds against the
    _INCOMING_DPS["bruiser"] reference attacker, which works out at 3,900
    effective health. That is below the squishiest build in the game: measured
    over the wide pool at level 15, the 5th-percentile time to die is 6.2s for
    Ezreal and 21.7s for Ornn, so NOTHING ever failed the threshold and this
    function returned exactly 1.0 for every legal five-item build. The
    defensive 40% of fight_score was a constant that cancelled out of every
    comparison, and ranking was decided entirely by damage. Sterak's Gage added
    +3,653 effective health to a Darius build and moved its score by 0.0.

    So the cut is now its own constant, swept rather than derived. Median
    percentile of a captured top-50 build over 20 champions, wide pool, lower
    is better:

        linear   3.9k    6k     8k    10k    12k    14k    17k    20k
         38.8%  33.4%  35.2%  34.6%  33.3%  33.3%  32.6%  37.0%  39.1%

    14,000 is a real minimum, not a plateau. The rise after it is tanks being
    over-rewarded again (Ornn 34.6% -> 73.0%, Amumu 14.6% -> 79.0%). It also
    matches a hand-set per-class threshold (Tank 6s / Bruiser 30s / rest 12s)
    to the decimal, with one number instead of seven, which is why there is no
    class knob here.

    It is deliberately NOT REF_SURV. That constant is also the reference fight
    length for the "surv" scorecard row, and moving it would silently move an
    unrelated number.

    At this cut the term finally discriminates instead of saturating:

        Riven 0.47-1.00   Malphite 0.75-1.00   Ahri 0.32-0.44   Ashe 0.30-0.32

    KNOWN LIMIT. Bruisers are not fixed by this. Darius' real builds sit at the
    86th percentile here against the 15th under the old linear term, because
    effective health is the wrong outcome to measure for a champion whose value
    is what he accomplishes WHILE surviving rather than the surviving itself.
    That wants a damage-before-death term alongside this one, not another
    coefficient on top of it.

    The plateau above the threshold is deliberate, not an oversight.
    """
    return min(1.0, (ehp + 0.5 * sustain) / REF_DURABILITY_CUT)


# How much damage a champion is under while it fights. 650 is one attacker (the
# existing _INCOMING_DPS["bruiser"]); 2200 is roughly three, which is what
# actually happens to a diving bruiser and does not happen to a marksman kiting
# at max range.
FOCUS_DPS = 2200.0
# The fight the offensive term integrates over. Matches the dps8 window, so
# "delivered" is a share of a number the engine already computes.
REF_FIGHT = 8.0


def incoming_damage_mix(name: str) -> tuple[float, float, float]:
    """Reference team pressure as (physical, magic, true) shares.

    A 50/50 physical/magic split was a useful first sanity check, but it made
    armor-only Rammus and MR-only tanks look interchangeable and gave every
    class the same defensive target.  Frontliners are the champions most often
    focused by mixed damage plus true-damage executes, while carries see a
    little more physical pressure from the marksman/fighter pair.  This is a
    scenario prior for *comparison*, not a claim that every game has these
    exact percentages; known enemy compositions still belong in the counter
    simulator.
    """
    cls = CHAMP_CLASS.get(name, "")
    if cls in {"Tank", "Juggernaut"}:
        return 0.42, 0.38, 0.20
    if cls in {"Bruiser", "Fighter"}:
        return 0.48, 0.37, 0.15
    return 0.52, 0.38, 0.10


def delivered_share(m: dict, name: str) -> float:
    """Share of an 8-second rotation this build survives long enough to deal.

    A tank benefits from surviving. A BRUISER benefits from what he does while
    surviving, and the difference is not a matter of degree: a bruiser's damage
    is gated on standing in melee range of people who are hitting him.

    Darius is the clearest case in the game. His damage is not in his items, it
    is in Hemorrhage stacking to Noxian Might and the ult reset, so it is a
    function of TIME ALIVE IN MELEE rather than of what he bought. Top-50 Darius
    players build accordingly: Sterak's Gage in 41 of 49 captured builds,
    Trinity Force in 39, and then Amaranth's Twinguard (26) and Force of Nature
    (25), two magic resist items, in roughly half. Scored as damage plus
    separate durability, those builds sat at the 86th percentile of everything
    the engine could reach; the engine preferred four damage items and one
    defensive one.

    So for bruisers the offensive term is DELIVERED damage: dps8 times the share
    of the fight survived. Durability keeps its own term -- this is not a
    replacement for it -- but it now also pays through the damage it enables,
    which is the way it actually pays in game.

    MEASURED over 15 bruisers, median percentile of a captured top-50 build,
    lower is better:

        current  58.0%     old linear ehp  34.0%
        1800dps  30.8%     2200dps  27.2%     3000dps  24.6%     6000dps  23.6%

    Per champion at 2200: Darius 85.8 -> 18.7, Jax 86.3 -> 18.4, Vi 69.8 -> 23.4,
    Sett 59.5 -> 21.1, Irelia 53.7 -> 13.6, Xin Zhao 66.2 -> 28.6.

    WHY 2200 AND NOT 6000, given the metric keeps improving. Past about 3000 the
    cap stops binding and the term is simply dps8 x effective health, a pure
    product. That the product scores best is the real finding and it is kept --
    but 2200 is the largest value with a physical meaning (three attackers on
    one target). 6000 would mean six enemies focusing one champion in a 5v5,
    and fitting to a number that cannot happen is how the last durability
    constant ended up describing a threshold nothing could fail.

    NOT APPLIED to other classes, and this is a claim about the game rather than
    a tuning choice. A marksman's damage is not gated on durability; it is gated
    on positioning, which the engine cannot see and should not pretend to, and
    applying the gate moved marksmen from 44.1% to 58.4% and mages from 9.6% to
    33.4%. A tank's own damage is close to irrelevant to its build. Only the
    bruiser trades health directly for damage dealt.

    KNOWN EXCEPTION: Tryndamere, whose ult makes him unkillable for its duration,
    so time-to-die is the wrong model for him outright (6.4% -> 20.0%). The gate
    costs him and he is left in it rather than special-cased, because one
    champion with an undying button does not earn a branch.
    """
    if CHAMP_CLASS.get(name) != "Bruiser":
        return 1.0
    # ``metrics`` predates the class-aware mixed-damage effective-health
    # panel, so normal purchase-order scoring supplies ``ehp`` rather than a
    # separate ``compEhp`` field.  Use the richer field when a caller has it,
    # otherwise fall back to the metric's ordinary effective health.  The old
    # bare ``comp_ehp`` reference made every Hecarim/bruiser purchase-order
    # evaluation raise NameError, which hid recipe coverage and left the
    # advisor evidence panel at zero.
    comp_ehp = float(m.get("compEhp") or m.get("ehp") or 0.0)
    ttd = ((comp_ehp + 0.5 * m["sustain"]) / FOCUS_DPS
           + float(m.get("ultimateInvulnS", 0.0) or 0.0))
    return min(1.0, ttd / REF_FIGHT)

#: What damage on OTHER targets is worth, against damage on the one you are
#: being scored against.
#:
#: metrics() has always computed aoe8 -- Runaan's bolt damage over the same 8s
#: window -- and fight_score ignored it completely, with a comment explaining
#: why that was a problem rather than why it was right: "a marksman buys
#: Runaan's for the wave and the teamfight spread, and a single-target number
#: can only ever call that item weak". It did exactly that. On a fixed Jinx
#: base the fifth slot resolved
#:
#:     blade-of-the-ruined-king  10,080 single-target,      0 bolts, score 130.6
#:     runaans-hurricane          7,360 single-target, 19,778 bolts, score  97.4
#:
#: so the engine preferred 10,080 total damage over 27,138, and ranked the item
#: 45 of 49 top-50 Jinx players build behind everything else. Her Pareto
#: frontier collapsed to a single undominated build for the same reason: with
#: multi-target value invisible there is no trade-off anywhere in her pool.
#:
#: NOT 1.0. Bolts win the fight; they do not remove the specific threat the
#: score is measured against, and waveclear does not show up in a duel at all.
#: Swept against captured top-50 builds, median percentile (lower is better):
#:
#:     weight   0.0    0.1    0.2    0.3    0.5    0.7    1.0
#:     mean    38.2%  38.2%  37.1%  36.6%  36.7%  36.6%  36.6%
#:     top5       22     27     27     27     27     27     27  builds
#:
#: The curve flattens by 0.3 -- past it the item is simply in or out -- so 0.3
#: is the smallest weight that buys the whole gain.
#:
#: It helps in proportion to how much players actually want the item, which is
#: the right shape even though it is not free:
#:
#:     Jinx     Runaan's in 45/49 builds   50.5% -> 24.2%
#:     Varus                43/50          21.8% ->  4.8%
#:     Ashe                 29/41          43.1% -> 48.6%
#:     Tristana             13/49          71.4% -> 78.2%
#:
#: A single global weight cannot say "core for Jinx, situational for Tristana",
#: so it overrates the item for the champion who builds it least. Net over 20
#: champions it is still worth it: 22 -> 27 exact captured builds inside the
#: engine's top five, covering 138 -> 154 players.
#:
#: Builds with no bolt item have aoe8 == 0, so this term vanishes for them and
#: 16 of the 20 champions measured are bit-for-bit unchanged.
#:
#: This legacy composite still prices item AoE only. The explicit tournament
#: damage_scenarios panel below now allocates tagged ultimates and curated basic
#: ability components to at most two nearby champions; moving that contextual
#: 1v3 value into this generic single-target score is a separate calibration.
AOE_WEIGHT = 0.3

def fight_score(m: dict, variant: str, name: str = "",
                weights: tuple[float, float] | None = None) -> float:
    """Variant presets pick the weights; `weights` overrides them directly —
    that's the user-facing playstyle dial (e.g. (0.5, 0.5))."""
    w_off, w_def = weights or VARIANT_WEIGHTS.get(variant, (0.6, 0.4))
    if weights is None:
        shift = kit_adjust(name) if name else 0.0
        w_off = max(0.15, min(0.9, w_off + shift))
        w_def = 1 - w_off
    off = (m["burst3"] / REF_BURST) if variant in BURSTY else (m["dps8"] / REF_DPS)
    # Damage on OTHER targets, at a discount. aoe8 is a TOTAL over the 8s
    # window and dps8 is per second, so it is divided by the window first.
    off += AOE_WEIGHT * (m.get("aoe8", 0.0) / 8.0) / REF_DPS
    # Bruisers are scored on damage DELIVERED, not damage theoretically dealt.
    off *= delivered_share(m, name) if name else 1.0
    deff = durability_term(m["ehp"], m["sustain"])
    self_val = w_off * off + w_def * deff
    # For supports, what you do for allies IS the build's value. Blend it in so
    # Ardent/Redemption/Mandate can win on their real contribution instead of
    # being judged on the enchanter's own (irrelevant) damage.
    sup_w = _support_weight(variant, name) if name else 0.0
    if sup_w > 0:
        sup = m.get("support", 0) / REF_SUP
        return round(100 * ((1 - sup_w) * self_val + sup_w * sup), 1)
    return round(100 * self_val, 1)


# Approx Wild Rift gold per unit of every purchasable stat, so an item's raw
# stats can be priced. Passive value is NOT priced here — it flows through the
# battle score, which is exactly what lets a strong passive justify a
# stat-inefficient item (Sterak's on a mage, Shojin's amp, etc.).
STAT_GOLD = {
    "ad": 35.0, "ap": 21.75, "abilityHaste": 26.7, "hp": 2.67,
    "armor": 20.0, "mr": 20.0, "attackSpeed": 30.0, "crit": 40.0,
    "magicPen": 41.7, "physicalPen": 41.7, "lethality": 50.0,
    "magicPenFlat": 41.7, "physicalPenFlat": 50.0,
    "healShieldPower": 26.7, "physicalVamp": 40.0, "lifesteal": 40.0,
    "mana": 1.4, "moveSpeed": 13.0,
}
# Stats that occur as BOTH flat and percent under a single key: scales the
# percent value to its flat equivalent so one STAT_GOLD rate prices both. 1% MS
# is ~3.4 flat MS at a ~340 base. attackSpeed/crit are percent-ONLY, so their
# rate is already per-percent and they must not be listed here.
STAT_GOLD_PCT_SCALE = {"moveSpeed": 3.4}
# FinalScore = BattleScore * efficiency**ALPHA. Small alpha => an efficient item
# is barely touched, an inefficient one is nudged down but can still win on
# combat value. Never a ban.
EFFICIENCY_ALPHA = 0.5
# Efficiency scales the score, so an efficiency of exactly 0 multiplied it to 0:
# a hard ban, which the design explicitly rejects. It reached 0 whenever a
# champion could use NONE of an item's stats (Rabadon's on Aatrox, who has no AP
# ratios), and that zeroed the item's PASSIVE too, even though a passive is
# often the whole reason to buy. The floor keeps a passive able to argue for
# itself. Nothing is lost by being lenient here: the simulation already prices
# unusable stats at ~0 damage, so BattleScore rejects genuinely dead items on
# its own without efficiency needing to veto them.
EFFICIENCY_FLOOR = 0.05


# A meaningful increment of each offensive stat, used to probe its marginal
# value. Sized so each probe costs a comparable amount of gold.
# Defensive stats are probed too, not floored. Sizes are chosen so each probe
# costs a comparable amount of gold (see STAT_GOLD), which is what makes the
# per-gold comparison between, say, crit and armour meaningful.
PROBE = {"ad": 50.0, "ap": 80.0, "attackSpeed": 30.0, "crit": 25.0,
         "abilityHaste": 20.0, "magicPen": 10.0, "physicalPen": 10.0}
_MARGINAL_CACHE: dict[str, dict] = {}


def _offense_value(name: str, level: int, bonus: dict | None) -> float:
    """Damage composite used to price stats: sustained DPS plus all-in burst."""
    st = resolve_stats(name, level, [], [], bonus=bonus)
    d8 = rotation(name, st, TARGETS["bruiser"], 8.0, level)["total"] / 8.0
    b3 = rotation(name, st, target_squishy(level), 3.0, level)["total"] / 3.0
    return 0.6 * d8 + 0.4 * b3


def _fight_value(name: str, level: int, bonus: dict | None) -> float:
    """What a stat is worth ON THE SCALE fight_score actually optimises.

    Offense used to be MEASURED (and normalised so the champion's best stat =
    1.0) while defense was a hardcoded floor (hp .8 / armor .75 / mr .75) that
    was identical on every champion. Those two are not commensurable, and the
    normalisation made it worse: Graves' best offensive stat is physical pen, so
    everything else scaled below it and crit landed at 0.17 -- against an
    absolute 0.75 for armour. Armour therefore priced 4.5x more useful than crit
    TO A MARKSMAN, Sunfire out-scored Infinity Edge on efficiency, and every
    "standard" build drifted tank. Pricing both halves through the same
    objective removes the mismatch by construction rather than by tuning.
    """
    st = resolve_stats(name, level, [], [], bonus=bonus)
    squishy = target_squishy(level)
    dmg8 = rotation(name, st, TARGETS["bruiser"], 8.0, level)["total"]
    burst3 = rotation(name, st, squishy, 3.0, level)["total"]
    off = 0.6 * (dmg8 / 8.0) / REF_DPS + 0.4 * burst3 / REF_BURST

    _r8 = rotation(name, st, TARGETS["bruiser"], 8.0, level)
    shield = effective_shield_for_damage_mix(st, 0.5, _r8)
    mixed_taken = _mixed_taken(st)
    ehp = (st["hp"] + shield) / mixed_taken / (1 - _effective_dr(st, 8.0))
    sustain = (_vamp_healing(st, _r8)
               + st["runeHealPerSec"] * 8.0 * (1 + st["healShieldAmp"])
               + kit_heal(name, st, level, 8.0, "self", _r8["bySlot"], _r8["total"])
               + _spellblade_heal(st, _r8, TARGETS["bruiser"])
               + _r8.get("procHealing", 0.0)
               + _active_item_heal(st, 8.0) + _conqueror_heal(st, dmg8, 8.0)
               + st.get("triggeredHeal", 0.0))
    deff = durability_term(ehp, sustain)
    # standard's neutral 60/40: stat_weights is variant-independent, and this is
    # the blend "the best all-around build" is defined by.
    return 0.6 * off + 0.4 * deff


def stat_marginal_value(name: str, level: int = 13) -> dict:
    """MEASURED value of each offensive stat for this champion: add a probe of
    the stat, re-simulate, and price the damage it actually bought per gold.

    This replaces flag-guessing. Because it runs the real sim, it respects
    ratio MAGNITUDE (a token 5% AP ratio buys almost nothing), auto-reliance
    (crit is worthless if you rarely auto) and kit mechanics (Graves' reload
    caps attack speed; on-hit kits love it). Normalised so the champion's best
    offensive stat = 1.0."""
    if name in _MARGINAL_CACHE:
        return _MARGINAL_CACHE[name]
    try:
        base = _offense_value(name, level, None)
        raw = {}
        for stat, amt in PROBE.items():
            gain = max(0.0, _offense_value(name, level, {stat: amt}) - base)
            raw[stat] = gain / (amt * STAT_GOLD[stat])  # damage per gold
        mx = max(raw.values()) or 1.0
        out = {k: round(min(1.0, v / mx), 3) for k, v in raw.items()}
    except Exception:  # noqa: BLE001 — fall back to neutral if a kit won't sim
        out = {k: 0.5 for k in PROBE}
    _MARGINAL_CACHE[name] = out
    return out


def stat_usability(name: str) -> dict:
    """How much of each OFFENSIVE stat a champion's kit can use (0..1), from its
    ability ratios and scaling — NOT its class. An AP caster uses AP fully but
    AD only as far as it auto-attacks; an ADC is the reverse."""
    champ = CHAMPS.get(name, {})
    scales = set(champ.get("scalesWith") or [])
    mechs = set(champ.get("mechanics") or [])
    ratio_stats = set()
    for ab in (FORMULAS.get(name, {}).get("abilities") or {}).values():
        for c in ab.get("damage") or []:
            for r in c.get("ratios") or []:
                ratio_stats.add(r.get("stat"))
    has_ap = "ap" in ratio_stats or "ap" in scales
    has_ad = any(s in ratio_stats for s in ("ad", "bonusAd")) or any(s in scales for s in ("ad", "bonusAd"))
    autos = "attackSpeed" in scales or "onHit" in mechs or champ.get("primaryDamage") == "physical"
    ap_use = 1.0 if has_ap else 0.05
    ad_use = 1.0 if has_ad else (0.35 if autos else 0.05)  # AD only feeds autos w/o AD ratios
    as_use = 1.0 if autos else 0.15
    crit_use = 1.0 if (autos and (has_ad or "crit" in scales or champ.get("primaryDamage") == "physical")) else 0.0
    return {"ad": ad_use, "ap": ap_use, "attackSpeed": as_use, "crit": crit_use,
            "magicPen": ap_use, "physicalPen": ad_use, "lethality": ad_use}


def mana_pressure(name: str, level: int = 15, window: float = 8.0) -> float:
    """Fraction of the mana pool a full rotation burns in one fight, 0..1.

    Replaces a behaviour guess with the real numbers: per-ability mana costs and
    cooldowns are now scraped, so an ability spammer on a small pool (Hecarim
    casting Rampage every 3s) is separable from a champion who casts rarely or
    sits on a huge pool. That is what should make Manamune and mana regen worth
    buying, without naming any champion.

    0 for resourceless kits: they have no mana entry at all.
    """
    bs = (CHAMPS.get(name) or {}).get("baseStats") or {}
    m = bs.get("mana")
    if not m:
        return 0.0
    pool = m["base"] + m["perLevel"] * level_steps(level)
    if pool <= 0:
        return 0.0
    drain = 0.0
    for a in ((WRMETA_CHAMPS.get(name) or {}).get("abilities") or []):
        costs, cds = a.get("manaCosts") or [], a.get("cooldowns") or []
        if not costs or not cds:
            continue
        cd = cds[-1]           # max rank: the state a build is judged in
        if cd > 0:
            drain += costs[-1] / cd
    return min(1.0, drain * window / pool)


def _support_stat_weight(name: str) -> float:
    """Usefulness of Heal and Shield Power. Derived from the kit, not a list: a
    champion who neither heals nor shields gains nothing from amplifying them."""
    rec = FORMULAS.get(name) or {}
    for ab in (rec.get("abilities") or {}).values():
        for d in ab.get("defensive") or []:
            if d.get("kind") in ("heal", "shield"):
                return 0.9
    return 0.1


def stat_weights(name: str) -> dict:
    """Per-champion usefulness (0..1) of EVERY item stat, for gold efficiency.

    Offensive stats come from kit scaling (stat_usability). Defensive stats keep
    a high universal weight — survival is real value on any champion, so this
    never punishes Guardian Angel / Sterak's / Randuin's. Haste helps everyone's
    abilities; mana is dead on resourceless kits."""
    # Offensive stats are PRICED BY MEASUREMENT (probe the sim), not by flags:
    # this is what stops a token AP ratio making AP "fully usable" on Graves, or
    # crit looking free on an ability bruiser like Hecarim. Kit mechanics are
    # respected because the probe runs the real rotation.
    u = stat_marginal_value(name)
    champ = CHAMPS.get(name, {})
    mechs = set(champ.get("mechanics") or [])
    no_resource = any(m.get("kind") == "noResource"
                      for m in FORMULAS.get(name, {}).get("mechanics") or [])
    mobile, has_dash = _mobility_profile(name)
    # short-range / committed champs (melee, or auto-attack marksmen like Graves,
    # Lucian) live in danger and need move speed to reposition, kite and stick.
    # Dash champs also value ability haste highly (more dashes = more mobility).
    ms_w = 0.75 if mobile else 0.45
    haste_w = 0.9 if has_dash else 0.85
    # Behaviour model (A3): a champion that casts a lot values ability haste and
    # mana more (Manamune/Shojin on Hecarim); one with long fights values mana as
    # a resource. Emergent from the metric, not a per-champion rule.
    beh = (FORMULAS.get(name, {}) or {}).get("behavior") or {}
    cast = beh.get("spellCastRate")
    if isinstance(cast, (int, float)):
        haste_w = min(1.0, haste_w + 0.15 * (cast - 0.5))   # +/- up to 0.075
    # Mana is priced by MEASURED drain now that costs and cooldowns are scraped.
    # Two things this fixes over the old cast-rate guess:
    #   - a champion with NO mana entry in baseStats is resourceless, full stop.
    #     The noResource mechanic is only extracted for some of them, so Viego,
    #     Sett and Aatrox were all being sold mana. The stat block is authority.
    #   - the cast-rate bump is gone rather than stacked on top: it was a proxy
    #     for exactly what mana_pressure now measures, so keeping both
    #     double-counted (it pushed Ziggs to 0.70 over a measured 0.40).
    has_mana = bool(((CHAMPS.get(name) or {}).get("baseStats") or {}).get("mana"))
    if no_resource or not has_mana:
        mana_w = 0.0
    else:
        mana_w = min(0.85, 0.15 + 0.9 * mana_pressure(name))
    # haste stays behaviour-driven: the probe quantises casts to whole numbers so
    # it under-reads haste, while cast-rate captures its real worth.
    return {
        "ad": u["ad"], "ap": u["ap"], "attackSpeed": u["attackSpeed"], "crit": u["crit"],
        "magicPen": u["magicPen"], "physicalPen": u["physicalPen"], "lethality": u["physicalPen"],
        # Flat variants mirror their percent twin. Without these they fall to the
        # 0.5 default in build_efficiency, which would price flat armor pen as
        # half-useful to EVERY champion (Malphite's % pen weight is 0.12).
        "physicalPenFlat": u["physicalPen"], "magicPenFlat": u["magicPen"],
        # Defensive weights stay FLOORED, and the reason is worth recording.
        # Measuring them through the same objective (see _fight_value) was tried
        # and made the tank drift WORSE, not better: HP came out as the best stat
        # on EVERY champion, Ziggs and Lucian included, and Sunfire's efficiency
        # went 0.78 -> 0.89 against Infinity Edge's 0.61 -> 0.40.
        #
        # That is not a weighting bug, it is the objective. fight_score is
        # ADDITIVE (w_off*off + w_def*deff), EHP is linear in HP, and HP costs
        # 2.67 gold/point against AD's 35 -- so per gold, defense really does buy
        # more of THIS score, and nothing in it models dying or contributing
        # nothing. A real fight is multiplicative (kill them before they kill
        # you); an additive sum cannot say that. Until the objective is fixed,
        # these floors are a deliberate counterweight, not a measurement.
        "abilityHaste": haste_w, "hp": 0.8, "armor": 0.75, "mr": 0.75,
        "mana": mana_w, "moveSpeed": ms_w,
        "healShieldPower": _support_stat_weight(name),
        # Physical vamp only converts damage you actually deal with attacks, so
        # it tracks how much of this kit's damage is physical autos.
        "physicalVamp": u["ad"] * 0.8,
    }


def build_efficiency(name: str, item_slugs: list[str]) -> float:
    """Fraction of a build's raw-stat gold that the champion's kit can use."""
    w = stat_weights(name)
    useful = total = 0.0
    for s in item_slugs:
        for k, v in ((ITEMS.get(s) or {}).get("stats") or {}).items():
            g = STAT_GOLD.get(k)
            if g is None:
                continue
            val = v.get("value", 0) if isinstance(v, dict) else v
            pct = v.get("percent", False) if isinstance(v, dict) else False
            # Some stats appear as BOTH flat and percent under one key, and the
            # flag was ignored: "+5% Move Speed" was priced as "+5 Move Speed",
            # a ~4x underprice. AS/crit are always percent, so their STAT_GOLD
            # rate is already per-percent and must not be rescaled here.
            if pct and k in STAT_GOLD_PCT_SCALE:
                val = (val or 0) * STAT_GOLD_PCT_SCALE[k]
            gold = g * (val or 0)
            total += gold
            useful += gold * w.get(k, 0.5)
    if total <= 0:
        return 1.0
    return max(useful / total, EFFICIENCY_FLOOR)


def _ttk(name: str, st: dict, target: dict, level: int, cap: float = 15.0) -> float | None:
    """Seconds to kill `target`, solved on the 0.25s grid (execute-aware)."""
    need = target["hp"] * (1 - st["execute"])
    steps = int(cap / 0.25)
    for i in range(1, steps + 1):
        t = i * 0.25
        if rotation(name, st, target, t, level)["total"] >= need:
            return round(t, 2)
    return None


def _clean_label(label: str) -> str:
    """'[1] Decisive Strike x3' -> 'Decisive Strike'; 'autos x9' -> 'Autos'."""
    base = label.split(" x")[0]
    if base.startswith("["):
        base = base.split("] ", 1)[-1]
    return base[:1].upper() + base[1:] if base else base


def analyze_build(name: str, items: list[str], runes: list[str] | None = None,
                  level: int = 15, ablation: bool = True) -> dict:
    """Full multi-dimensional simulator readout for one build (on-demand, not in
    the search hot loop). Damage over multiple windows and target profiles, the
    damage-type / source / per-ability / per-item / per-rune breakdown, TTK vs
    five target types, survivability, and gold efficiency."""
    runes = runes or []
    st = resolve_stats(name, level, items, runes)
    profs = target_profiles(level)
    bruiser = TARGETS["bruiser"]

    # burst curve vs a squishy; sustained damage/DPS vs a bruiser
    burst = {str(w): round(rotation(name, st, profs["adc"], w, level)["total"])
             for w in (0.5, 1.0, 2.0, 3.0)}
    win_dmg = {w: rotation(name, st, bruiser, w, level)["total"] for w in (3.0, 5.0, 10.0, 20.0)}
    dps = {str(int(w)): round(win_dmg[w] / w) for w in (5.0, 10.0, 20.0)}

    # time-to-kill each target type
    ttk = {k: _ttk(name, st, t, level) for k, t in profs.items()}

    # damage composition, measured over the 8s bruiser fight
    r8 = rotation(name, st, bruiser, 8.0, level)
    tot = r8["total"] or 1.0
    by_type = {k: round(v) for k, v in r8["byType"].items()}
    by_type_pct = {k: round(100 * v / tot) for k, v in r8["byType"].items()}
    auto = r8["autoDmg"]
    by_source = {"auto": round(auto), "ability": round(max(0.0, tot - auto))}
    by_ability: dict[str, float] = {}
    for label, d in r8["parts"]:
        key = _clean_label(label)
        by_ability[key] = round(by_ability.get(key, 0.0) + d)

    # per-item and per-rune damage contribution by ablation (remove one, re-sim)
    item_attr, rune_attr = [], []
    if ablation:
        for slug in items:
            if slug not in ITEMS:
                continue
            sub = [s for s in items if s != slug]
            d2 = rotation(name, resolve_stats(name, level, sub, runes), bruiser, 8.0, level)["total"]
            item_attr.append({"slug": slug, "name": ITEMS[slug]["name"], "dmg": round(tot - d2)})
        for rn in runes:
            sub = [r for r in runes if r != rn]
            d2 = rotation(name, resolve_stats(name, level, items, sub), bruiser, 8.0, level)["total"]
            rune_attr.append({"name": rn, "dmg": round(tot - d2)})
        item_attr.sort(key=lambda x: x["dmg"], reverse=True)
        rune_attr.sort(key=lambda x: x["dmg"], reverse=True)

    # survivability + gold efficiency
    m = metrics(name, items, runes, level)
    gold = sum((ITEMS.get(s) or {}).get("cost", 0) or 0 for s in items)
    surv = {k: round(m["ehp"] / dps_in, 2) if (dps_in := _incoming_dps(k)) else None
            for k in ("adc", "bruiser", "tank")}
    gold_eff = {
        "gold": gold,
        "dmgPerGold": round(win_dmg[3.0] / gold, 2) if gold else None,
        "ehpPerGold": round(m["ehp"] / gold, 2) if gold else None,
    }

    # #7 healing breakdown over the 8s fight (lifesteal keys off physical damage,
    # omnivamp off all; on-hit and rune heal are flat/time-based).
    phys8 = r8["byType"].get("physical", 0.0)
    healing = {
        "lifesteal": round(st["lifestealPct"] * r8.get("autoDmg", 0.0)),
        "physicalVamp": round(st.get("physicalVampPct", 0.0) * phys8),
        "omnivamp": round(st["omnivampPct"] * tot),
        "onHit": round(st["healOnHit"] * r8["nAutos"]),
        "spellblade": round(_spellblade_heal(st, r8, bruiser)),
        "firstHit": round(_first_hit_heal(st, r8)),
        "rune": round(st["runeHealPerSec"] * 8.0 * (1 + st["healShieldAmp"])),
        "itemActive": round(_active_item_heal(st, 8.0)),
        "conqueror": round(_conqueror_heal(st, tot, 8.0)),
        "conditional": round(st.get("triggeredHeal", 0.0)),
    }
    healing["total"] = sum(healing.values())

    # #8 shields: peak value + a coarse average uptime (kit shields recur;
    # reactive lifeline shields sit near half-uptime in a drawn-out fight).
    universal_shield, physical_shield, magic_shield = _shield_pools(st, r8)
    shield_val = universal_shield + 0.5 * (physical_shield + magic_shield)
    reactive = (st["shieldPctMaxHp"] > 0 or st["shieldPctBonusHp"] > 0
                or st.get("shieldPhysicalPctMaxHp", 0.0) > 0
                or st.get("shieldMagicPctMaxHp", 0.0) > 0
                or st.get("overhealShieldCap", 0.0) > 0
                or st.get("triggeredHp", 0.0) > 0)
    shields = {"value": round(shield_val),
               "avgUptime": 0.45 if reactive else (0.7 if shield_val else 0.0),
               "amp": round(st["healShieldAmp"] * 100)}

    # #5 EHP split by damage type; #9 damage prevented vs a reference 8s of
    # incoming pressure split 50/50 physical/magic.
    phys_taken = 100 / (100 + st["armor"])
    magic_taken = 100 / (100 + st["mr"])
    dr = _effective_dr(st, 8.0)
    ehp_split = {
        "physical": round((st["hp"] + universal_shield + physical_shield)
                          / phys_taken / (1 - dr)),
        "magic": round((st["hp"] + universal_shield + magic_shield)
                       / magic_taken / (1 - dr)),
    }
    raw_in = _INCOMING_DPS["bruiser"] * 8.0
    phys_raw, magic_raw = raw_in * 0.5, raw_in * 0.5
    prevented = {
        "armor": round(phys_raw * (1 - phys_taken)),
        "mr": round(magic_raw * (1 - magic_taken)),
        "dr": round((phys_raw * phys_taken + magic_raw * magic_taken) * dr),
        "shield": round(shield_val),
    }
    prevented["total"] = sum(prevented.values())

    # #14 cooldown utilization: casts landed vs cd-allowed in the 8s fight.
    clog = r8.get("castLog", {})
    used = sum(v["casts"] for v in clog.values())
    cap = sum(v["max"] for v in clog.values()) or 1
    cooldown_util = {
        "efficiency": round(100 * used / cap),
        "abilities": {v["name"]: {"casts": v["casts"], "max": v["max"]} for v in clog.values()},
    }

    # #12 damage lost to real-fight friction: auto uptime, and overkill past the
    # squishy's health bar at the kill.
    per_auto = (r8["autoDmg"] / r8["nAutos"]) if r8["nAutos"] else 0.0
    auto_lost = round(max(0, r8["nAutosIdeal"] - r8["nAutos"]) * per_auto)
    tsq = profs["adc"]
    ttk_sq = ttk.get("adc")
    overkill = 0
    if ttk_sq:
        dealt = rotation(name, st, tsq, ttk_sq, level)["total"]
        overkill = round(max(0.0, dealt - tsq["hp"] * (1 - st["execute"])))
    damage_lost = {
        "autoUptimePct": round(100 * r8["nAutos"] / max(1, r8["nAutosIdeal"])),
        "autoDmgLost": auto_lost,
        "overkill": overkill,
    }

    return {
        "level": level, "burst": burst, "dps": dps,
        "damage3s": round(win_dmg[3.0]), "damage8s": round(tot),
        "ttk": ttk, "byType": by_type, "byTypePct": by_type_pct,
        "bySource": by_source, "byAbility": by_ability,
        "items": item_attr, "runes": rune_attr,
        "ehp": m["ehp"], "ehpSplit": ehp_split, "sustain": m["sustain"],
        "survivalTime": surv, "goldEff": gold_eff,
        "healing": healing, "shields": shields, "damagePrevented": prevented,
        "cooldownUtil": cooldown_util, "damageLost": damage_lost,
    }


# Reference incoming pressure (team DPS onto you) by threat archetype, for the
# survivability-time metric. Rough but consistent across builds.
_INCOMING_DPS = {"adc": 900, "bruiser": 650, "tank": 400}


def _incoming_dps(kind: str) -> float:
    return _INCOMING_DPS.get(kind, 0.0)


# Composite Win Score (#20): fold the dimensions into one rankable number with
# role-dependent weights. Assassins favour burst + TTK; ADCs favour sustained
# DPS; tanks favour survivability. Weights sum to 1 and are tunable.
WIN_PRESETS = {
    "assassin": {"ttk": 0.30, "dps": 0.10, "burst": 0.35, "surv": 0.15, "heal": 0.05, "util": 0.05},
    "adc":      {"ttk": 0.30, "dps": 0.40, "burst": 0.05, "surv": 0.15, "heal": 0.05, "util": 0.05},
    "mage":     {"ttk": 0.25, "dps": 0.20, "burst": 0.35, "surv": 0.10, "heal": 0.05, "util": 0.05},
    "bruiser":  {"ttk": 0.30, "dps": 0.25, "burst": 0.10, "surv": 0.25, "heal": 0.05, "util": 0.05},
    "tank":     {"ttk": 0.10, "dps": 0.15, "burst": 0.05, "surv": 0.50, "heal": 0.10, "util": 0.10},
    "default":  {"ttk": 0.40, "dps": 0.25, "burst": 0.15, "surv": 0.10, "heal": 0.05, "util": 0.05},
}
# class -> preset routing
_CLASS_PRESET = {
    "Assassin": "assassin", "Marksman": "adc", "Mage": "mage",
    "Fighter": "bruiser", "Tank": "tank", "Support": "default",
}
REF_TTK, REF_SURV, REF_HEAL = 4.0, 6.0, 1500.0


def win_score(analysis: dict, preset: str = "default", champ_class: str = "") -> dict:
    """Weighted composite of the multi-dimensional readout -> one rankable score.

    `preset` picks the weighting; if left default and a champ_class is given, the
    class routes to its natural preset (assassin/adc/mage/bruiser/tank)."""
    if preset == "default" and champ_class:
        preset = _CLASS_PRESET.get(champ_class, "default")
    w = WIN_PRESETS.get(preset, WIN_PRESETS["default"])
    ttk_b = analysis["ttk"].get("bruiser")
    dps10 = analysis["dps"].get("10", 0)
    burst3 = analysis["burst"].get("3.0", 0)
    surv_b = (analysis.get("survivalTime") or {}).get("bruiser") or 0
    heal = analysis.get("sustain", 0)
    sub = {
        "ttk": (REF_TTK / ttk_b) if ttk_b else 0.0,
        "dps": dps10 / REF_DPS,
        "burst": burst3 / REF_BURST,
        "surv": surv_b / REF_SURV,
        "heal": heal / REF_HEAL,
        "util": 0.5,  # placeholder until CC/shielding utility is modeled
    }
    score = round(100 * sum(w[k] * sub[k] for k in w), 1)
    return {"score": score, "preset": preset,
            "subScores": {k: round(v, 3) for k, v in sub.items()}, "weights": w}


def _ttk_stochastic(name: str, st: dict, target: dict, level: int, rng,
                    cap: float = 15.0) -> float:
    """One randomized time-to-kill: realized crit rate, auto misses and small
    timing jitter vary around the deterministic expectation."""
    import math
    base_crit = st["crit"]
    n_ref = max(1, int(cap * st["as"]))
    # realized crit rate ~ Normal around p with binomial spread over the fight
    if base_crit > 0:
        sd = math.sqrt(max(base_crit * (1 - base_crit) / n_ref, 0.0))
        realized = min(1.0, max(0.0, rng.gauss(base_crit, sd)))
    else:
        realized = 0.0
    miss = rng.uniform(0.0, 0.08)          # dodge / step-back uptime loss
    jitter = rng.uniform(0.92, 1.08)       # cast/animation timing noise
    trial = dict(st)
    trial["crit"] = realized
    trial["as"] = st["as"] * (1 - miss)
    need = target["hp"] * (1 - st["execute"])
    steps = int(cap / 0.25)
    for i in range(1, steps + 1):
        t = i * 0.25
        if rotation(name, trial, target, t * jitter, level)["total"] >= need:
            return round(t, 3)
    return cap


def monte_carlo(name: str, items: list[str], runes: list[str] | None = None,
                level: int = 15, target_kind: str = "bruiser", trials: int = 400,
                opponent: tuple | None = None) -> dict:
    """Thousands of randomized fights -> a TTK distribution instead of a single
    number, plus an optional head-to-head win-rate versus another build.

    opponent = (name, items, runes, class) to race: win = your kill lands first.
    On-demand only; never call this inside the search loop."""
    import random, statistics
    rng = random.Random(0xC0FFEE)  # fixed seed -> reproducible reports
    st = resolve_stats(name, level, items, runes or [])
    target = target_profiles(level).get(target_kind, TARGETS["bruiser"])
    samples = sorted(_ttk_stochastic(name, st, target, level, rng) for _ in range(trials))

    def pct(p):
        return samples[min(len(samples) - 1, int(p * len(samples)))]

    out = {
        "target": target_kind, "trials": trials,
        "meanTtk": round(statistics.fmean(samples), 2),
        "bestTtk": round(samples[0], 2), "worstTtk": round(samples[-1], 2),
        "ci95": [round(pct(0.025), 2), round(pct(0.975), 2)],
        "stdev": round(statistics.pstdev(samples), 3),
    }
    if opponent:
        on, oi, oru, _ = opponent
        ost = resolve_stats(on, level, oi, oru or [])
        rng2 = random.Random(0xBEEF)
        wins = 0
        for _ in range(trials):
            mine = _ttk_stochastic(name, st, target, level, rng2)
            theirs = _ttk_stochastic(on, ost, target, level, rng2)
            wins += 1 if mine < theirs else 0
        out["winRateVs"] = {"name": on, "winRate": round(100 * wins / trials, 1)}
    return out


def _build_lists(bd: dict) -> tuple[list[str], list[str]]:
    items = [i["slug"] for i in bd.get("coreBuild") or []]
    if bd.get("boots"):
        items.append(bd["boots"]["slug"])
    runes = []
    r = bd.get("runes") or {}
    if r.get("keystone"):
        runes.append(r["keystone"]["name"])
    runes += [m["name"] for m in r.get("treeMinors") or []]
    if r.get("flexMinor"):
        runes.append(r["flexMinor"]["name"])
    return items, runes


# Level curve as the build comes online: rough WR level when you complete your
# Nth purchase (boots is the 2nd). Used for the gold/prefix curve.
PREFIX_LEVELS = [8, 10, 12, 13, 14, 15]

# A completed-build comparison uses late-game target profiles.  Purchase-order
# scoring needs a more honest default when no enemy team was supplied: early
# champions have much less armour, so percentage armour penetration should not
# automatically win the first purchase.  These are expected armour values at
# each completion checkpoint, not hard bans; an explicit high-armour context can
# opt out of the guard through `armor_pressure="high"`.
STAGE_EXPECTED_ARMOR = [65, 85, 105, 120, 135, 150]


def _percent_armor_pen(slug: str) -> float:
    """Return an item's percentage physical-penetration stat, if any."""
    stats = (ITEMS.get(slug) or {}).get("stats") or {}
    for key in ("physicalPen", "armorPen", "pctPen"):
        row = stats.get(key)
        if isinstance(row, dict) and row.get("percent"):
            try:
                return float(row.get("value", 0) or 0)
            except (TypeError, ValueError):
                return 0.0
    return 0.0

# Wild Rift is a fast game (15-20 min): the first drag/herald land at 6:00 and
# the 2nd-3rd item spikes usually decide games, so a build is scored across its
# whole purchase timeline, weighted heavily toward those early spikes rather
# than the theoretical full-6 inventory. (purchases in build order, weight).
EARLY_GAME_WEIGHTING = True
STAGE_PLAN = [(1, 0.10), (2, 0.30), (3, 0.35), (4, 0.15), (5, 0.07), (6, 0.03)]


def _build_order(name: str, items: list[str], runes: list[str],
                 variant: str) -> list[str]:
    """Return the measured completion order, including the real boot timing.

    The old shortcut silently moved the last slot to purchase two.  That made
    every staged score assume boots were second even when the optimizer had
    correctly found an early or late boot spike, and it also let tier-3 boots
    appear before their tier-2 prerequisite.  Use the same order function the
    UI shows so scoring and presentation cannot disagree.
    """
    boots = next((slug for slug in items
                  if (ITEMS.get(slug) or {}).get("category") == "Boots"), "")
    core = [slug for slug in items if slug != boots]
    return optimal_purchase_order(name, core, boots, runes, variant)


def _value(name: str, item_slugs: list[str], runes: list[str], variant: str,
           level: int, weights, fast: bool) -> float:
    """Battle score at a level, scaled by gold efficiency."""
    m = metrics(name, item_slugs, runes, level, fast=fast)
    eff = build_efficiency(name, [s for s in item_slugs if s in ITEMS])
    return fight_score(m, variant, name, weights) * (eff ** EFFICIENCY_ALPHA)


def _staged_score(name: str, items: list[str], runes: list[str], variant: str,
                  weights, fast: bool) -> float:
    """Early-game-weighted value: score the build at successive purchase stages
    and weight toward the first items that decide WR games."""
    order = _build_order(name, items, runes, variant)
    acc = tw = 0.0
    for n, w in STAGE_PLAN:
        prefix = order if n is None else order[:min(n, len(order))]
        if not prefix:
            continue
        lvl = PREFIX_LEVELS[min(len(prefix) - 1, len(PREFIX_LEVELS) - 1)]
        acc += w * _value(name, prefix, runes, variant, lvl, weights, fast)
        tw += w
    return acc / tw if tw else 0.0


def score_items(name: str, items: list[str], runes: list[str], variant: str,
                role: str = "", fast: bool = False,
                weights: tuple[float, float] | None = None,
                gold: float | None = None, level: int | None = None) -> dict:
    """Score an ordered item list (last slot = boots).

    Default: the early-game-weighted value across purchase stages (WR's first
    2-3 items decide games), reported alongside the full level-15 stats. When
    `gold` is given, only the affordable prefix is scored at that stage."""
    scored_items = items
    lvl = level or FULL_LEVEL
    if gold is not None:
        scored_items = affordable(items, gold)
        lvl = level or PREFIX_LEVELS[min(len(scored_items), len(PREFIX_LEVELS)) - 1]

    m = metrics(name, scored_items, runes, lvl, fast=fast)
    out = dict(m)
    # gold efficiency: scale the battle score by how much of the build's stat
    # gold the kit actually uses. An AP champ's AD items lose value, but a strong
    # passive still wins through the battle score. Identity via scaling, not class.
    eff = build_efficiency(name, [s for s in scored_items if s in ITEMS])
    if gold is None and level is None and EARLY_GAME_WEIGHTING:
        out["score"] = round(_staged_score(name, items, runes, variant, weights, fast), 1)
    else:
        out["score"] = round(fight_score(m, variant, name, weights) * (eff ** EFFICIENCY_ALPHA), 1)
    out["efficiency"] = round(eff, 3)
    out["level"] = lvl
    if gold is not None:
        out["gold"] = int(gold)
        out["itemsOwned"] = len(scored_items)
    return out


def optimal_purchase_order(name: str, items: list[str], boots: str = "",
                           runes: list[str] | None = None,
                           variant: str = "standard",
                           armor_pressure: str = "unknown") -> list[str]:
    """Choose a completion order for the returned six-slot set.

    Boots are a normal candidate, not an automatic second purchase. This is a
    completion-order model (not component shopping): each next purchase is the
    one that gives the strongest measured build value at that point in the
    curve, with a tiny cost tie-break so a cheaper equal-value purchase wins.

    Percentage penetration receives a stage-aware early-game discount when the
    enemy team is unknown.  This prevents the late-game target profiles from
    making Lord Dominik's Regards look like an efficient first purchase, while
    still allowing it early when the caller has supplied a high-armour context.
    """
    remaining = [s for s in list(items) + ([boots] if boots else []) if s]
    chosen: list[str] = []
    for i in range(len(remaining)):
        level = PREFIX_LEVELS[min(i, len(PREFIX_LEVELS) - 1)]
        best_slug, best_key = remaining[0], None
        for slug in remaining:
            pen = _percent_armor_pen(slug)
            item = ITEMS.get(slug) or {}
            flat_pen_boot = (
                item.get("category") == "Boots"
                and float((item.get("stats") or {}).get("physicalPenFlat", {})
                          .get("value", 0) or 0) > 0)
            if (flat_pen_boot and armor_pressure != "high" and i == 0
                    and CHAMP_CLASS.get(name, "") == "Marksman"
                    and any((ITEMS.get(other) or {}).get("category") != "Boots"
                            for other in remaining if other != slug)):
                # Dynamism is a strong full-build mathematical answer, but a
                # ranged carry normally buys attack speed/tempo before flat
                # penetration. Keep it available for later or explicit
                # high-armour contexts; do not let the full target profile
                # force it into the opening purchase.
                continue
            if (pen and armor_pressure != "high" and i < 2
                    and any(not _percent_armor_pen(other) for other in remaining
                            if other != slug)):
                # With no enemy composition, keep percentage penetration out of
                # the first two completed slots.  The staged armour discount
                # below handles close calls from slot three onward; this guard
                # prevents a late-game full-build comparison from overriding
                # the early purchase reality altogether.
                continue
            prefix = chosen + [slug]
            m = metrics(name, prefix, runes, level, fast=True)
            value = fight_score(m, variant, name)
            if pen and armor_pressure != "high" and i < 2:
                # Compare the expected early armour to the old bruiser reference
                # (130).  Keep a practical floor as this is also a lane-timing
                # prior: percentage pen is not forbidden, merely required to
                # beat a genuinely better first/second-item spike.
                expected = STAGE_EXPECTED_ARMOR[min(i, len(STAGE_EXPECTED_ARMOR) - 1)]
                late = (100.0 + 130.0) / (100.0 + 130.0 * (1.0 - pen / 100.0))
                early = (100.0 + expected) / (100.0 + expected * (1.0 - pen / 100.0))
                value *= max(0.68, min(1.0, early / max(late, 1e-9)))
                if i == 0:
                    value *= 0.82
            cost = float((ITEMS.get(slug) or {}).get("cost", 0) or 0)
            # Early purchases are a tempo decision, not a full-build ranking.
            # A 1,000g boots completion can be the correct first/second spike
            # even when a 3,000g item wins at level 15.  Use a mild cost
            # elasticity for the first two decisions, then return to raw
            # measured value so late scaling items are not penalised forever.
            tempo = value / max(cost, 1.0) ** 0.30 if i < 2 else value
            key = (tempo, value, -cost)
            if best_key is None or key > best_key:
                best_slug, best_key = slug, key
        chosen.append(best_slug)
        remaining.remove(best_slug)
    # Completing tier-2 boots as the final inventory slot leaves no sensible
    # window for their tier-3 upgrade.  Preserve the measured choice but move
    # a last-place boot to the earliest non-forced practical checkpoint; this
    # is a guard against the full-build stat proxy, not a rule that boots must
    # be second.
    if boots and boots in chosen and chosen[-1] == boots and len(chosen) > 2:
        chosen.insert(min(2, len(chosen) - 1), chosen.pop())
    return chosen


def build_curve(name: str, items: list[str], runes: list[str], variant: str,
                role: str = "", purchase_order: list[str] | None = None) -> list[dict]:
    """Engine metrics after each purchase in build order (the user's gold
    slider): prefix of N items -> {gold, level, score, burst3, dps8, ehp}."""
    order = list(purchase_order or items)
    curve = []
    spent = 0.0
    for i in range(len(order)):
        prefix = order[: i + 1]
        spent += (ITEMS.get(order[i]) or {}).get("cost", 0) or 0
        lvl = PREFIX_LEVELS[min(i, len(PREFIX_LEVELS) - 1)]
        m = metrics(name, prefix, runes, lvl, fast=True)
        curve.append({
            "n": i + 1, "gold": int(spent), "level": lvl,
            "item": (ITEMS.get(order[i]) or {}).get("name", order[i]),
            "score": fight_score(m, variant, name),
            "burst3": m["burst3"], "dps8": m["dps8"], "ehp": m["ehp"],
        })
    return curve


def score_build(name: str, bd: dict, variant: str, role: str = "",
                curve: bool = False) -> dict:
    items, runes = _build_lists(bd)
    out = score_items(name, items, runes, variant, role)
    if curve:
        boots = items[-1] if items and (ITEMS.get(items[-1]) or {}).get("category") == "Boots" else ""
        core = items[:-1] if boots else items
        order = optimal_purchase_order(name, core, boots, runes, variant)
        out["purchaseOrder"] = order
        out["curve"] = build_curve(name, items, runes, variant, role, order)
    return out


def score_champion_builds(name: str, rec: dict, level: int = 13) -> dict:
    """Score every variant of one champion_builds.json record."""
    out = {}
    if name not in FORMULAS or name not in CHAMPS:
        return out
    role = rec.get("role", "")
    for variant, bd in (rec.get("builds") or {}).items():
        out[variant] = score_build(name, bd, variant, role, curve=True)
    return out


if __name__ == "__main__":
    builds = _load("champion_builds.json")
    for name in sorted(builds):
        if name not in FORMULAS:
            continue
        print(f"=== {name} ===")
        for variant, m in score_champion_builds(name, builds[name]).items():
            ttk = f"{m['ttk']:.2f}s" if m["ttk"] else ">12s"
            print(f"  {variant:10} burst3 {m['burst3']:>5} | dps8 {m['dps8']:>4} | "
                  f"ttk {ttk:>6} | ehp {m['ehp']:>5} | sustain {m['sustain']:>4} | "
                  f"score {m['score']:>5}")


# ---------------------------------------------------------------------------
# THE FIGHT SURFACE
#
# A port of the duel functions that existed only in web-next/src/lib/engine.ts.
# The split was not a design: ranking lives in Python (fight_score, metrics,
# scripts/build_combination_table, the advisor) and the only code that could
# fight a real opponent lived in TypeScript, so counter-mode ranking could not
# be done at all on this side and no per-fight metric could enter fight_score.
#
# NOT ported: the `scaled` flag. In TypeScript it calls applyScaling, which
# delegates to web-next/src/lib/build-scaling.ts -- 441 lines with its own
# dependency on customizer-data.ts. Passing scaled=True here raises rather than
# silently returning guaranteed-stat numbers under a scaled label.
#
# scripts/engine_parity.py covers these, so the two implementations cannot
# drift apart again.
# ---------------------------------------------------------------------------

#: A fixed block to linearise kit sustain against. Deliberately NOT the real
#: opponent: this is sustain as a property of the champion, and feeding it
#: whoever they happen to be fighting would make Aatrox heal more against a
#: tank purely via resists. Mirrors SUSTAIN_REF_TARGET in engine.ts.
SUSTAIN_REF_TARGET = {"label": "ref", "hp": 2600, "armor": 90, "mr": 60, "bonusHp": 900}
SUSTAIN_REF_WINDOW = 8.0

_CC_DURATIONS = _load("hard_cc_durations.json") or {}
#: Mean stated hard-CC duration across the 82 champions whose text gives one.
CC_MEDIAN_SECONDS = float(_CC_DURATIONS.get("_median") or 1.5)


def _js_round(x: float) -> int:
    """JavaScript's Math.round: halves go toward +infinity.

    Python's round() is banker's rounding, so round(0.5) is 0 and round(2.5) is
    2. Every rounded field below is compared against the TypeScript engine by
    the parity harness, and a single half-value would show up as a mismatch.
    """
    return int(math.floor(x + 0.5))


def _cc_depth(name: str) -> int:
    """How many abilities in this kit actually lock somebody down.

    The raw scraped `mechanics` tag puts "cc" on 135 of 142 champions, which is
    why nothing could use it. This is the derived count from
    web/advisor/hardcc.py -- the same number the exporter writes into
    engine.json -- and it excludes slows.
    """
    try:
        from web.advisor import hardcc
    except Exception:
        return 0
    champ = CHAMPS.get(name) or {}
    try:
        return int(hardcc.hard_cc_depth(champ.get("abilities"), name))
    except Exception:
        return 0


def _cc_seconds(name: str) -> float:
    stated = (_CC_DURATIONS.get("champions") or {}).get(name)
    return float(stated) if stated else CC_MEDIAN_SECONDS


def dummy_target(hp: float, armor: float = 0.0, mr: float = 0.0) -> dict:
    """A plain practice-tool dummy: no build, only the numbers you give it."""
    return {"label": "Practice dummy", "hp": hp, "armor": armor, "mr": mr,
            "bonusHp": 0.0}


def champion_target(name: str, level: int, items: list[str],
                    runes: list[str] | None = None) -> dict | None:
    """A champion as a TARGET: their real defensive stats at a level and build.

    Everything past hp/armor/mr/bonusHp is what makes an opponent more than a
    dummy -- their sustain for Grievous Wounds to deny, their shielding for a
    shield-cut item to cut, their crowd control as dead time, and the two
    fields (Plated Steelcaps, Frozen Heart) that reach back and change the
    ATTACKER's numbers.
    """
    with_build = resolve_stats(name, level, items, list(runes or []))
    if not with_build:
        return None
    # Bonus health is what the items added, so it has to be measured against
    # the same champion at the same level with nothing equipped.
    naked = resolve_stats(name, level, [], [])
    st = with_build
    ref = rotation(name, st, SUSTAIN_REF_TARGET, SUSTAIN_REF_WINDOW, level)
    kit = kit_heal(name, st, level, SUSTAIN_REF_WINDOW, "self",
                   ref["bySlot"], ref["total"], SUSTAIN_REF_TARGET) / SUSTAIN_REF_WINDOW
    bonus_hp = max(0.0, with_build["hp"] - ((naked or with_build)["hp"]))
    return {
        "label": name,
        "hp": _js_round(with_build["hp"]),
        "armor": _js_round(with_build["armor"]),
        "mr": _js_round(with_build["mr"]),
        "bonusHp": _js_round(bonus_hp),
        # Vamp is excluded on purpose: it needs their damage output, which a
        # one-way calculator does not have. mutual_duel has both sides.
        "sustainPerSec": max(
            0.0,
            kit + st["runeHealPerSec"] + st["healOnHit"] * st["as"]
            + (_active_item_heal(st, SUSTAIN_REF_WINDOW)
               + _conqueror_heal(st, ref["total"], SUSTAIN_REF_WINDOW)
               + st.get("triggeredHeal", 0.0)) / SUSTAIN_REF_WINDOW),
        # Sterak's, Maw, Kaenic Rookern and Guardian Angel's revive all land here.
        "shield": max(0.0, st["shield"] + st["shieldPctBonusHp"] * bonus_hp
                      + st.get("shieldPctBonusAd", 0.0) * st.get("bonusAd", 0.0)
                      + st["shieldPctMaxHp"] * with_build["hp"]
                      + st.get("triggeredHp", 0.0) + _overheal_shield(st, ref)),
        "ccDepth": _cc_depth(name),
        "ccSeconds": _cc_seconds(name),
        "stasisSec": st.get("stasisSec", 0.0),
        "tenacity": st.get("tenacity", 0.0),
        "basicAttackDr": st.get("basicAttackDr", 0.0),
        "asSlow": st.get("targetAsSlow", 0.0),
    }


def duel(name: str, items: list[str], runes: list[str], target: dict,
         level: int = 15, cap: float = 20.0, scaled: bool = False) -> dict | None:
    """Fight a target with a build and report what it took.

    This is a DAMAGE CALCULATOR against a stationary target, not a duel: the
    target does not move, dodge, itemise reactively or fight back. It is the
    practice-tool dummy players already know, given a real champion's defensive
    stats. Presenting it as anything more would turn every modelling gap into a
    bug report.
    """
    if scaled:
        raise NotImplementedError(
            "duel(scaled=True) is TypeScript-only: it needs applyScaling, which "
            "delegates to web-next/src/lib/build-scaling.ts. Use the TS engine "
            "for fully-scaled fights, or port build-scaling first.")
    st = resolve_stats(name, level, items, runes)
    if not st:
        return None

    # What the target's own build does to MY output. Both default to no change,
    # so a target built before these fields existed fights exactly as before.
    foe = dict(st, fightClock=True)
    if target.get("basicAttackDr") or target.get("asSlow"):
        foe["autoDamageMult"] = 1 - (target.get("basicAttackDr") or 0.0)
        foe["externalAsMult"] = 1 - (target.get("asSlow") or 0.0)

    # Health that has to be removed BEFORE their sustain is counted: the bar
    # itself, less any execute, plus shielding my build cannot strip.
    fixed_need = (target["hp"] * (1 - st.get("execute", 0.0))
                  + (target.get("shield") or 0.0) * (1 - st.get("shieldCut", 0.0)))
    # ...and the part that grows with the fight, because a target who heals is
    # a moving target. This is what Grievous Wounds is for.
    heal_rate = (target.get("sustainPerSec") or 0.0) * (1 - st.get("grievousWounds", 0.0))

    # CROWD CONTROL, as dead time. Each of the target's hard-CC abilities lands
    # once for the duration its own text states; this build's cleanses and
    # spell shields remove that many instances outright; tenacity shortens what
    # is left; their stasis is added on top, because an untargetable enemy is
    # dead time for the same reason. Hard CC only -- slows are excluded,
    # matching web/advisor/hardcc.py, because a slow is not what tenacity is for.
    cc_left = max(0.0, (target.get("ccDepth") or 0.0) - st.get("ccRemoval", 0.0))
    lockdown = (cc_left * (target.get("ccSeconds") or 1.5) * (1 - st.get("tenacity", 0.0))
                + (target.get("stasisSec") or 0.0))

    ttk = None
    # 0.25s steps match _ttk, so this agrees with the number shown elsewhere.
    t = 0.25
    while t <= cap + 1e-9:
        acting = max(0.0, t - lockdown)
        if acting > 0 and rotation(name, foe, target, acting, level)["total"] \
                >= fixed_need + heal_rate * t:
            ttk = _js_round(t * 100) / 100
            break
        t += 0.25

    # The same kill with none of the target's crowd control landing: what a
    # practice-tool bot gives you, and what in-game timings were checked
    # against (2026-12-06). Mirrors engine.ts duel().ttkNoCc.
    ttk_no_cc = ttk if lockdown <= 0 else None
    if lockdown > 0:
        t = 0.25
        while t <= cap + 1e-9:
            if rotation(name, foe, target, t, level)["total"] >= fixed_need + heal_rate * t:
                ttk_no_cc = _js_round(t * 100) / 100
                break
            t += 0.25

    window = ttk if ttk is not None else cap
    acting = window - lockdown
    need = fixed_need + heal_rate * window
    detail = rotation(name, foe, target, acting, level) if acting > 0 else {
        "total": 0.0, "nAutos": 0, "nAutosIdeal": 0, "castLog": {},
        "byType": {"physical": 0.0, "magic": 0.0, "true": 0.0},
    }
    casts = sorted(
        ({"slot": slot, "name": v["name"], "casts": v["casts"]}
         for slot, v in (detail.get("castLog") or {}).items() if v.get("casts", 0) > 0),
        key=lambda c: c["slot"])

    return {
        "target": target,
        # The rotation the champion is actually meant to use, which the data
        # already carries for 137 champions.
        "combo": list((FORMULAS.get(name) or {}).get("combo") or []),
        "ttk": ttk,
        "ttkNoCc": ttk_no_cc,
        "damage": _js_round(detail["total"]),
        "autos": detail["nAutos"],
        "autosIdeal": detail["nAutosIdeal"],
        "casts": casts,
        "byType": {k: _js_round(v) for k, v in detail["byType"].items()},
        # Damage past the kill: high overkill means the last cast was wasted.
        "overkill": max(0, _js_round(detail["total"] - need)),
        # Damage per second of WALL CLOCK, not per second of acting: a fight you
        # spent half of stunned really did take that long.
        "dps": _js_round(detail["total"] / window) if window > 0 else 0,
        "lockdown": _js_round(lockdown * 100) / 100,
    }


def mutual_duel(a_name: str, a_items: list[str], a_runes: list[str],
                b_name: str, b_items: list[str], b_runes: list[str],
                level: int = 15, cap: float = 20.0, scaled: bool = False,
                head_start: float = 0.0) -> dict | None:
    """Both champions run their combo at once, and the clocks race.

    By default both rotations start at t=0 and the smaller clock simply wins.
    `head_start` shifts the OTHER side's clock later by that many seconds
    (positive = A engaged first). When the two clocks land within one 0.25s
    tick of each other the verdict is "trade", because at that distance the
    model cannot tell you who dies -- the engage does.
    """
    target_b = champion_target(b_name, level, b_items, b_runes)
    target_a = champion_target(a_name, level, a_items, a_runes)
    if not target_a or not target_b:
        return None
    you = duel(a_name, a_items, a_runes, target_b, level, cap, scaled)
    them = duel(b_name, b_items, b_runes, target_a, level, cap, scaled)
    if not you or not them:
        return None

    # Keep the full side projections, but only count kills inside the shared window.
    your_start = max(0.0, -head_start)
    their_start = max(0.0, head_start)
    your_finish = None if you["ttk"] is None else you["ttk"] + your_start
    their_finish = None if them["ttk"] is None else them["ttk"] + their_start
    your_clock = your_finish if your_finish is not None and your_finish <= cap else None
    their_clock = their_finish if their_finish is not None and their_finish <= cap else None

    margin = None
    if your_clock is None and their_clock is None:
        verdict = "stalemate"
    elif their_clock is None:
        verdict = "you"
    elif your_clock is None:
        verdict = "them"
    else:
        margin = _js_round(abs(your_clock - their_clock) * 100) / 100
        verdict = "trade" if margin <= 0.25 else ("you" if your_clock < their_clock else "them")

    # How much health the winner keeps: the loser's rotation ran only until the
    # winner's kill landed, minus any time the loser lost to a late engage.
    survivor_hp = None
    if verdict in ("you", "them"):
        win_clock = your_clock if verdict == "you" else their_clock
        loser_delay = their_start if verdict == "you" else your_start
        fought = win_clock - loser_delay
        winner_target = target_a if verdict == "you" else target_b
        dealt = 0.0
        if fought >= 0.25:
            partial = (duel(b_name, b_items, b_runes, target_a, level, fought, scaled)
                       if verdict == "you"
                       else duel(a_name, a_items, a_runes, target_b, level, fought, scaled))
            dealt = (partial or {}).get("damage", 0.0)
        survivor_hp = max(0.0, _js_round(
            (winner_target["hp"] - dealt) / winner_target["hp"] * 1000) / 1000)

    return {"you": you, "them": them, "cap": cap, "yourClock": your_clock, "theirClock": their_clock,
            "verdict": verdict,
            "margin": margin, "survivorHp": survivor_hp}


def score_vs_comp(name: str, items: list[str], runes: list[str], carry: dict,
                  ad_share: float, ap_share: float, level: int = 15) -> dict:
    """Score a build against a specific enemy comp: how fast it kills their
    carry, and how much effective health it has versus their actual damage mix.

    Defence-leaning on purpose: a counter build is a defensive answer.
    """
    st = resolve_stats(name, level, items, runes)
    if not st:
        return {"ttkCarry": None, "ehpVsComp": 0, "score": 0.0}
    # Mirrors duel(): the carry's shielding and sustain are part of what has to
    # be removed, and their crowd control is time this build is not acting.
    if carry.get("basicAttackDr") or carry.get("asSlow"):
        foe = dict(st)
        foe["autoDamageMult"] = 1 - (carry.get("basicAttackDr") or 0.0)
        foe["externalAsMult"] = 1 - (carry.get("asSlow") or 0.0)
    else:
        foe = st
    fixed_need = (carry["hp"] * (1 - st["execute"])
                  + (carry.get("shield") or 0.0) * (1 - st.get("shieldCut", 0.0)))
    heal_rate = (carry.get("sustainPerSec") or 0.0) * (1 - st.get("grievousWounds", 0.0))
    cc_left = max(0.0, (carry.get("ccDepth") or 0.0) - st.get("ccRemoval", 0.0))
    lockdown = (cc_left * (carry.get("ccSeconds") or 1.5) * (1 - st.get("tenacity", 0.0))
                + (carry.get("stasisSec") or 0.0))
    ttk = None
    t = 0.25
    while t <= 15 + 1e-9:
        acting = max(0.0, t - lockdown)
        if acting > 0 and rotation(name, foe, carry, acting, level)["total"] \
                >= fixed_need + heal_rate * t:
            ttk = _js_round(t * 100) / 100
            break
        t += 0.25

    shield = effective_shield_for_damage_mix(st, ad_share)
    # Typed damage reduction rides its own half here too, and this site knows
    # the enemy's ACTUAL damage split rather than assuming 50/50.
    phys_taken = 100 / (100 + st["armor"]) * (1 - st.get("drPhys", 0.0))
    magic_taken = 100 / (100 + st["mr"]) * (1 - st.get("drMagic", 0.0))
    # Randuin's Resilience only reduces the critical portion of incoming
    # physical damage.  Ordinary build scoring has no enemy crit profile, so
    # this stays neutral there; Counter Builder can provide carry.critShare as
    # a 0..1 fraction (or 0..100 percentage) when the enemy is known.
    _crit_share = float(carry.get("critShare") or 0.0)
    if _crit_share > 1.0:
        _crit_share /= 100.0
    _crit_share = max(0.0, min(1.0, _crit_share))
    phys_taken *= 1.0 - st.get("critDamageReductionPct", 0.0) * _crit_share
    taken = (ad_share * phys_taken + ap_share * magic_taken) or 1.0
    dr = _effective_dr(st, 8.0)
    ehp_vs_comp = _js_round((st["hp"] + shield) / taken / (1 - dr))
    off = REF_TTK / ttk if ttk else 0.0
    # Same saturating curve as everywhere else. This one matters most: it is
    # what the Counter Builder ranks its swaps on, and an unbounded term here
    # means the answer to every enemy comp drifts toward "buy more health".
    deff = durability_term(ehp_vs_comp, 0.0)
    return {"ttkCarry": ttk, "ehpVsComp": ehp_vs_comp,
            "score": _js_round(1000 * (0.45 * off + 0.55 * deff)) / 10}


# ---------------------------------------------------------------------------
# THE EVALUATION VECTOR
#
# metrics() answers a scalar question -- how much damage, how much effective
# health -- and fight_score collapses that further into one number. Two
# measurements taken on 2026-09-12 show what that costs, both against the
# rank-1 player on the champion:
#
#   Graves  4 of 5 items shared. fight_score prefers ours by +4.3 and the
#           rank-1 build kills a TANK a full second sooner, because 30 ability
#           haste beats 25 AD once the fight lasts long enough for the extra
#           casts to land. No scalar carried that.
#   Darius  fight_score prefers ours by +3.9. The rank-1 build (65.8% over 79
#           games) kills faster into all five standard targets AND wins the
#           mirror duel.
#
# So this returns the measurements SEPARATELY and lets the caller weight them.
# It is deliberately not wired into fight_score: the point is to stop
# collapsing, not to collapse differently.
#
# Kept out of metrics() on purpose. metrics(fast=True) is called tens of
# thousands of times by the combination table at 1.5ms each, and this runs a
# rotation per target per time point. It is an analysis tool, not a ranker.
# ---------------------------------------------------------------------------

#: Where damage is sampled. ttk alone saturates: every Graves build kills four
#: of the five standard targets at exactly 2.25s, the first tick of the solve,
#: so the panel reported four ties and could not tell the builds apart. Damage
#: AT a time discriminates where time TO a threshold cannot.
DAMAGE_SAMPLES = (2.0, 4.0, 8.0)


def _typed_ehp(st: dict) -> tuple[float, float]:
    """Effective health against pure physical and pure magic damage.

    metrics() reports the 50/50 blend, which is the right default and the wrong
    number for deciding whether a build answers THIS enemy team. A build with
    250 armour and 60 magic resist is not "averagely durable".
    """
    universal, physical_shield, magic_shield = _shield_pools(st)
    dr = _effective_dr(st, 8.0)
    phys = 100.0 / (100.0 + st["armor"]) * (1 - st.get("drPhys", 0.0))
    magic = 100.0 / (100.0 + st["mr"]) * (1 - st.get("drMagic", 0.0))
    return ((st["hp"] + universal + physical_shield) / (1 - dr) / phys,
            (st["hp"] + universal + magic_shield) / (1 - dr) / magic)


def damage_scenarios(name: str, item_slugs: list[str],
                     rune_names: list[str] | None = None,
                     level: int = 15,
                     condition_band: str = "expected") -> dict:
    """Comparable damage panel across five 1v1s and one explicit 1v3.

    The 1v3 is a fixed eight-second damage-delivery test: a bruiser is the
    focused target and an ADC plus mage are in range of item splash.  Only
    damage that the engine can allocate to those exact targets is counted.
    It is deliberately *not* a claim that the champion survives or wins the
    1v3: enemy actions, CC and positioning remain outside this panel. Ability
    area shapes are derived across the roster from each ability's own damage
    text (data/ability_aoe.json); passives and empowered-attack riders stay
    primary-only, because they land on the body being attacked.
    """
    runes = list(rune_names or [])
    st = resolve_stats(name, level, item_slugs, runes,
                       condition_band=condition_band)
    if not st:
        return {}

    profiles = target_profiles(level)
    targets: dict[str, dict] = {}
    for label, profile in profiles.items():
        target = dict(profile, label=label)
        burst = rotation(name, st, target, 3.0, level, secondary_targets=0)["total"]
        damage = rotation(name, st, target, REF_FIGHT, level,
                          secondary_targets=0)["total"]
        targets[label] = {
            "burst3": round(burst),
            "damage8": round(damage),
            "dps8": round(damage / REF_FIGHT),
        }

    primary = rotation(
        name, st, dict(profiles["bruiser"], label="bruiser"), REF_FIGHT,
        level, secondary_targets=0,
    )["total"]
    secondary_items = 0.0
    secondary_abilities = 0.0
    for label in ("adc", "mage"):
        result = rotation(
            name, st, dict(profiles[label], label=label), REF_FIGHT,
            level, secondary_targets=1,
        )
        secondary_items += result["boltDmg"]
        secondary_abilities += result["abilityAoeDmg"]

    primary_damage = round(primary)
    secondary_item_damage = round(secondary_items)
    secondary_ability_damage = round(secondary_abilities)
    # Fimbulwinter's 80% shield increase requires more than one enemy nearby.
    # Keep it as an explicit 1v3 context value instead of silently inflating
    # every generic 1v1 build score.
    nearby_shield_bonus = st.get("shieldManaComponent", 0.0) * max(
        0.0, st.get("shieldManaNearbyMult", 1.0) - 1.0)

    # Sequential takedown extension. The ordinary 1v3 remains the simultaneous
    # AoE delivery test above. This extension asks only whether the build can
    # finish a realistic first target (the ADC) inside the same eight seconds;
    # if so, takedown-only runes may affect the remainder. No takedown rune is
    # ever active in the five ordinary 1v1 rows.
    first_kill = None
    has_takedown_rune = bool(
        st.get("takedownHealLostHpPct", 0.0)
        or st.get("takedownAdaptiveForceBase", 0.0)
        or st.get("takedownAdaptiveForcePerKill", 0.0)
    )
    if has_takedown_rune:
        first_target = dict(profiles["adc"], label="adc")
        first_need = first_target["hp"] * (1 - st.get("execute", 0.0))
        for _tick in range(1, int(REF_FIGHT / 0.25) + 1):
            _time = _tick * 0.25
            if rotation(name, st, first_target, _time, level,
                        secondary_targets=0)["total"] >= first_need:
                first_kill = _time
                break

    takedown_heal = 0.0
    hubris_bonus = 0.0
    adaptive_stat = "none"
    adaptive_amount = 0.0
    if first_kill is not None:
        missing_pct = st.get("takedownExpectedMissingHpPct", 0.0) / 100.0
        takedown_heal = (st.get("takedownHealLostHpPct", 0.0) / 100.0
                         * missing_pct * st["hp"])
        base_force = st.get("takedownAdaptiveForceBase", 0.0)
        per_kill = st.get("takedownAdaptiveForcePerKill", 0.0)
        if base_force or per_kill:
            # The one simulated kill counts toward Hubris's per-kill term. No
            # previous scoreboard kills are invented.
            force = base_force + per_kill
            boosted = dict(st)
            if st["ap"] >= st["bonusAd"]:
                adaptive_stat = "ap"
                adaptive_amount = 2.0 * force * (1 + st.get("apAmp", 0.0))
                boosted["ap"] += adaptive_amount
            else:
                adaptive_stat = "ad"
                adaptive_amount = force
                boosted["bonusAd"] += adaptive_amount
                boosted["ad"] += adaptive_amount
            # Measure only the extra damage created after the kill. The
            # continuing bruiser timeline preserves cooldown cadence instead
            # of pretending every new target refreshes the champion's spells.
            follow_target = dict(profiles["bruiser"], label="bruiser")
            before_base = rotation(name, st, follow_target, first_kill, level)["total"]
            after_base = rotation(name, st, follow_target, REF_FIGHT, level)["total"]
            before_buff = rotation(name, boosted, follow_target, first_kill, level)["total"]
            after_buff = rotation(name, boosted, follow_target, REF_FIGHT, level)["total"]
            hubris_bonus = max(0.0, (after_buff - before_buff)
                               - (after_base - before_base))

    base_total = primary_damage + secondary_item_damage + secondary_ability_damage
    return {
        "conditionBand": condition_band,
        "conditionalEffects": st.get("conditionalEffects", []),
        "contextAssumptions": dict(CONTEXT_ASSUMPTIONS),
        "targets": targets,
        "oneVsThree": {
            "windowSeconds": REF_FIGHT,
            "primary": "bruiser",
            "secondaryTargets": ["adc", "mage"],
            "primaryDamage": primary_damage,
            "secondaryItemAoeDamage": secondary_item_damage,
            "secondaryChampionAoeDamage": secondary_ability_damage,
            "nearbyShieldBonus": round(nearby_shield_bonus),
            "hubrisBonusDamage": round(hubris_bonus),
            "postTakedownHealing": round(takedown_heal),
            "totalDamage": base_total + round(hubris_bonus),
            "sequentialTakedown": {
                "firstTarget": "adc",
                "firstKillSeconds": first_kill,
                "activated": first_kill is not None,
                "expectedMissingHealthPct": round(
                    st.get("takedownExpectedMissingHpPct", 0.0)),
                "healing": round(takedown_heal),
                "adaptiveStat": adaptive_stat,
                "adaptiveAmount": round(adaptive_amount, 2),
                "resourceRestoreMaxPct": round(
                    st.get("takedownResourceMaxPct", 0.0), 2),
                "moveSpeedFlat": round(st.get("takedownMoveSpeedFlat", 0.0), 2),
                "moveSpeedDurationSeconds": round(
                    st.get("takedownMoveSpeedDurationSec", 0.0), 2),
            },
            "scope": ("outgoing damage only; item and champion-ability AoE are capped "
                      "to the two secondary targets; passives and empowered-attack "
                      "riders stay primary-only; Hubris adds only its post-first-kill "
                      "increment; Triumph healing is reported separately; positioning, "
                      "enemy damage and enemy CC are not modeled"),
        },
    }


def conditional_damage_scenarios(name: str, item_slugs: list[str],
                                 rune_names: list[str] | None = None,
                                 level: int = 15,
                                 skill_level: str = "average") -> dict:
    """Floor/expected/ceiling panels for execution-dependent effects.

    Deterministic conditions (cooldowns, arm times, hit counts and health
    thresholds) remain inside each panel and are never skill-discounted. Only
    effects carrying explicit conditional bands are rerun. Builds without one
    reuse the expected panel so the tournament pays no extra simulation cost.
    """
    runes = list(rune_names or [])
    expected = damage_scenarios(name, item_slugs, runes, level, "expected")
    weights = CONDITION_SKILL_WEIGHTS.get(
        skill_level, CONDITION_SKILL_WEIGHTS["average"])
    if not expected.get("conditionalEffects"):
        return {
            "skillLevel": skill_level if skill_level in CONDITION_SKILL_WEIGHTS else "average",
            "weights": weights,
            "hasConditionalEffects": False,
            "bands": {"expected": expected},
        }
    return {
        "skillLevel": skill_level if skill_level in CONDITION_SKILL_WEIGHTS else "average",
        "weights": weights,
        "hasConditionalEffects": True,
        "bands": {
            band: (expected if band == "expected" else
                   damage_scenarios(name, item_slugs, runes, level, band))
            for band in CONDITION_BANDS
        },
    }


def evaluation_vector(name: str, item_slugs: list[str],
                      rune_names: list[str] | None = None,
                      level: int = 15,
                      ad_share: float = 0.5, ap_share: float = 0.5,
                      fast: bool = False) -> dict:
    """Everything the engine can measure about a build, unweighted.

    The caller decides what matters. An objective for a marksman and an
    objective for an enchanter are different weightings of the SAME vector,
    which is what lets one system serve both without a branch per champion.
    """
    runes = list(rune_names or [])
    st = resolve_stats(name, level, item_slugs, runes)
    if not st:
        return {}
    m = metrics(name, item_slugs, runes, level, fast=True)

    # ---- damage, per standard target, at fixed times ----------------------
    #
    # All five profiles, not the two metrics() uses. A build that wins against
    # a squishy and loses against a tank is the normal case, not an edge one.
    # `fast` skips the per-target panel, which is five duels and fifteen
    # rotations and costs ~57ms against the ~1.5ms everything else takes. No
    # objective reads perTarget -- the weights name burstDamage, sustainedDps,
    # timeToDie and so on -- so ranking thousands of candidates can skip it
    # entirely and the panel stays for when a human is reading one build.
    per_target = {}
    for label, prof in ({} if fast else target_profiles(level)).items():
        tgt = dict(prof)
        tgt.setdefault("label", label)
        tgt.setdefault("bonusHp", max(0.0, prof["hp"] - 1800))
        dmg = {f"t{int(s)}": round(rotation(name, st, tgt, s, level)["total"])
               for s in DAMAGE_SAMPLES}
        d = duel(name, item_slugs, runes, dict(tgt), level)
        per_target[label] = {**dmg, "ttk": (d or {}).get("ttk"),
                             "overkill": (d or {}).get("overkill", 0)}

    phys_ehp, magic_ehp = _typed_ehp(st)
    shielding = effective_shield_for_damage_mix(st, 0.5)
    # Effective health against THIS comp's actual damage split. Not a blend of
    # the two typed numbers: effective health is health over the share that
    # gets through, and shares add while their reciprocals do not.
    _dr = _effective_dr(st, 8.0)
    # The caller-supplied split remains available for counter-specific reads;
    # the generic tournament uses a class-aware mixed team pressure instead of
    # treating a tank and a carry as the same defensive target.  True damage
    # deliberately bypasses resists so stacking one resistance cannot dominate
    # the max-durability score.
    _phys_share, _magic_share, _true_share = incoming_damage_mix(name)
    if (ad_share, ap_share) != (0.5, 0.5):
        _phys_share, _magic_share, _true_share = ad_share, ap_share, 0.0
    shield = effective_shield_for_damage_mix(
        st, _phys_share / max(_phys_share + _magic_share, 1e-9))
    taken = (_phys_share * 100.0 / (100.0 + st["armor"])
             * (1 - st.get("drPhys", 0.0))
             + _magic_share * 100.0 / (100.0 + st["mr"])
             * (1 - st.get("drMagic", 0.0))
             + _true_share) or 1.0
    comp_ehp = (st["hp"] + shield) / taken / (1 - _dr)
    # Seconds alive under FOCUS_DPS, the same reference delivered_share uses.
    ttd = ((m["ehp"] + 0.5 * m["sustain"]) / FOCUS_DPS
           + float(m.get("ultimateInvulnS", 0.0) or 0.0))
    # What the build actually delivers before dying, rather than its rate.
    dbd = m["dps8"] * min(REF_FIGHT, ttd)

    return {
        # offence
        "burstDamage": m["burst3"],
        "sustainedDps": m["dps8"],
        "aoeDamage": m.get("aoe8", 0),
        "damageBeforeDeath": round(dbd),
        "perTarget": per_target,
        # defence
        "mixedEhp": m["ehp"],
        "physicalEhp": round(phys_ehp),
        "magicEhp": round(magic_ehp),
        "compEhp": round(comp_ehp),
        "timeToDie": round(ttd, 2),
        # what the kit does that is not damage
        # HEALING AND SHIELDING SEPARATELY. They were one number, and they are
        # not one thing: healing is denied by Grievous Wounds and shielding is
        # denied by shield-cut, so a build answering an anti-heal comp with
        # shields reads identically to one that walked into the counter.
        "selfSustain": m["sustain"],
        "shielding": round(shielding),
        "supportOutput": m.get("support", 0),
        # THE BUILD'S crowd control, not only the champion's kit.
        #
        # This was _cc_depth(name) * _cc_seconds(name), which is a property of
        # the champion and identical for every build of it -- so it could never
        # separate two builds, which is the only thing a vector field is for.
        # Items carry real lockdown: a slow is dead time for the target in the
        # same way a stun is, and stasis is dead time bought deliberately.
        #
        # HONESTLY, THAT IS THIN. Exactly three items in the game reach this --
        # Rylai's (30% slow at 50% uptime), Zhonya's and Seeker's (2.5s stasis
        # each) -- so for most builds this still reduces to the champion's own
        # kit. It is wired because it is correct when it fires, not because it
        # separates many builds: Zhonya's moves a Graves build from 0.0 to 2.5
        # and nothing else in his pool moves it at all.
        "ccSeconds": round(_cc_depth(name) * _cc_seconds(name)
                           + _for_window(name, st, REF_FIGHT).get("targetSlow", 0.0)
                           * REF_FIGHT
                           + st.get("stasisSec", 0.0), 2),
        # economy
        "gold": sum((ITEMS.get(s) or {}).get("cost", 0) for s in item_slugs),
        "goldEfficiency": round(build_efficiency(
            name, [s for s in item_slugs if s in ITEMS]), 3),
        "contextAssumptions": dict(CONTEXT_ASSUMPTIONS),
    }


#: What each vector field is measured against, so weights are comparable.
#: Every one reuses a constant the engine already had rather than inventing a
#: new scale.
OBJECTIVE_REFS = {
    "burstDamage": lambda: REF_BURST,
    "sustainedDps": lambda: REF_DPS,
    # aoe8 is a TOTAL over the window and dps8 is per second.
    "aoeDamage": lambda: REF_DPS * REF_FIGHT,
    "damageBeforeDeath": lambda: REF_DPS * REF_FIGHT,
    "mixedEhp": lambda: REF_DURABILITY_CUT,
    "physicalEhp": lambda: REF_DURABILITY_CUT,
    "magicEhp": lambda: REF_DURABILITY_CUT,
    "compEhp": lambda: REF_DURABILITY_CUT,
    "timeToDie": lambda: REF_FIGHT,
    "selfSustain": lambda: REF_HEAL,
    "shielding": lambda: REF_HEAL,
    "supportOutput": lambda: REF_SUP,
    "ccSeconds": lambda: 3.0,
    "goldEfficiency": lambda: 1.0,
}

#: Fields where enough is enough, capped at their reference. This is the 14k
#: durability finding generalised: surviving the fight twice over is worth no
#: more than surviving it once, and the same is true of every defensive
#: measurement. Offence is deliberately uncapped -- there is no point past
#: which more damage stops counting.
OBJECTIVE_CAPPED = {"mixedEhp", "physicalEhp", "magicEhp", "compEhp",
                    "timeToDie", "goldEfficiency"}

OBJECTIVES = _load("build_objectives.json") or {}


def objective_weights(name_or_weights) -> dict:
    """A named objective's weights, or a caller's own dict passed through."""
    if isinstance(name_or_weights, dict):
        return name_or_weights
    entry = (OBJECTIVES.get("objectives") or {}).get(name_or_weights) or {}
    return entry.get("weights") or {}


def default_objective(name: str) -> str:
    """The objective to use for this champion when nothing else says.

    A DEFAULT, not a rule. The whole reason objectives are data is that the
    scenario or the model overrides this; fight_score had to ask
    _support_weight(variant, name) whether a champion was an enchanter, and an
    objective asks nothing about the champion at all.
    """
    role = (OBJECTIVES.get("roleDefaults") or {}).get(CHAMP_CLASS.get(name, ""))
    return role or "sustained_damage"


def objective_score(vec: dict, name_or_weights) -> float:
    """Score an evaluation vector against one objective, 0-100.

    The objective says WHICH measurements matter. The vector says what the
    build achieves. Nothing here knows which champion it is looking at, which
    is what lets one system serve a marksman and an enchanter without a branch
    for either.
    """
    weights = objective_weights(name_or_weights)
    if not weights or not vec:
        return 0.0
    total = sum(weights.values()) or 1.0
    acc = 0.0
    for field, w in weights.items():
        ref = OBJECTIVE_REFS.get(field)
        if not ref:
            continue
        value = float(vec.get(field) or 0.0) / (ref() or 1.0)
        acc += (w / total) * (min(1.0, value) if field in OBJECTIVE_CAPPED else value)
    return round(100 * acc, 1)


# ---------------------------------------------------------------------------
# RUNE PAGES, ENUMERATED
#
# Runes were the one half of a build nothing ever measured. The model picked
# them, validation checked they were LEGAL, and no ranking ever compared two
# pages. Meanwhile the legality rules to enumerate them have existed in
# web/advisor/runemeta.py the whole time -- page_errors() describes exactly
# what a legal page is, so the same rules generate as well as reject.
#
# The space is small. Counted from the real slot data: 13 keystones, and per
# tree the minor combinations times the legal flexes come to 4,389 shapes, so
# 57,057 pages in total. Pin the keystone and tree -- which is the half the
# model is good at -- and it is a few thousand, which the engine scores in
# about a second.
# ---------------------------------------------------------------------------


def legal_rune_pages(tree: str, keystone: str = "",
                     limit: int | None = None) -> list[list[str]]:
    """Every legal rune page in one tree, as [keystone, m1, m2, m3, flex].

    A page is one keystone, one minor from each of slots 1, 2 and 3 of the
    primary tree, and one flex minor from a DIFFERENT tree. That is
    runemeta.page_errors' definition read forwards instead of backwards.
    """
    from itertools import product

    from web.advisor import runemeta

    by_slot = runemeta.minors_by_tree(tree)
    if sorted(by_slot) != [1, 2, 3]:
        return []
    flexes = [name for other in runemeta.trees() if other != tree
              for names in runemeta.minors_by_tree(other).values()
              for name in names]
    keystones = [keystone] if keystone else runemeta.keystones()
    out = []
    for ks in keystones:
        for minors in product(by_slot[1], by_slot[2], by_slot[3]):
            for flex in flexes:
                out.append([ks, *minors, flex])
                if limit and len(out) >= limit:
                    return out
    return out


def best_rune_page(name: str, item_slugs: list[str], objective,
                   tree: str, keystone: str = "", level: int = 15,
                   ad_share: float = 0.5, ap_share: float = 0.5) -> dict:
    """The page in this tree that serves the objective best, with the items fixed.

    Items and runes are not independent -- Lethal Tempo is worth nothing to a
    build that never auto-attacks -- so the page is chosen against the build it
    will actually be worn with rather than in the abstract.

    Returns the winner, its score, and the score of the page it beat, because
    "the best page" is only interesting next to what it was chosen over.
    """
    pages = legal_rune_pages(tree, keystone)
    if not pages:
        return {}
    scored = []
    for page in pages:
        vec = evaluation_vector(name, item_slugs, page, level, ad_share, ap_share,
                                fast=True)
        scored.append((objective_score(vec, objective), page))
    scored.sort(key=lambda r: -r[0])
    best, worst = scored[0], scored[-1]
    return {"page": best[1], "score": best[0],
            "keystone": best[1][0], "minors": best[1][1:4], "flex": best[1][4],
            "tree": tree, "consideredPages": len(scored),
            "worstScore": worst[0], "spread": round(best[0] - worst[0], 1)}


#: How hard the model's own preference pulls on the engine's ranking.
#:
#: SWEPT, AND THE SWEEP SAYS SOMETHING UNCOMFORTABLE. Agreement with the
#: leaderboard's five most-built items, over six champions with a model pool
#: (30 item slots):
#:
#:     alpha   0     0.5   1.0   1.5   2.0   3.0    the model's own five
#:     agree   15    17    18    19    19    21     23
#:
#: It rises monotonically, and the model's own answer beats the engine's
#: ranking at EVERY setting. On this sample the ranking subtracts value and the
#: prior only limits how much. That contradicts the 2026-08-19 measurement,
#: where ranking model pools produced builds real players hold; six champions
#: is a small sample and the two need reconciling before either is trusted.
#:
#: 1.5 is where Ezreal flips to the model's answer and where the curve has
#: mostly flattened. It is NOT chosen as the maximum, because the maximum of
#: this metric is "switch the engine off", which is a finding rather than a
#: setting.
NOMINATION_ALPHA = 1.5


def nomination_prior(item_slugs: list[str], scores: dict[str, float]) -> float:
    """How close a build is to the model's own preference, 0..1.

    THE PROBLEM THIS EXISTS FOR. On Ezreal the model scored Manamune 98, the
    highest it gave any item, and its own five were a 5/5 match with what all
    fifty captured top-50 players build. The engine then dropped Manamune and
    Spear of Shojin for Duskblade and Youmuu's, which the model scored 68 and
    65, because Duskblade adds 69% more sustained damage in an eight-second
    rotation than Manamune does.

    The engine's arithmetic is right and its premise is not. Mana is not
    damage, it is uptime: the simulation assumes every cast in the rotation is
    affordable, so an item bought to stop an ability spammer running dry buys
    nothing it can measure. The model cannot do the arithmetic, and it knows
    the mechanic.

    So the nomination scores stop being an unordered bag. They are a PRIOR the
    engine has to beat by a margin, exactly as gold efficiency already works
    (score * efficiency**alpha): a build far from what the model asked for
    needs to be a lot better on the objective to win.

    Normalised against the model's OWN best five rather than against 100, so
    the model's preferred build scores exactly 1.0 and the number reads as
    "how far from what it asked for". A build holding items the model never
    nominated is charged the pool's lowest score for them rather than zero --
    absence is weak evidence, not a veto.
    """
    if not scores:
        return 1.0
    floor = min(scores.values())
    best = sorted(scores.values(), reverse=True)[:len(item_slugs)]
    ideal = sum(best) / max(1, len(best))
    got = sum(scores.get(s, floor) for s in item_slugs) / max(1, len(item_slugs))
    return min(1.0, got / ideal) if ideal else 1.0
