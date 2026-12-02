"""Audit item icon matching across every build screenshot of a capture run.

Reads every item slot of every build popup, records what the matcher said
(name, score, gap, runner-up) and keeps the doubtful crops, so mismatched
templates can be found and new ones harvested from the game's own pixels.

    python -m scripts.audit_item_matches --region eu --region sea --out data/item_audit

Writes <out>/slots.csv (one row per slot) and <out>/doubtful.npz (normalised
64x64 tiles for slots scoring under --keep-below or unresolved), plus
<out>/examples.npz: up to 6 confident tiles per item, for review sheets.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def sessions(region: str) -> list[Path]:
    from src.capture_runs import current_run   # noqa: WPS433
    run = current_run(region.lower())
    return sorted(p for p in run.iterdir() if p.is_dir() and (p / "manifest.jsonl").exists()) if run else []


def scan_session(args: tuple[str, str, float]) -> tuple[list[dict], dict[str, np.ndarray], dict[str, list]]:
    session, region, keep_below = args
    from src import icon_match as m
    sess = Path(session)
    rows, doubtful, examples = [], {}, {}
    y0, size, x0, pitch, count = m.GEOMETRY["items"]
    for line in (sess / "manifest.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        e = json.loads(line)
        frame = e.get("build_frame")
        if not frame or not (sess / frame).exists():
            continue
        img = cv2.imread(str(sess / frame))
        if img is None:
            continue
        h, w = img.shape[:2]
        fy, fx = h / 1080.0, w / 2340.0
        dy, dx = m._align(img, "items", fy, fx)
        for i in range(count):
            ty, tx = int(y0 * fy) + dy, int((x0 + i * pitch) * fx) + dx
            tile = img[ty:ty + int(size * fy), tx:tx + int(size * fx)]
            if tile.size == 0 or float(tile.std()) < m.BLANK_STD:
                continue
            name, score, gap, runner = m.match_slot(tile, "items")
            key = f"{region}|{sess.name}|{e.get('rank')}|{i}"
            rows.append({"region": region, "session": sess.name, "champion": e.get("champion"),
                         "rank": e.get("rank"), "slot": i, "name": name,
                         "score": round(score, 4), "gap": round(gap, 4), "runner": runner})
            norm = m._norm_tile(tile).clip(0, 255).astype(np.uint8)
            if name == "?" or score < keep_below:
                doubtful[key] = norm
            elif len(examples.setdefault(name, [])) < 6:
                examples[name].append(norm)
    return rows, doubtful, examples


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", action="append", required=True)
    ap.add_argument("--out", default="data/item_audit")
    ap.add_argument("--keep-below", type=float, default=0.65)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    args = ap.parse_args()
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    work = [(str(s), r.lower(), args.keep_below) for r in args.region for s in sessions(r)]
    print(f"{len(work)} sessions, {args.jobs} workers", flush=True)
    all_rows, doubtful, examples = [], {}, {}
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for n, (rows, d, ex) in enumerate(pool.map(scan_session, work, chunksize=2), start=1):
            all_rows += rows
            doubtful.update(d)
            for k, v in ex.items():
                examples.setdefault(k, [])
                examples[k] += v[: max(0, 6 - len(examples[k]))]
            if n % 20 == 0:
                print(f"  {n}/{len(work)} sessions, {len(all_rows)} slots", flush=True)
    with (out / "slots.csv").open("w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(all_rows[0]))
        wr.writeheader()
        wr.writerows(all_rows)
    np.savez_compressed(out / "doubtful.npz", **doubtful)
    np.savez_compressed(out / "examples.npz", **{f"{k}#{i}": t for k, v in examples.items() for i, t in enumerate(v)})
    print(f"{len(all_rows)} slots, {len(doubtful)} doubtful -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
