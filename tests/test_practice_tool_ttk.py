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
