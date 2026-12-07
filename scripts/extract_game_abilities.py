"""Read the ability screenshots captured by scripts/walk_game_abilities.py.

For every champion folder and form: the table view gives per-level rows
("Cooldown 12 10 8 6", "Base Damage 10 40 70 100", "AD 75% 80% 85% 90%"),
the text view gives the name, tags, cooldown and the full description.
OCR is PaddleOCR through src.ocr (OCR_ENGINE=paddle); nothing is recaptured.

    python -m scripts.extract_game_abilities                    # newest run
    python -m scripts.extract_game_abilities data/captures/game_abilities/2026-12-07 --only 000

Writes <run>/abilities.json.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("OCR_ENGINE", "paddle")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import ocr  # noqa: E402

# Right-hand panel, as fractions of the frame (owner screenshots, 2340x1080).
PANEL = (0.52, 0.06, 0.92, 0.75)
NUM = re.compile(r"^-?\d+(?:\.\d+)?%?$")


def words_in(img: np.ndarray):
    h, w = img.shape[:2]
    x0, y0, x1, y1 = int(PANEL[0] * w), int(PANEL[1] * h), int(PANEL[2] * w), int(PANEL[3] * h)
    crop = img[y0:y1, x0:x1]
    return crop, ocr.read_words(crop)


def rows_of(words, tol=None):
    words = sorted(words, key=lambda wd: wd.y)
    rows, cur = [], []
    for wd in words:
        t = tol or max(8, wd.h * 0.6)
        if cur and abs(wd.y - cur[-1].y) > t:
            rows.append(sorted(cur, key=lambda x: x.x)); cur = []
        cur.append(wd)
    if cur:
        rows.append(sorted(cur, key=lambda x: x.x))
    return rows


def read_cell(crop: np.ndarray, cx: int, cy: int, half_w: int, half_h: int) -> str:
    """One table cell on its own, enlarged: lone digits ("6") and "90%" are
    misread or dropped when OCR sees them inside the whole panel."""
    h, w = crop.shape[:2]
    cell = crop[max(0, cy - half_h):min(h, cy + half_h), max(0, cx - half_w):min(w, cx + half_w)]
    if cell.size == 0:
        return ""
    big = cv2.resize(cell, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    big = cv2.copyMakeBorder(big, 20, 20, 20, 20, cv2.BORDER_REPLICATE)
    text = "".join(wd.text for wd in ocr.read_words(big)).replace(" ", "").replace(",", "")
    text = text.replace("o", "0").replace("O", "0")
    if re.fullmatch(r"%\d+", text):            # mirrored read of "90%"
        text = text[1:][::-1] + "%"
    return text


def read_row(crop: np.ndarray, cols: list[int], cy: int, step: int, hh: int) -> list[str]:
    """All of a row's value cells in ONE enlarged strip, split back into
    columns by x. One OCR call per row instead of one per cell."""
    h, w = crop.shape[:2]
    x0 = max(0, int(cols[0] - step * 0.5)); x1 = min(w, int(cols[-1] + step * 0.5))
    y0 = max(0, int(cy - hh * 0.9)); y1 = min(h, int(cy + hh * 0.9))
    strip = cv2.resize(crop[y0:y1, x0:x1], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    strip = cv2.copyMakeBorder(strip, 20, 20, 20, 20, cv2.BORDER_REPLICATE)
    out = [""] * len(cols)
    for wd in ocr.read_words(strip):
        x = (wd.x - 20) / 3 + x0
        i = min(range(len(cols)), key=lambda k: abs(cols[k] - x))
        t = wd.text.replace(" ", "").replace(",", "").replace("o", "0").replace("O", "0")
        if re.fullmatch(r"%\d+", t):
            t = t[1:][::-1] + "%"
        out[i] += t
    return out


def parse_table(img: np.ndarray) -> dict:
    crop, words = words_in(img)
    rows = rows_of(words)
    out = {"name": None, "cooldownText": None, "rows": {}, "raw": [[w.text for w in r] for r in rows]}
    if rows:
        out["name"] = " ".join(w.text for w in rows[0])
    header = next((r for r in rows if sum(w.text.upper().startswith("LVL") for w in r) >= 2), None)
    cols = [w.x for w in header if w.text.upper().startswith("LVL")] if header else []
    for r in rows:
        texts = [w.text.strip() for w in r]
        if not out["cooldownText"]:
            out["cooldownText"] = next((t for t in texts if re.fullmatch(r"\d+(\.\d+)?s", t)), None)
        if not cols or r is header or r[0].y < header[0].y:
            continue
        label_words = [w for w in r if w.x < cols[0] - (cols[1] - cols[0]) * 0.5]
        label = " ".join(w.text for w in label_words).strip()
        if not label:
            continue
        step = cols[1] - cols[0]
        hh = max(w.h for w in r)
        vals = read_row(crop, cols, r[0].y, step, hh)
        if sum(1 for v in vals if v) < len(cols) - 1:      # strip read lost cells: fall back per cell
            vals = [read_cell(crop, cx, r[0].y, int(step * 0.45), int(hh * 0.9)) for cx in cols]
        if not any(vals):
            continue
        pct = any(v.endswith("%") for v in vals)
        nums = []
        for v in vals:
            m = re.search(r"-?\d+(?:\.\d+)?", v)
            nums.append(float(m.group()) if m else None)
        out["rows"][label + (" (%)" if pct else "")] = nums
    return out


#: Hue (degrees) of coloured tooltip text -> what it means. Measured on
#: captures 2026-12-07: AD ratio orange ~30, physical damage ~20, AP ratio
#: purple ~244, magic damage cyan ~188, crowd control magenta ~312.
def hue_stat(hue: int, text: str) -> str:
    if 10 <= hue < 42:
        return "ad" if "%" in text else "physical"
    if 42 <= hue < 70:
        return "armorOrAs"
    if 70 <= hue < 165:
        return "hp"
    # Cyan/blue is shared by "magic damage" text, mana AND magic resist
    # (audit 2026-12-07: of 74 percentages read here, 5 were really mana), so
    # the colour alone cannot name the stat.
    if 165 <= hue < 215:
        return "magicManaOrMr" if "%" in text else "magic"
    if 215 <= hue < 295:
        return "ap"
    if 295 <= hue < 335:
        return "cc"
    return "crit"


def coloured_spans(crop: np.ndarray, wd) -> list[dict]:
    """Coloured stretches inside one OCR line: a ratio's stat is shown only by
    its colour and icon, so each stretch is OCR'd on its own with its hue."""
    x0, y0 = max(0, int(wd.x - wd.w / 2)), max(0, int(wd.y - wd.h / 2))
    box = crop[y0:y0 + wd.h, x0:x0 + wd.w]
    if box.size == 0:
        return []
    hsv = cv2.cvtColor(box, cv2.COLOR_BGR2HSV)
    mask = (hsv[:, :, 1] > 90) & (hsv[:, :, 2] > 120)
    cols = mask.sum(0) > 0
    out, i, width, gap = [], 0, len(cols), max(4, int(wd.h * 0.8))
    while i < width:
        if not cols[i]:
            i += 1
            continue
        j = last = i
        while j < width and (cols[j] or j - last < gap):
            if cols[j]:
                last = j
            j += 1
        if last - i >= 6:
            seg = box[:, max(0, i - 3):last + 4]
            hue = int(np.median(hsv[:, i:last + 1, 0][mask[:, i:last + 1]]) * 2)
            big = cv2.copyMakeBorder(cv2.resize(seg, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC),
                                     20, 20, 20, 20, cv2.BORDER_REPLICATE)
            text = "".join(w.text for w in ocr.read_words(big))
            out.append({"text": text, "hue": hue, "stat": hue_stat(hue, text)})
        i = j
    return out


