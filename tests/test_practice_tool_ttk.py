"""Practice Tool damage and timing checks against a stationary Fizz."""

import json
from pathlib import Path

import pytest

from web import fight_engine as engine


PRACTICE_RUNES = ["Guardian", "Unshakeable", "Second Wind", "Overgrowth", "Nimbus Cloak"]


def fizz_regen_per_second(level):
    regen = engine.CHAMPS["Fizz"]["baseStats"]["hpRegen"]
    return (regen["base"] + regen["perLevel"] * engine.level_steps(level)) / 5


def test_wukong_nimbus_strike_hits_one_target_once():
    stats = engine.resolve_stats("Wukong", 15, [], [])
    fizz = engine.dummy_target(2590, 104, 66)
    opening = engine.rotation("Wukong", dict(stats, comboOverride=["3"]), fizz, 0.45, 15)
    assert opening["bySlot"]["3"] == pytest.approx(93, abs=1)


@pytest.mark.parametrize(("name", "items", "clip"), [
    ("Ekko", ["lich-bane"], 11.75),
    ("Darius", [], 6.8),
    ("Katarina", ["nashors-tooth"], 12.2),
    ("Norra", ["morellonomicon"], 25.45),
])
def test_level_fifteen_recording_is_within_ttk_tolerance(name, items, clip):
    fizz = engine.dummy_target(2590, 104, 66)
    result = engine.duel(name, items, PRACTICE_RUNES, fizz, 15, cap=30)
    assert result is not None and result["ttk"] is not None
    ttk = result["ttk"]
    assert abs(ttk - clip) <= max(1, ttk * 0.15)


@pytest.mark.parametrize(("name", "clip"), [("Akali", 10.45), ("Wukong", 14.4)])
def test_itemless_recording_with_fizz_regeneration(name, clip):
    fizz = dict(engine.dummy_target(2590, 104, 66), sustainPerSec=fizz_regen_per_second(15))
    result = engine.duel(name, [], PRACTICE_RUNES, fizz, 15, cap=30)
    ttk = result["ttk"]
    assert ttk is not None
    assert abs(ttk - clip) <= max(1, ttk * 0.15)
    assert {cast["slot"]: cast["casts"] for cast in result["casts"]}["4"] == 2


def test_akali_marks_and_recasts_land_separately():
    fizz = dict(engine.dummy_target(2590, 104, 66), sustainPerSec=fizz_regen_per_second(15))
    stats = dict(engine.resolve_stats("Akali", 15, [], PRACTICE_RUNES), fightClock=True)

    def at(time):
        return engine.rotation("Akali", stats, fizz, time, 15)

    assert at(0.5)["bySlot"]["3"] == pytest.approx(91, abs=1)
    assert at(0.7)["bySlot"]["3"] - at(0.5)["bySlot"]["3"] == pytest.approx(192, abs=1)
    assert "P" not in at(0.7)["bySlot"]
    assert at(1.05)["bySlot"]["P"] == pytest.approx(123.5, abs=1)
    first_dash = at(4.2)["bySlot"]["4"]
    assert first_dash == pytest.approx(127, abs=1)
    assert at(4.3)["bySlot"]["4"] - first_dash == pytest.approx(302, abs=3)


def test_wukong_credits_cyclone_ticks_and_pauses_attacks_between_them():
    fizz = engine.dummy_target(2590, 104, 66)
    stats = dict(engine.resolve_stats("Wukong", 15, [], PRACTICE_RUNES), fightClock=True)
    opener = engine.rotation("Wukong", stats, fizz, 0.15, 15)
    first_staff = engine.rotation("Wukong", stats, fizz, 0.26, 15)
    assert opener["bySlot"]["3"] == pytest.approx(93, abs=1)
    assert first_staff["nAutos"] == 1
    assert first_staff["bySlot"]["1"] == pytest.approx(157, abs=1)
    before_second_spin = engine.rotation("Wukong", stats, fizz, 5.19, 15)
    first_tick = engine.rotation("Wukong", stats, fizz, 5.2, 15)
    full_spin = engine.rotation("Wukong", stats, fizz, 7.19, 15)
    assert first_tick["bySlot"]["4"] - before_second_spin["bySlot"]["4"] == pytest.approx(91, abs=1)
    assert full_spin["bySlot"]["4"] - before_second_spin["bySlot"]["4"] == pytest.approx(365, abs=1)
    assert full_spin["nAutos"] == first_tick["nAutos"]


