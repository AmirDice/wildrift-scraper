"""Compare the Wild Rift client's ability tables with data/ability_formulas.json.

    python -m scripts.compare_game_abilities            # newest data/captures/game_abilities run

Reads <run>/abilities.json (scripts/extract_game_abilities.py). The game is
the reference (owner, 2026-12-07: the CN app and our data were each partly
wrong). For every table row of every Q/W/E/R it finds our nearest value:

  match         same numbers per rank
  statMismatch  a ratio whose numbers match ours but on a different stat
                (the game says Bonus AD, we scale on total AD, or the reverse)
  mismatch      our nearest value of the same kind differs
  gameOnly      a damage/ratio/cooldown row with nothing close on our side

Passives and the seven abilities with no table are text-only; they are
listed, not compared, until the text-view reader exists.

Writes data/reports/game_ability_compare_<run>.json and .md.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.compare_profiles import distance, norm, our_vectors, same  # noqa: E402

FORMULAS = ROOT / "data" / "ability_formulas.json"
REPORTS = ROOT / "data" / "reports"
SLOT_KEY = {"Q": "1", "W": "2", "E": "3", "R": "4"}


def classify(label: str) -> tuple[str, str | None]:
    """(kind, stat) for a game row label."""
    l = re.sub(r"\s", "", label).lower()
    pct = l.endswith("(%)")
    core = l.removesuffix("(%)")
    if core in ("cooldown", "rechargetime"):
        return "cooldown", None
    if core == "cost":
        return "cost", None
    if pct:
        if "target" in core or "hp%damage" in core or "percenthealthdamage" in core or "maxhealthdamage" in core or "currenthealth" in core:
            return "ratio", "targetMaxHp" if "current" not in core else "targetCurrentHp"
        if "bonusad" in core or "2ndbonusad" in core:
            return "ratio", "bonusAd"
        if core in ("ad", "adratio", "damageratio"):
            return "ratio", "ad"
        if core in ("ap", "apratio"):
            return "ratio", "ap"
        if "bonushp" in core:
            return "ratio", "ownBonusHp"
        if core in ("maxhpratio", "maximumhealth", "hp"):
            return "ratio", "ownMaxHp"
        if core in ("armorratio",):
            return "ratio", "armor"
        if core in ("mrratio",):
            return "ratio", "mr"
        return "other", None
    if "damage" in core or core in ("perhit", "hyperdamage"):
        return "damage", None
    if "shield" in core or "heal" in core:
        return "defensive", None
    return "other", None


def ours_kind(kind: str, label: str) -> str:
    if kind == "ratio":
        return "ratio"
    if kind == "cooldown":
        return "cooldown"
    if kind == "damage":
        return "damage"
    if "shield" in label or "heal" in label:
        return "defensive"
    return "other"


def ratio_stat(label: str) -> str | None:
    m = re.search(r" (\w+) ratio", label)
    return m.group(1) if m else None


def compare_row(game_label: str, values: list[float], pool) -> dict:
    kind, stat = classify(game_label)
    row = {"label": game_label, "kind": kind, "game": values}
    if kind == "cost":
        row["status"] = "skipped"
        return row
    cands = [(lab, v) for k, lab, v in pool if ours_kind(k, lab) == (kind if kind != "other" else ours_kind(k, lab))]
    if kind == "ratio":
        same_stat = [(lab, v) for lab, v in cands if ratio_stat(lab) == stat]
        hit = next(((lab, v) for lab, v in same_stat if same(values, v)), None)
        if hit:
            return {**row, "status": "match", "ours": hit[1], "oursLabel": hit[0]}
        other = next(((lab, v) for lab, v in cands if same(values, v)), None)
        if other:
            return {**row, "status": "statMismatch", "gameStat": stat, "oursStat": ratio_stat(other[0]), "ours": other[1], "oursLabel": other[0]}
        cands = same_stat or cands
    hit = next(((lab, v) for lab, v in cands if same(values, v)), None)
    if hit:
        return {**row, "status": "match", "ours": hit[1], "oursLabel": hit[0]}
    scored = [(distance(values, v), lab, v) for lab, v in cands]
    scored = [s for s in scored if s[0] is not None]
    if scored:
        d, lab, v = min(scored)
        if d <= 0.5:
            return {**row, "status": "mismatch", "ours": v, "oursLabel": lab, "distance": round(d, 3)}
    return {**row, "status": "gameOnly" if kind in ("damage", "ratio", "cooldown", "defensive") else "unpaired"}


def main() -> int:
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else max(p for p in (ROOT / "data/captures/game_abilities").glob("20*") if p.is_dir())
    game = json.loads((run / "abilities.json").read_text(encoding="utf-8"))
    # The formulas as the engine sees them: raw extraction plus every
    # correction overlay (cooldowns, formula_corrections, auto_replacement).
    import web.fight_engine as fe
    formulas = fe.FORMULAS
    by = {norm(k): k for k in formulas}
    report, totals = {"run": run.name, "champions": {}}, Counter()
    for folder, entry in sorted(game.items()):
        champ = entry.get("champion")
        fkey = by.get(norm(champ or ""))
        rows = []
        for form, abilities in entry.items():
            if not form.startswith("form"):
                continue
            for ab in abilities:
                if ab["slot"] == "P":
                    continue
                table = ab.get("table") or {}
                pool = our_vectors((formulas.get(fkey) or {}).get("abilities", {}).get(SLOT_KEY[ab["slot"]]))
                if not table.get("rows"):
                    rows.append({"form": form, "slot": ab["slot"], "ability": table.get("name"), "status": "textOnly"})
                    totals["textOnly"] += 1
                    continue
                for label, values in table["rows"].items():
                    if not values or any(v is None for v in values):
                        continue
                    r = compare_row(label, values, pool)
                    r.update({"form": form, "slot": ab["slot"], "ability": table.get("name")})
                    rows.append(r)
                    totals[r["status"]] += 1
        report["champions"][champ or folder] = {"formulaKey": fkey, "rows": rows}
    report["totals"] = dict(totals)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"game_ability_compare_{run.name}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    md = [f"# Game client ability tables vs ours ({run.name})", "",
          "The game is the reference. " + ", ".join(f"{k} {v}" for k, v in sorted(totals.items())), ""]
    for status in ("statMismatch", "mismatch", "gameOnly"):
        md += [f"## {status}", "", "| Champion | Ability | Row | Game | Ours | Our field |", "|---|---|---|---|---|---|"]
        for champ, e in report["champions"].items():
            for r in e["rows"]:
                if r["status"] == status:
                    g = " / ".join(f"{x:g}" for x in r["game"])
                    o = " / ".join(f"{x:g}" for x in r.get("ours") or [])
                    extra = f" ({r['gameStat']} in game, {r['oursStat']} ours)" if status == "statMismatch" else ""
                    md.append(f"| {champ} | {r['slot']} {r.get('ability') or ''} | {r['label']}{extra} | {g} | {o} | {r.get('oursLabel', '')} |")
        md.append("")
    (REPORTS / f"game_ability_compare_{run.name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(dict(totals))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
