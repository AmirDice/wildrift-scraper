"""Regression tests for the ability corrections read from the game client's
tooltips on 2026-12-07 (scripts/apply_game_text_corrections.py).

Two layers per modified ability:
- the stored values are exactly what the game shows (stat, number, per-rank);
- the engine routes them correctly: the ability's own slot damage moves with
  the stat it scales on (AD, bonus AD, AP, target health) and with the
  target's resistances, and not with stats it does not use.
"""
from __future__ import annotations

import pytest

import web.fight_engine as fe

LEVEL = 13


def component(champ: str, slot: str, name: str) -> dict:
    ability = fe.FORMULAS[champ]["abilities"][slot]
    return next(c for c in ability["damage"] if c["name"] == name)


def ratios(champ: str, slot: str, name: str) -> dict:
    return {r["stat"]: r["pct"] for r in component(champ, slot, name).get("ratios") or []}


def slot_damage(champ: str, slot: str, items: list[str], target: dict, window: float = 2.5) -> float:
    st = fe.resolve_stats(champ, LEVEL, items, [])
    return fe.rotation(champ, st, target, window, LEVEL)["bySlot"].get(slot, 0.0)


SOFT = fe.dummy_target(3000, 50, 50)


# ------------------------------------------------------------ stored values

@pytest.mark.parametrize("champ,slot,name,expected", [
    ("Rek'Sai", "3", "Furious Bite", {"bonusAd": 80}),
    ("Rek'Sai", "4", "Void Rush", {"bonusAd": 100, "targetMaxHp": [15, 17.5, 20]}),
    ("Kennen", "2", "Electrical Surge Passive", {"bonusAd": [70, 80, 90, 100], "ap": 30}),
    ("Lucian", "1", "Piercing Light", {"bonusAd": 120}),
    ("Yone", "1", "Mortal Steel", {"ad": 100}),
    ("Yone", "1", "Mortal Steel (Empowered)", {"ad": 100}),
    ("Corki", "1", "Phosphorus Bomb", {"bonusAd": 110, "ap": 100}),
    ("Tristana", "3", "Explosive Charge (Active)", {"bonusAd": 120, "ap": 50}),
    ("Gwen", "4", "Needlework second cast", {"ap": 30}),
    ("Gwen", "4", "Needlework third cast", {"ap": 50}),
    ("Varus", "4", "Chain of Corruption", {"ap": 80}),
    ("Jinx", "4", "Super Mega Death Rocket!", {"bonusAd": 120, "targetMissingHp": [25, 30, 35]}),
    ("Mel", "1", "Radiant Volley total", {"ap": [42, 48, 54, 60]}),
    ("Aurelion Sol", "4", "The Skies Descend Main", {"ap": 82}),
    ("Aurelion Sol", "4", "Falling Star", {"ap": 65}),
    ("Fiddlesticks", "4", "Crowstorm", {"ap": 200}),
    ("Lee Sin", "1", "Sonic Wave", {"bonusAd": 90}),
    ("Lee Sin", "1", "Resonating Strike", {"bonusAd": 90}),
    ("Kayn", "4", "Umbral Trespass", {"bonusAd": 165}),
    ("Kayn (Rhaast)", "4", "Umbral Trespass (Rhaast)", {"targetMaxHp": 15}),
    ("Malphite", "3", "Ground Slam", {"ap": 45, "armor": 40}),
    ("Miss Fortune", "P", "Love Tap (third attack)", {"bonusAd": 50}),
    ("Volibear", "4", "Stormbringer landing", {"ap": 100, "bonusAd": 210}),
])
def test_stored_ratios_match_the_game(champ, slot, name, expected):
    assert ratios(champ, slot, name) == expected