def test_diana_consumes_q_and_r_marks_for_three_dashes():
    items = ["boots-of-mana", "infinity-orb"]
    runes = ["Electrocute", "Sudden Impact", "Tyrant", "Eyeball Collector", "Absolute Focus"]
    fizz = dict(engine.dummy_target(1078, 50, 45), sustainPerSec=1.9)
    stats = dict(engine.resolve_stats("Diana", 5, items, runes), fightClock=True)

    def at(time, combo):
        return engine.rotation("Diana", dict(stats, comboOverride=combo), fizz, time, 5)

    assert at(4, ["3", "3"])["castLog"]["3"]["casts"] == 1
    assert at(4, ["1", "3", "3", "3"])["castLog"]["3"]["casts"] == 2
    assert at(0.44, ["1", "3"])["total"] == 0
    assert "4" not in at(0.99, ["4", "3"])["bySlot"]
    assert at(1.0, ["4", "3"])["bySlot"]["4"] > 0
    assert at(3.6, ["1", "3", "auto", "2", "4", "3", "3", "auto"])["castLog"]["3"]["casts"] == 3

    result = engine.duel("Diana", items, runes, fizz, 5)
    assert result is not None and result["ttk"] is not None
    assert abs(result["ttk"] - 0.45 - 3.2) <= 0.5
    assert {cast["slot"]: cast["casts"] for cast in result["casts"]}["3"] == 3


def test_base_kayn_only_damages_champions_and_hits_on_ultimate_exit():
    items = ["boots-of-dynamism", "eclipse"]
    runes = ["Conqueror", "Battle Zeal", "Cut Down", "Legend: Haste", "Sudden Impact"]
    target = engine.dummy_target(1078, 50, 45)
    stats = dict(engine.resolve_stats("Kayn", 5, items, runes), fightClock=True)

    def at(time):
        return engine.rotation("Kayn", stats, target, time, 5)

    assert at(0.54)["total"] == 0
    assert at(0.55)["bySlot"]["2"] == pytest.approx(148, abs=2)
    assert at(0.8)["bySlot"]["1"] == pytest.approx(222, abs=3)
    assert "4" not in at(3.2)["bySlot"]
    assert at(3.35)["bySlot"]["4"] == pytest.approx(244, abs=6)
    assert "Kayn" not in engine.KIT_AMPS
    assert engine.KIT_AMPS["Kayn (Shadow Assassin)"]["amps"]


def test_ambessa_opener_uses_both_q_casts():
    stats = dict(engine.resolve_stats("Ambessa", 5, ["boots-of-dynamism", "seryldas-grudge"],
                                     ["Conqueror", "Battle Zeal", "Cut Down", "Legend: Alacrity", "Transcendence"]),
                 fightClock=True)
    target = engine.dummy_target(1078, 50, 45)

    def at(time):
        return engine.rotation("Ambessa", stats, target, time, 5)

    assert "4" not in at(1.29)["bySlot"]
    assert at(2.2)["castLog"]["1"]["casts"] == 1
    assert at(3)["castLog"]["1"]["casts"] == 2
    assert at(3)["bySlot"]["1"] - at(2.2)["bySlot"]["1"] == pytest.approx(217, abs=6)


