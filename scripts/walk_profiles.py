"""Walk the roster reading the champion page itself, not 国服数据.

Two jobs, picked with --what:

  abilities  The 简介 tab: tap each of the five ability icons and save the
             app's own text (name, type, description, per-rank lines like
             "cd:7/7/7/7"), then drag the 等级 slider through every level and
             save the eight base stats at each. Once per patch; not tied to a
             rank or lane. Writes data/captures/profiles/<date>/<champion>.json.

  summary    The card on 攻略 above 查看更多: win/pick rate and ranks, the
             two best and two worst matchups, and the win rates of the
             suggested runes, item core and spells, plus a screenshot for the
             icons. The FALLBACK for champions whose 国服数据 page never loads
             (Hwei, Cho'Gath, Yunara...), so by default it only visits the
             (champion, lane) pairs the current loadouts run is missing.
             Per lane, at --bracket. Writes data/captures/summaries/<date>/.

Navigation is walk_loadouts's: text targets from the hierarchy, the same hero
list, lane tabs and filter chips. Start on 攻略 > 英雄榜, like the loadout walk.

ABILITY ICONS ARE TAPPED BY POSITION when they cannot be found as nodes.
Some champions' icons do not render at all (Graves) but the tap target is
still there, so a missing icon is not a missing ability. The five slots sit
on a fixed row under 技能介绍, measured on the S24 and placed relative to that
header, so the row follows the page wherever it has scrolled.

Resumable: a champion (abilities) or champion+lane (summary) already on disk
is skipped.

Run:
    python -m scripts.walk_profiles --what abilities --limit 2     # smoke test
    python -m scripts.walk_profiles --what abilities
    python -m scripts.walk_profiles --what summary --bracket legendary
    python -m scripts.walk_profiles --what summary --bracket legendary --champions Hwei,Graves
    python -m scripts.walk_profiles --probe        # parse whatever screen is open
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2  # noqa: E402

from src.adb_client import ADBClient, ADBError  # noqa: E402
from src import uiauto  # noqa: E402
from src import loadouts as L  # noqa: E402
from src import champion_profile as P  # noqa: E402
from scripts.walk_loadouts import (  # noqa: E402
    BRACKET_ALIASES, DEFAULT_BRACKET, LANE_ORDER, LIST_BOTTOM, LIST_TOP,
    SIG_CHAMPION, SIG_HERO_LIST, SKIP_CHAMPIONS, DRY_SCROLLS,
    _back_to_list, _chips, _cn_names, _commit, _resume_set, _wait_for,
    lanes_for_champion, set_lane, set_rank,
)

SIG_PROFILE = ("技能介绍",)

#: Ability icon centres as fractions of screen width, and the row's offset
#: below the 技能介绍 header as a fraction of height. Measured on the S24 from
#: two champions' pages (header->row 108 and 107 px of 2000): used whenever
#: the icons are not five findable nodes, which is the Graves case.
SLOT_X = (0.094, 0.2275, 0.361, 0.494, 0.627)
SLOT_DY = 0.054

#: The 等级 slider's thumb centre at level 1 and at level 15, as fractions of
#: width, when no SeekBar node exposes the track. Same S24 measurement.
TRACK_X = (0.274, 0.930)
MAX_LEVEL = 15

#: A tap on an icon that does not change the block is retried once after this.
SETTLE = 0.8


# ------------------------------------------------------------------- helpers

def _area(n) -> int:
    x0, y0, x1, y1 = n.bounds
    return max(0, x1 - x0) * max(0, y1 - y0)


def _labels(nodes) -> list[str]:
    return [n.label for n in nodes if n.label and n.label.strip()]


def _node_rows(nodes) -> list[dict]:
    """The whole dump, small enough to keep, for re-parsing and icon crops."""
    return [{"t": n.label, "c": n.cls.rsplit(".", 1)[-1], "b": list(n.bounds)}
            for n in nodes if n.label.strip() or "Image" in n.cls]


def _bring(client, nodes, label: str, target: float, W: int, H: int,
           tries: int = 4):
    """Scroll until `label` sits near `target` (fraction of height).

    Slow swipes, so the list does not fling past. A clamped (zero-area) node
    is off screen: above if its clamped y is in the top half, else below.
    Returns (latest dump, the node or None).
    """
    for _ in range(tries):
        node = uiauto.find(nodes, label, exact=True)
        if node is not None and _area(node) > 0:
            cy = node.center[1]
            if abs(cy - target * H) <= 0.08 * H:
                return nodes, node
            delta = int(cy - target * H)
        elif node is not None:
            delta = int(0.35 * H) if node.bounds[1] > H / 2 else -int(0.35 * H)
        else:
            delta = int(0.35 * H)
        delta = max(-int(0.45 * H), min(int(0.45 * H), delta))
        y0 = int(0.70 * H) if delta > 0 else int(0.30 * H)
        client.swipe(W // 2, y0, W // 2, y0 - delta, 700)
        time.sleep(0.4)
        nodes = uiauto.dump(client)
    node = uiauto.find(nodes, label, exact=True)
    return nodes, node if node is not None and _area(node) > 0 else None


def _to_top(client, W: int, H: int, swipes: int = 2) -> list:
    for _ in range(swipes):
        client.swipe(W // 2, int(0.30 * H), W // 2, int(0.85 * H), 300)
        time.sleep(0.3)
    return uiauto.dump(client)


# ----------------------------------------------------------------- abilities

def _ability_block(nodes) -> list[str]:
    return P.between(_labels(nodes), "技能介绍", "数值")


def _slot_points(nodes, header, W: int, H: int) -> list[tuple[int, int]]:
    """Five tap points: real icon nodes if exactly five are found on the row,
    otherwise the measured fractions (invisible icons still take taps)."""
    y = int(header.center[1] + SLOT_DY * H)
    row = {}
    for n in nodes:
        if n.label.strip() or _area(n) == 0:
            continue
        x0, y0, x1, y1 = n.bounds
        w, h = x1 - x0, y1 - y0
        if abs(n.center[1] - y) < 0.03 * H and 0.04 * W < w < 0.15 * W and 0.7 < w / max(h, 1) < 1.4:
            row.setdefault(n.center[0] // 20, n.center)
    if len(row) == 5:
        return [row[k] for k in sorted(row)]
    return [(int(f * W), y) for f in SLOT_X]


def read_abilities(client, nodes, W: int, H: int, warnings: list) -> tuple[list, list]:
    nodes, header = _bring(client, nodes, "技能介绍", 0.22, W, H)
    if header is None:
        warnings.append("技能介绍 header never came on screen")
        return [], nodes
    points = _slot_points(nodes, header, W, H)
    out = []
    previous = None
    for slot, (x, y) in enumerate(points):
        client.tap(x, y)
        nodes = uiauto.dump(client)
        block = _ability_block(nodes)
        if block == previous and slot > 0:
            time.sleep(SETTLE)
            client.tap(x, y)
            nodes = uiauto.dump(client)
            block = _ability_block(nodes)
        parsed = P.parse_ability(block)
        parsed["slot"] = slot
        parsed["slotKey"] = P.SLOT_KEYS[slot]
        if block == previous:
            parsed["warning"] = "tap did not change the ability text"
            warnings.append(f"slot {slot}: tap did not change the ability text")
        if (slot == 0) != (parsed["kind"] == "passive") and parsed["kind"]:
            warnings.append(f"slot {slot} reads as {parsed['kindCn']}")
        out.append(parsed)
        previous = block
    return out, nodes


def _slider(nodes, level_node, W: int):
    """(x at level 1, x at MAX_LEVEL, y) of the slider thumb."""
    bar = next((n for n in nodes if ("SeekBar" in n.cls or "Slider" in n.cls) and _area(n) > 0), None)
    if bar is not None:
        x0, y0, x1, y1 = bar.bounds
        pad = (y1 - y0) // 2
        return x0 + pad, x1 - pad, bar.center[1]
    return int(TRACK_X[0] * W), int(TRACK_X[1] * W), level_node.center[1]


def read_stats(client, nodes, W: int, H: int, levels: list[int], warnings: list) -> dict:
    nodes, header = _bring(client, nodes, "数值", 0.50, W, H)
    if header is None:
        warnings.append("数值 header never came on screen")
        return {}
    level_node = next((n for n in nodes if n.label.strip().startswith("等级") and _area(n) > 0), None)
    if level_node is None:
        warnings.append("no 等级 slider label")
        return {}
    x1, x15, y = _slider(nodes, level_node, W)
    step = (x15 - x1) / (MAX_LEVEL - 1)
    at = lambda lv: int(x1 + (lv - 1) * step)  # noqa: E731

    def read(nodes):
        return P.parse_stats(P.between(_labels(nodes), "数值", None))

    level, stats = read(nodes)
    level = level or 1
    out: dict = {}
    for target in levels:
        for _attempt in range(3):
            if level == target:
                break
            # Drag the thumb from where it is to where the target should sit.
            # Past the ends is harmless and makes 1 and MAX_LEVEL exact.
            dest = at(target)
            if target == 1:
                dest -= int(step)
            elif target == MAX_LEVEL:
                dest += int(step)
            client.swipe(at(level), y, dest, y, 350)
            nodes = uiauto.dump(client)
            got, stats = read(nodes)
            level = got or level
        if level != target:
            warnings.append(f"slider would not reach level {target} (stuck at {level})")
            continue
        out[target] = stats
    return out


def capture_abilities(client, champion: str, cn: str, args, W: int, H: int) -> str:
    nodes = uiauto.dump(client)
    tab = uiauto.find(uiauto.visible(nodes, W, H), "简介", exact=True)
    if tab is None:
        return "no 简介 tab on the champion page"
    client.tap(*tab.center)
    nodes = _wait_for(client, *SIG_PROFILE, timeout=8.0)
    if nodes is None:
        return "简介 never loaded"
    warnings: list[str] = []
    abilities, nodes = read_abilities(client, nodes, W, H, warnings)
    stats = read_stats(client, nodes, W, H, args.levels, warnings)
    shot = args.out / "_screens" / f"{_slug(champion)}.png"
    shot.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(shot), client.screenshot())
    record = {
        "champion": champion, "cn": cn,
        "capturedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "abilities": abilities,
        "stats": {str(k): v for k, v in sorted(stats.items())},
        "warnings": warnings,
    }
    (args.out / f"{_slug(champion)}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    named = sum(1 for a in abilities if a.get("name"))
    ranked = sum(1 for a in abilities if a.get("ranks"))
    print(f"    {named}/5 abilities named, {ranked} with rank lines, "
          f"{len(stats)}/{len(args.levels)} levels" + (f", {len(warnings)} warning(s)" if warnings else ""))
    for w in warnings:
        print(f"      ! {w}")
    if not abilities or not stats:
        return "nothing read"
    return "ok"


# ------------------------------------------------------------------- summary

def capture_summary_lane(client, champion: str, lane_cn: str, lane_en: str,
                         args, nodes, W: int, H: int, names: set[str]) -> tuple[str, list]:
    ok, nodes = set_lane(client, nodes, lane_cn)
    if not ok:
        return f"could not set lane to {lane_cn}", nodes
    ok, nodes = set_rank(client, nodes, args.bracket_cn)
    if not ok:
        return f"could not set rank to {args.bracket_cn}", nodes
    lane_chip, rank_chip = _chips(nodes)
    chips = {"lane": lane_chip.label.strip() if lane_chip else None,
             "rank": rank_chip.label.strip() if rank_chip else None}
    if chips["lane"] != lane_cn:
        # set_lane can report success while the chip stays put (Rek'Sai
        # baron, 2026-12-06): the card is then the other lane's, mislabelled.
        return f"lane chip reads {chips['lane']}, not {lane_cn}", nodes
    time.sleep(1.0)               # the card refreshes after the filter
    # One slow scroll shows the whole card (owner, 2026-12-06): scrolling
    # until 国服排行 reached the top overshot it.
    client.swipe(W // 2, int(0.75 * H), W // 2, int(0.35 * H), 700)
    time.sleep(0.6)
    nodes = uiauto.dump(client)
    # 国服排行 ends up clipped under the tab bar after the scroll, so the
    # check is the next header down, which is always fully on screen.
    header = uiauto.find(nodes, "英雄对位", exact=True)
    if header is None or _area(header) == 0:
        return "summary card not on screen after one scroll", _to_top(client, W, H)
    base = args.out / f"{_slug(champion)}_{lane_en}_{args.bracket.lower()}"
    frames = [{"png": base.name + "_1.png", "nodes": _node_rows(nodes)}]
    cv2.imwrite(str(base) + "_1.png", client.screenshot())
    parsed = P.parse_summary(P.summary_labels(
        [(n.label, n.bounds[3] - n.bounds[1]) for n in nodes], H), names)
    record = {"champion": champion, "lane": lane_en, "laneCn": lane_cn,
              "bracket": args.bracket, "bracketCn": args.bracket_cn, "chips": chips,
              "capturedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
              "summary": parsed, "frames": frames}
    Path(str(base) + ".json").write_text(
        json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"      wr {parsed.get('winRate')} pick {parsed.get('pickRate')} "
          f"ranks {parsed.get('winRateRank')}/{parsed.get('pickRateRank')} "
          f"matchups {len(parsed['strongAgainst'])}+{len(parsed['weakAgainst'])} "
          f"runes {parsed.get('runesWinRate')} build {parsed.get('buildWinRate')} "
          f"spells {parsed.get('spellsWinRate')}")
    return "ok", _to_top(client, W, H)


def capture_summaries(client, champion: str, args, W: int, H: int,
                      names: set[str], gaps: set) -> list[tuple[str, str]]:
    nodes = uiauto.dump(client)
    lanes_cn, options, nodes, current = lanes_for_champion(client, nodes)
    if not lanes_cn:
        return [("?", "no lane filter on the champion page")]
    wanted = []
    for lane_cn in lanes_cn:
        lane_en = L.LANES.get(lane_cn, lane_cn).lower()
        if (args.out / f"{_slug(champion)}_{lane_en}_{args.bracket.lower()}.json").exists():
            continue
        if not args.all and (champion, lane_en) not in gaps and champion not in SKIP_CHAMPIONS:
            continue
        wanted.append((lane_cn, lane_en))
    if options:
        first = wanted[0][0] if wanted else current
        after = _commit(client, options, first, "lane") if first else None
        if after is None:
            client.back()
            after = uiauto.dump(client)
        nodes = after
    out = []
    for lane_cn, lane_en in wanted:
        print(f"    > {lane_en} ({lane_cn})")
        result, nodes = capture_summary_lane(client, champion, lane_cn, lane_en,
                                             args, nodes, W, H, names)
        if result != "ok":
            print(f"      ! {result}")
        out.append((lane_en, result))
    return out


# ---------------------------------------------------------------------- walk

def _slug(champion: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", champion.lower())


def _loadouts_done(args) -> set:
    """(champion, lane) pairs the loadouts run already has. A summary fills
    every lane NOT in it, resolved per champion on its page; champions with
    every lane done are kept in args._complete and skipped from the list."""
    from src.capture_runs import current_run
    run = args.loadouts_run or current_run("loadouts")
    if run is None:
        return set()
    done, complete = _resume_set(Path(run), args.bracket)
    args._complete = complete
    args._done = done
    return done


def walk(client, args) -> int:
    cn_map = _cn_names()
    labels = set(cn_map)
    names = labels
    gaps: set = set()
    if args.what == "summary" and not args.all:
        gaps = _Missing(_loadouts_done(args))
    only = {c.strip().lower() for c in args.champions.split(",") if c.strip()}
    visited: set[str] = set()
    ok = failed = 0
    failures: list[str] = []

    for lane_cn, lane_en in LANE_ORDER:
        nodes = _wait_for(client, *SIG_HERO_LIST)
        if nodes is None:
            print("! not on the hero list; open 攻略 > 英雄榜 and rerun")
            return 2
        tab = uiauto.find(nodes, lane_cn, exact=True)
        if tab is None:
            continue
        client.tap(*tab.center)
        time.sleep(1.0)
        print(f"\n== lane {lane_cn} ({lane_en}) ==")
        H, W = client.screenshot().shape[:2]
        roster = {n.label.strip() for n in uiauto.find_all(uiauto.dump(client), labels)}
        seen: set[str] = set()
        dry = 0
        while dry < DRY_SCROLLS and len(seen) < len(roster):
            nodes = uiauto.dump(client)
            rows = [n for n in uiauto.find_all(uiauto.visible(nodes, W, H, LIST_TOP, LIST_BOTTOM), labels)
                    if n.label.strip() not in seen]
            if not rows:
                client.swipe(W // 2, int(H * 0.75), W // 2, int(H * 0.35), 400)
                time.sleep(0.8)
                dry += 1
                continue
            dry = 0
            for node in rows:
                label = node.label.strip()
                seen.add(label)
                champion = cn_map.get(label)
                if champion is None or champion in visited:
                    continue
                if only and champion.lower() not in only and _slug(champion) not in only:
                    continue
                if args.what == "abilities" and (args.out / f"{_slug(champion)}.json").exists():
                    visited.add(champion)
                    continue
                if args.what == "summary" and not args.all and not only \
                        and champion in getattr(args, "_complete", set()) \
                        and champion not in SKIP_CHAMPIONS:
                    visited.add(champion)
                    continue
                print(f"  > {champion} ({label})")
                for attempt in range(2):
                    if attempt:
                        print(f"    retrying {champion} once")
                        time.sleep(3.0)
                    nodes = uiauto.dump(client)
                    if not uiauto.on_screen(nodes, *SIG_HERO_LIST):
                        _back_to_list(client)
                        nodes = uiauto.dump(client)
                    target = uiauto.find(uiauto.visible(nodes, W, H, LIST_TOP, LIST_BOTTOM), label, exact=True)
                    if target is None:
                        results = [("?", "row scrolled out of view")]
                        break
                    client.tap(*target.center)
                    if _wait_for(client, *SIG_CHAMPION) is None:
                        _back_to_list(client)
                        results = [("?", "champion page never appeared")]
                        continue
                    if args.what == "abilities":
                        results = [("-", capture_abilities(client, champion, label, args, W, H))]
                    else:
                        results = capture_summaries(client, champion, args, W, H, names, gaps)
                    _back_to_list(client)
                    if all(r == "ok" for _l, r in results):
                        break
                visited.add(champion)
                for lane, result in results:
                    if result == "ok":
                        ok += 1
                    else:
                        failed += 1
                        failures.append(f"{champion} {lane}: {result}")
                if args.limit and ok >= args.limit:
                    print(f"- stopping at --limit {args.limit}")
                    return _finish(args, ok, failed, failures)
    return _finish(args, ok, failed, failures)


class _Missing:
    """`pair in gaps` is True for every (champion, lane) NOT in the done set."""
    def __init__(self, done: set):
        self.done = done

    def __contains__(self, pair) -> bool:
        return pair not in self.done


def _finish(args, ok: int, failed: int, failures: list[str]) -> int:
    from src.capture_runs import mark_run
    if not args.limit and not args.champions:
        # A targeted run saw a few champions: it says nothing about whether
        # the whole run is complete, so it leaves the run's state alone.
        mark_run(args.out, complete=failed == 0, failures=failures)
    print(f"\ndone: {ok} captured, {failed} failed")
    for line in failures:
        print(f"  failed: {line}")
    return 0 if failed == 0 else 1


def _probe(client) -> int:
    nodes = uiauto.dump(client)
    if not nodes:
        print("uiautomator returned nothing")
        return 2
    labels = _labels(nodes)
    H, W = client.screenshot().shape[:2]
    if uiauto.on_screen(nodes, *SIG_PROFILE):
        print("简介 page. Ability block as parsed:")
        print(json.dumps(P.parse_ability(_ability_block(nodes)), ensure_ascii=False, indent=1))
        print("stats:", P.parse_stats(P.between(labels, "数值", None)))
        header = uiauto.find(nodes, "技能介绍", exact=True)
        if header is not None and _area(header) > 0:
            print("ability tap points:", _slot_points(nodes, header, W, H))
    elif uiauto.on_screen(nodes, "国服排行"):
        print("攻略 page. Summary card as parsed:")
        print(json.dumps(P.parse_summary(labels, set(_cn_names())), ensure_ascii=False, indent=1))
    else:
        print("neither 简介 nor 攻略; labels on screen:")
    print("\nall labels, document order:")
    for n in nodes:
        if n.label.strip() or "Image" in n.cls:
            print(f"  {n.cls.rsplit('.', 1)[-1]:14s} {str(n.bounds):24s} {n.label.strip()[:60]}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--what", choices=("abilities", "summary"))
    ap.add_argument("--bracket", default=DEFAULT_BRACKET, help="summary only")
    ap.add_argument("--champions", default="",
                    help="comma-separated English names to visit (default: all, "
                         "or for summary the champions missing from the loadouts run)")
    ap.add_argument("--all", action="store_true",
                    help="summary: every champion and lane, not only the gaps")
    ap.add_argument("--loadouts-run", type=Path, default=None,
                    help="summary: the loadouts run whose gaps to fill (default: the current one)")
    ap.add_argument("--levels", default="all",
                    help="abilities: slider levels to read, 'all' (1-15) or e.g. '1,8,15'")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--device", default=ADBClient.device)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--new-run", action="store_true")
    ap.add_argument("--probe", action="store_true",
                    help="parse the screen that is open now and exit (no taps)")
    args = ap.parse_args()

    client = ADBClient(device=args.device)
    try:
        client.connect()
    except ADBError as exc:
        print(f"adb: {exc}", file=sys.stderr)
        return 2
    if args.probe:
        return _probe(client)
    if not args.what:
        print("--what abilities|summary is required", file=sys.stderr)
        return 2
    args.levels = (list(range(1, MAX_LEVEL + 1)) if args.levels == "all"
                   else sorted({int(x) for x in args.levels.split(",") if x.strip()}))
    args.bracket_cn = BRACKET_ALIASES.get(args.bracket.strip().lower(), "")
    if args.what == "summary" and not args.bracket_cn:
        print(f"unknown --bracket {args.bracket!r}", file=sys.stderr)
        return 2
    if args.out is None:
        from src.capture_runs import run_resumable
        args.out = run_resumable("profiles" if args.what == "abilities" else "summaries",
                                 new_run=args.new_run, join=bool(args.champions))
    args.out.mkdir(parents=True, exist_ok=True)
    print(f"capture run: {args.out}")
    return walk(client, args)


if __name__ == "__main__":
    raise SystemExit(main())
