"""Time-to-kill predictions to check against the game.

    python scripts/ttk_check.py autos Garen --level 1 --target Ashe
    python scripts/ttk_check.py duel  Annie --level 9 --items morellonomicon --target Ashe

autos: basic attacks only, nothing else. Prints the attack speed the engine
resolves (base ratio x the 7.3 per-level curve x items), the damage of one
attack after armor, how many attacks kill, and how long that takes with the
first attack at 0 s. Tests attack speed and the attack-count arithmetic with
no ability or cooldown modelling in the way. Count the attacks in the game:
that number is exact, the time is a stopwatch reading.

duel: the engine's own duel (web/fight_engine.duel), which is what Build
Studio's numbers come from: the champion's combo, then abilities on cooldown
with attacks woven between, against a stationary target. Prints the time to
kill and what it spent. Reproduce in the game by casting each ability the
moment it is up and attacking in between.

Both use the target's level and items as given, at full health, and the
target's natural health regeneration is reported so a close call can be
judged (the engine's target has no out-of-combat regen).
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import web.fight_engine as fe  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("autos", "duel"))
    ap.add_argument("champion")
    ap.add_argument("--level", type=int, default=1)
    ap.add_argument("--items", default="")
    ap.add_argument("--runes", default="")
    ap.add_argument("--target", required=True)
    ap.add_argument("--target-level", type=int, default=None)
    ap.add_argument("--target-items", default="")
    a = ap.parse_args()
    items = [s for s in a.items.split(",") if s]
    runes = [s for s in a.runes.split(",") if s]
    tlevel = a.target_level or a.level
    target = fe.champion_target(a.target, tlevel, [s for s in a.target_items.split(",") if s])
    st = fe.resolve_stats(a.champion, a.level, items, runes)
    if not st or not target:
        print("unknown champion")
        return 2
    rg = (fe.CHAMPS.get(a.target) or {}).get("baseStats", {}).get("hpRegen") or {}
    regen5 = (rg.get("base", 0) + rg.get("perLevel", 0) * fe.level_steps(tlevel))  # per 5 s, no items

    print(f"{a.champion} level {a.level} {items or 'no items'} vs {a.target} level {tlevel}")
    print(f"  {a.target}: {target['hp']:.0f} HP, {target['armor']:.0f} armor, {target['mr']:.0f} MR, "
          f"regen {regen5:.1f} HP per 5 s")

    if a.mode == "autos":
        phys_m, _ = fe._mults(st, target)
        hit = st["ad"] * phys_m
        n = math.ceil(target["hp"] / hit)
        t = (n - 1) / st["as"]
        regen = regen5 / 5 * t
        n_regen = math.ceil((target["hp"] + regen) / hit)
        print(f"  attack speed {st['as']:.3f} per second ({1 / st['as']:.2f} s between attacks)")
        print(f"  one attack: {st['ad']:.1f} AD -> {hit:.1f} after armor")
        print(f"  attacks to kill: {n}   time: {t:.2f} s (first attack at 0 s)")
        if n_regen != n:
            print(f"  with her regen over that time ({regen:.0f} HP): {n_regen} attacks")
        if st.get("crit"):
            print(f"  NOTE: {st['crit']:.0%} crit chance in this build; crits make the count random")
        return 0

    d = fe.duel(a.champion, items, runes, target, a.level) or {}
    print(f"  combo the engine opens with: {' > '.join(d.get('combo') or [])}")
    ttk = d.get("ttk")
    print(f"  time to kill: {'no kill within 20 s' if ttk is None else f'{ttk:.2f} s'}")
    print(f"  damage {d.get('damage')} (physical {d['byType']['physical']}, magic {d['byType']['magic']}, "
          f"true {d['byType']['true']}), attacks {d.get('autos')}, overkill {d.get('overkill')}")
    if st.get("crit"):
        print(f"  NOTE: {st['crit']:.0%} crit chance: the engine uses the average, a real fight varies")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
