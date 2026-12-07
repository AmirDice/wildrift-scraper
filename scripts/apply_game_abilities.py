"""Write the game client's ability values into the correction overlays.

Reads data/reports/game_ability_compare_<run>.json (scripts/compare_game_abilities.py)
and applies only the unambiguous groups (owner, 2026-12-07: the game wins):

  cooldowns       every "Cooldown" row that differs -> data/ability_cooldown_corrections.json
  damage bases    a damage row paired with one of our components closely
                  (mean relative distance <= 0.35, same number of ranks)
                  -> data/formula_corrections.json components[name].base
  ratios          same stat, different numbers -> that stat's pct in the component
  stat fixes      bonus AD in the game where we scale on total AD (and the
                  numbers match) -> the ratio's stat

Left for review: rows whose game label is ambiguous ("HP% Damage": current
or missing health?), shields/heals, game-only rows, and the second form of
champions whose two forms share one slot (Nidalee, Rek'Sai).

Idempotent; existing overlay entries are merged into, never replaced.

    python -m scripts.apply_game_abilities          # newest report
    python -m scripts.apply_game_abilities --dry
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SOURCE = "Wild Rift client ability table, captured 2026-12-07 (scripts/walk_game_abilities.py)"
SLOT_KEY = {"Q": "1", "W": "2", "E": "3", "R": "4"}
CD = ROOT / "data" / "ability_cooldown_corrections.json"
FC = ROOT / "data" / "formula_corrections.json"


def comp_name(label: str) -> str | None:
    m = re.match(r"damage '(.+)' ", label or "")
    return m.group(1) if m else None


def main() -> int:
    dry = "--dry" in sys.argv
    reports = sorted((ROOT / "data" / "reports").glob("game_ability_compare_*.json"))
    report = json.loads(reports[-1].read_text(encoding="utf-8"))
    import web.fight_engine as fe
    formulas = fe.FORMULAS
    cd = json.loads(CD.read_text(encoding="utf-8"))
    fc = json.loads(FC.read_text(encoding="utf-8"))
    cd_ch, fc_ch = cd.setdefault("champions", {}), fc.setdefault("champions", {})
    counts = {"cooldowns": 0, "bases": 0, "ratios": 0, "stats": 0, "skipped": 0}
    log = []
    claimed: set = set()

    for champ, entry in report["champions"].items():
        fkey = entry.get("formulaKey")
        if not fkey:
            continue
        for r in entry["rows"]:
            if r.get("form") != "form0" or r["status"] not in ("mismatch", "statMismatch"):
                continue
            slot = SLOT_KEY.get(r["slot"])
            label = re.sub(r"\s", "", r["label"]).lower()
            ability = (formulas.get(fkey) or {}).get("abilities", {}).get(slot) or {}
            game = r["game"]

            # Kayn's game page shows his default form; our Kayn record is the
            # Shadow Assassin form, whose cooldowns the owner verified per form
            # in the game on 2026-07-29. Those stay.
            if r["kind"] == "cooldown" and label == "cooldown" and fkey.startswith("Kayn"):
                continue
            if r["kind"] == "cooldown" and label == "cooldown":
                e = cd_ch.setdefault(fkey, {}).setdefault("abilities", {}).setdefault(slot, {})
                if e.get("cooldowns") != game:
                    e.setdefault("_was", ability.get("cooldowns"))
                    e["cooldowns"] = game
                    e["_source"] = SOURCE
                    counts["cooldowns"] += 1
                    log.append(f"cooldown {fkey} {r['slot']}: {r.get('ours')} -> {game}")
                continue

            name = comp_name(r.get("oursLabel", ""))
            comp = next((c for c in ability.get("damage") or [] if c.get("name") == name), None)
            if not comp:
                counts["skipped"] += 1
                continue
            fc_ch.setdefault(fkey, {}).setdefault("reason", "Values from the Wild Rift client's ability table (scripts/apply_game_abilities.py, 2026-12-07): the game is the reference.")
            fix = fc_ch.setdefault(fkey, {}).setdefault("abilities", {}).setdefault(slot, {}) \
                       .setdefault("components", {}).setdefault(name, {})

            if r["kind"] == "damage" and r["status"] == "mismatch":
                ours = r.get("ours") or []
                key = (fkey, slot, name)
                # Two game rows on one component (Tristana E): ambiguous, review.
                if key in claimed:
                    fix.pop("base", None)
                    log.append(f"SKIP base {fkey} {r['slot']} '{name}': two game rows pair with it")
                    counts["skipped"] += 1
                    continue
                claimed.add(key)
                # "1,200" once read as 1.2: a value collapsing by 10x is an OCR slip.
                collapsed = any(o and g < o / 10 for g, o in zip(game, ours))
                if len(ours) == len(game) and r.get("distance", 1) <= 0.35 and not collapsed:
                    fix["base"] = game
                    fix["_source"] = SOURCE
                    counts["bases"] += 1
                    log.append(f"base {fkey} {r['slot']} '{name}': {ours} -> {game}")
                else:
                    counts["skipped"] += 1
                continue

            if r["kind"] == "ratio":
                ratios = copy.deepcopy(fix.get("ratios") or comp.get("ratios") or [])
                if r["status"] == "statMismatch":
                    if not (r.get("gameStat") == "bonusAd" and r.get("oursStat") == "ad"):
                        counts["skipped"] += 1          # vague HP% labels: review first
                        continue
                    for ratio in ratios:
                        if ratio.get("stat") == "ad":
                            ratio["stat"] = "bonusAd"
                    counts["stats"] += 1
                    log.append(f"stat {fkey} {r['slot']} '{name}': ad -> bonusAd")
                else:
                    stat = re.search(r" (\w+) ratio", r.get("oursLabel", ""))
                    stat = stat.group(1) if stat else None
                    hit = [x for x in ratios if x.get("stat") == stat]
                    if len(hit) != 1 or len(r.get("ours") or []) != len(game):
                        counts["skipped"] += 1
                        continue
                    hit[0]["pct"] = game
                    counts["ratios"] += 1
                    log.append(f"ratio {fkey} {r['slot']} '{name}' {stat}: {r.get('ours')} -> {game}")
                fix["ratios"] = ratios
                fix["_source"] = SOURCE
                continue
            counts["skipped"] += 1

    # Drop empty component fixes left by skipped rows.
    for champ in list(fc_ch):
        for slot, patch in list((fc_ch[champ].get("abilities") or {}).items()):
            comps = patch.get("components") or {}
            for n in [n for n, f in comps.items() if not f]:
                del comps[n]
            if "components" in patch and not comps:
                del patch["components"]
            if not patch:
                del fc_ch[champ]["abilities"][slot]
        if fc_ch[champ].get("abilities") == {}:
            del fc_ch[champ]["abilities"]
        if not fc_ch[champ]:
            del fc_ch[champ]

    print("\n".join(log))
    print(counts)
    if not dry:
        CD.write_text(json.dumps(cd, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        FC.write_text(json.dumps(fc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