def test_bases_and_counts_from_the_game_tables():
    assert component("Tristana", "3", "Explosive Charge (Active)")["base"] == [80, 110, 140, 170]
    assert component("Gwen", "4", "Needlework second cast")["base"] == [105, 150, 195]   # 3 needles x 35/50/65
    assert component("Gwen", "4", "Needlework third cast")["base"] == [175, 250, 325]    # 5 needles
    assert component("Akshan", "4", "Comeuppance")["hits"] == [5, 6, 7]
    assert component("Fiddlesticks", "4", "Crowstorm")["base"] == [600, 1000, 1400]     # 20 ticks x 30/50/70
    assert component("Volibear", "4", "Stormbringer landing")["base"] == [300, 500, 700]
    assert component("Cho'Gath", "4", "Feast")["base"] == [300, 450, 600]
    assert component("Nunu & Willump", "4", "Absolute Zero (full channel)")["base"] == [915, 1245, 1575]
    assert component("Nunu & Willump", "4", "Absolute Zero (instant)")["base"] == [180, 240, 300]
    rhaast_q = component("Kayn (Rhaast)", "1", "Reaping Slash")
    assert rhaast_q["hits"] == 2
    assert rhaast_q["crossRatios"] == [{"target": "targetMaxHp", "stat": "bonusAd", "pctPerStat": 0.06}]
    rhaast = component("Kayn (Rhaast)", "4", "Umbral Trespass (Rhaast)")
    assert rhaast["crossRatios"] == [{"target": "targetMaxHp", "stat": "bonusAd", "pctPerStat": 0.13}]
    for champ, name, amp in (("Lee Sin", "Resonating Strike", 1.0), ("Akshan", "Comeuppance", 2.0)):
        mh = component(champ, "1" if champ == "Lee Sin" else "4", name)["missingHealthAmp"]
        assert mh["maxAmp"] == amp and mh["capMissing"] == 1.0


def test_smolder_explosion_keeps_its_stored_values():
    assert ratios("Smolder", "2", "Sneeze Blast Explosion") == {"bonusAd": 55, "ap": 80}


# ------------------------------------------------------------ engine routing

def test_bonus_ad_abilities_grow_with_bonus_ad_not_ap():
    for champ, slot in (("Lucian", "1"), ("Corki", "1"), ("Kayn", "4"), ("Lee Sin", "1"), ("Rek'Sai", "3")):
        bare = slot_damage(champ, slot, [], SOFT, 5)
        ad = slot_damage(champ, slot, ["bloodthirster"], SOFT, 5)        # +75 bonus AD
        assert ad > bare, champ
    # Lucian Q has no AP ratio: AP must not move it.
    assert slot_damage("Lucian", "1", ["rabadons-deathcap"], SOFT, 5) == pytest.approx(slot_damage("Lucian", "1", [], SOFT, 5))


def test_ap_abilities_grow_with_ap():
    for champ, slot in (("Varus", "4"), ("Fiddlesticks", "4"), ("Mel", "1"), ("Volibear", "4"), ("Gwen", "4")):
        bare = slot_damage(champ, slot, [], SOFT, 10)
        ap = slot_damage(champ, slot, ["rabadons-deathcap"], SOFT, 10)
        assert ap > bare, champ


def test_volibear_r_now_deals_damage_and_scales_with_both_stats():
    bare = slot_damage("Volibear", "4", [], SOFT, 10)
    assert bare > 0
    assert slot_damage("Volibear", "4", ["bloodthirster"], SOFT, 10) > bare
    assert slot_damage("Volibear", "4", ["rabadons-deathcap"], SOFT, 10) > bare


def test_reksai_r_scales_with_target_max_health():
    small = slot_damage("Rek'Sai", "4", [], fe.dummy_target(2000, 50, 50), 10)
    big = slot_damage("Rek'Sai", "4", [], fe.dummy_target(5000, 50, 50), 10)
    assert big > small


def test_rhaast_r_scales_with_target_health_and_bonus_ad():
    small = slot_damage("Kayn (Rhaast)", "4", [], fe.dummy_target(2000, 50, 50), 10)
    big = slot_damage("Kayn (Rhaast)", "4", [], fe.dummy_target(5000, 50, 50), 10)
    assert big > small
    assert slot_damage("Kayn (Rhaast)", "4", ["bloodthirster"], fe.dummy_target(5000, 50, 50), 10) > big


