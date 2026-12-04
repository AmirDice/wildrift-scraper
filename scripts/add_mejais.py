"""Add Mejai's Soulstealer to the item catalogue (data/items.json).

It was the one purchasable finished item missing from the catalogue (players
were seen building it during the 2026-12 item audit). Stats, cost and effect
text come from wildriftguides.com's item page, captured by
scripts/fetch_item_recipes.py into data/item_build_paths.json; its build path
there is Amplifying Tome + Ruby Crystal. The icon was already in
web-next/public/items.

The Glory stacks (up to 30, 5 Ability Power each, so up to +150 AP) are
snowball value the fight engine does not simulate; it counts the base stats
only, the same way it treats other stacking items until they get an
item_engine entry.

Idempotent. Then run:
    python -m scripts.export_items
    python -m scripts.export_engine_data
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITEMS = ROOT / "data" / "items.json"
PATHS = ROOT / "data" / "item_build_paths.json"


def main() -> None:
    raw = ITEMS.read_text(encoding="utf-8")
    items = json.loads(raw)
    src = json.loads(PATHS.read_text(encoding="utf-8"))["items"]["mejais-soulstealer"]
    assert src["cost"] == 1800 and src["stats"] == ["+70 Health", "+25 Ability Power"], src
    record = {
        "slug": "mejais-soulstealer",
        "name": "Mejai's Soulstealer",
        "category": "Magic",
        "categories": ["Magic"],
        "cost": src["cost"],
        "stats": {"ap": {"value": 25, "percent": False}, "hp": {"value": 70, "percent": False}},
        "passives": list(src["effects"]),
        "tags": ["mobility"],
        "icon": "/items/mejais-soulstealer.webp",
    }
    existing = next((i for i in items if i["slug"] == record["slug"]), None)
    if existing:
        record["id"] = existing["id"]
        items[items.index(existing)] = {"id": existing["id"], **{k: v for k, v in record.items() if k != "id"}}
    else:
        items.append({"id": max(i["id"] for i in items) + 1, **record})
    out = json.dumps(items, ensure_ascii=False, indent=2) + ("\n" if raw.endswith("\n") else "")
    ITEMS.write_text(out, encoding="utf-8")
    print(f"Mejai's Soulstealer {'updated' if existing else 'added'}: {len(items)} items")


if __name__ == "__main__":
    main()
