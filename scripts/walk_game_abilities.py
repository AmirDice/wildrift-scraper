"""Capture every champion's ability pages from the Wild Rift client itself.

Owner, 2026-12-06: the CN app and our data are each partly wrong, so the
game's own Collection > Champions page is the source. Capture only: this
saves screenshots; scripts/extract_game_abilities.py reads them offline, so a
parsing fix never needs a recapture.

Start on a champion page (Collection > Champions > first champion). Per
champion: for each of the 5 ability icons, tap it, tap the text toggle (T)
and screenshot, tap the table toggle and screenshot. Champions with a form
button (Kayn: Default Form / Darkin / Shadow Assassin) repeat that per form.
Then the right arrow moves to the next champion.

Coordinates were measured on owner screenshots at 2000x923 and are scaled to
the device's real size. Never run during a match: check the phone first.

    python -m scripts.walk_game_abilities --device RFCX20KTG7K --limit 2   # smoke test
    python -m scripts.walk_game_abilities --device RFCX20KTG7K --count 144

Writes data/captures/game_abilities/<date>/<nnn>/{page,form*/ability*_text,_table}.png
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import time
from pathlib import Path

import numpy as np
from PIL import Image
import io

ROOT = Path(__file__).resolve().parents[1]
REF_W, REF_H = 2000, 923            # owner screenshot frame

ICONS = [(192, 517), (283, 517), (374, 517), (465, 517), (556, 517)]
TEXT_TOGGLE = (1755, 100)
TABLE_TOGGLE = (1825, 100)
NEXT = (1875, 690)
# The ability panel dims the next arrow and swallows its tap; a tap on the
# empty middle of the scene closes the panel first (measured 2026-12-06).
CLOSE_PANEL = (700, 700)
RIGHT_RAIL_X = 1882
RAIL_SLOTS = [120, 206, 292, 378, 465]   # 3D/2D, fullscreen, pose, (swap), controller
FORM_MENU_X = 1665
FORM_MENU_Y = [279, 380, 481]


class Phone:
    def __init__(self, device: str):
        self.device = device
        out = subprocess.run(["adb", "-s", device, "shell", "wm", "size"], capture_output=True, text=True).stdout
        w, h = map(int, out.strip().split()[-1].split("x"))
        self.w, self.h = max(w, h), min(w, h)          # landscape

    def xy(self, p):
        return int(p[0] * self.w / REF_W), int(p[1] * self.h / REF_H)

    def tap(self, p, wait=0.8):
        x, y = self.xy(p)
        subprocess.run(["adb", "-s", self.device, "shell", "input", "tap", str(x), str(y)], timeout=20)
        time.sleep(wait)

    def shot(self) -> Image.Image:
        # Raw RGBA, not -p: PNG-encoding 2340x1080 on the phone took ~1.5 s a
        # shot, most of the walk's time. Encoded on the PC when saved instead.
        raw = subprocess.run(["adb", "-s", self.device, "exec-out", "screencap"], capture_output=True, timeout=30).stdout
        w, h = int.from_bytes(raw[0:4], "little"), int.from_bytes(raw[4:8], "little")
        header = len(raw) - w * h * 4
        return Image.frombuffer("RGBA", (w, h), raw[header:], "raw", "RGBA", 0, 1).convert("RGB")


def rail_icon_present(img: Image.Image, phone: Phone, y_ref: int) -> bool:
    """A round button on the right rail: a bright ring on the dark backdrop."""
    x, y = phone.xy((RIGHT_RAIL_X, y_ref))
    r = int(30 * phone.w / REF_W)
    crop = np.asarray(img.crop((x - r, y - r, x + r, y + r)).convert("L"), dtype=float)
    return crop.std() > 28 and crop.max() > 170


def capture_abilities(phone: Phone, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for i, icon in enumerate(ICONS):
        phone.tap(icon, 0.6)
        phone.tap(TEXT_TOGGLE, 0.4)
        phone.shot().save(out / f"ability{i}_text.png")
        phone.tap(TABLE_TOGGLE, 0.4)
        phone.shot().save(out / f"ability{i}_table.png")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--device", default="RFCX20KTG7K")
    ap.add_argument("--count", type=int, default=144)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--forms", action="store_true", help="detect and walk form switchers (off by default)")
    ap.add_argument("--start", type=int, default=0, help="index of the champion currently open")
    a = ap.parse_args()
    phone = Phone(a.device)
    run = ROOT / "data" / "captures" / "game_abilities" / dt.date.today().isoformat()
    run.mkdir(parents=True, exist_ok=True)
    n = min(a.count, a.limit or a.count)
    log = []
    for k in range(a.start, a.start + n):
        d = run / f"{k:03d}"
        page = phone.shot()
        d.mkdir(exist_ok=True)
        page.save(d / "page.png")
        # Five rail buttons means a form switcher sits in slot 4 (Kayn).
        # Off for the main pass (owner, 2026-12-07): bright backgrounds read as a
        # fifth rail button, and the tap landed on the controller (Practice mode
        # prompt). Form champions are captured separately afterwards.
        has_forms = a.forms and rail_icon_present(page, phone, RAIL_SLOTS[4])
        if has_forms:
            for f, y in enumerate(FORM_MENU_Y):
                phone.tap((RIGHT_RAIL_X, RAIL_SLOTS[3]), 1.0)
                phone.tap((FORM_MENU_X, y), 1.5)
                capture_abilities(phone, d / f"form{f}")
            phone.tap((RIGHT_RAIL_X, RAIL_SLOTS[3]), 1.0)
            phone.tap((FORM_MENU_X, FORM_MENU_Y[0]), 1.0)     # back to the default form
        else:
            capture_abilities(phone, d / "form0")
        log.append({"index": k, "forms": 3 if has_forms else 1})
        print(f"{k:03d} captured, forms={'3' if has_forms else '1'}", flush=True)
        (run / "_log.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
        phone.tap(CLOSE_PANEL, 0.6)
        phone.tap(NEXT, 2.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
