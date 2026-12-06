"""Write the CN app's base stats into data/champions_wr.json.

    python scripts/apply_app_base_stats.py [profiles_run_dir] [--dry-run]

Why: the app's 简介 tab shows every champion's stats at levels 1-15. On
2026-12-06 the owner checked Darius, Ezreal, Vayne and Malphite at level 15 in
the game: the app was closer than ours on every stat (AD, armor, MR, mana,
regen, move speed). All 22 values in data/champion_stat_overrides.json, some
of them in-game observations, also match the app. Our scraped values were
integer-rounded per-level growth (Graves AD 3/level, so 108 at 15 against the
game's 116) and in places simply stale.

What it writes, per stat the app shows:
  base     = the app's level-1 value
  lvl15    = the app's level-15 value
  perLevel = (lvl15 - base) / 14, unrounded

perLevel is the NOMINAL growth: the engines spread it over levels on the
game's curve (web/fight_engine.level_steps), which reproduces the app's whole
1-15 table from these two ends.

Left alone: attack speed (the app does not show it; 7.3 published it
separately), stats the app shows as 0 (energy champions read mana 0), and
champions with no capture. champion_stat_overrides.json still applies on top.

Every change is recorded in data/base_stats_from_cn_app.json (old and new), so
the provenance survives in the repo after the capture folders are archived.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "champions_wr.json"
RECORD = ROOT / "data" / "base_stats_from_cn_app.json"

#: app stat key -> our baseStats key
STATS = {"attackDamage": "ad", "health": "hp", "mana": "mana", "moveSpeed": "moveSpeed",
         "armor": "armor", "magicResist": "mr", "healthRegen": "hpRegen",
         "manaRegen": "manaRegen"}


def clean(x: float) -> float | int:
    x = round(x, 4)
    return int(x) if float(x).is_integer() else x


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    run = Path(args[0]) if args else max(
        p for p in (ROOT / "data/captures/profiles").glob("20*") if p.is_dir())
    app = {}
    for f in run.glob("*.json"):
        if f.name.startswith("_"):
            continue
        cap = json.loads(f.read_text(encoding="utf-8"))
        if len(cap.get("stats") or {}) >= 15:
            app[cap["champion"]] = cap["stats"]

    champions = json.loads(SOURCE.read_text(encoding="utf-8"))
    changes: dict[str, dict] = {}
    for champ in champions:
        stats = app.get(champ["name"])
        if not stats:
            continue
        bs = champ.setdefault("baseStats", {})
        for app_key, key in STATS.items():
            l1, l15 = stats["1"].get(app_key), stats["15"].get(app_key)
            if not l1 or not l15:
                continue          # not shown, or shown as 0 (energy champions)
            new = {"base": clean(l1), "perLevel": clean((l15 - l1) / 14), "lvl15": clean(l15)}
            old = bs.get(key)
            if old and all(abs(float(old.get(k, 0)) - float(new[k])) < 1e-6 for k in new):
                continue
            changes.setdefault(champ["name"], {})[key] = {"old": old, "new": new}
            bs[key] = {**(old or {}), **new}

    n = sum(len(v) for v in changes.values())
    print(f"{len(app)} champions captured, {len(changes)} changed, {n} stat rows")
    if dry:
        return 0
    SOURCE.write_text(json.dumps(champions, ensure_ascii=False, indent=2), encoding="utf-8")
    RECORD.write_text(json.dumps({
        "source": f"CN app 简介 level 1-15 stat tables, capture run {run.name}",
        "applied": date.today().isoformat(),
        "evidence": "Owner checked Darius, Ezreal, Vayne and Malphite at level 15 in game on "
                    "2026-12-06: the app was closer than our values on every stat. All 22 "
                    "champion_stat_overrides.json values match the app.",
        "changes": changes,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {SOURCE}\nwrote {RECORD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
