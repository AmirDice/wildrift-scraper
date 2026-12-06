"""Capture the CN app's item and rune library (攻略 > 资料 > 物品 / 符文).

A second source for the numbers the engine takes from patch notes and
tooltips. The app is NOT ground truth (its champion pages were often a patch
behind, see compare_profiles.py): use it to find suspects, then test in game.

  items  Scrolls the 物品 grid; taps every item not yet on disk, reads the
         物品详情 page (name, cost, the whole description, recipe numbers),
         goes back. ~3 s per item.
  runes  Each tree tab (基石 主宰 坚决 巫术 精密) lists every rune with its
         full text inline: scroll and pair each name with the text under it.

Start with the app open on 资料 > 物品 (items) or any 资料 tab (runes).
Resumable: items already in the output file are skipped.

    python -m scripts.walk_items --what items
    python -m scripts.walk_items --what runes

Writes data/captures/items/<date>/items.json and runes.json.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import uiauto  # noqa: E402

CHROME = {"发现", "攻略", "电竞", "极地大乱斗", "符文大乱斗", "热门英雄", "版本更新", "资料",
          "英雄", "物品", "符文", "版本", "技能", "首页", "好友", "福利", "我的"}
TREES = ("基石", "主宰", "坚决", "巫术", "精密")
LIST_TOP, LIST_BOTTOM = 430, 2130          # the scrolling area on the S24 (1080x2340)


def out_dir() -> Path:
    d = ROOT / "data" / "captures" / "items" / dt.date.today().isoformat()
    d.mkdir(parents=True, exist_ok=True)
    return d


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def swipe(c, y0=1900, y1=900, ms=700) -> None:
    uiauto._adb(c, ["shell", "input", "swipe", "540", str(y0), "540", str(y1), str(ms)])
    time.sleep(1.2)


def read_item(nodes) -> dict | None:
    labels = [(n.label.strip(), n.bounds) for n in nodes if n.label.strip()]
    if not any(t == "物品详情" for t, _ in labels):
        return None
    texts = [t for t, _ in labels]
    i_desc = texts.index("物品描述") if "物品描述" in texts else -1
    i_path = texts.index("合成路径") if "合成路径" in texts else len(texts)
    head = texts[texts.index("物品详情") + 1:i_desc if i_desc > 0 else None]
    return {
        "name": head[0] if head else None,
        "cost": next((int(t) for t in head[1:] if t.isdigit()), None),
        "description": "\n".join(texts[i_desc + 1:i_path]) if i_desc >= 0 else "",
        "recipe": [t for t in texts[i_path + 1:] if t not in ("+", "=")],
        "rows": labels,
    }


def walk_items(c, path: Path) -> None:
    data = load(path)
    stale, failed = 0, []
    while stale < 3:
        nodes = uiauto.dump(c)
        names = [n for n in nodes if n.label.strip() and n.label.strip() not in CHROME
                 and LIST_TOP < n.bounds[1] < LIST_BOTTOM - 60]
        todo = [n for n in names if n.label.strip() not in data and n.label.strip() not in failed]
        if not names:
            print("no item names on screen: is the app on 资料 > 物品?")
            return
        for n in todo:
            name = n.label.strip()
            uiauto._adb(c, ["shell", "input", "tap", *map(str, n.center)])
            item = None
            for _ in range(4):
                time.sleep(0.8)
                item = read_item(uiauto.dump(c))
                if item:
                    break
            if item and item["name"] == name:
                data[name] = item
                save(path, data)
                print(f"{len(data):3d} {name} {item['cost']}")
            else:
                failed.append(name)
                print(f"    {name}: detail page not read ({item and item['name']})")
            uiauto._adb(c, ["shell", "input", "keyevent", "4"])
            time.sleep(1.2)
            if not uiauto.on_screen(uiauto.dump(c), "物品"):
                print("not back on the item list; stopping")
                return
        stale = 0 if todo else stale + 1
        swipe(c)
    print(f"done: {len(data)} items, {len(failed)} failed {failed}")


def walk_runes(c, path: Path) -> None:
    data = load(path)
    nodes = uiauto.dump(c)
    tab = uiauto.find(nodes, "符文", exact=True)
    if tab:
        uiauto._adb(c, ["shell", "input", "tap", *map(str, tab.center)])
        time.sleep(1.5)
    for tree in TREES:
        t = uiauto.find(uiauto.dump(c), tree, exact=True)
        if not t:
            print(f"tab {tree} not found")
            continue
        uiauto._adb(c, ["shell", "input", "tap", *map(str, t.center)])
        time.sleep(1.5)
        stale = 0
        while stale < 2:
            rows = [(n.label.strip(), n.bounds) for n in uiauto.dump(c)
                    if n.label.strip() and n.label.strip() not in CHROME and n.label.strip() not in TREES
                    and LIST_TOP + 100 < n.bounds[1] < LIST_BOTTOM]
            new = 0
            for (a, ba), (b, bb) in zip(rows, rows[1:]):
                # a name is short and sits directly above its text, same left edge
                if len(a) <= 12 and len(b) > 12 and abs(ba[0] - bb[0]) < 10 and bb[1] - ba[3] < 40:
                    if a not in data:
                        new += 1
                    data[a] = {"name": a, "tree": tree, "text": b}
            save(path, data)
            stale = 0 if new else stale + 1
            swipe(c, 1900, 1000)
        print(f"{tree}: {sum(1 for v in data.values() if v['tree'] == tree)} runes")
        for _ in range(6):                                     # back to the top for the next tab
            swipe(c, 800, 2000, 300)
    print(f"done: {len(data)} runes")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--what", choices=("items", "runes"), required=True)
    ap.add_argument("--device", default="RFCX20KTG7K")
    a = ap.parse_args()
    c = types.SimpleNamespace(device=a.device)
    d = out_dir()
    if a.what == "items":
        walk_items(c, d / "items.json")
    else:
        walk_runes(c, d / "runes.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