@pytest.mark.parametrize(("name", "level", "items", "pen"), [
    ("Ambessa", 4, [], 0),
    ("Ambessa", 5, [], 0.10),
    ("Ambessa", 9, [], 0.20),
    ("Ambessa", 13, [], 0.30),
    ("Ambessa", 5, ["seryldas-grudge"], 0.415),
    ("Pantheon", 4, [], 0),
    ("Pantheon", 5, [], 0.10),
    ("Pantheon", 9, [], 0.20),
    ("Pantheon", 13, [], 0.30),
    ("Darius", 2, [], 0.15),
    ("Darius", 13, [], 0.36),
    ("Nilah", 1, ["infinity-edge"], 0),
    ("Nilah", 2, [], 0),
    ("Nilah", 2, ["infinity-edge"], 0.07),
    ("Nilah", 2, ["infinity-edge", "essence-reaver"], 0.14),
])
def test_passive_armor_penetration_changes_damage_without_casting(name, level, items, pen):
    stats = dict(engine.resolve_stats(name, level, items, []), fightClock=True, comboOverride=["auto"])
    unarmored, armored = [
        engine.rotation(name, stats, engine.dummy_target(10000, armor, 0), 1, level)["autoDmg"]
        for armor in (0, 100)
    ]
    assert unarmored > 0
    assert stats["pctPen"] == pytest.approx(pen)
    assert armored == pytest.approx(unarmored / (2 - pen))


def test_graves_q_phases_and_pellets_match_the_armor_penetration_clip():
    items = ["boots-of-dynamism", "lord-dominiks-regard"]
    runes = ["Fleet Footwork", "Hextech Flashtraption", "Absolute Focus", "Gathering Storm", "Legend: Bloodline"]
    stats = dict(engine.resolve_stats("Graves", 5, items, runes), comboOverride=["1"])
    target = dict(engine.dummy_target(630, 34, 38), gravesPellets=2)

    def at(time, combo=None, crit=0):
        extra = {} if combo is None else {"comboOverride": combo}
        return engine.rotation("Graves", dict(stats, crit=crit, **extra), target, time, 5)

    assert "1" not in at(0.34)["bySlot"]
    assert at(0.35)["bySlot"]["1"] == pytest.approx(121, abs=12)
    assert at(1.34)["bySlot"]["1"] == pytest.approx(at(0.35)["bySlot"]["1"])
    assert at(1.35)["bySlot"]["1"] - at(0.35)["bySlot"]["1"] == pytest.approx(182, abs=18)
    assert at(0.15, ["auto"])["autoDmg"] == pytest.approx(128, abs=2)
    assert at(0.15, ["auto"], crit=1)["autoDmg"] == pytest.approx(192, abs=2)


def test_ezreal_w_waits_for_damage_and_trueshot_has_windup():
    items = ["gluttonous-greaves", "spear-of-shojin"]
    runes = ["Conqueror", "Brutal", "Cut Down", "Legend: Bloodline", "Bone Plating"]
    stats = engine.resolve_stats("Ezreal", 5, items, runes)
    target = engine.dummy_target(630, 34, 38)

    def at(time, combo):
        return engine.rotation("Ezreal", dict(stats, comboOverride=combo), target, time, 5)

    assert at(4, ["2"])["total"] == 0
    assert "2" not in at(0.89, ["2", "3"])["bySlot"]
    assert at(0.9, ["2", "3"])["bySlot"]["2"] > 0
    assert at(1.24, ["4"])["total"] == 0
    assert at(1.25, ["4"])["bySlot"]["4"] > 0


@pytest.mark.parametrize(("name", "slot", "impact"), [
    ("Lux", "4", 1.0), ("Janna", "1", 0.75), ("Fiddlesticks", "4", 1.5),
    ("Morgana", "4", 0.35), ("Ezreal", "1", 0.45), ("Ezreal", "3", 0.65),
    ("Ezreal", "4", 1.25),
])
def test_cast_starts_before_damage_lands(name, slot, impact):
    target = engine.dummy_target(10000, 50, 45)
    stats = dict(engine.resolve_stats(name, 15, [], []), fightClock=True, comboOverride=[slot])
    before = engine.rotation(name, stats, target, impact - 0.01, 15)
    after = engine.rotation(name, stats, target, impact, 15)
    assert before["castLog"][slot]["casts"] == 1
    assert not before["bySlot"].get(slot)
    assert after["bySlot"][slot] > 0


