"""Check our ratio STATS against the colours in the game's ability text.

    python -m scripts.compare_game_text           # newest data/captures/game_abilities run

The tooltip text shows each ratio once, at rank 1, coloured by the stat it
scales on (orange AD, purple AP, green health, blue mana, yellow armor or
attack speed; scripts/extract_game_abilities.hue_stat). For every coloured
percentage this finds our ratios on the same ability:

  match         a ratio of ours with that number at rank 1, on a compatible stat
  statConflict  that number exists, but on an incompatible stat (AP in game, AD ours)
  missing       no ratio of ours on that ability has that number at rank 1

It also settles the table rows labelled only "HP% Damage" by the ability's
wording: "current", "missing" or "maximum" Health.

Writes data/reports/game_text_compare_<run>.json and .md.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SLOT_KEY = {"P": "P", "Q": "1", "W": "2", "E": "3", "R": "4"}
COMPATIBLE = {
    "ad": {"ad", "bonusAd"},
    "ap": {"ap"},
    "hp": {"ownMaxHp", "ownBonusHp", "targetMaxHp", "targetCurrentHp", "targetMissingHp", "hp", "bonusHp"},
    "mana": {"mana", "maxMana", "bonusMana", "mr", "bonusMr"},          # captures before the relabel
    "magicManaOrMr": {"mana", "maxMana", "bonusMana", "mr", "bonusMr"},
    "armorOrAs": {"armor", "bonusArmor", "attackSpeed", "bonusAs", "mr", "bonusMr"},
}


def rank1(p) -> float | None:
    if isinstance(p, (int, float)):
        return float(p)
    if isinstance(p, list) and p and isinstance(p[0], (int, float)):
        return float(p[0])
    if isinstance(p, dict) and "lvlRange" in p:
        return float(p["lvlRange"][0])
    return None


def our_ratios(ability: dict) -> list[tuple[str, float, str]]:
    out = []
    for comp in ability.get("damage") or []:
        for r in comp.get("ratios") or []:
            v = rank1(r.get("pct"))
            if v is not None:
                out.append((r.get("stat"), v, f"damage '{comp.get('name')}'"))
    for group in ("defensive", "steroids"):
        for e in ability.get(group) or []:
            for r in e.get("ratios") or []:
                v = rank1(r.get("pct"))
                if v is not None:
                    out.append((r.get("stat"), v, f"{group} {e.get('kind') or e.get('stat')}"))
    return out


def health_kind(lines: list[str]) -> str | None:
    text = " ".join(lines).lower().replace(" ", "")
    for word, kind in (("missinghealth", "targetMissingHp"), ("currenthealth", "targetCurrentHp"),
                       ("maximumhealth", "targetMaxHp"), ("maxhealth", "targetMaxHp")):
        if word in text:
            return kind
    return None


def main() -> int:
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else max(p for p in (ROOT / "data/captures/game_abilities").glob("20*") if p.is_dir())
    game = json.loads((run / "abilities.json").read_text(encoding="utf-8"))
    import web.fight_engine as fe
    from scripts.compare_profiles import norm
    by = {norm(k): k for k in fe.FORMULAS}
    rows, totals = [], Counter()
    for folder, entry in sorted(game.items()):
        champ = entry.get("champion")
        fkey = by.get(norm(champ or ""))
        if not fkey:
            continue
        for form, abilities in entry.items():
            if not form.startswith("form"):
                continue
            for ab in abilities:
                ability = (fe.FORMULAS[fkey].get("abilities") or {}).get(SLOT_KEY[ab["slot"]]) or {}
                ours = our_ratios(ability)
                text = ab.get("text") or {}
                lines = text.get("lines") or []
                for line in text.get("rich") or []:
                    for sp in line["spans"]:
                        if "%" not in sp["text"] or sp["stat"] not in COMPATIBLE:
                            continue
                        m = re.search(r"(\d+(?:\.\d+)?)\s*%", sp["text"])
                        if not m:
                            continue
                        v = float(m.group(1))
                        same_num = [o for o in ours if abs(o[1] - v) < 0.01]
                        ok = [o for o in same_num if o[0] in COMPATIBLE[sp["stat"]]]
                        # A percentage of SOMEONE'S HEALTH, or of damage dealt, inside a
                        # coloured damage sentence takes that sentence's colour (cyan
                        # "magic damage", orange "physical damage"), not a stat colour.
                        flat = line["text"].lower().replace(" ", "")
                        if not ok and ("health" in flat or "damage" in flat):
                            ok = [o for o in same_num if "Hp" in o[0] or o[0] in ("damageDealt", "ownMissingHp", "hp", "bonusHp")]
                        status = "match" if ok else "statConflict" if same_num else "missing"
                        totals[status] += 1
                        rows.append({"champion": champ, "form": form, "slot": ab["slot"], "status": status,
                                     "gamePct": v, "gameStat": sp["stat"], "line": line["text"][:160],
                                     "ours": [f"{s} {p:g}% ({w})" for s, p, w in (same_num or ours)][:4]})
                # The vague table rows ("HP% Damage"): which health, by the wording.
                for label in (ab.get("table") or {}).get("rows") or {}:
                    if re.search(r"hp%|percent ?health|hp ?%", label.replace(" ", "").lower()):
                        kind = health_kind(lines)
                        rows.append({"champion": champ, "form": form, "slot": ab["slot"], "status": "healthWording",
                                     "label": label, "gameHealth": kind, "lineHint": next((l for l in lines if "ealth" in l), "")[:160]})
                        totals["healthWording"] += 1
    out = {"run": run.name, "totals": dict(totals), "rows": rows}
    rep = ROOT / "data" / "reports"
    (rep / f"game_text_compare_{run.name}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    md = [f"# Game ability text colours vs our ratio stats ({run.name})", "", ", ".join(f"{k} {v}" for k, v in sorted(totals.items())), ""]
    for status in ("statConflict", "missing", "healthWording"):
        md += [f"## {status}", ""]
        for r in rows:
            if r["status"] != status:
                continue
            if status == "healthWording":
                md.append(f"- **{r['champion']}** {r['slot']} `{r['label']}`: {r['gameHealth'] or 'unclear'} ({r['lineHint']})")
            else:
                md.append(f"- **{r['champion']}** {r['slot']}: game {r['gamePct']:g}% {r['gameStat']}; ours: {', '.join(r['ours']) or 'no ratios'}. _{r['line']}_")
        md.append("")
    (rep / f"game_text_compare_{run.name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(dict(totals))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
