"""Engine parity check: the Python fight engine and the TS port must resolve
identical stats for identical inputs, or the advisor argues from different
numbers than the site displays. Runs both sides over the battery in
scripts/engine_parity_battery.json and diffs field-by-field.

Usage:  python -m scripts.engine_parity
Add a case to the battery whenever an itemFx key gains an engine channel.
"""
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parent.parent

FIELDS = ["ap", "bonusAd", "hp", "bonusHp", "mana", "haste", "crit", "critMult",
          "onHitPhys", "onHitMagic", "onHitPctMaxHp", "onHitPctCurrentHp",
          "mrShred", "mrShredFlat", "spellbladeApPct", "spellbladeMagic",
          "cleaveFlat", "cleavePctBonusHp", "healShieldAmp", "shieldPctMaxHp", "apAmp",
          "armor", "mr", "dotPctMaxHp", "extraOnHitApplications", "as", "baseAs",
          # Penetration, vamp and tenacity. Added after the two engines were found
          # to disagree on every one of them with nothing here to catch it: the
          # item stat line and the extracted itemFx both carried the same effect,
          # Python applied both and the TS port applied neither (or, for
          # physicalPen, ignored the percent flag and charged 36% as 36 flat).
          "flatPen", "pctPen", "flatMagicPen", "pctMagicPen",
          "vamp", "lifestealPct", "omnivampPct", "tenacity",
          "dr", "giant", "execute", "armorShred",
          # Target-side, crowd-control and clone channels, all added at once
          # and all previously unreadable by either engine.
          "grievousWounds", "shieldCut", "basicAttackDr", "targetAsSlow",
          "ccRemoval", "stasisSec", "drMagic", "drPhys", "ehp",
          # The damage path itself, not only the stats feeding it.
          "rot8", "rot8Autos",
          # Internal rotation decisions. Equal totals can conceal opposite
          # mistakes (extra ability cast offset by missing proc damage), so the
          # contract compares the decisions that produced the total as well.
          "rot8Casts", "rot8UltCasts", "rot8Physical", "rot8Magic",
          "rot8True", "rot8SpellbladeProcs", "rot8FirstHitProcs",
          "rot8ProcHealing", "rot8ProcMaxHealthGain",
          # `bonusAd` was here and `ad` was not, so a base-stat divergence was
          # invisible: Kayn resolved 112 AD in one engine and 126 in the other.
          "ad", "baseAd", "baseAs",
          # The ally model, ported to TS after shipping Python-only.
          "runeAllyHealPerSec", "allyShield", "shield", "support",
          # Area damage, which the TS engine had no channel for at all.
          "rot8Bolts",
          # Champion ABILITY area damage in the 1v3, added when the targeting
          # rules stopped being Graves-only and started covering 119 champions.
          "rot8AbilityAoe",
          # THE FIGHT SURFACE, ported to Python on 2026-09-11 after living only
          # in TypeScript. duel/mutual_duel/score_vs_comp/champion_target are
          # what counter-mode ranking needs, and a port with nothing guarding it
          # would drift the same way the damage path silently did for as long as
          # Ashe's multiShot existed on one side only.
          "tgtHp", "tgtArmor", "tgtMr", "tgtBonusHp", "tgtSustain", "tgtShield",
          "tgtCcDepth", "tgtCcSeconds",
          "duelTtk", "duelDamage", "duelDps", "duelLockdown", "duelOverkill",
          "duelAutos", "duelPhys", "duelMagic",
          # Low-level duels (2026-12-06): ability ranks now follow the level,
          # and everything above ran at 15, where the old fixed ranks happened
          # to be right. Level 4 has no ultimate; level 8 has rank 1.
          "duelTtk4", "duelDamage4", "duelTtk8", "duelDamage8", "duelTtkNoCc",
          "compTtk", "compEhp", "compScore"]

# A plain stat block, so the two engines are compared on their own maths
# rather than on whatever championTarget currently returns.
PARITY_TARGET = {"hp": 2600, "armor": 90, "mr": 60, "bonusHp": 900}

# A FIXED opponent for the duel fields, so every battery case fights the same
# thing and a mismatch points at the attacker rather than at the target drifting.
# Enriched on purpose: sustain, shield and crowd control are exactly the
# channels the fight surface added, so a bare dummy would exercise none of them.
DUEL_FOE = {"label": "foe", "hp": 4100, "armor": 180, "mr": 70, "bonusHp": 1400,
            "sustainPerSec": 90.0, "shield": 1100.0, "ccDepth": 2,
            "ccSeconds": 1.5, "stasisSec": 0.0, "tenacity": 0.0,
            "basicAttackDr": 0.12, "asSlow": 0.15}
# The enemy carry for score_vs_comp, with a 60/40 physical split.
COMP_CARRY = {"name": "carry", "hp": 2900, "armor": 95, "mr": 60, "bonusHp": 950,
              "sustainPerSec": 40.0, "shield": 300.0, "ccDepth": 1,
              "ccSeconds": 1.5, "basicAttackDr": 0.0, "asSlow": 0.0,
              "stasisSec": 0.0}