def test_resistances_reduce_the_right_damage_type():
    # Physical abilities fall with armor, not magic resist; magic ones the other way.
    for champ, slot in (("Lucian", "1"), ("Volibear", "4")):
        base = slot_damage(champ, slot, ["bloodthirster"], fe.dummy_target(3000, 50, 50), 10)
        armored = slot_damage(champ, slot, ["bloodthirster"], fe.dummy_target(3000, 200, 50), 10)
        assert armored < base, champ
    base = slot_damage("Varus", "4", ["rabadons-deathcap"], fe.dummy_target(3000, 50, 50), 10)
    assert slot_damage("Varus", "4", ["rabadons-deathcap"], fe.dummy_target(3000, 50, 200), 10) < base
    assert slot_damage("Varus", "4", ["rabadons-deathcap"], fe.dummy_target(3000, 200, 50), 10) == pytest.approx(base)


def test_akshan_r_fires_every_bullet():
    # Five bullets at rank 1 against one bullet before: well over 3x a single shot.
    comp = component("Akshan", "4", "Comeuppance")
    assert fe._rank_val(comp["hits"], 0) == 5


# ------------------------------------------------------------ mechanics (scripts/apply_game_mechanics.py)

def test_mordekaiser_q_isolation_multiplier_and_level_damage():
    q = fe.FORMULAS["Mordekaiser"]["abilities"]["1"]
    assert q["isolatedMultiplier"] == [1.45, 1.5, 1.55, 1.6]
    assert component("Mordekaiser", "1", "Obliterate")["baseAdd"] == {"lvlRange": [4, 70]}
    assert component("Mordekaiser", "1", "Obliterate Single-Target Bonus")["dropped"] is True
    st = fe.resolve_stats("Mordekaiser", LEVEL, ["rabadons-deathcap"], [])
    alone = fe.rotation("Mordekaiser", st, SOFT, 2.5, LEVEL)["bySlot"]["1"]
    crowd = fe.rotation("Mordekaiser", st, SOFT, 2.5, LEVEL, secondary_targets=2)["bySlot"]["1"]
    assert alone == pytest.approx(crowd * 1.6, rel=1e-6)          # rank 4 at level 13


def test_ryze_q_scales_with_bonus_mana_not_base_mana():
    assert ratios("Ryze", "1", "Overload") == {"ap": 45, "bonusMana": 2}
    bare = slot_damage("Ryze", "1", [], SOFT, 2.5)
    st = fe.resolve_stats("Ryze", LEVEL, [], [])
    assert st["baseMana"] == pytest.approx(st["mana"])          # no items: no bonus mana
    assert slot_damage("Ryze", "1", ["archangels-staff"], SOFT, 2.5) > bare


def test_swain_r_has_its_recast():
    names = [c["name"] for c in fe.FORMULAS["Swain"]["abilities"]["4"]["damage"]]
    assert "Demonflare (recast)" in names
    assert ratios("Swain", "4", "Demonflare (recast)") == {"ap": 45}


def test_reksai_burrowed_engage_counts_once_per_fight():
    st = fe.resolve_stats("Rek'Sai", LEVEL, ["black-cleaver"], [])
    short = fe.rotation("Rek'Sai", st, SOFT, 8, LEVEL)["bySlot"].get("2", 0.0)
    long = fe.rotation("Rek'Sai", st, SOFT, 20, LEVEL)["bySlot"].get("2", 0.0)
    assert short > 0 and long == pytest.approx(short)            # the eruption lands once
    names = {c["name"]: c for c in fe.FORMULAS["Rek'Sai"]["abilities"]["1"]["damage"]}
    assert names["Prey Seeker (burrowed)"]["oncePerFight"] is True
    assert ratios("Rek'Sai", "1", "Prey Seeker (burrowed)") == {"bonusAd": 25, "ap": 70}
    assert ratios("Rek'Sai", "2", "Un-burrow eruption") == {"ap": 80}
