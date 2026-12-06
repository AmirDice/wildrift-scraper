"""The base-stat growth curve and the 2026-12-06 profile-comparison fixes.

The curve: Wild Rift grows a stat by perLevel x (0.7 + 0.04 x l) per level
gained, measured on the CN app's level tables for 138 champions. Both engines
use it (web/fight_engine.level_steps, web-next/src/lib/stat-growth.ts) and
scripts/engine_parity keeps them equal.
"""
import json
from pathlib import Path

import pytest

from web.fight_engine import level_steps, resolve_stats

ROOT = Path(__file__).resolve().parents[1]

#: Share of level-15 growth reached at each level, measured on health in the
#: CN app's tables (data/reports/profile_compare_2026-12-06.json growthCurve).
MEASURED = {1: 0.0, 2: 0.0525, 3: 0.1083, 4: 0.1669, 5: 0.2285, 6: 0.2927,
            7: 0.3598, 8: 0.4297, 9: 0.5026, 10: 0.5784, 11: 0.657, 12: 0.7383,
            13: 0.8225, 14: 0.9096, 15: 1.0}


@pytest.mark.parametrize("level,share", MEASURED.items())
def test_curve_matches_the_measured_tables(level, share):
    assert abs(level_steps(level) / 14 - share) < 0.002


def test_level_15_is_unchanged_from_the_straight_line():
    # perLevel x 14 at level 15, so every stored lvl15 value still holds
    assert level_steps(15) == pytest.approx(14)
    assert level_steps(1) == 0


def test_graves_level_8_health_is_the_games_not_the_lines():
    # app: 1448. Straight line gave 630 + 136 x 7 = 1582.
    hp = resolve_stats("Graves", 8, [], [])["hp"]
    assert abs(hp - 1448) <= 3, hp


def _engine_formula(champion, slot):
    return json.loads((ROOT / "web-next/src/data/engine.json").read_text(encoding="utf-8"))[
        "formulas"][champion]["abilities"][slot]


def test_draven_q_has_the_7_3a_ratio():
    ratios = _engine_formula("Draven", "1")["damage"][0]["ratios"]
    assert ratios == [{"stat": "bonusAd", "pct": [90, 100, 110, 120]}]


def test_kaisa_r_shield_carries_its_ad_ratio():
    shield = _engine_formula("Kai'Sa", "4")["defensive"][0]
    assert {"stat": "ad", "pct": [80, 120, 160]} in shield["ratios"]
    assert {"stat": "ap", "pct": 100} in shield["ratios"]