def test_morgana_second_hit_waits_for_tether():
    target = engine.dummy_target(10000, 50, 45)
    stats = dict(engine.resolve_stats("Morgana", 15, [], []), fightClock=True, comboOverride=["4"])
    before = engine.rotation("Morgana", stats, target, 3.34, 15)["bySlot"]["4"]
    after = engine.rotation("Morgana", stats, target, 3.35, 15)["bySlot"]["4"]
    assert after == pytest.approx(2 * before)


@pytest.mark.parametrize(("name", "slot", "category"), [
    ("Ahri", "3", "skillshot"), ("Brand", "2", "area"), ("Teemo", "1", "targeted"),
])
def test_standard_cast_categories_wait_for_quarter_second(name, slot, category):
    cast = engine.FORMULAS[name]["abilities"][slot]["castTiming"]
    assert cast["defaultCategory"] == category
    stats = dict(engine.resolve_stats(name, 15, [], []), fightClock=True, comboOverride=[slot])
    target = engine.dummy_target(10000)
    assert not engine.rotation(name, stats, target, 0.24, 15)["bySlot"].get(slot)
    assert engine.rotation(name, stats, target, 0.25, 15)["bySlot"][slot] > 0


def test_standard_cast_spacing_and_targeted_ally_heal_wait_for_cast():
    stats = dict(engine.resolve_stats("Brand", 15, [], []), fightClock=True, comboOverride=["1", "2"])
    target = engine.dummy_target(10000)
    assert not engine.rotation("Brand", stats, target, 0.49, 15)["bySlot"].get("2")
    assert engine.rotation("Brand", stats, target, 0.50, 15)["bySlot"]["2"] > 0

    nami = dict(engine.resolve_stats("Nami", 15, [], []), fightClock=True)
    assert engine.kit_heal("Nami", nami, 15, 0.24, "ally") == 0
    assert engine.kit_heal("Nami", nami, 15, 0.25, "ally") > 0


def test_instant_slow_and_authored_timing_take_precedence():
    def timing(name, slot):
        return engine.FORMULAS[name]["abilities"][slot].get("castTiming", {})

    assert timing("Nami", "3")["castS"] == 0
    assert timing("Lux", "2")["castS"] == 0
    assert timing("Jhin", "2")["castS"] == 0.75
    assert not timing("Graves", "1")
    assert not timing("Vi", "1")
    assert not timing("Zoe", "1")


def test_documented_cooldown_resets_require_the_right_hits():
    target = engine.dummy_target(10000, 50, 45)

    def at(name, combo):
        stats = engine.resolve_stats(name, 15, [], [])
        return engine.rotation(name, dict(stats, comboOverride=combo), target, 4, 15)["castLog"]["1"]["casts"]

    assert at("Irelia", ["1", "1"]) == 1
    assert at("Irelia", ["3", "3", "1", "1", "1"]) == 2
    assert at("Ryze", ["1", "2", "1", "3", "1"]) == 3
    assert at("Amumu", ["1", "1", "1"]) == 2


def test_returning_orbs_and_spirit_damage_land_on_separate_events():
    target = engine.dummy_target(10000, 50, 45)
    ahri = dict(engine.resolve_stats("Ahri", 15, [], []), comboOverride=["1"])
    yone = dict(engine.resolve_stats("Yone", 15, [], []), comboOverride=["3", "1", "auto", "3"])
    assert engine.rotation("Ahri", ahri, target, 0.4, 15)["byType"]["true"] == 0
    assert engine.rotation("Ahri", ahri, target, 0.85, 15)["byType"]["true"] > 0
    assert "3" not in engine.rotation("Yone", yone, target, 0.6, 15)["bySlot"]
    assert engine.rotation("Yone", yone, target, 2, 15)["bySlot"]["3"] > 0


