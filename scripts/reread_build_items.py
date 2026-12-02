"""Re-read the ITEM slots of every build popup in a run and rewrite builds.jsonl.

For when the item templates change (a new bank entry) and the screenshots
still exist: only the items list of each row is replaced, spells and runes
stay as extracted, and nothing else in the session is touched. Rows whose
items did not change are written back byte for byte.

    python -m scripts.reread_build_items --region eu --region sea [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _canon() -> dict[str, str]:
    items = json.loads((ROOT / "data" / "items.json").read_text(encoding="utf-8"))
    return {re.sub(r"[^a-z0-9]", "", i["name"].lower()): i["slug"] for i in items}


def reread(args: tuple[str, bool]) -> tuple[str, int, int, Counter]:
    session, dry = args
    from src.icon_match import read_build_icons
    sess = Path(session)
    builds_path = sess / "builds.jsonl"
    if not builds_path.exists():
        return session, 0, 0, Counter()
    canon = _canon()
    frames = {}
    for line in (sess / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            e = json.loads(line)
            if e.get("build_frame"):
                frames[int(e["rank"])] = sess / e["build_frame"]
    out_lines, changed, total, swaps = [], 0, 0, Counter()
    for line in builds_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        total += 1
        frame = frames.get(int(row["rank"]))
        img = cv2.imread(str(frame)) if frame and frame.exists() else None
        if img is not None:
            names = read_build_icons(img).get("items") or []
            new = [{"name": n, "slug": canon.get(re.sub(r"[^a-z0-9]", "", n.lower())) if n != "?" else None}
                   for n in names]
            old_names = [i.get("name") for i in row.get("items") or []]
            if [i["name"] for i in new] != old_names:
                changed += 1
                for a, b in zip(old_names, [i["name"] for i in new]):
                    if a != b:
                        swaps[f"{a} -> {b}"] += 1
                row["items"] = new
                line = json.dumps(row, ensure_ascii=False)
        out_lines.append(line)
    if changed and not dry:
        builds_path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return session, changed, total, swaps


def main() -> int:
    from src.capture_runs import current_run
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", action="append", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    args = ap.parse_args()
    work = []
    for r in args.region:
        run = current_run(r.lower())
        if run:
            work += [(str(p), args.dry_run) for p in sorted(run.iterdir())
                     if p.is_dir() and (p / "builds.jsonl").exists()]
    swaps, changed, total = Counter(), 0, 0
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for session, c, t, s in pool.map(reread, work, chunksize=2):
            changed += c
            total += t
            swaps += s
    print(f"{changed} of {total} builds changed{' (dry run, nothing written)' if args.dry_run else ''}")
    for k, v in swaps.most_common(25):
        print(f"  {v:5d}  {k}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
