"""Re-parse saved 简介 ability captures from the raw labels they keep.

    python scripts/reparse_profiles.py [run_dir]

Every ability block stores `raw` (its labels in document order), so a fix
in src/champion_profile.parse_ability reaches old captures offline. Stats
are left alone: they are stored parsed per level, not as raw labels.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import champion_profile as P  # noqa: E402


def main() -> int:
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else max(
        (ROOT / "data/captures/profiles").glob("20*"))
    changed = 0
    for f in sorted(run.glob("*.json")):
        if f.name.startswith("_"):
            continue
        rec = json.loads(f.read_text(encoding="utf-8"))
        new = []
        for old in rec["abilities"]:
            a = P.parse_ability(old.get("raw") or [])
            for k in ("slot", "slotKey"):
                if k in old:
                    a[k] = old[k]
            new.append(a)
        if [a["name"] for a in new] != [a["name"] for a in rec["abilities"]]:
            changed += 1
            print(f"{f.stem:14} {[a['name'] for a in new]}")
        rec["abilities"] = new
        f.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{changed} champions' ability names changed in {run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
