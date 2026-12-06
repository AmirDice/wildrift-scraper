"""Parse what the CN app's champion page says about a champion, from dumps.

Two screens, both read from the uiautomator hierarchy (src/uiauto.py), so
these are the app's own strings rather than OCR:

  简介 (profile)  - each ability's name, type, description and its per-rank
                   lines ("cd:7/7/7/7", "基础伤害:10/12/14/16"), and the
                   eight base stats at every level of the 等级 slider.
  攻略 (summary)  - the card above 查看更多: win/pick rate and their ranks,
                   the top two matchups each way, and the win rates of the
                   suggested rune page, item core and spells. The fallback
                   for champions whose 国服数据 page never loads.

Everything here is pure: it takes labels in DOCUMENT ORDER and returns dicts,
so a capture can be re-parsed offline after a parser fix without touching the
phone. Document order, not y order, because a scrolled-out node keeps its
text but its bounds are clamped, and sorting by y would shuffle those.
"""
from __future__ import annotations

import re

NUM = re.compile(r"^-?\d+(?:\.\d+)?$")
PCT = re.compile(r"^(\d{1,3}(?:\.\d+)?)%")
RANK_LINE = re.compile(
    r"^\s*([^:：]{1,24}?)\s*[:：]\s*"
    r"(-?[\d.]+%?(?:\s*/\s*-?[\d.]+%?)+|-?[\d.]+%?)\s*$")
#: Greedy, so the LAST colon splits name from type: Orianna's "指令：攻击："
#: and Hwei's "主题：灾：" are one name each (split at the first colon, all
#: four of Orianna's abilities came out as "指令").
TITLE = re.compile(r"^(.+?)\s*[:：]\s*([^:：]*)$")
LEVEL = re.compile(r"等级\s*[:：]?\s*(\d+)?")

KINDS = {"被动技能": "passive", "主动技能": "active", "终极技能": "ultimate",
         "大招": "ultimate", "被动": "passive"}
#: The app lists abilities P, Q, W, E, R left to right. Kept as the default
#: reading only: the parsed `kind` is recorded beside it so a champion whose
#: row differs shows up as a passive in a non-passive slot.
SLOT_KEYS = ("passive", "q", "w", "e", "r")

STAT_KEYS = {
    "攻击力": "attackDamage", "生命值": "health", "魔法值": "mana",
    "移动速度": "moveSpeed", "护甲": "armor", "魔法抗性": "magicResist",
    "生命回复": "healthRegen", "魔法回复": "manaRegen",
    "能量值": "energy", "能量回复": "energyRegen",
    "攻击速度": "attackSpeed", "攻击距离": "attackRange",
}


def _num(text: str):
    text = text.strip().rstrip("%")
    try:
        value = float(text)
    except ValueError:
        return None
    return int(value) if value.is_integer() else value


def between(labels: list[str], start: str, stop: str | None) -> list[str]:
    """The labels after the first `start` and before the next `stop`."""
    try:
        i = next(k for k, s in enumerate(labels) if s.strip() == start)
    except StopIteration:
        return []
    out = []
    for s in labels[i + 1:]:
        if stop is not None and s.strip() == stop:
            break
        out.append(s)
    return out


# ------------------------------------------------------------------ abilities

def parse_ability(lines: list[str]) -> dict:
    """One ability block: the labels between 技能介绍 and 数值.

    The title is "名字：  主动技能" as one label or as two; the per-rank lines
    are any "key: a/b/c/d"; everything else is description, kept verbatim.
    """
    lines = [s.strip() for s in lines if s and s.strip()]
    out = {"name": None, "kind": None, "kindCn": None,
           "description": "", "ranks": {}, "raw": lines}
    if not lines:
        return out
    rest = lines[:]
    m = TITLE.match(rest[0])
    if m and len(m.group(1)) <= 16:
        out["name"] = m.group(1).strip()
        kind = m.group(2).strip()
        rest = rest[1:]
        if not kind and rest and rest[0] in KINDS:
            kind = rest.pop(0)
        out["kindCn"] = kind or None
        out["kind"] = KINDS.get(kind)
    desc = []
    for line in rest:
        r = RANK_LINE.match(line)
        if r and ("/" in r.group(2) or len(r.group(1)) <= 8):
            key = r.group(1).strip()
            values = [v.strip() for v in r.group(2).split("/")]
            out["ranks"][key] = {
                "values": [_num(v) for v in values],
                "percent": all(v.endswith("%") for v in values),
            }
        else:
            desc.append(line)
    out["description"] = "\n".join(desc)
    return out


