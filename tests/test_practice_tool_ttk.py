"""Garen and Annie vs. a stationary Fizz, recorded 6–7 December 2026."""

import pytest

from web import fight_engine as engine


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
    regen = engine.CHAMPS["Fizz"]["baseStats"]["hpRegen"]
    hp_per_second = (regen["base"] + regen["perLevel"] * engine.level_steps(level)) / 5

    # First hit at zero. Passive health regeneration continues between hits.
    for count, lethal in [(attacks - 1, False), (attacks, True)]:
        recovered = (count - 1) * interval * hp_per_second
        assert (count * damage >= fizz["hp"] + recovered) == lethal


@pytest.fixture
def annie_against_static_fizz(monkeypatch):
    # The recording used Q1/W2. Patch just the practice setup and let the
    # normal engine calculate the casts and kill time.
    guide = engine.GUIDE_META["Annie"]
    monkeypatch.setitem(engine.GUIDE_META, "Annie", {**guide, "skillOrder": {"1": [1], "2": [2, 4]}})
    fizz = engine.champion_target("Fizz", 4, [])
    assert fizz is not None

    def replay(items):
        duel = engine.duel("Annie", items, [], fizz, 4)
        assert duel is not None
        assert all(cast["slot"] != "4" for cast in duel["casts"])
        return duel

    return replay


def test_annie_no_items_matches_recorded_time(annie_against_static_fizz):
    duel = annie_against_static_fizz([])
    assert duel["ttkNoCc"] == pytest.approx(16.2, abs=0.25)
    assert duel["autos"] == 12
    assert next(cast["casts"] for cast in duel["casts"] if cast["slot"] == "2") == 3


def test_annie_morellonomicon_matches_recorded_actions(annie_against_static_fizz):
    duel = annie_against_static_fizz(["morellonomicon"])
    assert duel["autos"] == 8
    assert {cast["slot"]: cast["casts"] for cast in duel["casts"]} == {"1": 4, "2": 2}


@pytest.mark.xfail(raises=AssertionError, reason="The current no-item replay counts five Q casts. The game recording shows four.")
def test_annie_no_items_matches_recorded_q_casts(annie_against_static_fizz):
    duel = annie_against_static_fizz([])
    assert next(cast["casts"] for cast in duel["casts"] if cast["slot"] == "1") == 4


@pytest.mark.xfail(raises=AssertionError, reason="The current engine replays the Morellonomicon kill at 10.75 s, versus about 11.5 s in game.")
def test_annie_morellonomicon_matches_recorded_time(annie_against_static_fizz):
    assert annie_against_static_fizz(["morellonomicon"])["ttkNoCc"] == pytest.approx(11.5, abs=0.25)