def test_transformed_abilities_have_their_own_cooldowns():
    target = engine.dummy_target(10000, 50, 45)
    jayce = engine.resolve_stats("Jayce", 15, [], [])
    cannon = engine.rotation("Jayce", dict(jayce, comboOverride=["1"]), target, 4, 15)
    combo = engine.rotation("Jayce", dict(jayce, comboOverride=["1", "4", "1"]), target, 4, 15)
    assert cannon["castLog"]["1"]["casts"] == 1
    assert combo["castLog"]["1"]["casts"] == 2
    assert combo["bySlot"]["1"] > cannon["bySlot"]["1"]
    nidalee = engine.resolve_stats("Nidalee", 15, [], [])
    setup = dict(nidalee, comboOverride=["4", "1", "auto"])
    assert "1" not in engine.rotation("Nidalee", setup, target, 0.35, 15)["bySlot"]
    assert engine.rotation("Nidalee", setup, target, 0.6, 15)["bySlot"]["1"] > 0


def test_camille_automatically_readies_precision_protocol_followup():
    target = engine.dummy_target(10000, 50, 45)
    stats = dict(engine.resolve_stats("Camille", 15, [], []), comboOverride=["1", "auto", "auto", "auto", "auto"])
    early = engine.rotation("Camille", stats, target, 1.5, 15)
    full = engine.rotation("Camille", stats, target, 4, 15)
    assert early["bySlot"]["1"] > 0 and early["byType"]["true"] == 0
    assert full["castLog"]["1"]["casts"] == 1
    assert full["byType"]["true"] > 0


def test_syndra_only_has_two_charges_when_transcendent_and_r_counts_ground_spheres():
    target = engine.dummy_target(10000, 50, 45)
    stats = engine.resolve_stats("Syndra", 15, [], [])

    def at(combo, **overrides):
        return engine.rotation("Syndra", dict(stats, comboOverride=combo, **overrides), target, 4, 15)

    assert at(["1", "1"])["castLog"]["1"]["casts"] == 1
    assert at(["1", "1", "1"], combatFullyScaled=True)["castLog"]["1"]["casts"] == 2
    three_spheres = at(["4"])["bySlot"]["4"]
    assert at(["1", "auto", "4"])["bySlot"]["4"] == pytest.approx(three_spheres)
    assert at(["1", "2", "auto", "4"])["bySlot"]["4"] == pytest.approx(three_spheres * 4 / 3)


def test_milio_starts_with_two_separate_shield_charges():
    stats = engine.resolve_stats("Milio", 15, [], [])
    short = engine.kit_heal("Milio", stats, 15, 0.5, "self", kind_filter="shield")
    both = engine.kit_heal("Milio", stats, 15, 2, "self", kind_filter="shield")
    assert short > 0
    assert both == pytest.approx(2 * short)


def test_urgot_reels_in_an_eligible_target_before_executing():
    stats = dict(engine.resolve_stats("Urgot", 15, [], []), comboOverride=["4"])
    durable = engine.dummy_target(10000, 50, 45)
    hit = engine.rotation("Urgot", stats, durable, 1, 15)["bySlot"]["4"]
    target = engine.dummy_target(hit / 0.8, 50, 45)
    assert engine.rotation("Urgot", stats, target, 1.94, 15)["byType"]["true"] == 0
    assert engine.rotation("Urgot", stats, target, 1.95, 15)["byType"]["true"] > 0


def test_gwen_needlework_applies_thousand_cuts_with_each_needle():
    fizz = engine.dummy_target(2590, 104, 66)
    stats = engine.resolve_stats("Gwen", 15, ["nashors-tooth"], PRACTICE_RUNES)

    def damage(casts):
        setup = dict(stats, comboOverride=["4"] * casts)
        return engine.rotation("Gwen", setup, fizz, 3, 15)["bySlot"]["4"]

    assert damage(1) == pytest.approx(66, abs=1)
    assert damage(2) - damage(1) == pytest.approx(3 * 66, abs=1)
    assert damage(3) - damage(2) == pytest.approx(5 * 66, abs=1)