#: ttk is None when the rotation never gets there; -1 travels through JSON.
NO_KILL = -1.0


def exhaustive_battery() -> list:
    """Every live item and every live rune, one at a time, across archetypes.

    The curated battery is a set of cases someone thought to write down, and
    that is exactly its weakness: Statikk Shiv's chain lightning existed only in
    the Python engine for as long as the channel had existed, and no case held a
    chain-lightning item, so parity stayed green across the whole gap. This
    sweep is the version that cannot miss one. It found three real divergences
    the 75-case battery never touched: the missing chain lightning, First
    Strike's timed amp reaching ability AoE in one engine only, and a cast count
    that differed because Python's `//` and JavaScript's `Math.floor(a / b)`
    are not the same operation on floats.

    Slow (a few hundred cases), so it is opt-in rather than the default.
    """
    from web.advisor import runemeta
    from web import fight_engine as fe
    items = json.loads((ROOT / "data" / "items.json").read_text("utf-8"))
    live = [i["slug"] for i in items
            if not i.get("removedIn") and (i.get("stats") or i.get("passives"))]
    runes = [r.get("name") if isinstance(r, dict) else r for r in runemeta.RUNES]
    cases = []
    for rune in filter(None, runes):
        # A ranged carry, a melee bruiser and a mage, each holding an item the
        # rune can actually key off.
        cases.append(["Caitlyn", ["infinity-edge"], [rune]])
        cases.append(["Darius", ["black-cleaver"], [rune]])
        cases.append(["Lux", ["rabadons-deathcap"], [rune]])
    cases += [["Caitlyn", [slug], []] for slug in live]
    cases += [["Darius", [slug], []] for slug in live]
    # Every champion exercises its formula, combo, form and champion-specific
    # branches. The former "exhaustive" sweep covered every item but only two
    # item carriers, which is how Rammus + Thornmail remained Python-only while
    # the suite stayed green.
    cases += [[champion, [], []] for champion in sorted(fe.CHAMPS)]
    # Intersections whose behavior cannot be proven by a bare champion or a
    # generic item carrier.
    cases += [
        ["Rammus", ["thornmail"], []],
        ["Jax", ["titanic-hydra", "hullbreaker"], []],
    ]
    # Keep the generated battery stable and avoid repeating curated overlaps.
    seen = set()
    unique = []
    for champion, item_slugs, rune_names in cases:
        key = (champion, tuple(item_slugs), tuple(rune_names))
        if key not in seen:
            unique.append([champion, item_slugs, rune_names])
            seen.add(key)
    return unique


