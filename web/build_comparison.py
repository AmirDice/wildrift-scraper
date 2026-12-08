"""Judge two exact WRTrueMeta builds using the website's model policy."""
from __future__ import annotations

import json
import sys

from web.build_advisor import website_completion


SYSTEM = (
    "You are a Challenger Wild Rift coach judging two exact builds. Use champion game "
    "knowledge for play patterns, but treat the supplied champion, item, rune, price, "
    "and passive data as the only current-patch facts. Average games last roughly "
    "15-20 minutes and fights are short. Do not substitute items or runes and do not "
    "imply a fight simulation."
)
MAX_PROMPT_CHARS = 32_000


def judge_build_comparison(prompt: str) -> dict:
    result = website_completion(prompt, system=SYSTEM, thinking_level="medium")
    if not isinstance(result, dict) or result.get("winner") not in ("left", "right", "tie"):
        raise RuntimeError("comparison returned an invalid winner")
    return result


def main() -> None:
    payload = json.loads(sys.stdin.read() or "{}")
    prompt = payload.get("prompt") if isinstance(payload, dict) else None
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT_CHARS:
        raise SystemExit("a valid build comparison prompt is required")
    print(json.dumps(judge_build_comparison(prompt), ensure_ascii=False))


if __name__ == "__main__":
    main()