def test_malphite_ground_slam_matches_recorded_item_damage_differences():
    bundle_path = Path(__file__).resolve().parents[1] / "web-next" / "src" / "data" / "engine.json"
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    assert (bundle["formulas"]["Malphite"]["abilities"]["3"]["damage"]
            == engine.FORMULAS["Malphite"]["abilities"]["3"]["damage"])

    fizz = engine.dummy_target(1078, 46, 45)
    stats = engine.resolve_stats("Malphite", 15, [], [])

    def damage_per_cast(build_stats):
        rotation = engine.rotation("Malphite", build_stats, fizz, 8, 15)
        return rotation["bySlot"]["3"] / rotation["castLog"]["3"]["casts"]

    baseline = damage_per_cast(stats)
    # Compare damage deltas for the reported stat additions. The recording
    # shows Fizz's resistance, but not Malphite's starting armor.
    lich_bane = damage_per_cast(dict(stats, ap=stats["ap"] + 100))
    thornmail = damage_per_cast(dict(stats, armor=stats["armor"] + 75))
    assert lich_bane - baseline == pytest.approx(212 - 181, abs=1)
    assert thornmail - baseline == pytest.approx(202 - 181, abs=1)


def test_jinx_fishbones_crits_in_short_and_sustained_fights():
    stats = engine.resolve_stats("Jinx", 15, ["infinity-edge"], [])
    target = engine.dummy_target(3000, 100, 100)
    for window in (3.6, 8):
        normal = engine.rotation("Jinx", dict(stats, crit=0), target, window, 15)
        critical = engine.rotation("Jinx", dict(stats, crit=1), target, window, 15)
        assert normal["autoDmg"] / normal["nAutos"] == pytest.approx(stats["ad"] * 1.12 / 2)
        assert critical["autoDmg"] == pytest.approx(normal["autoDmg"] * stats["critMult"])


def test_jinx_rockets_start_at_base_attack_speed_before_any_takedowns():
    stats = engine.resolve_stats("Jinx", 7, [], [])
    growth = engine.CHAMPS["Jinx"]["baseStats"]["attackSpeed"]
    expected_as = growth["base"] + growth["perLevel"] * engine.level_steps(7)
    assert stats["as"] == pytest.approx(expected_as)
    detail = engine.rotation("Jinx", stats, engine.dummy_target(1204, 51, 47), 8, 7)
    assert detail["nAutos"] == int(8 * expected_as)


def test_jinx_rocket_only_ttk_matches_infinity_edge_recordings(monkeypatch):
    name = "Jinx"
    formula = engine.FORMULAS[name]
    # The clips used rockets continuously. Keep Switcheroo and its attacks in
    # the normal sustained rotation and remove the spells the player skipped.
    monkeypatch.setitem(formula, "abilities", {"1": formula["abilities"]["1"]})
    monkeypatch.setitem(formula, "combo", [])
    runes = ["Lethal Tempo", "Brutal", "Coup de Grace", "Legend: Alacrity", "Bone Plating"]
    fizz = dict(engine.dummy_target(1204, 51, 47), sustainPerSec=fizz_regen_per_second(6))
    result = engine.duel(name, ["infinity-edge"], runes, fizz, 7)
    assert result is not None and result["ttk"] is not None
    assert {cast["slot"]: cast["casts"] for cast in result["casts"]} == {"1": 1}
    # The engine uses average crit damage. Individual clips vary with the crit rolls.
    assert 7.0 <= result["ttk"] <= 8.2