def main() -> int:
    import web.fight_engine as fe
    exhaustive = "--exhaustive" in sys.argv
    battery = json.loads(
        (ROOT / "scripts" / "engine_parity_battery.json").read_text("utf-8"))
    if exhaustive:
        battery = exhaustive_battery()
        print(f"exhaustive sweep: {len(battery)} cases", file=sys.stderr)
    py = {}
    for champ, items, runes in battery:
        st = fe.resolve_stats(champ, 15, items, runes)
        pen = 1.0
        for factor in st.get("pctPenFactors") or []:
            pen *= 1 - factor
        # ROTATION DAMAGE, not just resolved stats. The harness diffed only
        # resolve_stats, so the entire damage path was unguarded in both
        # directions: Ashe's multiShot was modelled here and missing from the
        # TS port for as long as the mechanic has existed, worth 6% of her
        # output over an 8s window, and parity was green the whole time.
        # A fixed dummy target keeps this a pure engine comparison.
        rot = fe.rotation(champ, st, dict(PARITY_TARGET), 8.0, 15)
        # The multi-target axis is 30% of the tournament objective and had
        # nothing here comparing it, which is how one engine could credit a
        # kit's area damage while the other scored it at zero. Two secondaries
        # is the scenario's own cap.
        rot3 = fe.rotation(champ, st, dict(PARITY_TARGET), 8.0, 15,
                           secondary_targets=2)
        _sh = (st["shield"] + st["shieldPctBonusHp"] * st["bonusHp"]
               + st["shieldPctMaxHp"] * st["hp"]) * (1 + st["healShieldAmp"])
        _dr = st["dr"] if st["dr"] < 1 else 0.99
        st = dict(st, ehp=round((st["hp"] + _sh) / fe._mixed_taken(st) / (1 - _dr), 2),
                  support=round(fe.support_value(champ, items, runes, 15), 2),
                  pctPen=1 - pen,
                  rot8=round(float(rot["total"]), 2),
                  rot8Casts=sum(float(row.get("casts", 0) or 0)
                                for row in (rot.get("castLog") or {}).values()),
                  rot8UltCasts=float(((rot.get("castLog") or {}).get("4") or {})
                                     .get("casts", 0) or 0),
                  rot8Physical=float((rot.get("byType") or {}).get("physical", 0)),
                  rot8Magic=float((rot.get("byType") or {}).get("magic", 0)),
                  rot8True=float((rot.get("byType") or {}).get("true", 0)),
                  rot8SpellbladeProcs=float(rot.get("spellbladeProcs", 0) or 0),
                  rot8FirstHitProcs=float(rot.get("firstHitProcs", 0) or 0),
                  rot8ProcHealing=float(rot.get("procHealing", 0) or 0),
                  rot8ProcMaxHealthGain=float(rot.get("procMaxHealthGain", 0) or 0),
                  rot8Bolts=round(float(rot.get("boltDmg", 0.0)), 2),
                  rot8Autos=round(float(rot.get("autoDmg", 0.0)), 2),
                  rot8AbilityAoe=round(float(rot3.get("abilityAoeDmg", 0.0)), 2))
        # ---- the fight surface ------------------------------------------
        tgt = fe.champion_target(champ, 15, items, runes) or {}
        d = fe.duel(champ, items, runes, dict(DUEL_FOE), 15) or {}
        comp = fe.score_vs_comp(champ, items, runes, dict(COMP_CARRY), 0.6, 0.4, 15)
        d4 = fe.duel(champ, items, runes, dict(DUEL_FOE), 4) or {}
        d8 = fe.duel(champ, items, runes, dict(DUEL_FOE), 8) or {}
        st = dict(
            st,
            tgtHp=tgt.get("hp", 0), tgtArmor=tgt.get("armor", 0),
            tgtMr=tgt.get("mr", 0), tgtBonusHp=tgt.get("bonusHp", 0),
            tgtSustain=round(float(tgt.get("sustainPerSec", 0)), 2),
            tgtShield=round(float(tgt.get("shield", 0)), 2),
            tgtCcDepth=tgt.get("ccDepth", 0), tgtCcSeconds=tgt.get("ccSeconds", 0),
            duelTtk=NO_KILL if d.get("ttk") is None else d["ttk"],
            duelTtkNoCc=NO_KILL if d.get("ttkNoCc") is None else d["ttkNoCc"],
            duelDamage=d.get("damage", 0), duelDps=d.get("dps", 0),
            duelLockdown=d.get("lockdown", 0), duelOverkill=d.get("overkill", 0),
            duelAutos=d.get("autos", 0),
            duelPhys=(d.get("byType") or {}).get("physical", 0),
            duelMagic=(d.get("byType") or {}).get("magic", 0),
            duelTtk4=NO_KILL if d4.get("ttk") is None else d4["ttk"],
            duelDamage4=d4.get("damage", 0),
            duelTtk8=NO_KILL if d8.get("ttk") is None else d8["ttk"],
            duelDamage8=d8.get("damage", 0),
            compTtk=NO_KILL if comp.get("ttkCarry") is None else comp["ttkCarry"],
            compEhp=comp.get("ehpVsComp", 0), compScore=comp.get("score", 0),
        )
        key = f"{champ}|{'+'.join(items)}|{'+'.join(runes)}"
        py[key] = {f: round(float(st.get(f, 0)), 4) for f in FIELDS}

    ts_out = ROOT / "scratch_ts_stats.json"
    # See tests/test_engine_model.py: shell=True with a LIST is platform
    # specific and silently runs a bare `npx` on POSIX.
    env = dict(os.environ)
    if exhaustive:
        sweep = ROOT / "scripts" / "_battery_sweep.json"
        sweep.write_text(json.dumps(battery, indent=1, ensure_ascii=False),
                         encoding="utf-8")
        env["PARITY_BATTERY"] = str(sweep)
    subprocess.run([shutil.which("npx") or "npx", "tsx", "scripts/engine_parity.ts"],
                   cwd=ROOT / "web-next", check=True, env=env)
    ts = json.loads(ts_out.read_text("utf-8"))

    #: fields both engines round to whole numbers (duel(): Math.round / _js_round)
    WHOLE_NUMBER_FIELDS = {"duelDamage", "duelDps", "duelOverkill", "duelDamage4", "duelDamage8"}
    mismatches = 0
    for key, a in py.items():
        b = ts.get(key, {})
        for f, va in a.items():
            vb = b.get(f, 0)
            tol = max(0.01, abs(va) * 0.005)
            if f in WHOLE_NUMBER_FIELDS:
                # Rounded to an integer by both engines. A sum that lands on
                # x.5 rounds either way depending on float accumulation order:
                # Aatrox's duel dps is 150.49999999999997 in Python and 150.5
                # in JS (2026-12-06). One unit is that knife edge, not logic.
                tol = max(tol, 1.0)
            if abs(va - vb) > tol:
                print(f"MISMATCH {key} .{f}: py={va} ts={vb}")
                mismatches += 1
    ts_out.unlink(missing_ok=True)
    print(f"parity: {len(py)} cases, {mismatches} mismatches")
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
