"""Archive the CURRENT EU and NA tables, before a fresh collection replaces them.

WHY THIS IS NOT export_json.py

    export_json.py writes these snapshots too, but only as a side effect of
    REBUILDING site.json from the captures. That is the wrong tool for "keep
    what is on disk now": if the captures have moved on, or a re-run produces
    anything different, the archive records something the site never served.
    This reads the shipped JSON and writes exactly that.

    The stored win rates are RAW, matching _save_snapshot: the site displays
    raw + wrOffset, so the offset is stored alongside and subtracted back out
    here. Movement between two collections has to be measured in the units the
    reader saw, which needs both offsets.

    Keyed by the collection date, so running it twice is idempotent rather
    than additive -- and it refuses to overwrite a DIFFERENT snapshot already
    sitting on that date unless told to.

    python scripts/snapshot_current.py            # archive both regions
    python scripts/snapshot_current.py --force    # overwrite a differing one
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGIONS = {
    "eu": (ROOT / "web-next" / "src" / "data" / "site.json", ROOT / "data" / "history" / "eu"),
    "na": (ROOT / "web-next" / "src" / "data" / "site_na.json", ROOT / "data" / "history" / "na"),
    "sea": (ROOT / "web-next" / "src" / "data" / "site_sea.json", ROOT / "data" / "history" / "sea"),
}


def snapshot_date(collected_on: str | None) -> str:
    """'August 20, 2026' -> '2026-08-20'."""
    if not collected_on:
        return datetime.now().date().isoformat()
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(collected_on, fmt).date().isoformat()
        except ValueError:
            pass
    return datetime.now().date().isoformat()


def build(site: dict, region: str) -> dict:
    offset = site.get("wrOffset")
    if offset is None:
        # Older exports did not record it. Guess nothing: a wrong offset
        # silently corrupts every future movement calculation.
        raise SystemExit(f"{region}: site file has no wrOffset; refusing to guess")
    champions = {}
    for c in site.get("champions", []):
        if c.get("wr") is None:
            continue
        champions[c["slug"]] = {
            "wr": round(c["wr"] - offset, 1),      # back to raw
            "tier": c.get("tier"),
            "tierRole": c.get("tierRole"),
            "role": c.get("role"),
        }
    return {
        "date": snapshot_date(site.get("collectedOn")),
        "region": region.upper(),
        "wrOffset": offset,
        "champions": champions,
    }


def main() -> int:
    force = "--force" in sys.argv
    made = 0
    for region, (src, hist) in REGIONS.items():
        if not src.exists():
            print(f"{region}: {src} missing, skipped")
            continue
        site = json.loads(src.read_text(encoding="utf-8"))
        snap = build(site, region)
        hist.mkdir(parents=True, exist_ok=True)
        out = hist / f"{snap['date']}.json"

        if out.exists():
            existing = json.loads(out.read_text(encoding="utf-8"))
            if existing.get("champions") == snap["champions"]:
                print(f"{region}: {out.relative_to(ROOT).as_posix()} already matches "
                      f"({len(snap['champions'])} champions)")
                continue
            if not force:
                print(f"{region}: {out.relative_to(ROOT).as_posix()} exists and DIFFERS "
                      f"-- not overwriting. Re-run with --force if that is intended.")
                continue
            print(f"{region}: overwriting a differing snapshot on {snap['date']}")

        out.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{region}: wrote {out.relative_to(ROOT).as_posix()} "
              f"({len(snap['champions'])} champions, collected {site.get('collectedOn')})")
        made += 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
