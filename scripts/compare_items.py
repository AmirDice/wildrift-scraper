"""Compare the CN app's item and rune library with ours.

    python -m scripts.compare_items                 # newest data/captures/items/<date>/
    python -m scripts.compare_items data/captures/items/2026-12-06

Reads items.json / runes.json from scripts/walk_items.py. For every item and
rune it can name in English it compares the NUMBERS in the app's text with
the numbers in ours (data/items.json stats, cost and passives; data/runes.json
descriptions), then asks our patch archive (data/official_patch_history.json)
which side is out of date:

  appStale    the app shows a value a patch replaced, and ours is the newer one
  oursStale   ours is the replaced value and the app shows the newer one
  unexplained neither; these are the in-game test candidates

The app is NOT ground truth: its champion pages were often a patch behind
(compare_profiles.py). And neither are the notes: Blade of the Ruined King's
notes said 8.5% / 7%, the game reads 8% / 6% (owner, 2026-12-06).

Names: web-next/src/data/i18n_names.json gives the Chinese name of most items
and runes; the rest are matched by the overlap of their numbers, and the
match is printed so it can be checked.

Writes data/reports/item_compare_<run>.json and .md.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
I18N = ROOT / "web-next" / "src" / "data" / "i18n_names.json"
ITEMS = ROOT / "data" / "items.json"
RUNES = ROOT / "data" / "runes.json"
ARCHIVE = ROOT / "data" / "official_patch_history.json"

NUM = re.compile(r"\d+(?:\.\d+)?")


def numbers(text: str) -> set[float]:
    return {float(x) for x in NUM.findall(text or "")}


def our_item_text(it: dict) -> str:
    stats = " ".join(f"{k} {v.get('value')}" for k, v in (it.get("stats") or {}).items())
    return f"{it.get('cost', '')} {stats} " + " ".join(it.get("passives") or [])


def history(names: list[str]) -> dict[str, list[tuple[str, set[float], set[float]]]]:
    """(patch, before numbers, after numbers) for each named thing, from the
    text blocks of every patch: lines under a line that is exactly its name."""
    want = {n.lower(): n for n in names}
    out: dict[str, list] = {n: [] for n in names}
    patches = json.loads(ARCHIVE.read_text(encoding="utf-8"))["patches"]
    for p in reversed(patches):                     # oldest first
        for block in p.get("textBlocks") or []:
            current = None
            for line in str(block).split("\n"):
                s = line.strip()
                if s.lower() in want:
                    current = want[s.lower()]
                    continue
                if current and "→" in s:
                    before, _, after = s.partition("→")
                    out[current].append((p["patch"], numbers(before), numbers(after)))
    return out


def verdict(app_only: set[float], ours_only: set[float], hist) -> str:
    if not app_only and not ours_only:
        return "match"
    app_old = any(app_only & b and ours_only & a for _, b, a in hist)
    ours_old = any(ours_only & b and app_only & a for _, b, a in hist)
    if app_old and not ours_old:
        return "appStale"
    if ours_old and not app_old:
        return "oursStale"
    return "unexplained"


def match_names(app: dict, ours: dict[str, str], zh_map: dict[str, str]) -> dict[str, tuple[str, str]]:
    """app name -> (our name, how). Chinese names first, then number overlap."""
    out = {}
    for cn in app:
        if cn in zh_map and zh_map[cn] in ours:
            out[cn] = (zh_map[cn], "name")
    taken = {v[0] for v in out.values()}
    # best pairs first across everything, so one loose match cannot take a
    # name a closer one needs (调节 took Brutal from 残暴 when done in order)
    scored = []
    for cn, text in app.items():
        a = numbers(text)
        if cn in out or len(a) < 2:
            continue
        for en, t in ours.items():
            if en not in taken:
                b = numbers(t)
                scored.append((len(a & b) / len(a | b), cn, en))
    for score, cn, en in sorted(scored, reverse=True):
        if score < 0.5:
            break
        if cn not in out and en not in taken:
            out[cn] = (en, f"numbers {score:.2f}")
            taken.add(en)
    return out


def compare(kind: str, app: dict[str, str], ours: dict[str, str], zh_map: dict[str, str]) -> dict:
    names = match_names(app, ours, zh_map)
    hist = history(list(ours))
    rows = []
    for cn, (en, how) in sorted(names.items(), key=lambda kv: kv[1][0]):
        a, o = numbers(app[cn]), numbers(ours[en])
        app_only, ours_only = a - o, o - a
        rows.append({"name": en, "cn": cn, "matchedBy": how,
                     "verdict": verdict(app_only, ours_only, hist.get(en, [])),
                     "appOnly": sorted(app_only), "oursOnly": sorted(ours_only),
                     "app": app[cn], "ours": ours[en]})
    matched = {r["name"] for r in rows}
    return {"kind": kind, "rows": rows,
            "appUnmatched": sorted(cn for cn in app if cn not in names),
            "oursNotInApp": sorted(en for en in ours if en not in matched)}


def markdown(run: str, reports: list[dict]) -> str:
    out = [f"# CN app item and rune library vs ours ({run})", "",
           "Numbers only. appStale = the app shows a value a patch replaced; oursStale = ours is the "
           "replaced one; unexplained = test in game. The app is not ground truth, and neither are "
           "the notes (Blade of the Ruined King).", ""]
    for rep in reports:
        rows = rep["rows"]
        counts = {v: sum(1 for r in rows if r["verdict"] == v) for v in ("match", "appStale", "oursStale", "unexplained")}
        out += [f"## {rep['kind'].title()}: {len(rows)} compared", "",
                ", ".join(f"{k} {v}" for k, v in counts.items()), ""]
        for v in ("oursStale", "unexplained", "appStale"):
            sel = [r for r in rows if r["verdict"] == v]
            if not sel:
                continue
            out += [f"### {v} ({len(sel)})", ""]
            for r in sel:
                out.append(f"- **{r['name']}** ({r['cn']}; {r['matchedBy']}): app only {fmt(r['appOnly'])}, "
                           f"ours only {fmt(r['oursOnly'])}")
            out.append("")
        if rep["appUnmatched"]:
            out += [f"In the app, not matched to ours: {', '.join(rep['appUnmatched'])}", ""]
        if rep["oursNotInApp"]:
            out += [f"Ours, not found in the app: {', '.join(rep['oursNotInApp'])}", ""]
    return "\n".join(out) + "\n"


def fmt(v: list[float]) -> str:
    return ", ".join(f"{x:g}" for x in v) or "-"


def main() -> int:
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else max(
        p for p in (ROOT / "data/captures/items").glob("20*") if p.is_dir())
    i18n = json.loads(I18N.read_text(encoding="utf-8"))
    reports = []
    items_path = run / "items.json"
    if items_path.exists():
        cap = json.loads(items_path.read_text(encoding="utf-8"))
        app = {k: f"{v.get('cost') or ''} {v.get('description', '')}" for k, v in cap.items()}
        ours = {it["name"]: our_item_text(it) for it in json.loads(ITEMS.read_text(encoding="utf-8"))}
        zh = {v["zh"]: en for en, v in i18n["items"].items() if v.get("zh")}
        reports.append(compare("items", app, ours, zh))
    runes_path = run / "runes.json"
    if runes_path.exists():
        cap = json.loads(runes_path.read_text(encoding="utf-8"))
        app = {k: v["text"] for k, v in cap.items()}
        ours = {r["name"]: r.get("description", "") for r in json.loads(RUNES.read_text(encoding="utf-8"))}
        zh = {v["zh"]: en for en, v in i18n["runes"].items() if v.get("zh")}
        reports.append(compare("runes", app, ours, zh))
    out = ROOT / "data" / "reports"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"item_compare_{run.name}.json").write_text(
        json.dumps({"run": run.name, "reports": reports}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / f"item_compare_{run.name}.md").write_text(markdown(run.name, reports), encoding="utf-8")
    for rep in reports:
        c = {}
        for r in rep["rows"]:
            c[r["verdict"]] = c.get(r["verdict"], 0) + 1
        print(rep["kind"], len(rep["rows"]), c, "| app unmatched", len(rep["appUnmatched"]),
              "| ours not in app", len(rep["oursNotInApp"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