def test_yi_kills_on_the_recorded_double_strike_with_lethal_tempo(monkeypatch):
    name = "Master Yi"
    monkeypatch.setitem(engine.GUIDE_META, name, {**engine.GUIDE_META[name], "skillOrder": {"3": [1]}})
    monkeypatch.setitem(engine.FORMULAS[name], "combo", ["3", "auto", "auto", "auto", "auto"])
    items = ["blade-of-the-ruined-king"]
    # This clip predates the 7.3h melee item buff.
    monkeypatch.setitem(engine.ENGINE_FX[items[0]], "onHitPctCurrentHp", 8)
    secondary = ["Unshakeable", "Bone Plating", "Overgrowth", "Legend: Alacrity"]
    runes = ["Lethal Tempo", *secondary]
    stats = engine.resolve_stats(name, 1, items, runes)
    fizz = dict(engine.dummy_target(630, 30, 38), sustainPerSec=1.4)

    assert stats["lethalTempo"]["asPctPerStack"] == 6
    assert not any(buff.get("slot") == "4" for buff in stats["timedSteroids"])
    first = engine.rotation(name, stats, fizz, 0.25, 1)
    assert first["byType"]["true"] == pytest.approx(42, abs=0.5)
    assert first["byType"]["physical"] == pytest.approx(117, abs=0.5)
    with_tempo = engine.duel(name, items, runes, fizz, 1)
    without_tempo = engine.duel(name, items, secondary, fizz, 1)
    assert with_tempo["ttk"] == pytest.approx(2.84, abs=0.25)
    assert with_tempo["autos"] == 4
    assert with_tempo["byType"]["true"] == round(5 * first["byType"]["true"])
    assert with_tempo["ttk"] < without_tempo["ttk"]


def test_darius_five_stack_ultimate_matches_the_no_item_recording():
    name = "Darius"
    stats = engine.resolve_stats(name, 5, [],
                                 ["Conqueror", "Unshakeable", "Second Wind", "Perseverance", "Gathering Storm"])
    target = engine.dummy_target(10000, 100, 100)
    early = engine.rotation(name, dict(stats, comboOverride=["4"]), target, 3.5, 5)
    stacked = engine.rotation(name, dict(stats, comboOverride=["auto"] * 6 + ["4"]), target, 3.5, 5)
    assert stacked["bySlot"]["4"] == pytest.approx(404, abs=2)
    assert early["bySlot"]["4"] < stacked["bySlot"]["4"]
    assert stacked["byType"]["true"] == stacked["bySlot"]["4"]
    assert stacked["bySlot"]["P"] > 0


def test_vayne_silver_bolts_needs_three_hits_without_casting_w():
    stats = engine.resolve_stats("Vayne", 15, ["blade-of-the-ruined-king"], [])
    fizz = engine.dummy_target(2590, 104, 66)
    two = engine.rotation("Vayne", dict(stats, comboOverride=["auto", "auto"]), fizz, 0.91, 15)
    three = engine.rotation("Vayne", dict(stats, comboOverride=["auto", "auto", "3"]), fizz, 1.36, 15)
    assert two["byType"]["true"] == 0
    assert three["byType"]["true"] == pytest.approx(259)


def test_tibbers_counts_attacks_only_after_they_land(monkeypatch):
    formula = engine.FORMULAS["Annie"]
    monkeypatch.setitem(formula, "combo", ["4", "4"])
    stats = engine.resolve_stats("Annie", 8, [], [])
    target = engine.dummy_target(10000, 100, 100)
    before_first = engine.rotation("Annie", stats, target, 1, 8)
    first_hit = engine.rotation("Annie", stats, target, 1.25, 8)
    full = engine.rotation("Annie", stats, target, 20, 8)
    assert before_first["castLog"]["4"]["casts"] == 1
    assert before_first["bySlot"]["4"] == 65
    assert first_hit["bySlot"]["4"] - before_first["bySlot"]["4"] == 35
    # 65 summon damage and 35 pounce damage are separate from his 15 attacks.
    assert full["bySlot"]["4"] == 65 + 35 + 15 * 35


