"""Write the overlay app's copy of the item recipes, for its recall prompt.

The app's BuyPlan.java turns a build into a shopping list and needs each
item's name, cost and direct components. It reads them from
wrdraft-overlay/app/assets/item_paths.json, which this writes from the
site's own files:

  - web-next/src/data/item_build_paths.json (wildriftguides recipes), and
  - web-next/src/data/items.json for any live finished item that has no
    recipe there, bought as one step at full cost (none on 2026-12-04; the
    three catalogue items without a recipe are all removed ones).

Re-run after fetch_item_recipes.py or a patch, then rebuild the APK; the
asset is a COPY, like champion_palettes.json.

    python scripts/export_overlay_item_paths.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATHS = ROOT / "web-next" / "src" / "data" / "item_build_paths.json"
ITEMS = ROOT / "web-next" / "src" / "data" / "items.json"
OUT = ROOT.parent / "wrdraft-overlay" / "app" / "assets" / "item_paths.json"


def main() -> None:
    paths = json.loads(PATHS.read_text(encoding="utf-8"))["items"]
    raw = json.loads(ITEMS.read_text(encoding="utf-8"))
    catalogue = raw["items"] if isinstance(raw, dict) and "items" in raw else raw
    out: dict[str, dict] = {}
    for slug, e in sorted(paths.items()):
        out[slug] = {"n": e["name"], "c": int(e["cost"]), "f": list(e.get("from") or [])}
    added = []
    for it in catalogue:
        if it["slug"] not in out and not it.get("removedIn"):
            out[it["slug"]] = {"n": it["name"], "c": int(it["cost"]), "f": []}
            added.append(it["slug"])
    OUT.write_text(json.dumps({"items": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT} ({len(out)} items, {OUT.stat().st_size} bytes); no recipe, one step: {added}")


if __name__ == "__main__":
    main()
