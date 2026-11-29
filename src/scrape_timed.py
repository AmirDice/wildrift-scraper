"""Timer-driven manual-scroll scraper.

Wild Rift's leaderboard refreshes every ~60 seconds at the back-from-profile
transition. So the strategy is:

  1. Run a window: scrape profiles back-to-back from a known starting rank.
  2. Before starting a NEW profile, check elapsed time. If finishing the
     profile would push us past the refresh threshold, stop the window early
     rather than getting caught mid-scrape.
  3. Tell you exactly which rank to scroll to next. You scroll the
     leaderboard manually, press Enter, and the next window starts.

Works with any ADB device — emulator OR a phone over USB. Just point
--device at the right ADB serial:

    # emulator (MuMu default)
    python -m src.scrape_timed --target Aatrox --device 127.0.0.1:7555

    # physical phone via USB (run `adb devices` to find the serial)
    python -m src.scrape_timed --target Aatrox --device ABCD1234

Tune --window-duration (when to call it quits in a window) and
--expected-profile-time (how long one full tap chain takes) based on what
you measure. The bot prints both after every window so you can see how it
performs and adjust.

Pause: press 'p' (Windows only). Bot finishes the current profile, then
waits for Enter.

Usage:
    python -m src.scrape_timed --target Aatrox --n 200 \\
        --window-duration 55 --expected-profile-time 6 --profiles-per-window 20
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import subprocess
import threading
import time
import traceback
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from .adb_client import ADBClient, ADBError
from .config import (
    LEADERBOARD_LAYOUT,
    resolve_badge_calibration,
    LEADERBOARD_CHAMPION_TAB,
    LEADERBOARD_TAB_BAR_REGION,
    MAIN_MENU_LEADERBOARD_BADGE,
    MAIN_MENU_PLAY_REGION,
    MAIN_MENU_PLAY_WORDS,
    MAIN_MENU_PANEL_REGION,
    MAIN_MENU_PANEL_WORDS,
    MAIN_MENU_NAME_REGION,
    QUIT_DIALOG_CANCEL,
    QUIT_DIALOG_REGION,
    ROWS_PER_PAGE,
    CN_ANONYMOUS_NAME_MARKERS,
    CN_HIDDEN_PROFILE_MARKERS,
    SCREEN_2_BADGE_X_RANGE,
    SCREEN_LIST_Y_RANGE,
    SCREEN_2_NAME_HEIGHT,
    SCREEN_2_NAME_X_RANGE,
    SCREEN_1_PORTRAIT_X,
    SCREEN_1_ROW_TAP_X,
    SCREEN_2_PORTRAIT_X,
    PROFILE_BACK_POINT,
    QUIT_DIALOG_CONFIRM,
    SCREEN_2_BACK_POINT,
    SCREEN_2_BOOK,
    SCREEN_2_BUILD_CLOSE,
    SCREEN_2_NAME_Y_OFFSET,
    SCREEN_5_OCR_REGION,
    SCREEN_5_STATS_TAB,
    STATS_LIST_TOGGLE,
    STATS_QUEUE_DROPDOWN,
    STATS_QUEUE_OPTIONS,
    load_calibration,
    load_screen_points,
    save_calibration,
    badge_band_plausible,
)
# Champion identity moved from OCR to portrait matching in the 2026-09-25
# relayout: the CHAMPION tab no longer renders champion names as text.
from .icon_match import (
    leaderboard_state,
    read_champion_portraits,
    read_selected_champion,
    scan_champion_rows_by_portrait,
)
from . import collection_progress
from .navigator import LeaderboardNavigator
from .ocr import (
    _run_paddle,
    locate_badge_column,
    read_champion_name,
    read_player_name,
    read_rank_badge,
    read_text,
    scan_champion_rows,
    scan_visible_ranks,
)
from .storage import CSVWriter, LeaderboardRow
from .strip import find_target_in_strip


# ---- pause key polling (Windows-only) ----
if os.name == "nt":
    import msvcrt

    def _key_pressed() -> str | None:
        if msvcrt.kbhit():
            ch = msvcrt.getch()
            if ch in (b"\x00", b"\xe0"):
                msvcrt.getch()
                return None
            try:
                return ch.decode("utf-8").lower()
            except UnicodeDecodeError:
                return None
        return None
else:
    def _key_pressed() -> str | None:
        return None


def _handle_pause(window_start: float) -> float:
    """Pause until user presses Enter. Returns how long the pause lasted so
    the caller can shift its window_start_time forward by that amount (paused
    time shouldn't count against the window budget)."""
    print("\n=== PAUSED ===  fix Wild Rift state, then press Enter to resume")
    pause_start = time.time()
    input()
    print("=== RESUMED ===\n")
    return time.time() - pause_start


class PauseRequested(Exception):
    """Raised mid-profile when user presses 'p' so the caller can abort
    cleanly, prompt for state recovery, and retry the same rank."""
    pass


def _ensure_gemini_key() -> bool:
    """True if GEMINI_API_KEY is available. Falls back to reading it out of
    web-next/.env.local (where it already lives for the site) so the scraper
    works without exporting it separately."""
    if os.environ.get("GEMINI_API_KEY"):
        return True
    env_file = Path(__file__).resolve().parent.parent / "web-next" / ".env.local"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*GEMINI_API_KEY\s*=\s*(.+?)\s*$", line)
            if m:
                os.environ["GEMINI_API_KEY"] = m.group(1).strip().strip('"')
                print("[gemini] using GEMINI_API_KEY from web-next/.env.local")
                return True
    return False


class NameReader:
    """Async page-level name/score reader for the leaderboard screen.

    One Gemini call reads ALL visible rows (rank, name, score) — including the
    CJK names Tesseract cannot read. Calls run on a background thread so they
    are off the critical path: fire on the pre-tap screenshot, collect at
    CSV-write time. Because one page yields 4-5 ranks per call, "submit only
    when the current rank is unknown" naturally batches to one call per page.
    """

    def __init__(self, model: str) -> None:
        self._model = model
        self._pool = ThreadPoolExecutor(max_workers=1)
        self._lock = threading.Lock()
        self._names: dict[int, str] = {}
        self._scores: dict[int, int] = {}
        self._pending: Future | None = None
        self._errors = 0

    def cached(self, rank: int) -> str | None:
        with self._lock:
            return self._names.get(rank)

    def cached_score(self, rank: int) -> int | None:
        with self._lock:
            return self._scores.get(rank)

    def maybe_submit(self, img: np.ndarray, rank: int) -> None:
        """Queue a page read if `rank` is unknown and nothing is in flight."""
        if self._errors >= 3:  # repeated API failures: stop burning time
            return
        with self._lock:
            if rank in self._names:
                return
            if self._pending is not None and not self._pending.done():
                return
            self._pending = self._pool.submit(self._read, img.copy())

    def _read(self, img: np.ndarray) -> None:
        try:
            from .gemini_ocr import read_leaderboard
            rows = read_leaderboard(img, model=self._model)
        except Exception as e:  # noqa: BLE001 -- network/API: names just stay Tesseract
            self._errors += 1
            print(f"  [gemini-names] read failed ({e}); Tesseract fallback stays in effect")
            return
        with self._lock:
            for r in rows:
                if r.player_name:
                    self._names[r.rank] = r.player_name
                if r.score is not None:
                    self._scores[r.rank] = r.score

    def get(self, rank: int, timeout: float = 3.0) -> str | None:
        """Wait briefly for an in-flight read, then return the cached name."""
        pending = self._pending
        if pending is not None and self.cached(rank) is None:
            try:
                pending.result(timeout=timeout)
            except Exception:  # noqa: BLE001 -- timeout or read error: use fallback
                pass
        return self.cached(rank)


def _check_pause_or_raise() -> None:
    """Poll the keyboard; if 'p' was pressed, raise PauseRequested. Caller
    catches it, pauses, and retries the same rank on resume."""
    if _key_pressed() == "p":
        raise PauseRequested()



#: The phone dims the game to a near-black "Power-saving mode enabled. Tap
#: anywhere to return to the game." screen when it sits idle, and a slow retry
#: loop is exactly how the scraper goes idle. Every frame after that is the
#: overlay, so a run can burn its remaining hours reading a black screen.
#:
#: Measured on a captured overlay against real leaderboard frames:
#:     overlay      mean  16.7   pixels>100  0.29%
#:     leaderboard  mean  42-54  pixels>100  4.3-11%
#: Brightness is the cheap gate and runs on every frame; the TEXT confirms it,
#: so an ordinary dark loading frame is never tapped.
POWER_SAVING_MAX_MEAN = 25.0
POWER_SAVING_MAX_BRIGHT_FRAC = 0.015
POWER_SAVING_WORDS = ("power-saving", "power saving", "tap anywhere")



def roster_size() -> int:
    """How many champions a complete collection covers.

    Read from the roster rather than taken from --champions, because that flag
    is a stop condition for one run and has been wrong against the real roster
    (144 passed for 142 champions, so the site read 98% at 141/144). Falls back
    to the icon templates, then to a constant, so a missing file degrades the
    number instead of taking the scrape down.
    """
    try:
        roster = json.loads(
            (Path(__file__).resolve().parent.parent / "web-next" / "src" /
             "data" / "roster.json").read_text(encoding="utf-8"))
        if isinstance(roster, dict) and roster:
            return len(roster)
        if isinstance(roster, list) and roster:
            return len(roster)
    except Exception:  # noqa: BLE001 -- never break a scrape over a count
        pass
    try:
        from .icon_match import champion_templates
        n = len(champion_templates())
        if n:
            return n
    except Exception:  # noqa: BLE001
        pass
    return 142


#: Returned in the player-name slot when a CN row was skipped because the
#: profile is hidden. Distinct from None, which means "the name could not be
#: read" -- those are worth retrying and these are not.
ANONYMOUS_CN = "<anonymous-cn>"

#: Half the CN row pitch. Rows are ~150px apart, so a window this tall around
#: the tap point always contains the row's own name and never the neighbour's.
_CN_ROW_HALF = 75
#: The score line that sits ~38px UNDER every name ("评分：14250"). It is not a
#: name, and OCR mangles it variously (平分, 中力, or just the digits), so the
#: filter has to catch the shape rather than the exact characters.
_CN_SCORE_LINE = re.compile(r"^(?:[评平苹][分价]|中力)|^[\d\s,.:：]+$")


def read_cn_row_name(image, tap_y: int) -> str | None:
    """The player name on the CN row at `tap_y`.

    FINDS the name rather than assuming an offset. Measured across one
    champion's 12 rows, the name sits anywhere from 60px above the tap point
    to 58px below it -- the fixed EU/NA offset landed on the name for some
    rows and on the score line underneath for others, which is how half the
    hidden profiles went unnoticed: 3 of 6 detected.

    So: read a window half a row tall, discard the score lines, and take
    whichever remains closest to the tap point.
    """
    x0, x1 = SCREEN_2_NAME_X_RANGE
    top = max(0, tap_y - _CN_ROW_HALF)
    bottom = min(image.shape[0], tap_y + _CN_ROW_HALF)
    crop = image[top:bottom, x0:x1]
    if crop.size == 0:
        return None
    try:
        _text, _score, words = _run_paddle(crop)
    except Exception:  # noqa: BLE001 -- OCR backend missing; caller copes
        return None
    best, best_dy = None, None
    for word in words:
        label = (word.text or "").strip()
        if not label or _CN_SCORE_LINE.match(label):
            continue
        dy = abs((top + word.y) - tap_y)
        if best_dy is None or dy < best_dy:
            best, best_dy = label, dy
    return best


def looks_anonymous_cn(name: str | None) -> bool:
    """True when a CN leaderboard row belongs to a hidden profile.

    CN lets a player hide their profile. The row keeps its real rank and
    score, but the name reads "匿名玩家" and there is nothing behind it:
    tapping through shows a brief toast and a "shy" panel. Only CN does
    this, so callers gate on the region rather than paying for the check --
    an extra on-device name read -- on EU and NA.
    """
    if not name:
        return False
    return any(m in name for m in CN_ANONYMOUS_NAME_MARKERS)


def looks_hidden_profile_cn(image) -> bool:
    """True when the screen is CN's "this player is shy" panel, not a profile.

    The safety net behind the name check, and the reason it is worth having:
    the tap chain never confirms a profile opened, so without this it would
    screenshot the ranking screen as a profile and then fire the next two
    taps into it, which can navigate away and desync every champion after.
    """
    from .ocr import GENERAL_TESSERACT_CONFIG, read_text
    try:
        text = (read_text(image, GENERAL_TESSERACT_CONFIG).text or "")
    except Exception:  # noqa: BLE001 -- a failed read is not evidence either way
        return False
    return any(m in text for m in CN_HIDDEN_PROFILE_MARKERS)


def looks_like_power_saving(img) -> bool:
    """Whether this frame is the device's power-saving overlay."""
    if img is None or getattr(img, "size", 0) == 0:
        return False
    try:
        grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
        if float(grey.mean()) > POWER_SAVING_MAX_MEAN:
            return False
        if float(np.mean(grey > 100)) > POWER_SAVING_MAX_BRIGHT_FRAC:
            return False
        h, w = grey.shape[:2]
        band = img[int(h * 0.60):int(h * 0.70), int(w * 0.25):int(w * 0.75)]
        from .ocr import GENERAL_TESSERACT_CONFIG, read_text
        text = (read_text(band, GENERAL_TESSERACT_CONFIG).text or "").lower()
        return any(word in text for word in POWER_SAVING_WORDS)
    except Exception:  # noqa: BLE001 -- detection is best effort
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", default="Aatrox", help="Champion whose winrate to extract per player")
    parser.add_argument("--n", type=int, default=200, help="Total ranks to scrape across all windows")
    parser.add_argument("--start-rank", type=int, default=1)
    parser.add_argument("--profiles-per-window", type=int, default=20,
                        help="Hard cap on profiles per window. Most windows will hit the time cap first.")
    parser.add_argument("--window-duration", type=float, default=55.0,
                        help="Soft deadline (seconds). Bot won't START a profile if elapsed + expected-profile-time would exceed this.")
    parser.add_argument("--expected-profile-time", type=float, default=4.0,
                        help="Rough seconds per full tap chain on YOUR setup. Used only to decide whether the next profile fits in the window budget. Tune based on the per-window summary the bot prints.")
    parser.add_argument("--device", default="127.0.0.1:7555",
                        help="ADB device — emulator IP:port OR phone USB serial")
    parser.add_argument("--no-connect", action="store_true")
    parser.add_argument("--step-wait", type=float, default=0.8,
                        help="Wait after each tap. Lower if your device's UI transitions are fast.")
    parser.add_argument("--profile-wait", type=float, default=1.0,
                        help="Wait after tapping VIEW PROFILE. Separate from "
                             "--step-wait because it is a full page load, not "
                             "a popup: it was hardcoded at 1.0s and ignored "
                             "--step-wait entirely. It is the single longest "
                             "wait per rank, so lower it first if a run feels "
                             "slow -- but the profile frame is the only source "
                             "of the season and peak ranks, so too low "
                             "captures a half-rendered page.")
    parser.add_argument("--tap-hold-ms", type=int, default=60,
                        help="How long each tap is held (ms). 60 is fast and reliable; raise if taps get dropped.")
    parser.add_argument("--output", type=Path, default=Path("data/winrates.csv"))
    parser.add_argument("--save-screenshots", action="store_true")
    parser.add_argument("--max-strip-swipes", type=int, default=3)
    parser.add_argument("--strip-swipe-scale", type=float, default=0.7)
    parser.add_argument("--strip-swipe-duration-ms", type=int, default=400)
    parser.add_argument("--max-retries-per-player", type=int, default=2)
    parser.add_argument("--no-rank-check", action="store_true",
                        help="Skip the pre-tap rank-badge OCR check (faster but won't catch unexpected refreshes)")
    parser.add_argument("--auto-scroll", action="store_true",
                        help="Tap-by-detection mode: read the rank badges to find rows, travel to the "
                             "target rank automatically (fling + slow-drag correction), and recover from "
                             "leaderboard snap-backs without manual scrolling. Falls back to a manual "
                             "prompt whenever detection is lost.")
    parser.add_argument("--badge-x", default=None,
                        help="Rank-badge column x-range as 'x0,x1' (auto-located and remembered if omitted)")
    parser.add_argument("--gemini-names", action="store_true",
                        help="Read player names + scores with one async Gemini call per leaderboard page "
                             "(handles CJK names Tesseract cannot read; off the critical path). "
                             "Tesseract stays as the fallback.")
    parser.add_argument("--gemini-strip", action="store_true",
                        help="Read the screen-5 champion strip with one structured Gemini call per frame "
                             "instead of ~4 Tesseract passes. Falls back to Tesseract on any API error.")
    parser.add_argument("--gemini-model", default="gemini-3.5-flash-lite",
                        help="Gemini model for --gemini-names / --gemini-strip")
    parser.add_argument("--capture-only", action="store_true",
                        help="Fastest mode: save screenshots + a manifest instead of reading anything "
                             "on the critical path (no strip OCR, no swipes, no live name read). "
                             "Extract afterwards with: python -m src.extract_frames <capture dir>")
    parser.add_argument("--capture-dir", type=Path, default=None,
                        help="Where --capture-only sessions are stored. Leave it out: with "
                             "--region the run folder is chosen for you, "
                             "data/captures/<region>/<date>/, resuming an unfinished run "
                             "and starting a new dated one only once every champion is done "
                             "(src/capture_runs.py)")
    parser.add_argument("--new-run", action="store_true",
                        help="Start a new dated run even though the current one is unfinished "
                             "(the unfinished run is archived as it is)")
    parser.add_argument("--builds", action="store_true",
                        help="capture-only: also capture each player's BUILD popup (book icon "
                             "on the right rail; ~2s/profile)")
    parser.add_argument("--region", choices=["EU", "NA", "SEA", "CN"], default=None,
                        help="Which server this run collects. Publishes live progress to "
                             "the site's collection bar. There is no way to read the region "
                             "off the device, so it is declared here; without it nothing is "
                             "published, which is safer than mislabelling a run and "
                             "overwriting another server's progress.")
    parser.add_argument("--champions", type=int, default=0,
                        help="Carousel mode: process this many champions from the CHAMPION tab, "
                             "navigating rows by name OCR and returning after each top-N capture. "
                             "Requires --auto-scroll --capture-only.")
    parser.add_argument("--auto-extract", action="store_true",
                        help="Carousel: launch offline extraction for each finished champion in "
                             "the background, so capture and extraction overlap")
    parser.add_argument("--manual-label", action="store_true",
                        help="Carousel: when the champion label cannot be read, ASK instead of "
                             "backing out. Types the name yourself and the capture proceeds. "
                             "For the champions whose label never OCRs (Vi, Master Yi, ...); "
                             "needs someone at the keyboard.")
    parser.add_argument("--only", default="",
                        help="Carousel: comma-separated champions to process, skipping every "
                             "other row. Use for a targeted re-scrape ('Veigar,Shen,Nami'); "
                             "unlike --skip-existing it does NOT care whether a champion "
                             "already has a complete session, so it can redo one.")
    parser.add_argument("--exclude", default="",
                        help="Carousel: comma-separated champions to SKIP. The mirror of "
                             "--only, for the common case of 'everything except these'. "
                             "Patch week is the reason it exists: a champion changed "
                             "yesterday has a win rate that is still moving, so it is "
                             "collected LAST, in a second run, once the rest are done "
                             "and its numbers have had more hours to settle.")
    parser.add_argument("--skip-existing", action="store_true",
                        help="Carousel: skip champions that already have a near-complete capture "
                             "session under --capture-dir (resume overnight runs)")
    parser.add_argument("--unattended", action="store_true",
                        help="Never block on a keyboard prompt when detection is lost: abandon the "
                             "current champion and move on. Abandoned champions stay below the "
                             "--skip-existing completeness bar, so the next run redoes them.")
    parser.add_argument("--stats", action="store_true",
                        help="capture-only: also capture the STATS page for "
                             "BOTH queues (Ranked + Legendary Ranked; ~5s/profile)")
    parser.add_argument("--refresh-after-hours", "--restart-hours", dest="refresh_after_hours",
                        type=float, default=0.0,
                        help="Carousel maintenance restart interval, in hours. OFF by "
                             "default: the game is closed and relaunched only between "
                             "completed champions, and only if you ask for it. Pass e.g. "
                             "2 to restore the old two-hour cycle.")
    parser.add_argument("--app-start-timeout", type=float, default=75.0,
                        help="Maximum seconds to wait for Wild Rift's main menu after a "
                             "maintenance restart (the normal load is about 40s).")
    parser.add_argument("--app-package", default="com.riotgames.league.wildrift",
                        help="Android package launched after a maintenance restart.")
    parser.add_argument("--maintenance-test", action="store_true",
                        help="Run only the close/relaunch/leaderboard-recovery cycle on the "
                             "currently selected leaderboard champion; do not scrape ranks.")
    args = parser.parse_args()

    if args.maintenance_test:
        # Enter the carousel setup so the exact same recovery closure is used,
        # but short-circuit before a champion/rank capture begins.
        args.auto_scroll = True
        args.capture_only = True
        args.champions = 1

    if args.champions and not (args.auto_scroll and args.capture_only):
        print("error: --champions requires --auto-scroll --capture-only", file=sys.stderr)
        return 1

    # Resolve --only NOW, not at match time. A typo'd champion would otherwise
    # be a silent no-op: the run would sweep the whole list, match nothing, and
    # report "end of the champion list" after a quiet hour.
    if args.manual_label and args.unattended:
        print("note: --manual-label still blocks for the label prompt; --unattended covers "
              "everything else (lost navigation, recovery).")

    # Built unconditionally: --only resolves against it up front, and the
    # --manual-label prompt resolves against it mid-run.
    from .champions import CHAMPIONS
    by_key = {re.sub(r"[^a-z]", "", c.lower()): c for c in CHAMPIONS}

    only: set[str] = set()
    if args.only:
        unknown = []
        for raw in args.only.split(","):
            raw = raw.strip()
            if not raw:
                continue
            hit = by_key.get(re.sub(r"[^a-z]", "", raw.lower()))
            (only.add(hit) if hit else unknown.append(raw))
        if unknown:
            print(f"error: --only does not recognise {unknown}. Names must match "
                  f"src/champions.py.", file=sys.stderr)
            return 1
        if not args.champions:
            args.champions = len(only)
        print(f"restricted to {len(only)} champion(s): {', '.join(sorted(only))}")

    # Resolved here rather than at match time, for the same reason --only is:
    # a typo would otherwise mean a champion silently collected anyway, and
    # nobody would notice until the numbers were already in the table.
    skip: set[str] = set()
    if args.exclude:
        unknown = []
        for raw in args.exclude.split(","):
            raw = raw.strip()
            if not raw:
                continue
            hit = by_key.get(re.sub(r"[^a-z]", "", raw.lower()))
            (skip.add(hit) if hit else unknown.append(raw))
        if unknown:
            print(f"error: --exclude does not recognise {unknown}. Names must match "
                  f"src/champions.py.", file=sys.stderr)
            return 1
        if only & skip:
            print(f"error: {sorted(only & skip)} is in both --only and --exclude.",
                  file=sys.stderr)
            return 1
        print(f"excluding {len(skip)} champion(s): {', '.join(sorted(skip))}")

    # The run folder, resolved once, before anything is written. Resuming an
    # unfinished run is the default so a crashed night or a recapture of the
    # stragglers lands in the same collection; a new date starts only when
    # every champion on the roster reached rank --n.
    if args.capture_only and args.capture_dir is None:
        if not args.region:
            print("error: --capture-only needs --region (or an explicit --capture-dir) "
                  "so the session lands in the right region's run", file=sys.stderr)
            return 1
        from .capture_runs import run_for_ladder
        from .capture_runs import ladder_completed
        args.capture_dir = run_for_ladder(args.region, args.n, new_run=args.new_run)
        print(f"capture run        : {args.capture_dir}")
        # Resuming means skipping what is done; without it a resumed run
        # would recapture every finished champion. --only still redoes the
        # champions it names, which is what it is for.
        if ladder_completed(args.capture_dir, args.n) and not args.only and not args.skip_existing:
            args.skip_existing = True
            print("resuming           : champions already captured in this run are skipped")
    elif args.capture_dir is None:
        args.capture_dir = Path("data/captures")

    capture_dir: Path | None = None
    if args.capture_only:
        if not args.champions:
            # One directory per session so reruns never mix frames. Carousel
            # mode creates a fresh directory per champion instead.
            stamp = time.strftime("%Y%m%d_%H%M")
            capture_dir = args.capture_dir / f"{args.target.lower().replace(' ', '-')}_{stamp}"
            capture_dir.mkdir(parents=True, exist_ok=True)
        # Live Gemini is pointless here -- extraction happens offline.
        args.gemini_names = False
        args.gemini_strip = False

    name_reader: NameReader | None = None
    if args.gemini_names or args.gemini_strip:
        if _ensure_gemini_key():
            if args.gemini_names:
                name_reader = NameReader(args.gemini_model)
        else:
            print("warning: GEMINI_API_KEY not found; --gemini-names/--gemini-strip disabled", file=sys.stderr)
            args.gemini_names = False
            args.gemini_strip = False

    client = ADBClient(device=args.device)
    if not args.no_connect:
        try:
            client.connect()
        except ADBError as e:
            print(f"error: {e}", file=sys.stderr)
            return 1

    s2 = load_screen_points(2)
    s3 = load_screen_points(3)
    s4 = load_screen_points(4)
    s5 = load_screen_points(5)

    missing = []
    if "player_row_1" not in s2:
        missing.append("screen_2.json:player_row_1 (rank 1 tap position)")
    if "profile" not in s3:
        missing.append("screen_3.json:profile (view-profile button)")
    if "champion_lane" not in s4:
        missing.append("screen_4.json:champion_lane (CHAMPION AND LANE tab)")
    if "recent" not in s5:
        missing.append("screen_5.json:recent (sort/filter button tapped after CnL)")
    if "back" not in s5:
        missing.append("screen_5.json:back (top-left back chevron)")
    if missing:
        print("error: missing required coord keys:", file=sys.stderr)
        for m in missing:
            print(f"  {m}", file=sys.stderr)
        return 1

    target_x, start_y = s2["player_row_1"]

    # Prefer EXPLICIT per-row y positions when mapped (most accurate — row
    # spacing isn't actually uniform: rank-1->2 has extra header padding).
    # Fall back to derived pitch if only a subset is mapped.
    row_ys: list[int] = []
    pitch_y = 0.0  # only used in pitch-fallback mode
    n_mapped = sum(1 for i in range(1, 6) if f"player_row_{i}" in s2)
    if n_mapped >= 2:
        # Build explicit list of available row ys (contiguous from row 1)
        for i in range(1, 6):
            key = f"player_row_{i}"
            if key not in s2:
                break
            row_ys.append(s2[key][1])
        rows_per_window = len(row_ys)
        pitch_src = f"explicit ys from {rows_per_window} mapped rows: {row_ys}"
    else:
        rows_per_window = 1
        pitch_src = ("single-row mode — only player_row_1 is mapped. Map "
                     "player_row_2 (or more) on screen 2 to scrape multiple "
                     "ranks per scroll.")

    s3_view = s3["profile"]
    s4_lane = s4["champion_lane"]
    s5_back = s5["back"]
    s5_recent = s5["recent"]
    writer = CSVWriter(args.output)
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)

    def slot_xy(slot: int) -> tuple[int, int]:
        if row_ys:
            return (target_x, row_ys[slot])
        return (target_x, int(round(start_y + slot * pitch_y)))

    #: CN is the only region that lets a player hide their profile, and the
    #: extra name read this costs is not worth paying anywhere else.
    is_cn = (getattr(args, "region", None) or "").upper() == "CN"

    def scrape_one(rank: int, tap_y: int) -> tuple[float | None, int | None, int | None, str | None]:
        """Tap chain through one player's profile at the given row y. Returns
        (winrate, score, games, player_name). Raises PauseRequested if the user
        presses 'p' between any two steps so the caller can abort and retry."""
        px, py = target_x, tap_y

        # Player name from the leaderboard BEFORE tapping in. When the async
        # Gemini page reader already knows this rank (one call covers the whole
        # page), skip the screenshot + Tesseract read entirely; otherwise OCR
        # it as the fallback and hand the screenshot to the page reader.
        # Capture mode reads nothing: it saves the leaderboard frame for the
        # offline extractor and moves on.
        player_name = name_reader.cached(rank) if name_reader else None
        if capture_dir is not None:
            try:
                # Reuse the navigator's decision frame as the leaderboard
                # capture: it is the EXACT frame tap_y came from (stronger
                # for offline tap-verification) and saves a ~1.2s screenshot.
                pre_img = None
                try:
                    pre_img = nav.last_frame
                except NameError:
                    pre_img = None
                if pre_img is None:
                    pre_img = client.screenshot()
                cv2.imwrite(str(capture_dir / f"{rank:03d}_leaderboard.jpg"), pre_img,
                            [cv2.IMWRITE_JPEG_QUALITY, 92])
            except Exception:
                pass
        elif player_name is None:
            try:
                pre_img = client.screenshot()
                if name_reader is not None:
                    name_reader.maybe_submit(pre_img, rank)
                name_x0, name_x1 = SCREEN_2_NAME_X_RANGE
                name_region = (
                    name_x0,
                    max(0, py + SCREEN_2_NAME_Y_OFFSET),
                    name_x1 - name_x0,
                    SCREEN_2_NAME_HEIGHT,
                )
                player_name = read_player_name(pre_img, name_region)
            except Exception:
                player_name = None

        # 2026-09-25 relayout. Tapping the row no longer opens a mini profile
        # popup; it SELECTS the row, and the right-hand rail then acts on that
        # selection. So the row tap happens once, here, and both the build
        # popup and the profile are reached from the rail afterwards. The old
        # order tapped a per-row book icon BEFORE the row.
        # CN only: a hidden profile is identifiable from the row itself, so
        # skip the whole excursion rather than tapping into a toast. The
        # leaderboard frame is already saved above, which is where the rank
        # and score live, so nothing true about this player is lost.
        if is_cn:
            probe = None
            try:
                probe = pre_img if capture_dir is not None else client.screenshot()
            except Exception:  # noqa: BLE001
                probe = None
            if probe is not None:
                name_x0, name_x1 = SCREEN_2_NAME_X_RANGE
                # Paddle, and a FOUND name rather than a fixed offset. The
                # default reader is Tesseract, which cannot read Chinese and
                # does not fail quietly: on a crop plainly showing 匿名玩家 it
                # returned "BRITK". And the EU/NA offset does not fit CN rows,
                # where the name moves +-60px relative to the tap point. Each
                # fault alone hid profiles; together they hid all of them.
                cn_name = read_cn_row_name(probe, py)
                if looks_anonymous_cn(cn_name):
                    print(f"  [cn] rank {rank}: hidden profile -- row kept, profile skipped")
                    return (None, None, None, ANONYMOUS_CN)

        client.tap(px, py, hold_ms=args.tap_hold_ms)
        time.sleep(args.step_wait)
        _check_pause_or_raise()

        build_frame: str | None = None
        if capture_dir is not None and args.builds:
            # BUILD popup via the rail book, on the row selected just above.
            # The popup prints "Rank: N" inside, so correlation is intrinsic.
            client.tap(*SCREEN_2_BOOK, hold_ms=args.tap_hold_ms)
            # The build card is now effectively immediate on the phone. Keep
            # a short settling floor, but don't carry the full page-transition
            # wait into this already-rendered popup.
            time.sleep(min(max(args.step_wait, 0.1) + 0.05, 0.4))
            build_frame = f"{rank:03d}_build.jpg"
            cv2.imwrite(str(capture_dir / build_frame), client.screenshot(),
                        [cv2.IMWRITE_JPEG_QUALITY, 92])
            client.tap(*SCREEN_2_BUILD_CLOSE, hold_ms=args.tap_hold_ms)
            time.sleep(min(max(args.step_wait, 0.1), 0.3))
            _check_pause_or_raise()

        client.tap(*s3_view, hold_ms=args.tap_hold_ms)
        time.sleep(args.profile_wait)
        profile_frame: str | None = None
        if capture_dir is not None:
            # The main profile is the only authoritative source for the
            # current-season and historical peak ranks.  Save it before
            # entering Champion and Lane; the latter no longer carries a
            # reliable rank badge after the 2026 profile relayout.
            profile_frame = f"{rank:03d}_profile.jpg"
            profile_img = client.screenshot()
            # Safety net: if the profile did not open, the following taps
            # would land on whatever IS on screen. Back out instead.
            if is_cn and looks_hidden_profile_cn(profile_img):
                print(f"  [cn] rank {rank}: profile did not open (shy panel) -- backing out")
                for _ in range(2):
                    client.back()
                    time.sleep(0.4)
                return (None, None, None, ANONYMOUS_CN)
            cv2.imwrite(str(capture_dir / profile_frame), profile_img,
                        [cv2.IMWRITE_JPEG_QUALITY, 92])
        _check_pause_or_raise()

        client.tap(*s4_lane, hold_ms=args.tap_hold_ms)
        time.sleep(args.step_wait)
        _check_pause_or_raise()

        # Tap RECENT to switch to the recent-games sort/filter view before
        # reading the champion strip.
        client.tap(*s5_recent, hold_ms=args.tap_hold_ms)
        time.sleep(args.step_wait)
        _check_pause_or_raise()

        if capture_dir is not None:
            # Capture mode: save the strip frame + manifest entry and leave.
            # No OCR, no swipes -- if the target isn't in the visible tiles,
            # the offline extractor flags this rank for manual review.
            strip_img = client.screenshot()
            strip_name = f"{rank:03d}_strip.jpg"
            cv2.imwrite(str(capture_dir / strip_name), strip_img,
                        [cv2.IMWRITE_JPEG_QUALITY, 92])
            stats_frames: dict[str, str] = {}
            if args.stats:
                # STATS tab -> list view. The page always opens on Ranked
                # (owner-verified), so capture it directly and open the
                # dropdown only ONCE, to switch to Legendary Ranked. The
                # extractor re-verifies the queue label visible in each
                # frame, so a surprise default gets flagged, not mislabeled.
                client.tap(*SCREEN_5_STATS_TAB, hold_ms=args.tap_hold_ms)
                time.sleep(args.step_wait + 0.3)
                client.tap(*STATS_LIST_TOGGLE, hold_ms=args.tap_hold_ms)
                time.sleep(0.5)
                fn = f"{rank:03d}_stats_ranked.jpg"
                cv2.imwrite(str(capture_dir / fn), client.screenshot(),
                            [cv2.IMWRITE_JPEG_QUALITY, 92])
                stats_frames["ranked"] = fn
                client.tap(*STATS_QUEUE_DROPDOWN, hold_ms=args.tap_hold_ms)
                time.sleep(0.45)
                client.tap(*STATS_QUEUE_OPTIONS["legendary"], hold_ms=args.tap_hold_ms)
                time.sleep(0.7)
                fn = f"{rank:03d}_stats_legendary.jpg"
                cv2.imwrite(str(capture_dir / fn), client.screenshot(),
                            [cv2.IMWRITE_JPEG_QUALITY, 92])
                stats_frames["legendary"] = fn
            entry = {
                "leaderboard_layout": LEADERBOARD_LAYOUT,
                "badge_x_range": list(badge_x if args.auto_scroll else SCREEN_2_BADGE_X_RANGE),
                "champion": args.target,
                "rank": rank,
                "strip_frame": strip_name,
                "lb_frame": f"{rank:03d}_leaderboard.jpg",
                "tap_y": py,
                "strip_region": list(SCREEN_5_OCR_REGION),
                "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
            if build_frame:
                entry["build_frame"] = build_frame
            if profile_frame:
                entry["profile_frame"] = profile_frame
            if stats_frames:
                entry["stats_frames"] = stats_frames
            with (capture_dir / "manifest.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            wr = sc = gm = None
        else:
            wr, sc, gm, _, _, last_img = find_target_in_strip(
                client, args.target,
                max_swipes=args.max_strip_swipes,
                swipe_scale=args.strip_swipe_scale,
                swipe_duration_ms=args.strip_swipe_duration_ms,
                wait_after_swipe=args.step_wait,
                use_gemini=args.gemini_strip,
                gemini_model=args.gemini_model,
            )
            if args.save_screenshots:
                cv2.imwrite(str(data_dir / f"run_rank_{rank:03d}.png"), last_img)
        _check_pause_or_raise()

        if capture_dir is not None and args.stats:
            # Leave the profile with the game's OWN back chevron, never system
            # back. Every profile screen (profile, champion and lane, stats,
            # legendary) carries it at PROFILE_BACK_POINT, and it can only move
            # one level up INSIDE the game. System back could not: with the
            # chain one screen shallower than expected it walked out of the
            # leaderboard entirely, and the next press on the main menu opened
            # the quit dialog -- which is how runs kept ending up ejected.
            #
            # The count is known: from the stats page it is EXACTLY TWO taps
            # back to the leaderboard (owner-confirmed). So both are taken
            # up front, and verification only decides whether a THIRD is
            # needed -- which happens when an earlier tap in the chain missed
            # and we started one screen shallower.
            for _ in range(2):
                client.tap(*PROFILE_BACK_POINT, hold_ms=args.tap_hold_ms)
                time.sleep(args.step_wait + 0.3)

            # Identity check: the champion LABEL (bottom-left) renders with the
            # screen chrome immediately and appears on no other screen in the
            # chain, so unlike the rank badges it does not depend on the row
            # list finishing its reload. Give it a moment before spending a tap.
            for _press in range(3):
                img_chk = client.screenshot()
                if leaderboard_state(img_chk) is not None:
                    break
                try:
                    # RAW scan, not the self-relocating wrapper: mid-chain
                    # screens read as empty, and an empty read sends the
                    # wrapper into its ~15s column-relocation sweep.
                    ranks_chk, _pchk = scan_visible_ranks(
                        img_chk, badge_x, y_range=SCREEN_LIST_Y_RANGE,
                        expected_pitch=nav.last_pitch)
                    if len(ranks_chk) >= 3:
                        break
                except NameError:   # manual mode: no scanner state in scope
                    break
                except Exception:   # noqa: BLE001 -- scan hiccup: label rules anyway
                    pass
                if _looks_like_main_menu(img_chk):
                    print("  [detect] back-out overshot to the MAIN MENU -- stopping, "
                          "recovery will re-enter")
                    break
                if _press == 0:
                    time.sleep(0.6)     # still settling: wait before tapping again
                    continue
                if _press == 2:
                    print("  [detect] back-out could not verify the leaderboard -- stopping")
                    break
                client.tap(*PROFILE_BACK_POINT, hold_ms=args.tap_hold_ms)
                time.sleep(args.step_wait + 0.3)
        else:
            client.tap(*s5_back, hold_ms=args.tap_hold_ms)
            time.sleep(args.step_wait)
        return wr, sc, gm, player_name

    def quick_rank_check(slot: int) -> int | None:
        """Return the integer rank that OCR sees at the given slot, or None if
        nothing parseable. Returns within ~200ms."""
        try:
            img = client.screenshot()
            row_y = int(round(start_y + slot * pitch_y))
            crop = img[max(0, row_y - 22): row_y + 22,
                       SCREEN_2_BADGE_X_RANGE[0]:SCREEN_2_BADGE_X_RANGE[1]]
            text = read_text(crop).text
            digits = re.sub(r"\D", "", text)
            if not digits:
                return None
            v = int(digits)
            return v if 1 <= v <= 250 else None
        except Exception:
            return None

    # Cap profiles_per_window by what's actually mapped. A "window" can't
    # be longer than the number of visible rows we can tap before needing
    # a manual scroll.
    effective_window_profiles = min(args.profiles_per_window, rows_per_window)
    # The rank-badge OCR check uses SCREEN_2_BADGE_X_RANGE which was tuned
    # for the 1600x900 emulator. Phone layouts (2340x1080 etc.) need a new
    # crop region. Default the check OFF unless user has handled this.
    # (--auto-scroll mode does not need it: it auto-locates the badge column.)
    if not args.no_rank_check:
        args.no_rank_check = True

    # ------------------------------------------------------------------
    # AUTO-SCROLL MODE: tap-by-detection + closed-loop travel.
    #
    # Instead of requiring rows to land on calibrated positions (impossible:
    # Android flings are inertial), every profile starts from a screenshot:
    # scan the rank-badge column (one small OCR, all visible rows at once),
    # tap the target rank at its REAL y. Travel to off-screen ranks is dead
    # reckoning (fast flings) plus one slow-drag correction — slow drags have
    # no inertia, so they move exactly the requested distance. Snap-backs
    # after ~6 profile views are detected by the same scan (suddenly seeing
    # ranks 1-5) and recovered by travelling again; scrolling itself does not
    # trigger the reset, so a ~6s journey is safe.
    # ------------------------------------------------------------------
    if args.auto_scroll:
        cal = load_calibration()
        try:
            badge_x, badge_ref, geometry = resolve_badge_calibration(cal, args.badge_x)
        except ValueError as exc:
            print(f"error: invalid --badge-x {args.badge_x!r}: {exc}", file=sys.stderr)
            return 1
        if any(cal.get(key) != value for key, value in geometry.items()):
            print(f"  [detect] updating leaderboard calibration to x={badge_x}")
            save_calibration(geometry)
        fling_rows = float(cal.get("fling_rows", 10.0))  # rows one fling moves; self-tunes
        # The trusted column for this device. Relocation is measured against
        # this and it is never rewritten by a relocation, so drift cannot
        # accumulate. Seeded once from the calibrated value.

        low_reads = 0
        #: Consecutive scans the configured column must fail before a REPLACEMENT
        #: is written to calibration.json. High on purpose: that file outlives
        #: the run and a wrong value there silently ruins every champion after
        #: it, while a column that is genuinely wrong fails every single scan
        #: and reaches this in seconds.
        RELOCATE_PERSIST_AFTER = 12

        def scan(img, hint: float | None = None) -> tuple[dict[int, int], float | None]:
            """Badge scan; re-locates the column on a total miss OR after
            consecutive degraded reads. (A miscalibrated column can read the
            narrow single-digit ranks fine while clipping two-digit ones --
            it looks like flaky deep-rank OCR, but it's geometry.)"""
            nonlocal badge_x, low_reads
            # y_range confines the scan to the four RANKED rows. Outside it
            # the badge column holds digits that are not ranks: the "Server"
            # dropdown above (its S reads as a 5) and the pinned "Top N%" row
            # below (its N is a real digit in the badge font).
            ranks, pitch = scan_visible_ranks(img, badge_x, hint=hint,
                                              y_range=SCREEN_LIST_Y_RANGE,
                                              expected_pitch=nav.last_pitch)
            if len(ranks) >= 3:
                low_reads = 0
                return ranks, pitch

            # SECOND ENGINE before any waiting or relocating. The badges are
            # the one field where a bad read used to cost 45s of nudging and
            # re-reading the same pixels the same way -- which is also how the
            # phone gets idle enough to drop into power-saving. PaddleOCR
            # reads this font far better than Tesseract (measured 53/60 against
            # 44/60 on the name crops), so asking it is strictly better than
            # asking Tesseract again more slowly.
            #
            # Deliberately NO sleep around this: the point is to answer now.
            if _paddle_available():
                engine_before = os.environ.get("OCR_ENGINE")
                try:
                    os.environ["OCR_ENGINE"] = "paddle"
                    ranks_p, pitch_p = scan_visible_ranks(
                        img, badge_x, hint=hint, y_range=SCREEN_LIST_Y_RANGE,
                        expected_pitch=nav.last_pitch)
                except Exception:  # noqa: BLE001 -- optional backend
                    ranks_p, pitch_p = {}, None
                finally:
                    if engine_before is None:
                        os.environ.pop("OCR_ENGINE", None)
                    else:
                        os.environ["OCR_ENGINE"] = engine_before
                if len(ranks_p) > len(ranks):
                    print(f"  [scan] tesseract read {len(ranks)}, paddle read "
                          f"{len(ranks_p)} -- using paddle")
                    ranks, pitch = ranks_p, pitch_p
                    if len(ranks) >= 3:
                        low_reads = 0
                        return ranks, pitch

            low_reads += 1
            if not ranks or low_reads >= 2:
                # Relocation is cheap to TRY and expensive to BELIEVE, so the
                # two are separated: a couple of bad frames is enough to look
                # elsewhere for one scan, but replacing a proven column on
                # disk needs sustained failure.
                rng, ranks2, pitch2 = locate_badge_column(img)
                # A re-location gets PERSISTED, so it must prove itself: full
                # window, physical pitch, and agreement with where the
                # navigator believes we are. One real run re-located on a
                # degraded frame, locked onto avatar digits, and poisoned
                # every following run -- a proven-good column must never lose
                # to one bad frame.
                ok = (
                    rng is not None and len(ranks2) >= 4 and pitch2 is not None
                    and (nav.last_pitch is None
                         or abs(pitch2 - nav.last_pitch) / nav.last_pitch <= 0.3)
                    and (hint is None
                         or abs((min(ranks2) + max(ranks2)) / 2 - hint) <= 8)
                    # Judged against the IMMUTABLE reference column, never
                    # against the current one. Comparing to the current value
                    # is a ratchet: a live run walked (985,1155) -> (1060,1230)
                    # -> (1135,1305) in two hops that each overlapped their
                    # predecessor by 95px, landed on the player avatars, saved
                    # that, and every champion afterwards read nothing. The
                    # leaderboard layout does not move on a given device, so a
                    # proposal far from the reference is another screen's
                    # digits, however plausible it looks on its own.
                    and rng is not None
                    and min(rng[1], badge_ref[1]) - max(rng[0], badge_ref[0])
                        >= 0.7 * (badge_ref[1] - badge_ref[0])
                )
                if ok and badge_band_plausible(rng, badge_ref):
                    # Plausibly the same column, re-measured. Use it for this
                    # scan; it is not worth writing, because by definition it
                    # is within a few pixels of what we already had.
                    print(f"  [detect] badge column re-measured at x={rng} "
                          f"(same column as {badge_ref}; not persisted)")
                    badge_x = rng
                    low_reads = 0
                    return ranks2, pitch2
                if ok:
                    # Readable, but NOT plausibly this column -- a sweep window
                    # or a different column of digits entirely. Use it for this
                    # ONE scan if it helps, and never write it down.
                    #
                    # Runtime does not persist the badge column at all any
                    # more. Three separate values have been auto-saved to
                    # calibration.json and each one silently ruined every run
                    # afterwards, because that file wins over the source
                    # constant and nothing in the code shows its value. Not one
                    # auto-relocation has ever been recorded as helping. A run
                    # that stops is recoverable; a poisoned calibration is not
                    # noticed until a night of collection is wasted.
                    if low_reads >= RELOCATE_PERSIST_AFTER:
                        print(f"  [detect] the configured column {badge_ref} has "
                              f"failed {low_reads} scans. A sweep suggests "
                              f"x={rng[0]},{rng[1]} -- if that is right, re-run "
                              f"with --badge-x {rng[0]},{rng[1]} (it is NOT "
                              f"saved automatically).")
                        low_reads = 0
                    return ranks2, pitch2
            return ranks, pitch

        def slow_drag(rows: float, pitch: float) -> None:
            """Move the list by ~rows rows with an inertia-free drag.
            rows > 0 reveals deeper ranks (content moves up)."""
            H = nav.screen_h or 1080
            dist = int(round(rows * pitch))
            if dist == 0:
                return
            y_from = int(H * 0.72) if dist > 0 else int(H * 0.30)
            y_to = max(int(H * 0.08), min(int(H * 0.92), y_from - dist))
            dur = max(500, min(1300, int(abs(y_from - y_to) * 1.8)))
            client.swipe(target_x, y_from, target_x, y_to, dur)
            time.sleep(0.45)

        def fling(down: bool) -> None:
            """Fast inertial page-jump. Imprecise by nature; used only for
            long hauls, always followed by a scan + slow-drag correction.
            The settle wait must outlast the coast, or the next scan reads a
            moving (blurred, misread-prone) list."""
            H = nav.screen_h or 1080
            y_a, y_b = int(H * 0.80), int(H * 0.22)
            if down:
                client.swipe(target_x, y_a, target_x, y_b, 120)
            else:
                client.swipe(target_x, y_b, target_x, y_a, 120)
            time.sleep(1.0)

        #: The phone dims the game to a near-black "Power-saving mode enabled.
        #: Tap anywhere to return to the game." screen when it sits idle, and a
        #: slow retry loop is exactly how the scraper goes idle. Every frame
        #: after that is the overlay, so a run can burn its remaining hours
        #: reading a black screen.
        #:
        #: Measured on a captured overlay against real leaderboard frames:
        #:     overlay      mean  16.7   pixels>100  0.29%
        #:     leaderboard  mean  42-54  pixels>100  4.3-11%
        #: Brightness is the cheap gate; the text confirms it, so an ordinary
        #: dark loading frame is not tapped.
        def _wake_if_power_saving(img) -> bool:
            """True if this frame was the power-saving overlay and we tapped."""
            if not looks_like_power_saving(img):
                return False
            print("[device] power-saving overlay -- tapping to wake the game")
            h_img, w_img = img.shape[:2]
            client.tap(w_img // 2, h_img // 2, hold_ms=args.tap_hold_ms)
            time.sleep(0.6)
            return True

        _paddle_checked: list = []

        def _paddle_available() -> bool:
            """Whether the optional backend can actually run, asked ONCE.

            A missing package does not appear mid-run, and probing it per
            degraded frame would reintroduce exactly the per-crop import cost
            that the warning de-duplication removed.
            """
            if not _paddle_checked:
                try:
                    from .ocr import _get_paddle_engine
                    _get_paddle_engine()
                    _paddle_checked.append(True)
                except Exception:  # noqa: BLE001 -- optional dependency
                    _paddle_checked.append(False)
            return bool(_paddle_checked[0])

        def stable_screenshot() -> np.ndarray:
            """Screenshot only once the list has STOPPED moving: two frames
            250ms apart must match on the badge column. Every 'clearly visible
            badge that failed to read' traced back to scanning a frame taken
            while the list was still coasting or bounce-settling -- the saved
            (settled) frames from the same runs all scan perfectly."""
            prev = client.screenshot()
            if _wake_if_power_saving(prev):
                prev = client.screenshot()
            cur = prev
            for _ in range(4):
                time.sleep(0.15)
                cur = client.screenshot()
                a = prev[:, badge_x[0]:badge_x[1]]
                b = cur[:, badge_x[0]:badge_x[1]]
                if a.shape == b.shape and float(np.mean(cv2.absdiff(a, b))) < 2.0:
                    return cur
                prev = cur
            return cur

        def careful_rescan(img) -> dict[int, int]:
            """Arbitration read for when the action ledger proves the fast
            scan wrong (e.g. a systematically dropped leading digit).

            Preferred arbitrator: one Gemini read of the leaderboard -- it
            reads the stylized badges near-perfectly where Tesseract cannot.
            Its rank NUMBERS are mapped onto the badge y POSITIONS the fast
            scan located (positions are reliable even when digits misread;
            both are top-to-bottom). Falls back to a per-badge multi-PSM
            Tesseract pass without a key or on API failure. Only runs in the
            rare locked state, so its 1-2s latency is irrelevant."""
            fast, _p = scan(img)
            ys = sorted(fast.values())
            if not ys:
                return {}
            if _ensure_gemini_key():
                from .gemini_ocr import read_leaderboard
                # One empty Gemini response during a live run left a confirmed
                # misread ('30-34' as '50-54') with no arbiter and cost the
                # whole champion. Empty/transient failures deserve one retry;
                # a sane-but-unusable answer does not.
                for attempt in (1, 2):
                    try:
                        rows = read_leaderboard(img, model=args.gemini_model)
                    except Exception as e:  # noqa: BLE001 -- retry once, then Tesseract
                        print(f"  [detect] gemini arbitration failed ({e})"
                              + (" -- retrying" if attempt == 1 else ""))
                        if attempt == 1:
                            time.sleep(0.6)
                        continue
                    rr = sorted(r.rank for r in rows)
                    if rr and rr == list(range(rr[0], rr[0] + len(rr))):
                        if len(rr) == len(ys) + 1:
                            # Gemini saw a row whose badge the fast scan missed
                            # (usually clipped under the header): drop the top.
                            rr = rr[1:]
                        if len(rr) == len(ys):
                            mapping = dict(zip(rr, ys))
                            print(f"  [detect] arbitration: screen shows ranks "
                                  f"{rr[0]}-{rr[-1]}")
                            return mapping
                    break
            reads: list[tuple[int, int]] = []  # (y, rank)
            for y in ys:
                r = read_rank_badge(img, 0, y, 0.0, badge_x)
                if r is not None:
                    reads.append((y, r[0]))
            best: list[tuple[int, int]] = []
            for i in range(len(reads)):
                chain = [reads[i]]
                for j in range(i + 1, len(reads)):
                    if reads[j][1] == chain[-1][1] + 1:
                        chain.append(reads[j])
                if len(chain) > len(best):
                    best = chain
            if len(best) < 2:
                return {}
            out = {r: y for y, r in best}
            # fill unread badges by grid position relative to the chain
            pitch = (best[-1][0] - best[0][0]) / (best[-1][1] - best[0][1])
            for y in ys:
                slots = (y - best[0][0]) / pitch
                slot = round(slots)
                if abs(slots - slot) <= 0.35:
                    inferred = best[0][1] + slot
                    if inferred >= 1:
                        out.setdefault(inferred, y)
            return out

        def _region_text(img, region: tuple[int, int, int, int]) -> str:
            from .ocr import GENERAL_TESSERACT_CONFIG, read_text
            x, y, w, h = region
            crop = img[y:y + h, x:x + w]
            if crop.size == 0:
                return ""
            return (read_text(crop, GENERAL_TESSERACT_CONFIG).text or "").lower()

        _profile_name = str(load_calibration().get("profile_name", "")).lower().strip()

        def _looks_like_main_menu(img) -> bool:
            """Multi-signal main-menu test; any one signal is enough.

            The PLAY button alone was the original check and it is NOT
            reliable -- live frames OCR it as "( pay", "cn gy", "po n ( bay",
            so ejections went unnoticed for a minute at a time. The left
            panel ("Wild Pass", "Stellar Bonds", "EVENT(S)") is flat UI text
            and reads perfectly on every captured menu, including through the
            dimmed quit dialog. The account chip at top-left is a third
            signal when the profile name is calibrated."""
            panel = _region_text(img, MAIN_MENU_PANEL_REGION)
            if any(w in panel for w in MAIN_MENU_PANEL_WORDS):
                return True
            if _profile_name:
                chip = _region_text(img, MAIN_MENU_NAME_REGION)
                if _profile_name in chip:
                    return True
            play = _region_text(img, MAIN_MENU_PLAY_REGION)
            return any(w in play for w in MAIN_MENU_PLAY_WORDS)

        def _off_leaderboard(img) -> str:
            """Name the screen when it is definitely not a leaderboard.

            Cheap OCR of two small regions, and it only runs on a scan that
            already failed, so the happy path pays nothing. Returning a name
            makes the navigator hand over to recovery on the FIRST bad frame
            instead of waiting out four cycles (a live run burned over a
            minute scanning the main menu for rows that could not exist)."""
            from .ocr import GENERAL_TESSERACT_CONFIG, read_text

            def region(box):
                x, y, w, h = box
                crop = img[y:y + h, x:x + w]
                if crop.size == 0:
                    return ""
                return (read_text(crop, GENERAL_TESSERACT_CONFIG).text or "").lower()

            try:
                d = region(QUIT_DIALOG_REGION)
                if "quit" in d or "notice" in d:
                    return "quit dialog"
                # The leaderboard ROOT (champions list) ejection. A dismissed
                # popup sometimes lands here, and before this check the
                # navigator spent four cycles nudging what it thought was a
                # stuck leaderboard -- scrolling the CHAMPIONS LIST instead,
                # which moved the current champion's row away and made the
                # subsequent recovery re-enter the wrong board (a live run
                # captured an empty Rengar session hunting for Xin Zhao).
                # The new sidebar appears in BOTH leaderboard states: check
                # portrait selection before using its text as a root signal.
                state = leaderboard_state(img)
                if state == "detail":
                    return ""
                tab = region(LEADERBOARD_TAB_BAR_REGION)
                if state == "overview" or any(w in tab for w in ("collection", "guild")):
                    return "leaderboard root (champions tab)"
                if _looks_like_main_menu(img):
                    return "main menu"
            except Exception:  # noqa: BLE001 -- never let detection break a run
                return ""
            return ""

        def _dump_frame(img, rank):
            dump = Path("data/debug_scans")
            dump.mkdir(parents=True, exist_ok=True)
            path = dump / f"lost_rank{rank}_{time.strftime('%H%M%S')}.png"
            try:
                cv2.imwrite(str(path), img)
                return str(path)
            except Exception:  # noqa: BLE001
                return None

        # The travel logic lives in navigator.py so it can be simulated
        # offline against replayed failure frames (tests/test_navigator.py).
        nav = LeaderboardNavigator(
            screenshot=stable_screenshot,
            screenshot_fast=client.screenshot,
            scan=scan,
            drag_rows=slow_drag,
            fling=fling,
            arbitrate=careful_rescan,
            on_fling_calibrated=lambda v: save_calibration({"fling_rows": round(v, 1)}),
            dump_frame=_dump_frame,
            off_leaderboard=_off_leaderboard,
            fling_rows=fling_rows,
        )

        print(f"target        : {args.target}")
        print(f"ranks         : {args.start_rank}..{args.start_rank + args.n - 1}")
        print(f"mode          : AUTO-SCROLL (tap-by-detection)")
        print(f"badge column  : x={badge_x} (auto-relocates if wrong)")
        print(f"fling estimate: ~{fling_rows:.0f} rows/fling (self-tuning)")
        print(f"CSV output    : {args.output}")
        print()
        if args.maintenance_test:
            print("Leave Wild Rift on the currently selected champion leaderboard.")
            input("Press Enter to start the maintenance test: ")
        else:
            print("Open the leaderboard at ANY scroll position. The bot finds its own way.")
            print("Press 'p' anytime to pause after the current profile.")
            input("Press Enter to start: ")

        # The carousel installs a self-recovery here: from any wrecked
        # mid-chain UI state, walk back to the champions page and re-enter
        # the current champion's leaderboard. run_ranks calls it before
        # abandoning a champion.
        recovery: dict = {"fn": None}

        def run_ranks() -> int:
            """Capture ranks start..start+n-1 for the CURRENT args.target
            into the CURRENT capture_dir. Returns the number of profiles
            captured (the carousel uses 0 as a leaderboard-down signal).
            Re-raises KeyboardInterrupt after its summary so a carousel
            stops cleanly."""
            interrupted = False
            current_rank = args.start_rank
            end_rank = args.start_rank + args.n - 1
            successes = 0
            anonymous_skipped = 0
            total = 0
            recoveries = 0
            t0 = time.time()
            try:
                while current_rank <= end_rank:
                    if _key_pressed() == "p":
                        _handle_pause(time.time())

                    tap_y = nav.ensure_visible(current_rank)
                    if tap_y is None:
                        print(f"\n[detect] lost position looking for rank {current_rank}.")
                        if args.unattended:
                            # Overnight runs cannot wait on a human. First
                            # choice: SELF-RECOVER -- re-enter this champion's
                            # leaderboard from the champions page and continue
                            # at the same rank. Only when that fails (twice)
                            # is the champion abandoned; the partial session
                            # stays under the --skip-existing completeness
                            # bar, so the next run redoes it from scratch.
                            if recovery["fn"] is not None and recoveries < 2:
                                recoveries += 1
                                print(f"[unattended] self-recovery {recoveries}/2: "
                                      f"re-entering {args.target}'s leaderboard")
                                if recovery["fn"]():
                                    nav.last_center = None
                                    continue
                            print(f"[unattended] abandoning {args.target} at rank "
                                  f"{current_rank} -- will be redone next run")
                            break
                        input(f">>> Scroll so rank {current_rank} is visible, then press Enter: ")
                        continue

                    t_profile = time.time()
                    print(f"\n--- rank {current_rank} (tap y={tap_y}) ---")
                    wr: float | None = None
                    sc: int | None = None
                    gm: int | None = None
                    player_name: str | None = None
                    for attempt in range(args.max_retries_per_player):
                        try:
                            wr, sc, gm, player_name = scrape_one(current_rank, tap_y)
                            if player_name is ANONYMOUS_CN:
                                # A hidden profile is not a failure and not a
                                # row: it yields nothing to write. It must not
                                # consume one of the ranks asked for either, so
                                # the window grows by one and the board still
                                # ends up --n players deep.
                                anonymous_skipped += 1
                                end_rank += 1
                                break
                            # Capture mode has no live read result -- one clean pass
                            # through the tap chain is success by definition.
                            if wr is not None or capture_dir is not None:
                                break
                        except PauseRequested:
                            print(f"\n[PAUSED] rank {current_rank} aborted mid-chain.")
                            input("Restore the leaderboard, then press Enter to re-do this rank: ")
                        except Exception:
                            print(f"  exception on attempt {attempt + 1}:")
                            traceback.print_exc()
                            # Verified recovery: CHECK first (the exception may
                            # have left us on the leaderboard already -- an
                            # unneeded back exits it), then back out one press
                            # at a time. The champion label is the identity
                            # signal; it shows even while the rows repopulate.
                            for _ in range(4):
                                img_chk = client.screenshot()
                                if leaderboard_state(img_chk) is not None:
                                    break
                                try:
                                    # raw scan: the wrapper's relocation sweep
                                    # costs ~15s on every empty mid-chain frame
                                    r_chk, _pc = scan_visible_ranks(
                                        img_chk, badge_x,
                                        y_range=SCREEN_LIST_Y_RANGE,
                                        expected_pitch=nav.last_pitch)
                                    if len(r_chk) >= 3:
                                        break
                                except Exception:  # noqa: BLE001
                                    pass
                                # chevron, not system back: this is the same
                                # profile chain, and system back here is what
                                # walked runs out to the main menu
                                client.tap(*PROFILE_BACK_POINT, hold_ms=args.tap_hold_ms)
                                time.sleep(0.4)
                        # Whatever happened, re-detect before the next attempt —
                        # the list may have snapped back mid-recovery.
                        ny = nav.ensure_visible(current_rank)
                        if ny is None:
                            break
                        tap_y = ny

                    # A hidden CN profile yields no row at all. This has to
                    # come before the row write and before total/successes:
                    # the sentinel is not a player name, and the rank was
                    # never collected, so counting it would overstate the
                    # board and write a bogus name into the CSV.
                    if player_name is ANONYMOUS_CN:
                        current_rank += 1
                        continue

                    # Collect the async Gemini page read (if any): its names beat
                    # Tesseract's (CJK), and its screen-2 score fills a missing one.
                    if name_reader is not None:
                        g_name = name_reader.get(current_rank)
                        if g_name:
                            player_name = g_name
                        if sc is None:
                            sc = name_reader.cached_score(current_rank)

                    # Capture mode: the manifest is the record; the offline
                    # extractor writes the CSV.
                    if capture_dir is None:
                        writer.write(LeaderboardRow(
                            champion=args.target,
                            rank=current_rank,
                            player_name=player_name or "",
                            score=sc,
                            games=gm,
                            winrate=wr,
                        ))
                    total += 1
                    if wr is not None or capture_dir is not None:
                        successes += 1
                    print(f"  player={player_name!r}  winrate={wr}  score={sc}  games={gm}"
                          f"  [took {time.time() - t_profile:.1f}s]")
                    current_rank += 1
            except KeyboardInterrupt:
                interrupted = True
                print("\n^C — stopping")

            mins = (time.time() - t0) / 60
            print(f"\n==================== SESSION DONE ====================")
            print(f"profiles scraped : {total} in {mins:.1f} min")
            if capture_dir is not None:
                print(f"frames captured  : {capture_dir}")
                print(f"next step        : python -m src.extract_frames \"{capture_dir}\"")
            else:
                print(f"winrate parsed   : {successes}")
                if anonymous_skipped:
                    print(f"hidden profiles  : {anonymous_skipped} skipped "
                          f"(CN); window extended to rank {end_rank}")
                print(f"CSV              : {args.output}")
            if interrupted:
                raise KeyboardInterrupt
            return total

        if not args.champions:
            try:
                run_ranks()
            except KeyboardInterrupt:
                pass
            return 0

        # ------------------------------------------------------------------
        # CHAMPION CAROUSEL: full automation across the CHAMPION tab.
        # Rows have no number badges, so navigation is name-driven: scan the
        # visible champion names (unread rows become grid slots), tap the
        # first unvisited one, let the screen-2 champion label be the
        # AUTHORITATIVE identity, capture its top-N, back out verified, and
        # page down when the visible rows are exhausted.
        # ------------------------------------------------------------------
        def completed_on_disk() -> set[str]:
            """Champions with a COMPLETE capture under --capture-dir.

            Complete means the journey REACHED rank n: top 50 means 50. The
            old 90% bar declared 45/50 done, which quietly shipped boards
            missing their last five ranks; with resume support finishing a
            partial costs minutes, so the bar buys nothing.
            """
            found: set[str] = set()
            for mf in args.capture_dir.glob("*/manifest.jsonl"):
                lines = [ln for ln in mf.read_text(encoding="utf-8").splitlines()
                         if ln.strip()]
                if not lines:
                    continue
                try:
                    ch = json.loads(lines[0]).get("champion")
                    top = max(int(json.loads(ln)["rank"]) for ln in lines)
                except (json.JSONDecodeError, KeyError, ValueError):
                    continue
                if ch and top >= args.n:
                    found.add(ch)
            return found

        scraped: set[str] = set()
        if args.skip_existing:
            scraped = completed_on_disk()
            if scraped:
                print(f"[carousel] resuming: {len(scraped)} champion(s) already captured")

        print(f"CAROUSEL MODE: {args.champions} champion(s), top {args.n} each"
              + (", builds" if args.builds else "") + (", stats" if args.stats else "")
              + (", UNATTENDED" if args.unattended else ""))
        if args.maintenance_test:
            print("Leave Wild Rift on the currently selected champion leaderboard.")
            input("Press Enter to run the maintenance recovery test: ")
        else:
            print("Open the CHAMPION tab of the leaderboard (the champions list).")
            input("Press Enter to start: ")

        done = 0
        stale_pages = 0
        empty_sessions = 0   # consecutive zero-profile champions (down detector)
        t_carousel = time.time()

        # Live progress for the site's collection bar. Declared, never guessed:
        # see --region. Publishing is entirely best-effort and every call here
        # swallows its own failures, so KV being down cannot touch the scrape.
        progress_region = collection_progress.resolve_region(args.region)
        # The site's bar is about the COLLECTION, not this invocation, so
        # neither number may come from the command line. --champions is a stop
        # condition: `--only Kayle,Zeri --champions 2` would otherwise publish
        # a total of 2 and show the region at 100% after two champions. And it
        # was simply wrong even on a full run -- 144 was passed for a roster of
        # 142, so the bar read 141/144 at 98% when it was really 141/142.
        progress_total = max(roster_size(), len(scraped), 1)
        # Count from DISK, not from this run's bookkeeping: a targeted run
        # starts with an empty `scraped` and would otherwise report the region
        # as back at zero.
        progress_done = len(completed_on_disk())
        if progress_region:
            collection_progress.start(progress_region, progress_total)
            print(f"[carousel] publishing {progress_region} progress to the site")
            if scraped:
                collection_progress.advance(progress_region, progress_done,
                                            progress_total, force=True)

        def back_to_champions() -> None:
            """Verified return to the champions page (never blind).

            HOW we leave matters as much as how many times: the champions TAB
            is not in Android's back stack, so SYSTEM back from a champion's
            leaderboard pops the whole leaderboard activity to the MAIN MENU
            (a live run ended there when one flaky label read triggered this
            recovery). When the current screen IS a leaderboard, leave via
            the chevron tap; system back is only for deeper screens (profile,
            popups), where it is the correct control.

            Full ejections are also recoverable now: from the MAIN MENU the
            last badge on the bottom bar opens the leaderboard and the
            CHAMPION tab sits in its bottom tab bar (owner-supplied path);
            and the quit dialog that a stray system back opens on the main
            menu is dismissed with CANCEL, never CONFIRM."""
            # Once the quit dialog or the main menu has been seen, we KNOW we
            # are outside the leaderboard, and SYSTEM BACK becomes forbidden:
            # on the main menu it re-opens the quit dialog, so the old loop
            # ping-ponged cancel/back/cancel/back until it gave up. From that
            # point on the only way out is the leaderboard badge.
            at_menu = False
            for _ in range(8):
                img = client.screenshot()
                if leaderboard_state(img) is not None:
                    return
                # Leaderboard ROOT (any tab): the CHAMPION tab is one tap
                # away. This must outrank the badge heuristic below -- the
                # RANKED tab shows rank badges of its own, and a live run
                # mistook it for a champion leaderboard, chevron-tapped, and
                # ejected itself further.
                # 'collection'/'guild' identify the leaderboard sidebar; the
                # profile page's own tabs contain 'champion and lane', so the
                # word 'champion' would misfire there.
                tab_bar = _region_text(img, LEADERBOARD_TAB_BAR_REGION)
                if any(w in tab_bar for w in ("collection", "guild")):
                    print("[recover] on the leaderboard root -- tapping the CHAMPION tab")
                    client.tap(*LEADERBOARD_CHAMPION_TAB, hold_ms=args.tap_hold_ms)
                    time.sleep(1.2)
                    continue
                on_leaderboard = leaderboard_state(img) is not None
                if not on_leaderboard:
                    try:
                        r_chk, _pc = scan_visible_ranks(img, badge_x,
                                                        y_range=SCREEN_LIST_Y_RANGE,
                                                        expected_pitch=nav.last_pitch)
                        on_leaderboard = len(r_chk) >= 3
                    except Exception:  # noqa: BLE001
                        pass
                if on_leaderboard:
                    client.tap(*SCREEN_2_BACK_POINT, hold_ms=args.tap_hold_ms)
                    time.sleep(0.7)
                    continue
                dialog = _region_text(img, QUIT_DIALOG_REGION)
                if "quit" in dialog or "notice" in dialog:
                    at_menu = True   # the dialog only exists on the main menu
                    print("[recover] quit dialog open -- cancelling it")
                    client.tap(*QUIT_DIALOG_CANCEL, hold_ms=args.tap_hold_ms)
                    time.sleep(1.2)  # let the dialog finish fading before re-reading
                    continue
                if at_menu or _looks_like_main_menu(img):
                    at_menu = True
                    print("[recover] on the MAIN MENU -- re-entering the leaderboard")
                    client.tap(*MAIN_MENU_LEADERBOARD_BADGE, hold_ms=args.tap_hold_ms)
                    time.sleep(2.5)   # the leaderboard screen loads from scratch
                    continue        # next loop: the tab-bar case taps CHAMPION
                if at_menu:
                    continue        # never system-back from the menu
                # Unrecognised screen. Every screen in this flow carries the
                # in-app chevron, so prefer it; a tap that lands on nothing is
                # harmless, whereas system back can leave the game entirely.
                client.tap(*PROFILE_BACK_POINT, hold_ms=args.tap_hold_ms)
                time.sleep(0.7)

        def switch_detail_champion(target: str) -> bool:
            """Switch from the current detail board using its persistent icon rail.

            The relayout keeps five champion portraits visible while the player
            list changes. This avoids returning to the overview (and losing the
            current board/scroll state) between targeted champions.
            """
            for _ in range(3):
                img = stable_screenshot()
                if leaderboard_state(img) != "detail":
                    return False
                rows = read_champion_portraits(img, "switcher")
                hit = next((r for r in rows if r.get("champion") == target), None)
                if hit is None:
                    return False
                client.tap(599, int(hit["y"]), hold_ms=args.tap_hold_ms)
                time.sleep(args.step_wait + 0.5)
                if read_selected_champion(client.screenshot()) == target:
                    return True
            return False

        def reenter_champion() -> bool:
            """Self-recovery from any wrecked mid-chain state: navigate back
            to the champions page, page down until the CURRENT champion's row
            is visible, tap it, and verify the label. True = the leaderboard
            is open again (at the top; the caller resets position memory)."""
            target = args.target
            back_to_champions()
            for _page in range(12):
                img = stable_screenshot()
                slots = scan_champion_rows_by_portrait(img, "overview")
                if not slots:
                    return False
                H = nav.screen_h or img.shape[0]
                hit = next((y for y, cname in slots
                            if cname == target and 260 <= y <= H * 0.88), None)
                if hit is not None:
                    client.tap(SCREEN_1_ROW_TAP_X, hit, hold_ms=args.tap_hold_ms)
                    time.sleep(args.step_wait + 0.5)
                    # Re-READ rather than re-wait: the screenshot itself takes
                    # about a second, which is all the settling time a
                    # transition needs, and a sleep here is dead time the phone
                    # counts toward going idle.
                    for _read in range(3):
                        if read_selected_champion(client.screenshot()) == target:
                            return True
                    return False
                y_from = int(H * 0.78)
                y_to = max(int(H * 0.10), y_from - int(4 * 146))
                client.swipe(SCREEN_1_ROW_TAP_X, y_from, SCREEN_1_ROW_TAP_X, y_to,
                             max(500, min(1300, int((y_from - y_to) * 1.8))))
                time.sleep(0.7)
            return False

        recovery["fn"] = reenter_champion

        # A long carousel run can eventually hit a Wild Rift memory leak or a
        # force-close.  Restart only at this boundary: run_ranks has returned
        # to the champion leaderboard, so no player/profile chain can be
        # interrupted and the completed session is already on disk.
        last_game_restart = [time.time()]

        def restart_game_between_champions(restore_target: str | None = None) -> bool:
            """Close and relaunch Wild Rift, then restore the current board.

            The owner-verified path is two Android BACK presses from the
            leaderboard to the Quit Game dialog, followed by CONFIRM.  After
            the app is relaunched, the normal main-menu/leaderboard recovery
            is reused instead of introducing a second navigation path.
            """
            print("\n[maintenance] restarting Wild Rift between champions")
            try:
                # At this point run_ranks has finished the champion and is on
                # its leaderboard. The first BACK returns to the game's main
                # menu; wait for that screen before sending the second BACK.
                # Sending both keys back-to-back can fall through to Android's
                # launcher while the menu is still loading.
                # Wake FIRST. This poll is a 10 second idle loop and it reads
                # raw screenshots, so if the phone had already dimmed into
                # power-saving every frame here is black, the menu is never
                # recognised, and the restart aborts a healthy run -- which is
                # exactly what "main menu did not appear after the first Back"
                # looks like from the outside.
                _wake_if_power_saving(client.screenshot())
                client.back()
                menu_deadline = time.time() + 10.0
                menu_seen = False
                while time.time() < menu_deadline:
                    img = client.screenshot()
                    if _wake_if_power_saving(img):
                        continue
                    if _looks_like_main_menu(img):
                        menu_seen = True
                        break
                    time.sleep(0.6)
                if not menu_seen:
                    print("[maintenance] main menu did not appear after the first Back; "
                          "stopping before risking a home-screen press")
                    return False
                client.back()
                time.sleep(1.0)
                dialog_seen = False
                for _ in range(8):
                    img = client.screenshot()
                    text = _region_text(img, QUIT_DIALOG_REGION)
                    if "quit" in text or "notice" in text:
                        dialog_seen = True
                        break
                    time.sleep(0.5)
                if not dialog_seen:
                    print("[maintenance] Quit Game dialog was not detected; stopping "
                          "before risking a wrong screen")
                    return False

                client.tap(*QUIT_DIALOG_CONFIRM, hold_ms=args.tap_hold_ms)
                time.sleep(2.0)
                # A missed tap is recoverable while the dialog is still on
                # screen, so retry the confirm once before declaring failure.
                img = client.screenshot()
                text = _region_text(img, QUIT_DIALOG_REGION)
                if "quit" in text or "notice" in text:
                    client.tap(*QUIT_DIALOG_CONFIRM, hold_ms=args.tap_hold_ms)
                    time.sleep(2.0)

                # The in-game confirmation is the user-visible quit flow. A
                # force-stop after it guarantees the process is really gone
                # instead of merely backgrounded/minimized before relaunch.
                client.force_stop(args.app_package)
                time.sleep(0.8)

                client.launch_app(args.app_package)
                deadline = time.time() + max(10.0, args.app_start_timeout)
                menu_seen = False
                while time.time() < deadline:
                    img = client.screenshot()
                    if _looks_like_main_menu(img):
                        menu_seen = True
                        break
                    time.sleep(2.0)
                if not menu_seen:
                    print(f"[maintenance] main menu not detected after {args.app_start_timeout:.0f}s")
                    return False

                if restore_target:
                    args.target = restore_target
                    if not reenter_champion():
                        print("[maintenance] Wild Rift reopened, but leaderboard recovery "
                              f"could not restore {restore_target}")
                        return False
                else:
                    # Root-screen test/recovery: re-enter the leaderboard and
                    # leave it on the Champion overview. There is no selected
                    # champion to restore when the run began on this screen.
                    client.tap(*MAIN_MENU_LEADERBOARD_BADGE, hold_ms=args.tap_hold_ms)
                    time.sleep(2.5)
                    client.tap(*LEADERBOARD_CHAMPION_TAB, hold_ms=args.tap_hold_ms)
                    time.sleep(1.5)
                    if leaderboard_state(client.screenshot()) is None:
                        print("[maintenance] leaderboard reopened, but Champion overview "
                              "was not detected")
                        return False
                nav.last_center = None
                last_game_restart[0] = time.time()
                print("[maintenance] restart complete; leaderboard recovery succeeded")
                return True
            except Exception as exc:  # noqa: BLE001 -- caller decides whether to stop
                print(f"[maintenance] restart failed: {exc}")
                return False

        if args.maintenance_test:
            # Read the selected champion before leaving the board so recovery
            # returns to the exact board the owner left open, rather than the
            # default target used by ordinary scraping runs.
            frame = client.screenshot()
            state = leaderboard_state(frame)
            selected = read_selected_champion(frame) if state == "detail" else None
            if state == "detail" and selected:
                print(f"[maintenance-test] selected champion: {selected}")
            elif state is not None:
                print("[maintenance-test] starting from leaderboard overview")
            else:
                print("[maintenance-test] current screen is not a recognized leaderboard; "
                      "stopping before closing the game")
                return 1
            ok = restart_game_between_champions(restore_target=selected)
            print("[maintenance-test] SUCCESS" if ok else "[maintenance-test] FAILED")
            return 0 if ok else 1

        def find_partial_session(champ: str) -> tuple[Path | None, int]:
            """The newest incomplete capture session for `champ`, and the rank
            to resume from. (None, 1) when there is nothing worth resuming.

            A champion that died at rank 45 used to redo all 44 captured
            profiles in a fresh directory; resuming appends to the same
            manifest, so extraction and the completeness bar see one whole
            session. Sessions with fewer than 3 ranks are not worth the
            deep-rank journey bookkeeping -- redo those from scratch."""
            best: tuple[str, Path, int] | None = None
            for mf in args.capture_dir.glob("*/manifest.jsonl"):
                lines = [ln for ln in mf.read_text(encoding="utf-8").splitlines() if ln.strip()]
                if not lines:
                    continue
                try:
                    if json.loads(lines[0]).get("champion") != champ:
                        continue
                    ranks_seen = {int(json.loads(ln)["rank"]) for ln in lines}
                except (json.JSONDecodeError, KeyError, ValueError):
                    continue
                if max(ranks_seen) >= args.n:
                    continue    # complete: --skip-existing territory, not ours
                if len(ranks_seen) < 3:
                    continue    # not worth the deep-rank journey bookkeeping
                # Never stitch two leaderboard weeks into one session: a
                # partial older than ~20h may predate a ranking reset, and
                # its ranks 1..k would describe a different ladder than the
                # fresh ranks k+1..n appended to it.
                try:
                    stamp = time.strptime(mf.parent.name.split("_", 1)[1], "%Y%m%d_%H%M")
                    if time.time() - time.mktime(stamp) > 20 * 3600:
                        continue
                except (IndexError, ValueError):
                    continue
                if best is None or mf.parent.name > best[0]:
                    best = (mf.parent.name, mf.parent, max(ranks_seen))
            if best is None:
                return None, 1
            return best[1], best[2] + 1

        prev_names: set[str] = set()
        skip_ys: list[int] = []   # rows on THIS page that resolved to captured champions
        label_fails: dict[str, int] = {}   # per-champion label-read failures
        skipped: dict[str, int] = {}       # what this run gave up on, and after how many tries
        #: Consecutive failures on rows the OVERVIEW could not even name. Those
        #: cannot be written off by champion, because there is no champion to
        #: write off, and `skip_ys` does not survive the page scroll -- so
        #: without a counter of their own an unnameable row can be re-tapped
        #: for the rest of the run. An unattended overnight run spun on exactly
        #: this after the label read started failing.
        blind_fails = 0
        MAX_LABEL_FAILS = 2       # per champion, before giving up on it
        MAX_BLIND_FAILS = 3       # unnameable rows in a row, before paging past them
        try:
            while done < args.champions:
                img = stable_screenshot()
                # The overview's champion rows and the detail screen's
                # persistent switcher use the same portrait column. Always
                # tap that portrait rather than the wider overview row: if a
                # faded/moving selection border makes the detail screen look
                # like the overview, x=900 is inside the player list and opens
                # a player profile instead of switching champions.
                on_detail = leaderboard_state(img) == "detail"
                row_x = SCREEN_2_PORTRAIT_X if on_detail else SCREEN_1_PORTRAIT_X
                slots = scan_champion_rows_by_portrait(img, "overview")
                H = nav.screen_h or img.shape[0]
                cand = None
                for y, cname in slots:
                    if not (260 <= y <= H * 0.88):
                        continue          # header overlap / bottom clip
                    if cname is not None and cname in scraped:
                        continue
                    if only and cname is not None and cname not in only:
                        continue
                    if skip and cname is not None and cname in skip:
                        continue
                    # A row whose name did NOT read stays a candidate even
                    # under --only: the champions worth targeting are often
                    # exactly the ones whose label will not OCR, and screen 2
                    # is what confirms identity anyway.
                    if any(abs(y - sy) < 40 for sy in skip_ys):
                        continue          # tapped before; resolved to a captured champion
                    cand = (y, cname)
                    break
                if cand is None:
                    # The list resets to the TOP each time we back out, so a
                    # resumed (or deep) run must page down through screens of
                    # already-captured names to reach fresh ones. A page whose
                    # names are still CHANGING between swipes is progress --
                    # only an unchanged or unreadable view counts as stale.
                    names = {c for _, c in slots if c}
                    if names and names != prev_names:
                        stale_pages = 0
                    else:
                        stale_pages += 1
                    prev_names = names or prev_names
                    if stale_pages >= 3 and on_detail:
                        # The switcher is a WINDOW on the champion list and it
                        # is not proven that swiping it pages further. If it
                        # stops yielding new names, fall back to the overview
                        # rather than calling it the end of the list: the
                        # overview definitely pages, and this is the one place
                        # the staying-on-detail shortcut could otherwise cut a
                        # run short at five champions.
                        print("[carousel] switcher has no new champions -- "
                              "returning to the overview")
                        client.tap(*SCREEN_2_BACK_POINT, hold_ms=args.tap_hold_ms)
                        time.sleep(args.step_wait + 0.4)
                        back_to_champions()
                        stale_pages = 0
                        skip_ys.clear()
                        prev_names.clear()
                        continue
                    if not slots and stale_pages >= 3:
                        print("[carousel] champions page not detected -- stopping")
                        break
                    if stale_pages >= 5:
                        print("[carousel] end of the champion list")
                        break
                    # page exhausted (or unreadable): scroll one page down
                    y_from = int(H * 0.78)
                    y_to = max(int(H * 0.10), y_from - int(4 * 146))
                    client.swipe(row_x, y_from, row_x, y_to,
                                 max(500, min(1300, int((y_from - y_to) * 1.8))))
                    time.sleep(0.7)
                    skip_ys.clear()       # rows moved; the y blacklist no longer maps
                    continue
                stale_pages = 0
                prev_names = {c for _, c in slots if c}

                y, cname = cand
                client.tap(row_x, y, hold_ms=args.tap_hold_ms)
                time.sleep(args.step_wait + 0.5)
                # One label read is not a verdict: the screen may still be
                # loading, and a false 'no label' sends us into a back-out
                # that skips a champion (and once ended on the main menu).
                label = None
                img_lbl = None
                for _read in range(3):
                    img_lbl = client.screenshot()
                    label = read_selected_champion(img_lbl)
                    if label is not None:
                        break
                    time.sleep(0.6)
                if label is None and args.manual_label:
                    # The label is on screen; only the OCR failed. A human can
                    # read it in a second, and for the handful of champions
                    # whose name never resolves that is the difference between
                    # collecting them and not.
                    path = _dump_frame(img_lbl, 0) if img_lbl is not None else None
                    # The old hint OCR'd the champion name label. That label
                    # no longer exists, so the useful hint is now the portrait
                    # matcher's own runner-up: it says WHAT it nearly matched
                    # and how close it was, which is what a human needs to
                    # confirm or overrule.
                    raw = ""
                    if img_lbl is not None:
                        try:
                            from .icon_match import (read_champion_portraits,
                                                     selected_champion_row)
                            sel = selected_champion_row(img_lbl)
                            if sel is not None:
                                r = read_champion_portraits(img_lbl, "switcher")[sel]
                                raw = (f"best {r['champion'] or r['runnerUp']} "
                                       f"score {r['score']} gap {r['gap']}")
                        except Exception:  # noqa: BLE001 -- a hint, never a blocker
                            raw = ""
                    print()
                    print(f"[carousel] could not read the champion label at y={y}.")
                    if raw:
                        print(f"           OCR saw: {raw!r}")
                    if path:
                        print(f"           frame:   {path}")
                    if only:
                        remaining = sorted(only - scraped)
                        print(f"           still wanted: {', '.join(remaining) or 'none'}")
                    while True:
                        try:
                            typed = input("           champion name (Enter to skip this row): ").strip()
                        except EOFError:
                            typed = ""
                        if not typed:
                            break
                        hit = by_key.get(re.sub(r"[^a-z]", "", typed.lower()))
                        if hit:
                            label = hit
                            print(f"           -> {label}")
                            break
                        print(f"           {typed!r} is not a champion name; try again or press Enter")
                if label is None:
                    print(f"[carousel] no champion label after tapping y={y} -- backing out")
                    if img_lbl is not None and not args.manual_label:
                        path = _dump_frame(img_lbl, 0)
                        if path:
                            print(f"[carousel] label-fail frame saved -> {path}")
                    # One failed read is not a verdict on the CHAMPION: give
                    # each name a second attempt later in the run before
                    # writing it off (a live run skipped Zoe on a single
                    # unexplained miss). The y blacklist still stops an
                    # immediate re-tap of the same row.
                    if cname:
                        blind_fails = 0
                        label_fails[cname] = label_fails.get(cname, 0) + 1
                        if label_fails[cname] >= MAX_LABEL_FAILS:
                            scraped.add(cname)   # twice broken: stop looping on it
                            skipped[cname] = label_fails[cname]
                            print(f"[carousel] SKIPPING {cname}: label unreadable "
                                  f"{label_fails[cname]}x -- moving on")
                    else:
                        blind_fails += 1
                    skip_ys.append(y)
                    back_to_champions()
                    if blind_fails >= MAX_BLIND_FAILS:
                        # Nothing here can be named from the overview OR from
                        # the detail screen, so retrying these same rows cannot
                        # improve. Page past them: the swipe is the only thing
                        # that changes which rows are on offer, and the
                        # stale-page counter still ends the run if paging stops
                        # producing new names.
                        print(f"[carousel] {blind_fails} unnameable rows in a row "
                              f"-- paging past this screen")
                        skipped[f"<unnamed row at y={y}>"] = blind_fails
                        blind_fails = 0
                        skip_ys.clear()
                        y_from = int(H * 0.78)
                        y_to = max(int(H * 0.10), y_from - int(4 * 146))
                        client.swipe(row_x, y_from, row_x, y_to,
                                     max(500, min(1300, int((y_from - y_to) * 1.8))))
                        time.sleep(0.7)
                    continue
                # Both of these reached a DETAIL screen with a valid
                # selection, so the switcher is right there: pick a different
                # portrait next time round rather than backing out to the
                # overview and walking back in.
                if (only and label not in only) or (skip and label in skip):
                    why = "excluded" if label in skip else "not in --only"
                    print(f"[carousel] {label} is {why} -- next")
                    skip_ys.append(y)
                    continue
                if label in scraped:
                    print(f"[carousel] {label} already captured -- next")
                    scraped.add(label)
                    skip_ys.append(y)        # this row IS that champion; never re-tap it
                    continue

                slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
                resume_dir, resume_from = find_partial_session(label)
                if resume_dir is not None:
                    capture_dir = resume_dir
                else:
                    capture_dir = args.capture_dir / f"{slug}_{time.strftime('%Y%m%d_%H%M')}"
                    capture_dir.mkdir(parents=True, exist_ok=True)
                args.target = label
                nav.last_center = None   # fresh position memory per champion
                print()
                print(f"#################### {label} ({done + 1}/{args.champions}) ####################")
                if resume_dir is not None:
                    print(f"[carousel] resuming {label} at rank {resume_from} "
                          f"({resume_dir.name}: ranks 1-{resume_from - 1} already captured)")
                prev_start, prev_n = args.start_rank, args.n
                if resume_dir is not None:
                    args.start_rank = resume_from
                    args.n = prev_n - (resume_from - prev_start)
                try:
                    n_captured = run_ranks()
                finally:
                    args.start_rank, args.n = prev_start, prev_n
                scraped.add(label)
                done += 1
                if progress_region:
                    collection_progress.advance(progress_region,
                                                len(completed_on_disk()),
                                                progress_total)
                if args.unattended:
                    # Champions failing with ZERO profiles back-to-back means
                    # the leaderboard itself is broken (rankings lock, server
                    # maintenance) -- stop instead of burning the champion
                    # list on a dead screen all night.
                    empty_sessions = empty_sessions + 1 if n_captured == 0 else 0
                    if empty_sessions >= 3:
                        print("[unattended] 3 consecutive champions captured NOTHING -- "
                              "the leaderboard looks down; stopping the carousel")
                        break
                if args.auto_extract:
                    log_path = capture_dir / "extract.log"
                    with log_path.open("w", encoding="utf-8") as lf:
                        subprocess.Popen(
                            [sys.executable, "-m", "src.extract_frames", str(capture_dir),
                             "--engine", "auto"],
                            stdout=lf, stderr=subprocess.STDOUT,
                            cwd=str(Path(__file__).resolve().parent.parent),
                        )
                    print(f"[carousel] extraction launched in background -> {log_path}")

                # Never restart in the middle of a champion.  The completed
                # champion is marked and extracted above; only now, when a
                # next champion is actually needed, is the two-hour timer
                # allowed to trigger a maintenance cycle.
                refresh_due = (
                    args.refresh_after_hours > 0
                    and done < args.champions
                    and time.time() - last_game_restart[0]
                    >= args.refresh_after_hours * 3600
                )
                if refresh_due:
                    if not restart_game_between_champions():
                        # Opt-in now, so reaching here means the restart was
                        # asked for. It still ends the run rather than
                        # continuing from an unknown screen, because a failed
                        # restart leaves the app wherever the Back presses
                        # landed.
                        print("[carousel] stopping safely after failed maintenance restart")
                        break

                # STAY on the detail board. Its champion switcher is still on
                # screen with the next champion one tap away, and the loop
                # reads that column the same way it reads the overview. The
                # old path backed out, which cost a main-menu round trip per
                # champion AND was where an unattended run got stuck
                # re-tapping the CHAMPION tab after a failed label read.
                #
                # Only a targeted (--only) run still asks for a SPECIFIC next
                # champion, because it may not be among the five on screen.
                skip_ys.clear()
                prev_names.clear()
                remaining = sorted(only - scraped) if only else []
                if remaining and not switch_detail_champion(remaining[0]):
                    client.tap(*SCREEN_2_BACK_POINT, hold_ms=args.tap_hold_ms)
                    time.sleep(args.step_wait + 0.4)
                    back_to_champions()
        except KeyboardInterrupt:
            print()
            print("^C -- carousel stopped")

        if progress_region:
            # Only a run that reached the target is "Completed". A stopped or
            # partial run stays at its last count, so the bar keeps showing
            # how far it actually got instead of claiming a finish it never
            # made and stamping today's date on half a collection.
            if len(completed_on_disk()) >= progress_total:
                collection_progress.finish(progress_region, progress_total)
            else:
                collection_progress.advance(progress_region,
                                            len(completed_on_disk()),
                                            progress_total, force=True)

        mins = (time.time() - t_carousel) / 60
        print()
        print("==================== CAROUSEL DONE ====================")
        print(f"champions captured : {done} in {mins:.1f} min")
        print(f"sessions under     : {args.capture_dir}")
        if skipped:
            # Say so loudly. A skip keeps an unattended run moving, but it is
            # still a champion missing from the collection, and a silent one is
            # worse than a stall because nothing ever goes back for it.
            print(f"SKIPPED ({len(skipped)}): "
                  + ", ".join(f"{k} ({v}x)" for k, v in sorted(skipped.items())))
            named = [k for k in skipped if not k.startswith("<")]
            if named:
                print("re-run just those with: --only "
                      + ",".join(sorted(named)))
        print("extract each session with: python -m src.extract_frames <session dir>")
        return 0


    print(f"target            : {args.target}")
    print(f"ranks to scrape   : {args.start_rank}..{args.start_rank + args.n - 1}")
    print(f"row mapping       : {pitch_src}")
    print(f"profiles per scroll: {effective_window_profiles}  (mapped rows: {rows_per_window})")
    print(f"window time cap   : {args.window_duration:.0f}s")
    print(f"expected per profile: {args.expected_profile_time:.1f}s  (tune this after first window)")
    print(f"rank-check OCR    : {'OFF' if args.no_rank_check else 'ON'}")
    print(f"CSV output        : {args.output}")
    print()
    print(f"Open Wild Rift. Scroll the leaderboard so rank {args.start_rank} is at slot 0 (top).")
    print("Press 'p' anytime during scraping to pause after the current profile.")
    input("Press Enter when ready to start: ")

    current_rank = args.start_rank
    end_rank = args.start_rank + args.n - 1
    successes = 0
    total_profiles = 0
    window_num = 0

    try:
        while current_rank <= end_rank:
            window_num += 1
            window_start_rank = current_rank
            window_start_time = time.time()
            window_profiles = 0
            window_successes = 0

            print(f"\n========== WINDOW {window_num} starts at rank {window_start_rank} ==========")

            while True:
                if current_rank > end_rank:
                    break
                if window_profiles >= effective_window_profiles:
                    print(f"  reached profile cap ({window_profiles}/{effective_window_profiles})")
                    break

                elapsed = time.time() - window_start_time
                # Soft deadline: would the next profile push us past the window?
                if elapsed + args.expected_profile_time > args.window_duration:
                    print(f"  would push past {args.window_duration:.0f}s window "
                          f"(elapsed={elapsed:.1f}s + ~{args.expected_profile_time:.1f}s); "
                          f"stopping window early")
                    break

                # Pause check between profiles
                if _key_pressed() == "p":
                    pause_dur = _handle_pause(window_start_time)
                    window_start_time += pause_dur

                slot = (current_rank - window_start_rank) % rows_per_window

                # Optional rank-badge OCR sanity check (catches mid-window refresh)
                if not args.no_rank_check:
                    detected = quick_rank_check(slot)
                    if detected is not None and detected != current_rank:
                        # Slot 0 has rank-1 trophy that won't OCR; only react
                        # to a confirmed wrong rank (not an empty OCR).
                        print(f"\n  [GUARDRAIL] expected rank {current_rank} at slot {slot}, "
                              f"OCR sees rank {detected}. Leaderboard probably refreshed.")
                        print(f"  Stopping window early. Your last good rank was {current_rank - 1}.")
                        break

                profile_start = time.time()
                print(f"\n--- rank {current_rank} (slot {slot}, t={elapsed:.1f}s, "
                      f"window {window_profiles + 1}/{effective_window_profiles}) ---")

                wr: float | None = None
                sc: int | None = None
                gm: int | None = None
                player_name: str | None = None
                # Loop wraps the retry block so a mid-profile 'p' press redoes
                # the whole rank from scratch instead of advancing.
                while True:
                    pause_mid_profile = False
                    for attempt in range(args.max_retries_per_player):
                        try:
                            wr, sc, gm, player_name = scrape_one(current_rank, slot_xy(slot)[1])
                            if wr is not None or capture_dir is not None:
                                break
                        except PauseRequested:
                            pause_mid_profile = True
                            break
                        except Exception:
                            print(f"  exception on attempt {attempt + 1}:")
                            traceback.print_exc()
                            # In-app chevron recovery (legacy timed mode).
                            # Hardware back was used here too and carries the
                            # same ejection risk.
                            for _ in range(3):
                                client.tap(*PROFILE_BACK_POINT, hold_ms=args.tap_hold_ms)
                                time.sleep(0.2)

                    if not pause_mid_profile:
                        break

                    # User paused mid-chain. Shift window_start so the pause
                    # doesn't count against the timing budget, and prompt
                    # them to restore leaderboard state before retrying.
                    print(f"\n[PAUSED MID-PROFILE] aborted rank {current_rank} mid-chain.")
                    print(f"Navigate Wild Rift back to the leaderboard so rank {current_rank} is at slot {slot}.")
                    pause_t0 = time.time()
                    input("Press Enter to resume and RE-DO this profile: ")
                    window_start_time += time.time() - pause_t0
                    print(f"=== RESUMED, re-doing rank {current_rank} ===\n")
                    # Reset profile_start so the per-profile timer reflects
                    # only the successful run, not the aborted attempt.
                    profile_start = time.time()

                profile_time = time.time() - profile_start
                print(f"  player={player_name!r}  winrate={wr}  score={sc}  games={gm}  [took {profile_time:.1f}s]")

                if name_reader is not None:
                    g_name = name_reader.get(current_rank)
                    if g_name:
                        player_name = g_name
                    if sc is None:
                        sc = name_reader.cached_score(current_rank)

                if capture_dir is None:
                    writer.write(LeaderboardRow(
                        champion=args.target,
                        rank=current_rank,
                        player_name=player_name or "",
                        score=sc,
                        games=gm,
                        winrate=wr,
                    ))
                if wr is not None or capture_dir is not None:
                    successes += 1
                    window_successes += 1
                current_rank += 1
                window_profiles += 1
                total_profiles += 1

            elapsed = time.time() - window_start_time
            avg_per_profile = elapsed / window_profiles if window_profiles else 0.0
            print(f"\n========== WINDOW {window_num} done ==========")
            print(f"  scraped {window_profiles} profiles in {elapsed:.1f}s  (avg {avg_per_profile:.1f}s/profile)")
            print(f"  {window_successes}/{window_profiles} had winrate parsed")

            if current_rank > end_rank:
                break

            # Manual scroll prompt
            print(f"\n>>> Scroll Wild Rift so rank {current_rank} is at slot 0 (top of visible list). <<<")
            print("    (Or type 'p' + Enter to pause first if Wild Rift needs other fixing.)")
            response = input("    Press Enter to start the next window: ").strip().lower()
            if response.startswith("p"):
                _handle_pause(time.time())

    except KeyboardInterrupt:
        print("\n^C — stopping")

    print(f"\n==================== SESSION DONE ====================")
    print(f"total profiles scraped : {total_profiles}")
    if capture_dir is not None:
        print(f"frames captured        : {capture_dir}")
        print(f"next step              : python -m src.extract_frames \"{capture_dir}\"")
    else:
        print(f"with winrate parsed    : {successes}")
        print(f"CSV                    : {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
