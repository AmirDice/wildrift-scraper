"""Re-parse saved 攻略 summary captures from their stored node rows.

    python scripts/reparse_summaries.py [run_dir]

Each capture keeps every frame's node rows, so a parser fix in
src/champion_profile.py reaches old captures without touching the phone.
Matchup names are the CN names of the whole roster (data/cn_names via the
loadout walker's lookup), the same set the walker passes.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import champion_profile as P  # noqa: E402
from walk_loadouts import _cn_names  # noqa: E402

SCREEN_H = 2340


def main() -> int:
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else max(
        (ROOT / "data/captures/summaries").glob("20*"))
    names = set(_cn_names())          # keys are the CN names, as the walker passes
    n = 0
    for f in sorted(run.glob("*.json")):
        if f.name.startswith("_"):
            continue
        rec = json.loads(f.read_text(encoding="utf-8"))
        rows = [(r["t"], r["b"][3] - r["b"][1]) for r in rec["frames"][-1]["nodes"]]
        rec["summary"] = P.parse_summary(P.summary_labels(rows, SCREEN_H), names)
        f.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        s = rec["summary"]
        print(f"{f.stem:32} wr {s['winRate']} pick {s['pickRate']} ranks "
              f"{s['winRateRank']}/{s['pickRateRank']} mu {len(s['strongAgainst'])}+"
              f"{len(s['weakAgainst'])} runes {s['runesWinRate']}")
        n += 1
    print(f"{n} re-parsed in {run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