@pytest.mark.parametrize(("level", "items", "attacks", "observed_interval"), [
    (1, [], 14, 1.254),
    (9, ["bloodthirster"], 16, 1.110),
])
def test_garen_basic_attacks(level, items, attacks, observed_interval):
    garen = engine.resolve_stats("Garen", level, items, [])
    fizz = engine.champion_target("Fizz", level, [])
    assert garen is not None and fizz is not None
    interval = 1 / garen["as"]
    assert interval == pytest.approx(observed_interval, abs=0.01)

    physical_multiplier, _ = engine._mults(garen, fizz)
    damage = garen["ad"] * physical_multiplier
    hp_per_second = fizz_regen_per_second(level)

    # First hit at zero. Passive health regeneration continues between hits.
    for count, lethal in [(attacks - 1, False), (attacks, True)]:
        recovered = (count - 1) * interval * hp_per_second
        assert (count * damage >= fizz["hp"] + recovered) == lethal


@pytest.fixture
def annie_practice_target(monkeypatch):
    # The recording used Q1/W2. Patch just the practice setup and let the
    # normal engine calculate the casts and kill time.
    guide = engine.GUIDE_META["Annie"]
    monkeypatch.setitem(engine.GUIDE_META, "Annie", {**guide, "skillOrder": {"1": [1], "2": [2, 4]}})
    fizz = engine.champion_target("Fizz", 4, [])
    assert fizz is not None
    # The 7.3g recording used Fizz's original armor.
    return dict(fizz, armor=42, ccDepth=0, sustainPerSec=fizz_regen_per_second(4))


@pytest.fixture
def annie_against_static_fizz(annie_practice_target):
    def replay(items):
        duel = engine.duel("Annie", items, [], annie_practice_target, 4)
        assert duel is not None
        assert all(cast["slot"] != "4" for cast in duel["casts"])
        return duel

    return replay


@pytest.mark.parametrize(("items", "engine_window", "last_hit_s", "q_hits", "w_hits", "attacks"), [
    ([], 16, 16.045, 4, 3, 12),
    (["morellonomicon"], 11, 11.311, 4, 2, 8),
])
def test_annie_damage_is_lethal_on_the_recorded_final_spell(
        annie_practice_target, items, engine_window, last_hit_s, q_hits, w_hits, attacks):
    fizz = annie_practice_target
    stats = engine.resolve_stats("Annie", 4, items, [])
    # Use the engine for damage, and the footage for action counts and time.
    detail = engine.rotation("Annie", stats, fizz, engine_window, 4)
    damage_per_cast = {
        slot: damage / detail["castLog"][slot]["casts"]
        for slot, damage in detail["bySlot"].items()
    }

    damage_at_last_hit = (q_hits * damage_per_cast["1"] + w_hits * damage_per_cast["2"]
                          + attacks * detail["autoDmg"] / detail["nAutos"])
    expected_hp = fizz["hp"] + last_hit_s * fizz["sustainPerSec"] * (1 - stats["grievousWounds"])
    assert damage_at_last_hit - damage_per_cast["1"] < expected_hp <= damage_at_last_hit


def test_annie_no_items_matches_recorded_time(annie_against_static_fizz):
    duel = annie_against_static_fizz([])
    assert duel["ttkNoCc"] == pytest.approx(16.2, abs=0.25)
    assert duel["autos"] == 12
    assert {cast["slot"]: cast["casts"] for cast in duel["casts"]} == {"1": 4, "2": 3}


def test_annie_morellonomicon_matches_recorded_actions_and_time(annie_against_static_fizz):
    duel = annie_against_static_fizz(["morellonomicon"])
    assert duel["autos"] == 8
    assert {cast["slot"]: cast["casts"] for cast in duel["casts"]} == {"1": 4, "2": 2}
    # Death appears at 11.311 s of footage, with the opening W already landed
    # in the first frame. Allow half a second for the cutoff and cast timing.
    assert duel["ttkNoCc"] == pytest.approx(11.311, abs=0.5)
