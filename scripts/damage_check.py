"""What our engine says one hit should deal, for checking against the game.

    python scripts/damage_check.py Garen --target Darius
    python scripts/damage_check.py Garen --level 3 --items long-sword --target Darius --target-level 3

Prints, for the attacker at that level and build against that champion at
theirs: both sides' stats as the engine resolves them, a basic attack, and
every damage component of every ability at the rank you have at that level,
before and after the target's armor / magic resist. Compare the "hits for"
column with the damage number the game shows.

The per-hit math is base[rank] + every ratio x its stat, times the hit count,
times the mitigation multiplier: the same terms the rotation's comp_dmg uses
(web/fight_engine.rotation). The rotation also applies fight-level effects --
crit expectation, %-health assumptions (current health taken as 70%),
execute uptimes, AoE shares, damage amps from items and runes. Those are
listed per component as caveats instead of folded in, because a single hit in
the game has none of the averaging.

Test setup that keeps the comparison clean: a custom game or practice tool,
both champions at the stated level, no items unless listed, and a rune page
with no stat runes (or pass the runes with --runes so the engine adds them).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import web.fight_engine as fe  # noqa: E402

SLOTS = (("P", "Passive"), ("1", "Q"), ("2", "W"), ("3", "E"), ("4", "R"))


def default_ranks(level: int) -> dict[str, int]:
    """A plausible max-order at a level when the user does not give one:
    Q/W/E one point each first, then Q > W > E, R at 5/9/13 (Wild Rift)."""
    r_rank = sum(1 for lv in (5, 9, 13) if level >= lv)
    points = max(0, level - r_rank)
    ranks = {"1": 0, "2": 0, "3": 0}
    order = ["1", "2", "3"] + ["1"] * 3 + ["2"] * 3 + ["3"] * 3
    for slot in order[:points]:
        ranks[slot] = min(4, ranks[slot] + 1)
    return {**ranks, "4": r_rank, "P": 1}


def stat_value(stat: str, st: dict, target: dict) -> float:
    return {"ad": st["ad"], "bonusAd": st["bonusAd"], "ap": st["ap"],
            "targetMaxHp": target["hp"], "targetCurrentHp": target["hp"],
            "targetMissingHp": 0.0, "ownMaxHp": st["hp"],
            "ownBonusHp": st["bonusHp"], "armor": st["armor"], "mr": st["mr"],
            "bonusMs": st.get("bonusMs", 0.0)}.get(stat, 0.0)


CAVEAT_KEYS = {
    "critScale": "scales with crit", "critAdBonus": "adds crit-rate damage",
    "critMultiplier": "always crits", "missingHealthAmp": "more vs a wounded target",
    "lowHealthMultiplier": "execute below a threshold", "hitsByCrit": "hit count from crit",
    "gritScale": "Grit (Sett)", "minDamage": "has a minimum",
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("champion")
    ap.add_argument("--level", type=int, default=1)
    ap.add_argument("--items", default="", help="comma-separated item slugs")
    ap.add_argument("--runes", default="", help="comma-separated rune names")
    ap.add_argument("--ranks", default="", help="e.g. Q2,W1,E1,R0 (default: a usual max order)")
    ap.add_argument("--target", required=True)
    ap.add_argument("--target-level", type=int, default=None)
    ap.add_argument("--target-items", default="")
    a = ap.parse_args()

    name, target_name = a.champion, a.target
    items = [s for s in a.items.split(",") if s]
    runes = [s for s in a.runes.split(",") if s]
    tlevel = a.target_level or a.level
    st = fe.resolve_stats(name, a.level, items, runes)
    target = fe.champion_target(target_name, tlevel, [s for s in a.target_items.split(",") if s])
    if not st or not target:
        print("unknown champion")
        return 2
    phys_m, magic_m = fe._mults(st, target)
    ranks = default_ranks(a.level)
    for part in filter(None, a.ranks.upper().split(",")):
        slot = {"Q": "1", "W": "2", "E": "3", "R": "4"}[part[0]]
        ranks[slot] = int(part[1:])

    print(f"{name} level {a.level} {items or 'no items'} -> {target_name} level {tlevel}")
    print(f"  {name}: AD {st['ad']:.1f} (base {st['baseAd']:.1f} + bonus {st['bonusAd']:.1f}), "
          f"AP {st['ap']:.1f}, armor pen {st['flatPen']:.0f} flat / {st['pctPen']:.0%}, "
          f"magic pen {st['flatMagicPen']:.0f} flat / {st['pctMagicPen']:.0%}")
    print(f"  {target_name}: HP {target['hp']:.0f}, armor {target['armor']:.1f} "
          f"(physical x{phys_m:.3f}), MR {target['mr']:.1f} (magic x{magic_m:.3f})")
    print(f"  ranks: Q{ranks['1']} W{ranks['2']} E{ranks['3']} R{ranks['4']}\n")
    print(f"  {'what':44} {'raw':>7} {'hits for':>9}")
    print(f"  {'basic attack (no crit)':44} {st['ad']:7.1f} {st['ad'] * phys_m:9.1f}")
    print(f"  {'basic attack (crit)':44} {st['ad'] * st['critMult']:7.1f} "
          f"{st['ad'] * st['critMult'] * phys_m:9.1f}")

    abilities = (fe.FORMULAS.get(name) or {}).get("abilities") or {}
    for slot, key in SLOTS:
        ab = abilities.get(slot) or {}
        rank = ranks.get(slot, 0)
        if slot != "P" and rank == 0:
            continue
        idx = max(0, rank - 1)
        for comp in ab.get("damage") or []:
            if comp.get("dropped"):
                continue      # removed by a correction overlay; the engine skips it too
            base = fe._scale_val(comp.get("base"), idx, a.level) + fe._scale_val(comp.get("baseAdd"), idx, a.level)
            raw, terms = base, [f"{base:g}"]
            for r in comp.get("ratios") or []:
                pct = fe._scale_val(r.get("pct", 0), idx, a.level)
                v = pct / 100 * stat_value(r.get("stat"), st, target)
                raw += v
                terms.append(f"{pct:g}% {r.get('stat')}")
            hits = fe._rank_val(comp.get("hits", 1), idx) or 1
            m = {"physical": phys_m, "magic": magic_m, "true": 1.0}[comp["type"]]
            label = f"{key} {ab.get('name', '')}: {comp.get('name', '')}"[:44]
            per_hit = raw * m
            note = [CAVEAT_KEYS[k] for k in CAVEAT_KEYS if comp.get(k)]
            if comp.get("when") == "dot total":
                note.append(f"total over {comp.get('durationS')}s")
            if comp.get("when") == "per auto":
                note.append("added to a basic attack")
            if hits and hits != 1:
                note.append(f"x{hits:g} hits = {per_hit * hits:.0f}")
            print(f"  {label:44} {raw:7.1f} {per_hit:9.1f}  {comp['type']}"
                  f"  [{' + '.join(terms)}]" + (f"  ({'; '.join(note)})" if note else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
