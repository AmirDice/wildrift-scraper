"""Fetch every Wild Rift item's recipe (build path) from wildriftguides.com.

Each item page there renders its build path as a nested list of
`a.build-node` links (item slug in the href, gold cost in
`.build-node-cost`), the same tree the game shows: a finished item, the
components it combines, and theirs in turn. robots.txt allows crawling
("Allow: /"); pages are fetched one at a time with a pause.

Output: data/item_build_paths.json (+ a web copy)

NOT data/item_recipes.json: that older file (component NAMES from the 7.3
patch notes) is read by web/build_advisor.py and web/fight_engine.py and
must not be overwritten.

    {
      "source": "...", "generatedAt": "...",
      "items": {
        "black-cleaver": {
          "name": "Black Cleaver", "cost": 3000,
          "from": ["kindlegem", "phage"],           # direct components
          "tree": {"slug": "black-cleaver", "cost": 3000,
                   "from": [{"slug": "kindlegem", "cost": 1000, "from": [...]}, ...]}
        }, ...
      }
    }

Keyed by OUR slugs: the two sites agree on slugs except for a handful,
mapped in ALIASES. Components (Kindlegem, Phage, ...) are included as
entries too, so a reader can walk any tree. Used by the item pages and by
the overlay's recall prompt ("you have 1300 gold: buy X").

Run from the repository root:
    python -m scripts.fetch_item_recipes
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "item_build_paths.json"
WEB_OUT = ROOT / "web-next" / "src" / "data" / "item_build_paths.json"
BASE = "https://www.wildriftguides.com"
UA = {"User-Agent": "Mozilla/5.0 (WrTrueMeta item recipes; +https://wrtruemeta.com/contact)"}
# theirs -> ours
ALIASES = {"staff-of-flowing-waters": "staff-of-flowing-water"}


def get(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


class TreeParser(HTMLParser):
    """Builds the FIRST build-path tree on the page from nested ul/li/a.build-node."""

    def __init__(self) -> None:
        super().__init__()
        self.root: dict | None = None
        self.stack: list[dict] = []        # open nodes, by li depth
        self.li_depth = 0
        self.node_depth: list[int] = []    # li depth at which each stacked node opened
        self.in_cost = False
        self.done = False
        self.current: dict | None = None

    def handle_starttag(self, tag, attrs):
        if self.done:
            return
        a = dict(attrs)
        if tag == "li":
            self.li_depth += 1
        elif tag == "a" and "build-node" in (a.get("class") or "").split():
            m = re.match(r"/items/([a-z0-9-]+)", a.get("href") or "")
            if not m:
                return
            node = {"slug": m.group(1), "name": a.get("title") or m.group(1), "cost": None, "from": []}
            # close nodes that belong to a shallower or equal li level
            while self.node_depth and self.node_depth[-1] >= self.li_depth and self.root is not None:
                self.node_depth.pop()
                self.stack.pop()
            if self.root is None:
                self.root = node
            elif self.stack:
                self.stack[-1]["from"].append(node)
            else:
                return
            self.stack.append(node)
            self.node_depth.append(self.li_depth)
            self.current = node
        elif tag == "span" and "build-node-cost" in (a.get("class") or "").split():
            self.in_cost = True

    def handle_endtag(self, tag):
        if self.done:
            return
        if tag == "li":
            self.li_depth -= 1
            if self.root is not None and self.li_depth < (self.node_depth[0] if self.node_depth else 0):
                self.done = True
        elif tag == "span":
            self.in_cost = False

    def handle_data(self, data):
        if self.in_cost and self.current is not None and self.current["cost"] is None:
            digits = re.sub(r"[^0-9]", "", data)
            if digits:
                self.current["cost"] = int(digits)


def _text(fragment: str) -> str:
    import html as _html
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def page_details(page: str) -> tuple[list[str], list[str]]:
    """The item page's "Stats" list ("+400 Health") and "Official Effects"
    paragraphs, as plain text. Components are not in our item catalogue, so
    this is where the items page gets their stats from."""
    stats, effects = [], []
    m = re.search(r"<h2[^>]*>Stats</h2>\s*<ul[^>]*>(.*?)</ul>", page, re.S)
    if m:
        stats = [t for t in (_text(li) for li in re.findall(r"<li[^>]*>(.*?)</li>", m.group(1), re.S)) if t]
    m = re.search(r"<h2[^>]*>Official Effects</h2>\s*<div[^>]*>(.*?)</div>", page, re.S)
    if m:
        effects = [t for t in (_text(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", m.group(1), re.S)) if t]
    return stats, effects


def ours(slug: str) -> str:
    return ALIASES.get(slug, slug)


def remap(node: dict) -> dict:
    return {"slug": ours(node["slug"]), "name": node["name"], "cost": node["cost"],
            "from": [remap(child) for child in node["from"]]}


ICON_DIR = ROOT / "web-next" / "public" / "items"


def attach_icons(out: dict) -> int:
    """Give every item and tree node OUR OWN local icon path when we have one
    (web-next/public/items); the source site's images are never hotlinked.
    Returns how many items still have no icon."""
    have = {p.stem: f"/items/{p.name}" for p in ICON_DIR.iterdir() if p.is_file()}
    missing = 0

    def walk(node: dict) -> None:
        node["icon"] = have.get(node["slug"])
        for child in node["from"]:
            walk(child)

    for slug, item in out["items"].items():
        # The source prints a placeholder where it has no effect text yet.
        item["effects"] = [e for e in item.get("effects") or [] if e != "No effect details available yet."]
        item["icon"] = have.get(slug)
        missing += item["icon"] is None
        walk(item["tree"])
    return missing


def write(out: dict) -> None:
    """Full trees for the pipeline; the web copy keeps only direct components
    (the items page ships in the browser, and every component is itself an
    entry, so the tree can still be walked one level at a time)."""
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    slim = {"source": out["source"], "generatedAt": out["generatedAt"],
            "items": {slug: {k: item.get(k) for k in ("name", "cost", "category", "from", "icon", "stats", "effects")}
                      for slug, item in out["items"].items()}}
    WEB_OUT.write_text(json.dumps(slim, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> int:
    if "--icons-only" in sys.argv:
        out = json.loads(OUT.read_text(encoding="utf-8"))
        missing = attach_icons(out)
        write(out)
        print(f"icons attached; {missing} items without a local icon")
        return 0
    listing = get(f"{BASE}/items")
    slugs = sorted(set(re.findall(r'href="/items/([a-z0-9-]+)"', listing)))
    print(f"{len(slugs)} item pages")
    # The listing embeds one record per item (name, category, gold). Items
    # with nothing to combine -- basic components, starter and support
    # items -- have no build-path tree on their page; they come from here.
    flat_listing = listing.replace('\\"', '"')
    meta = {m.group(1): {"name": m.group(2), "category": m.group(3), "cost": int(m.group(4))}
            for m in re.finditer(r'\{"id":"([a-z0-9-]+)","slug":"[a-z0-9-]+","name":"([^"]+)",'
                                 r'"category":"([a-z]+)","tier":"[a-z]+","goldCost":(\d+)', flat_listing)}
    print(f"{len(meta)} item records in the listing")
    items, failed, flat = {}, [], []
    for i, slug in enumerate(slugs, 1):
        try:
            page = get(f"{BASE}/items/{slug}")
            p = TreeParser()
            p.feed(page)
            tree = p.root
            stats, effects = page_details(page)
        except Exception as error:  # noqa: BLE001 - report and continue
            failed.append(f"{slug} ({error})")
            continue
        if not tree or tree["slug"] != slug:
            m = meta.get(slug)
            if not m:
                failed.append(f"{slug} (no build path and no listing record)")
                continue
            tree = {"slug": slug, "name": m["name"], "cost": m["cost"], "from": []}
        tree = remap(tree)
        items[ours(slug)] = {"name": tree["name"], "cost": tree["cost"],
                             "category": (meta.get(slug) or {}).get("category"),
                             "stats": stats, "effects": effects,
                             "from": [child["slug"] for child in tree["from"]], "tree": tree}
        if not tree["from"]:
            flat.append(slug)
        if i % 25 == 0:
            print(f"  {i}/{len(slugs)}")
        time.sleep(0.5)

    if len(items) < len(slugs) * 0.9:
        print(f"REFUSED: only {len(items)} of {len(slugs)} pages gave a build path. Failed: {failed[:10]}")
        return 2
    out = {"source": f"{BASE}/items (per-item build path)",
           "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "items": dict(sorted(items.items()))}
    no_icon = attach_icons(out)
    write(out)
    print(f"{no_icon} items without a local icon")
    print(f"wrote {OUT.relative_to(ROOT)} and the web copy: {len(items)} items, "
          f"{len(flat)} with no components (basic items), {len(failed)} failed")
    if failed:
        print("  failed:", failed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