def parse_text(img: np.ndarray) -> dict:
    crop, words = words_in(img)
    lines = []
    for row in rows_of(words):
        text = " ".join(w.text for w in row)
        spans = [sp for w in row for sp in coloured_spans(crop, w)]
        lines.append({"text": text, "spans": spans})
    return {"lines": [l["text"] for l in lines], "rich": lines}


def extract_folder(champ: Path) -> dict:
    entry = {}
    for form in sorted(p for p in champ.iterdir() if p.is_dir()):
        abilities = []
        for i in range(5):
            t, tx = form / f"ability{i}_table.png", form / f"ability{i}_text.png"
            ab = {"slot": ["P", "Q", "W", "E", "R"][i]}
            if t.exists():
                ab["table"] = parse_table(cv2.imread(str(t)))
            if tx.exists():
                ab["text"] = parse_text(cv2.imread(str(tx)))
            abilities.append(ab)
        entry[form.name] = abilities
    return entry


def main() -> int:
    """Each champion is saved to <folder>/extracted.json as soon as it is read,
    and skipped when that file exists, so a stopped run resumes. --shard i/n
    takes every n-th folder, for n processes in parallel. --merge writes the
    combined <run>/abilities.json."""
    argv = sys.argv[1:]
    flag = lambda name: argv[argv.index(name) + 1] if name in argv else None  # noqa: E731
    only, shard, merge = flag("--only"), flag("--shard"), "--merge" in argv
    args = [a for k, a in enumerate(argv) if not a.startswith("--") and (k == 0 or argv[k - 1] not in ("--only", "--shard"))]
    run = Path(args[0]) if args else max(p for p in (ROOT / "data/captures/game_abilities").glob("20*") if p.is_dir())
    folders = sorted(p for p in run.iterdir() if p.is_dir() and p.name[0].isdigit())
    if merge:
        names = json.loads((run / "_champions.json").read_text(encoding="utf-8")) if (run / "_champions.json").exists() else {}
        result = {}
        for f in folders:
            out = f / "extracted.json"
            if out.exists():
                result[f.name] = {"champion": names.get(f.name), **json.loads(out.read_text(encoding="utf-8"))}
        (run / "abilities.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"merged {len(result)} of {len(folders)}")
        return 0
    if shard:
        k, n = map(int, shard.split("/"))
        folders = folders[k::n]
    for champ in folders:
        if only and champ.name != only:
            continue
        out = champ / "extracted.json"
        if "--text-only" in argv:
            if not out.exists():
                continue
            entry = json.loads(out.read_text(encoding="utf-8"))
            if any("rich" in (a.get("text") or {}) for f in entry.values() for a in f):
                continue                                   # already re-read
            for form, abilities in entry.items():
                for i, ab in enumerate(abilities):
                    tx = champ / form / f"ability{i}_text.png"
                    if tx.exists():
                        ab["text"] = parse_text(cv2.imread(str(tx)))
            out.write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
            print(champ.name, "text", flush=True)
            continue
        if out.exists() and not only:
            continue
        entry = extract_folder(champ)
        out.write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
        print(champ.name, {f: [a.get("table", {}).get("name") for a in v] for f, v in entry.items()}, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