# ---------------------------------------------------------------------- stats

def parse_stats(labels: list[str]) -> tuple[int | None, dict]:
    """(slider level, {stat key: value}) from the labels after 数值.

    Each cell is a number then its name ("54", "攻击力"), so a number
    followed by a name is one stat. A name the table does not know is kept
    under its Chinese label rather than dropped: an energy champion's
    resource row is exactly the kind of thing to notice, not lose.
    """
    level = None
    stats: dict = {}
    pending = None
    for k, raw in enumerate(labels):
        s = raw.strip()
        if not s:
            continue
        lv = LEVEL.match(s)
        if lv and s.startswith("等级"):
            if lv.group(1):
                level = int(lv.group(1))
            else:
                nxt = next((t.strip() for t in labels[k + 1:k + 3] if NUM.match(t.strip())), None)
                level = int(nxt) if nxt else None
            continue
        if NUM.match(s):
            if level is None and pending is None and labels[k - 1].strip().startswith("等级"):
                level = int(float(s))
                continue
            pending = _num(s)
            continue
        if pending is not None:
            stats[STAT_KEYS.get(s, s)] = pending
            pending = None
    return level, stats


# -------------------------------------------------------------------- summary

SECTIONS = ("国服排行", "英雄对位", "符文", "出装推荐", "召唤师技能")


def summary_labels(rows: list[tuple[str, int]], screen_h: int) -> list[str]:
    """Labels for parse_summary from (text, node height) pairs.

    A rank's change since the last update ("26 ↑3") is a separate, smaller
    digit node (33px against the rank's 64px on a 2340px screen); left in,
    it is read as the next rank. Bare numbers under 2% of the screen height
    are dropped here; the raw node rows in the capture still hold them.
    """
    return [t for t, h in rows
            if t and t.strip() and not (t.strip().isdigit() and h < 0.02 * screen_h)]


def parse_summary(labels: list[str], champion_names: set[str]) -> dict:
    """The 攻略 card. Best-effort and raw-preserving: every section keeps the
    labels it was parsed from, because this layout has been seen on one
    screenshot and a field that comes back None is a parser fix away."""
    labels = [s.strip() for s in labels if s and s.strip()]
    sec: dict[str, list[str]] = {}
    for i, name in enumerate(SECTIONS):
        stop = SECTIONS[i + 1] if i + 1 < len(SECTIONS) else None
        sec[name] = [s for s in between(labels, name, stop) if s != "查看更多"]

    out: dict = {"raw": sec}

    # The rank block is everything before 英雄对位: its own header is often
    # scrolled under the tab bar. Its labels do NOT come in reading order
    # ("35.60%, 胜率, 47, 2.10%, 37, 胜率排名, ..."), so read by kind instead:
    # the first two percentages are win then pick rate, the first two plain
    # integers their ranks. Anything else (a rank-change arrow) stays in raw.
    try:
        stop = labels.index("英雄对位")
    except ValueError:
        stop = 0
    rank = [s for s in labels[:stop] if s != "查看更多"]
    if "国服排行" in rank:
        rank = rank[rank.index("国服排行") + 1:]
    sec["国服排行"] = rank
    pcts = [float(PCT.match(s).group(1)) for s in rank if PCT.match(s)]
    ints = [int(s) for s in rank if re.fullmatch(r"\d+", s)]
    out["winRate"] = pcts[0] if len(pcts) > 0 else None
    out["pickRate"] = pcts[1] if len(pcts) > 1 else None
    out["winRateRank"] = ints[0] if len(ints) > 0 else None
    out["pickRateRank"] = ints[1] if len(ints) > 1 else None
    if len(ints) != 2:
        out["rankWarning"] = f"expected 2 rank numbers, read {ints}"

    pairs = []
    mu = sec.get("英雄对位", [])
    for k, s in enumerate(mu):
        if s in champion_names:
            pct = next((PCT.match(t) for t in mu[k + 1:k + 3] if PCT.match(t)), None)
            pairs.append({"cn": s, "winRate": float(pct.group(1)) if pct else None})
    out["strongAgainst"] = pairs[:2]
    out["weakAgainst"] = pairs[2:4]
    if len(pairs) != 4:
        out["matchupWarning"] = f"expected 4 matchups, read {len(pairs)}"

    for name, key in (("符文", "runes"), ("出装推荐", "build"), ("召唤师技能", "spells")):
        pct = next((PCT.match(s) for s in sec.get(name, []) if PCT.match(s)), None)
        out[f"{key}WinRate"] = float(pct.group(1)) if pct else None
    return out
