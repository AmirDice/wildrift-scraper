"""Compare the CN app's own champion numbers against ours.

    python scripts/compare_profiles.py [profiles_run_dir]

Inputs:
  data/captures/profiles/<run>/<slug>.json   the 简介 capture (walk_profiles.py)
  data/ability_formulas.json                 our modelled abilities
  web-next/src/data/champion_details.json    our base stats + tooltip text

Writes data/reports/profile_compare_<run>.json (every line, for tooling) and
data/reports/profile_compare_<run>.md (what a person reads).

Abilities are matched BY NUMBERS, not by label: the app uses ~170 distinct
rank-line labels ("二段额外攻击系数", "没骨火丨基础伤害"), so translating them
would be a dictionary that is always one champion behind. Instead every rank
line is looked for among the number lists our formula holds for that slot
(cooldowns, damage bases, per-rank ratios, steroid/defensive values). The
label only narrows where to look: cd -> cooldowns, 系数 -> ratios, 伤害 ->
damage bases, anything else -> all of them.

Statuses per line:
  match      the same numbers are in our formula
  textOnly   not modelled, but our tooltip text has the same numbers
  mismatch   not found; the nearest list of the same kind is reported beside
             it. "Nearest" is a candidate, not proof they describe the same
             thing: read the pair before acting on it
  unmatched  nothing of that kind and length in our formula
  skipped    a line we never model (MP / Resource costs)

Base stats: the app's value at each level 1-15 against base + perLevel*(L-1).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORMULAS = ROOT / "data" / "ability_formulas.json"
DETAILS = ROOT / "web-next" / "src" / "data" / "champion_details.json"
REPORTS = ROOT / "data" / "reports"

SLOTS = ("P", "1", "2", "3", "4")
SLOT_NAMES = ("Passive", "Q", "W", "E", "R")
SKIP_KEYS = {"MP", "Resource", "None", "怒气回复"}

#: app stat key -> champion_details baseStats key
STAT_MAP = {"attackDamage": "ad", "health": "hp", "mana": "mana",
            "moveSpeed": "moveSpeed", "armor": "armor", "magicResist": "mr",
            "healthRegen": "hpRegen", "manaRegen": "manaRegen"}

SEQ = re.compile(r"\d+(?:\.\d+)?%?(?:\s*/\s*\d+(?:\.\d+)?%?)+")


def norm(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower().replace("&amp;", "").replace("amp", ""))


def nums(v) -> list[float] | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return [float(v)]
    if isinstance(v, list) and v and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v):
        return [float(x) for x in v]
    return None


def same(a: list[float], b: list[float]) -> bool:
    """Equal per rank, or one side a constant the other repeats. A single
    app number against our per-rank list is the app showing rank 1 only
    (Cho'Gath Q "基础伤害:80"), so it matches our first rank."""
    if len(a) == 1 and len(b) > 1 and len(set(b)) > 1:
        return abs(a[0] - b[0]) <= 0.01 * max(1.0, abs(a[0]))
    if len(b) == 1 and len(a) > 1:
        a, b = b, a
    if len(a) == 1 and len(b) > 1:
        return all(abs(x - a[0]) <= 0.01 * max(1.0, abs(x)) for x in b)
    return len(a) == len(b) and all(abs(x - y) <= 0.01 * max(1.0, abs(x)) for x, y in zip(a, b))


def distance(a: list[float], b: list[float]) -> float | None:
    if len(b) == 1:
        b = b * len(a)
    if len(a) == 1:
        a = a * len(b)
    if len(a) != len(b):
        return None
    return sum(abs(x - y) / max(1.0, abs(x), abs(y)) for x, y in zip(a, b)) / len(a)


def our_vectors(ability: dict | None) -> list[tuple[str, str, list[float]]]:
    """(kind, label, numbers) for every number list in one formula ability."""
    out: list[tuple[str, str, list[float]]] = []
    if not ability:
        return out
    cd = nums(ability.get("cooldowns"))
    if cd:
        out.append(("cooldown", "cooldowns", cd))
    for d in ability.get("damage") or []:
        name = d.get("name") or "damage"
        base = nums(d.get("base"))
        if base and any(base):
            out.append(("damage", f"damage '{name}' base", base))
        ratios = d.get("ratios") or []
        stats = {r.get("stat") for r in ratios}
        n = len(base or [])
        if len(ratios) > 1 and len(stats) == 1 and len(ratios) == n:
            # the per-rank shape: one entry per rank (Graves Q detonation)
            out.append(("ratio", f"damage '{name}' {ratios[0].get('stat')} ratio by rank",
                        [float(r.get("pct", 0)) for r in ratios]))
        else:
            for r in ratios:
                p = nums(r.get("pct"))
                if p:
                    out.append(("ratio", f"damage '{name}' {r.get('stat')} ratio", p))
    for group in ("steroids", "defensive"):
        for e in ability.get(group) or []:
            label = e.get("stat") or e.get("kind") or e.get("type") or group
            for field, value in e.items():
                v = nums(value)
                if v and field not in ("duration",):
                    out.append(("other", f"{group[:-1]} {label}.{field}", v))
                elif v:
                    out.append(("other", f"{group[:-1]} {label}.duration", v))
                if isinstance(value, list) and value and isinstance(value[0], dict):
                    for r in value:
                        p = nums(r.get("pct"))
                        if p:
                            out.append(("ratio", f"{group[:-1]} {label} {r.get('stat')} ratio", p))
    return out


def text_vectors(text: str) -> list[list[float]]:
    out = []
    for m in SEQ.finditer(text or ""):
        out.append([float(x.strip().rstrip("%")) for x in m.group(0).split("/")])
    return out


HISTORY = ROOT / "web-next" / "src" / "data" / "champion_change_history.json"
_NUMSEQ = r"\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)*"
ARROW = re.compile(rf"({_NUMSEQ})\s*[a-z%]*\s*(?:→|->)\s*({_NUMSEQ})", re.I)


def history_pairs(entries: list) -> list[tuple[str, list[float], list[float]]]:
    """(patch, before, after) for every "a/b/c → d/e/f" in a champion's notes,
    oldest first. Mode-only patches are left out."""
    out = []
    for p in entries or []:
        if p.get("modeOnly"):
            continue
        for c in p.get("changes") or []:
            for m in ARROW.finditer(c.get("text") or ""):
                before = [float(x) for x in re.split(r"\s*/\s*", m.group(1))]
                after = [float(x) for x in re.split(r"\s*/\s*", m.group(2))]
                out.append((p.get("patch", "?"), before, after))
    return out


def verdict(app: list[float], ours: list[float], pairs) -> dict:
    """Which side is out of date, by our own patch history.

    The CN app is NOT always current: Lux Q there is 70/130/190/250, the
    value 6.0e replaced. So a mismatch is only "ours is wrong" when the
    notes say so."""
    if len(app) == len(ours) and len(app) > 1 and all(abs(a - o) <= 1 for a, o in zip(app, ours)):
        return {"verdict": "rounding"}
    app_old = ours_old = None
    for patch, before, after in pairs:
        if same(app, before) and not same(app, after):
            app_old = patch
        if same(ours, before) and not same(ours, after):
            ours_old = patch
        if same(app, after):
            app_old = None          # set again later if a newer patch replaced it
        if same(ours, after):
            ours_old = None
    if app_old and not ours_old:
        return {"verdict": "appStale", "patch": app_old}
    if ours_old and not app_old:
        return {"verdict": "oursStale", "patch": ours_old}
    return {"verdict": "unexplained"}


def kind_of(key: str) -> str:
    k = key.lower()
    if k in ("cd", "冷却时间"):
        return "cooldown"
    if "系数" in key:
        return "ratio"
    if "伤害" in key and "减免" not in key and "比例" not in key:
        return "damage"
    return "other"


def compare_line(key: str, values: list[float], ours, text) -> dict:
    kind = kind_of(key)
    # An exact match may come from any field (a 持续时间 line can equal a
    # steroid's duration); the NEAREST candidate only from the same kind, or
    # a 50% slow gets paired with a 60% AP ratio.
    for k, label, vec in ours:
        if (kind == "other" or k == kind) and same(values, vec):
            return {"status": "match", "ours": label}
    pool = [v for v in ours if v[0] == kind]
    for vec in text:
        if same(values, vec):
            return {"status": "textOnly"}
    best = None
    for k, label, vec in pool:
        d = distance(values, vec)
        if d is not None and (best is None or d < best[0]):
            best = (d, label, vec)
    if best is None:
        return {"status": "unmatched", "kind": kind}
    return {"status": "mismatch", "kind": kind, "nearest": best[1],
            "oursValues": best[2], "distance": round(best[0], 3)}


#: The app shows whole numbers, so regen (10.5 shown as 10) needs a point of slack.
STAT_TOL = {"hpRegen": 1.0, "manaRegen": 1.0}


def compare_stats(cn_stats: dict, base: dict) -> list[dict]:
    """Per stat: where the app's level table departs from our straight line.

    `kind` says what that means for the fix:
      base    level 1 differs: our base value is wrong
      growth  level 1 agrees, level 15 differs: our total growth is wrong
      curve   both ends agree, levels between differ: the game's growth is
              not linear (it speeds up with level), our perLevel model is
    """
    out = []
    for cn_key, key in STAT_MAP.items():
        s = base.get(key)
        if not s:
            continue
        tol = STAT_TOL.get(key, 0.5)
        diffs, table = [], {}
        for lv in range(1, 16):
            app = (cn_stats.get(str(lv)) or {}).get(cn_key)
            if app is None:
                continue
            table[lv] = app
            ours = s["base"] + s["perLevel"] * (lv - 1)
            if abs(app - ours) > max(tol, 0.005 * abs(app)):
                diffs.append({"level": lv, "app": app, "ours": round(ours, 2)})
        if not diffs:
            continue
        at = {d["level"] for d in diffs}
        kind = "base" if 1 in at else "growth" if 15 in at else "curve"
        out.append({"stat": key, "kind": kind, "levels": len(diffs), "diffs": diffs,
                    "app": table, "oursBase": s["base"], "oursPerLevel": s["perLevel"]})
    return out


def growth_curve(run: Path) -> dict[int, float]:
    """Fraction of level-15 growth reached at each level, measured.

    Every champion follows the same curve (health and mana spread 0.000
    across 138 champions on 2026-12-06; AD/armor/MR differ only by integer
    rounding), so the median of health is the game's curve. It is NOT linear:
    level 8 is 0.43 of the growth, not 0.50."""
    import statistics
    fr: dict[int, list[float]] = {}
    for f in run.glob("*.json"):
        if f.name.startswith("_"):
            continue
        st = json.loads(f.read_text(encoding="utf-8")).get("stats") or {}
        if len(st) < 15:
            continue
        a1, a15 = st["1"].get("health"), st["15"].get("health")
        if a1 is None or a15 is None or a15 - a1 < 200:
            continue
        for lv in range(1, 16):
            fr.setdefault(lv, []).append((st[str(lv)]["health"] - a1) / (a15 - a1))
    return {lv: round(statistics.median(v), 4) for lv, v in sorted(fr.items())}


def main() -> int:
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else max(
        p for p in (ROOT / "data/captures/profiles").glob("20*") if p.is_dir())
    formulas = json.loads(FORMULAS.read_text(encoding="utf-8"))
    details = json.loads(DETAILS.read_text(encoding="utf-8"))
    f_by = {norm(k): k for k in formulas}
    d_by = {norm(k): k for k in details}
    d_by.update({norm(v.get("name", "")): k for k, v in details.items()})
    history = json.loads(HISTORY.read_text(encoding="utf-8")).get("champions", {})
    h_by = {norm(k): k for k in history}

    report = {"run": run.name, "champions": {}}
    totals = Counter()
    for f in sorted(run.glob("*.json")):
        if f.name.startswith("_"):
            continue
        cap = json.loads(f.read_text(encoding="utf-8"))
        key = norm(cap.get("champion") or f.stem)
        fname, dname = f_by.get(key), d_by.get(key)
        entry = {"formulaKey": fname, "detailsKey": dname, "abilities": [], "stats": []}
        pairs = history_pairs(history.get(h_by.get(key), []))
        if dname:
            entry["stats"] = compare_stats(cap.get("stats") or {}, details[dname].get("baseStats") or {})
            for st in entry["stats"]:
                totals[f"stat_{st['kind']}"] += 1
        d_abilities = {a.get("slot"): a for a in (details[dname].get("abilities") if dname else []) or []}
        f_abilities = (formulas[fname].get("abilities") if fname else {}) or {}
        for i, a in enumerate(cap.get("abilities") or []):
            slot = SLOTS[i] if i < len(SLOTS) else str(i)
            ours = our_vectors(f_abilities.get(slot))
            text = text_vectors((d_abilities.get(slot) or {}).get("text", ""))
            lines = []
            for rk, rv in (a.get("ranks") or {}).items():
                values = [v for v in rv.get("values") or [] if v is not None]
                if not values:
                    continue
                if rk in SKIP_KEYS:
                    res = {"status": "skipped"}
                else:
                    res = compare_line(rk, [float(v) for v in values], ours, text)
                    if res["status"] == "mismatch":
                        res.update(verdict([float(v) for v in values], res["oursValues"], pairs))
                        totals[f"verdict_{res['verdict']}"] += 1
                res.update({"key": rk, "app": values})
                totals[res["status"]] += 1
                lines.append(res)
            entry["abilities"].append({
                "slot": SLOT_NAMES[i] if i < 5 else slot, "cn": a.get("name"),
                "ours": (f_abilities.get(slot) or {}).get("name"), "lines": lines})
        report["champions"][cap.get("champion") or f.stem] = entry
    report["totals"] = dict(totals)
    report["growthCurve"] = growth_curve(run)

    REPORTS.mkdir(parents=True, exist_ok=True)
    jpath = REPORTS / f"profile_compare_{run.name}.json"
    jpath.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    mpath = REPORTS / f"profile_compare_{run.name}.md"
    mpath.write_text(markdown(report), encoding="utf-8")
    print(json.dumps(report["totals"]))
    print(f"wrote {jpath}\nwrote {mpath}")
    return 0


def fmt(v) -> str:
    return "/".join(f"{x:g}" for x in v)


def markdown(rep: dict) -> str:
    t = rep["totals"]
    checked = sum(t.get(k, 0) for k in ("match", "textOnly", "mismatch", "unmatched"))
    out = [f"# CN app vs our data ({rep['run']})", "",
           f"{len(rep['champions'])} champions. {checked} ability rank lines checked "
           f"(MP/resource lines skipped: {t.get('skipped', 0)}).", "",
           f"- match: {t.get('match', 0)}",
           f"- in our tooltip text but not modelled: {t.get('textOnly', 0)}",
           f"- mismatch: {t.get('mismatch', 0)}",
           f"- nothing comparable in our formula: {t.get('unmatched', 0)}",
           "",
           "Mismatches checked against our patch history (the CN app is not always current):",
           f"- ours is out of date (the notes replaced our value): {t.get('verdict_oursStale', 0)}",
           f"- the app is out of date (it shows a value the notes replaced): {t.get('verdict_appStale', 0)}",
           f"- rounding only (each rank within 1): {t.get('verdict_rounding', 0)}",
           f"- unexplained by the notes: {t.get('verdict_unexplained', 0)}",
           f"- base stats wrong at level 1: {t.get('stat_base', 0)}",
           f"- base stats right at level 1, wrong at level 15: {t.get('stat_growth', 0)}",
           f"- base stats right at both ends, off in between (curve only): {t.get('stat_curve', 0)}", ""]
    out += ["## Cooldown, damage and ratio mismatches", "",
            "The nearest of our values is a candidate pairing; check it reads as the same thing."]
    rows = []
    for champ, e in rep["champions"].items():
        for a in e["abilities"]:
            for ln in a["lines"]:
                if ln["status"] == "mismatch" and ln["kind"] in ("cooldown", "damage", "ratio"):
                    rows.append((ln["distance"], champ, a, ln))
    def likely(ln):
        return len(ln["app"]) == len(ln["oursValues"]) and len(ln["app"]) > 1 and ln["distance"] <= 0.2
    for title, keep in (("Likely value changes (same rank count, within 20%)", likely),
                        ("Needs a look (single values, different rank counts, or far apart: may be a wrong pairing)",
                         lambda ln: not likely(ln))):
        picked = [r for r in rows if keep(r[3])]
        out += ["", f"### {title}: {len(picked)}", "",
                "| Champion | Ability | App line | App | Ours (nearest) | Our field | By the notes |",
                "|---|---|---|---|---|---|---|"]
        order = {"oursStale": 0, "unexplained": 1, "appStale": 2, "rounding": 3}
        for _, champ, a, ln in sorted(picked, key=lambda r: (order.get(r[3].get("verdict"), 9), r[1], r[2]["slot"])):
            v = ln.get("verdict", "")
            note = {"oursStale": f"**ours is pre-{ln.get('patch')}**", "appStale": f"app is pre-{ln.get('patch')}",
                    "rounding": "rounding", "unexplained": "not in the notes"}.get(v, v)
            out.append(f"| {champ} | {a['slot']} {a['ours'] or ''} | {ln['key']} | {fmt(ln['app'])} | "
                       f"{fmt(ln['oursValues'])} | {ln['nearest']} | {note} |")
    out += ["", "## Base stats that are wrong at level 1 or 15", "",
            "Our model is base + perLevel x (level - 1). Rows where the curve alone differs "
            f"(right at both ends) are counted, not listed: {t.get('stat_curve', 0)}.", "",
            "| Champion | Stat | Wrong at | Ours (base + per level) | App L1 / L15 | Ours L1 / L15 |",
            "|---|---|---|---|---|---|"]
    for champ, e in rep["champions"].items():
        for s in e["stats"]:
            if s["kind"] == "curve":
                continue
            o1, o15 = s["oursBase"], s["oursBase"] + 14 * s["oursPerLevel"]
            out.append(f"| {champ} | {s['stat']} | {'level 1' if s['kind'] == 'base' else 'level 15'} | "
                       f"{s['oursBase']:g} + {s['oursPerLevel']:g} | {s['app'].get(1, '?'):g} / "
                       f"{s['app'].get(15, '?'):g} | {o1:g} / {o15:g} |")
    curve = rep.get("growthCurve") or {}
    if curve:
        out += ["", "## The game's stat growth curve", "",
                "Share of the level-15 growth reached at each level, the same for every champion "
                "(measured on health; our model assumes a straight line).", "",
                "| Level | " + " | ".join(str(k) for k in curve) + " |",
                "|---|" + "---|" * len(curve),
                "| Game | " + " | ".join(f"{v:.3f}" for v in curve.values()) + " |",
                "| Linear | " + " | ".join(f"{(int(k) - 1) / 14:.3f}" for k in curve) + " |"]
    missing = [c for c, e in rep["champions"].items() if not e["formulaKey"] or not e["detailsKey"]]
    if missing:
        out += ["", f"No formula or details entry for: {', '.join(missing)}"]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
