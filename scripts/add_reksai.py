"""Add Rek'Sai (released 4 December 2026 UTC, patch 7.3g cycle) to the
hand-kept build files, with LAUNCH BUILDS from our own generator.

Kit text and base stats come from wildriftfire via
`python -m scripts.scrape_champions --only reksai --refresh`. On release day
wildriftfire lists her abilities WITHOUT numbers (every cooldown "0 / 0 / 0",
no damage values), so:

  * ability_formulas.json carries her abilities with every effect listed as
    unmodelled and no invented values; the engine simulates her basic attacks
    and base stats only. Re-run scrape_champions and extract_formulas once the
    values are published.
  * no combo and no hard-CC duration are pinned (Unburrow knocks up, but its
    duration is not published).

Builds: at the owner's request (2026-12-04) she gets three builds from our
build generator instead of wildriftfire's guide build, for people to try while
she has no ladder data:

    standard  "Balanced"     build bias balanced
    damage    "Max damage"   build bias max_damage
    tanky     "Defensive"    build bias max_durability
                             (durability picked the same five items as
                             balanced, so it was not a real third option)

The generator's raw answers are kept in data/launch_builds/reksai/ and this
script only converts them. Generated with:

    ADVISOR_MODEL=gemini-4-hydrogen python -m web.build_advisor \\
        --champion "Rek'Sai" --role Jungle --mode studio --build-bias <bias>

Regenerated the same day once the owner sent the client's ability numbers
(Tencent hero page screenshots): with real damage the engine reshaped Max
damage around Trinity Force and Stridebreaker.

Offline and idempotent:
    python -m scripts.add_reksai
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "launch_builds" / "reksai"
WRF = "https://www.wildriftfire.com/images/runes/"
GENERATED_AT = "2026-12-04"
MODEL = "gemini-4-hydrogen"

VARIANTS = [
    ("standard", "Balanced", "balanced.json"),
    ("damage", "Max damage", "max_damage.json"),
    ("tanky", "Defensive", "max_durability.json"),
]


def _indent_of(raw: str):
    m = re.match(r"\{\n( +)\"", raw)
    return len(m.group(1)) if m else None


def read(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def write_like(rel, value):
    """Rewrite a JSON file keeping its line endings, indent and final newline."""
    path = ROOT / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    norm = raw.replace("\r\n", "\n")
    out = json.dumps(value, ensure_ascii=False, indent=_indent_of(norm))
    if norm.endswith("\n"):
        out += "\n"
    if crlf:
        out = out.replace("\n", "\r\n")
    path.write_bytes(out.encode("utf-8"))


def rune_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("'", "")).strip("-")


def convert(gen: dict, label: str, items: dict, runes: dict) -> dict:
    reasons = {s["item"]: s.get("reason", "") for s in gen.get("itemScores") or []}

    def item(slug, reason=""):
        meta = items[slug]
        out = {"slug": slug, "name": meta["name"], "cost": meta["cost"],
               "icon": meta.get("icon", f"/items/{slug}.webp")}
        if reason:
            out["reason"] = reason
        return out

    def rune(name, reason=""):
        meta = runes.get(name) or {}
        r = {"name": name, "slug": rune_slug(name)}
        if meta.get("tree"):
            r["tree"] = meta["tree"]
        r["icon"] = WRF + r["slug"] + ".png"
        if reason:
            r["reason"] = reason
        return r

    rp, rr = gen["runes"], gen.get("runeReasons") or {}
    minor_reasons = rr.get("minors") or []
    page = {
        "keystone": rune(rp["keystone"], rr.get("keystone", "")),
        "primaryTree": rp.get("primaryTree", ""),
        "treeMinors": [rune(n, minor_reasons[i] if i < len(minor_reasons) else "")
                       for i, n in enumerate(rp.get("minors") or [])],
        "flexMinor": rune(rp["flex"], rr.get("flex", "")) if rp.get("flex") else None,
    }
    core = [item(s, reasons.get(s, "")) for s in gen["items"]]
    t2, t3 = gen.get("boots"), gen.get("bootsUpgrade")
    situational = []
    for s in gen.get("situational") or []:
        if s.get("item") in items and s.get("replaces"):
            x = item(s["item"])
            x.update({"when": s.get("when", ""), "replaces": s["replaces"],
                      "atPosition": s.get("atPosition") or s.get("insertAtPosition")})
            situational.append(x)
    return {
        "summary": " ".join(gen.get("why") or []),
        "label": label,
        "why": gen.get("why") or [],
        "trustTier": "experimental",
        "buildScore": gen.get("buildScore"),
        "coreBuild": core,
        "boots": item(t3 or t2, gen.get("bootsReason", "")) if (t3 or t2) else None,
        "bootsEarly": item(t2) if t2 and t3 else None,
        "bootsPurchaseAfter": gen.get("bootsPurchaseAfter"),
        "bootsUpgradeAfter": gen.get("bootsUpgradeAfter"),
        "enchantment": None,
        "situational": situational,
        "situationalRunes": [],
        "summoners": [dict(s, reason=gen.get("summonerReason", "")) if i == 0 else s
                      for i, s in enumerate(gen.get("summoners") or [])],
        "runes": page,
        "playGuide": gen.get("playGuide"),
    }


def build_record() -> dict:
    engine = read("web-next/src/data/engine.json")
    items, runes = engine["items"], engine["runes"]
    builds = {}
    for key, label, fname in VARIANTS:
        gen = json.loads((SRC / fname).read_text(encoding="utf-8"))
        builds[key] = convert(gen, label, items, runes)
    return {
        "name": "Rek'Sai", "class": "Bruiser", "role": "Jungle", "damageProfile": "ad-bruiser",
        "canOneshot": False,
        "variants": [k for k, _, _ in VARIANTS],
        "builds": builds,
        "launch": {
            "generatedAt": GENERATED_AT,
            "model": MODEL,
            "note": "Her ability numbers come from the in-game hero page, so the engine "
                    "scored her real damage; the Burrowed abilities' numbers are not "
                    "published yet and are left out.",
        },
        "synergyNotes": [
            "Burrow and Tunnel move her under the map; Unburrow is her engage and her knock-up.",
            "Void Rush finishes targets she has already damaged, so early damage items pay off twice.",
        ],
    }


def main():
    rec = build_record()
    for rel in ("data/champion_builds.json", "web-next/src/data/builds.json"):
        data = read(rel)
        data["Rek'Sai"] = rec
        write_like(rel, data)
    print("Rek'Sai: three launch builds written ("
          + ", ".join(f"{k}={rec['builds'][k]['label']}" for k in rec["variants"]) + ")")


if __name__ == "__main__":
    main()
