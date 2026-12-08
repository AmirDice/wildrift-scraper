"""Vercel Python function wrapping the build advisor.

Why this exists
---------------
web-next/src/app/api/build/route.ts used to `spawn()` a Python process. That
works locally and cannot work on Vercel, which was the launch blocker for the
build tools. Vercel does run Python (python3.12+) with a 300-second ceiling on
every plan, and the advisor needs 30-60 seconds, so the fix is to deploy it as a
function rather than to rewrite it in TypeScript. Rewriting would have produced
a second implementation of ~2,000 lines of build rules; this project has already
watched two implementations drift apart twice.

This file is deliberately thin. It does NOT own quota, caching, sessions or
event tracking -- those stay in the TypeScript route, which already does them
well and has the KV and cookie access to do them. All this does is turn an HTTP
request into an `advise()` call.

Deployment shape
----------------
It lives at the REPO ROOT, not inside web-next/, because the advisor reads data
files (champions_wr.json, ability_formulas.json, ...) that live at the repo root.
vercel.json therefore sets the build to run inside web-next while the deployment
root stays here, so both the Next.js app and this function see what they need.
"""
from __future__ import annotations

import json
import hashlib
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler
from pathlib import Path

# The advisor imports as `web.advisor.*`, so the repo root has to be importable
# regardless of where the function is invoked from.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from web.build_advisor import ITEMS, advise_runes, advise_best_of, start_usage, why_not  # noqa: E402
from web.build_comparison import MAX_PROMPT_CHARS, judge_build_comparison  # noqa: E402
from web.site_agent import answer_site_question  # noqa: E402
from web import observability  # noqa: E402

# Error tracking. Every failure below is caught so the caller gets a clean
# message, which also meant it only ever reached the function log. Sentry gets
# a copy. Inert without SENTRY_DSN, and optional as an import so local runs
# (the site spawns this file as a subprocess) need nothing new installed.
#
# sentry-sdk 3 replaced send_default_pii / include_local_variables with
# data_collection (passing the old names raises at init, which would have
# taken the whole function down). Everything automatic is off: frame
# variables hold the prompt, the model response and, one frame down, the
# provider API key; headers carry ADVISOR_SECRET.
SENTRY_DSN = os.environ.get("SENTRY_DSN", "")
_PRODUCTION = os.environ.get("VERCEL_ENV") == "production"
try:
    import sentry_sdk  # noqa: E402
except ImportError:  # pragma: no cover - local runs without the package
    sentry_sdk = None
def _disabled_integrations() -> list:
    try:
        from sentry_sdk.integrations.google_genai import GoogleGenAIIntegration
        return [GoogleGenAIIntegration()]
    except Exception:  # noqa: BLE001 - older SDK without the integration
        return []


if SENTRY_DSN and sentry_sdk is not None:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=os.environ.get("VERCEL_ENV", "development"),
        release=os.environ.get("VERCEL_GIT_COMMIT_SHA") or None,
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "allowlist", "terms": ["user-agent", "content-type"]}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "gen_ai": {"inputs": False, "outputs": False},
            "stack_frame_variables": False,
        },
        # Every trace locally, a tenth in production. Prompts and outputs are
        # Langfuse's job (web/observability.py), so gen_ai capture stays off.
        traces_sample_rate=0.1 if _PRODUCTION else 1.0,
        # The auto-enabled Gemini integration reported EVERY failed attempt as
        # its own error, so one failed request became 4 events (and 4x the
        # alert email). Langfuse already traces Gemini; Sentry gets one event
        # per failed request, from _report().
        disabled_integrations=_disabled_integrations(),
    )


def _report(context: str) -> None:
    """Send the exception being handled to Sentry, then flush: the function
    can be frozen as soon as the response is written."""
    traceback.print_exc(file=sys.stderr)
    if not SENTRY_DSN or sentry_sdk is None:
        return
    try:
        with sentry_sdk.new_scope() as scope:
            scope.set_tag("advisor.context", context)
            sentry_sdk.capture_exception()
        sentry_sdk.flush(timeout=2)
    except Exception:  # noqa: BLE001 - monitoring must never break a response
        pass

# Shared secret so only our own Next.js route can spend DeepSeek credit. Without
# it this endpoint is an open, billable API.
ADVISOR_SECRET = os.environ.get("ADVISOR_SECRET", "")

# Deployed, an unset secret is not "no auth configured", it is a public endpoint
# that spends money on request. The per-IP daily cap lives in the Next route, so
# anyone calling this URL directly bypasses it completely. When Vercel is the
# host and no secret is set, refuse everything rather than serve openly.
#
# Locally there is no VERCEL variable and the site spawns the advisor as a
# subprocess instead of calling over HTTP, so this never affects development.
REQUIRE_SECRET = bool(os.environ.get("VERCEL"))

MAX_BODY_BYTES = 16_384
# The website supplies patch notes, champion details, and chat history for
# these two tasks. Regular build requests continue to use the smaller limit.
MAX_CONTEXT_BODY_BYTES = 65_536


def _catalog_version() -> str:
    """Fingerprint the item catalogue baked into this advisor deployment."""
    slugs = "\n".join(sorted(ITEMS)).encode("utf-8")
    return hashlib.sha256(slugs).hexdigest()[:16]


ITEM_CATALOG_VERSION = _catalog_version()


def _clean(value, limit: int = 40) -> str:
    """Mirror the sanitising the TS route already does, so a direct call to this
    function cannot get looser validation than a call through the route."""
    if not isinstance(value, str):
        return ""
    allowed = [c for c in value if c.isalnum() or c in " .'&-"]
    # Strip after filtering, so an input of only spaces (or only stripped
    # characters) collapses to "" and gets dropped rather than surviving as a
    # truthy blank that reaches the advisor as a champion name.
    return "".join(allowed)[:limit].strip()


def _clean_list(value, limit: int = 5) -> list[str]:
    if not isinstance(value, list):
        return []
    return [c for c in (_clean(v) for v in value) if c][:limit]


def _language(value) -> str:
    """Whitelisted output language; anything else is English."""
    value = value if isinstance(value, str) else ""
    return value if value in {"zh", "vi", "tr", "fr", "pl", "ko", "es"} else "en"


def _slug(value, limit: int = 60) -> str:
    if not isinstance(value, str):
        return ""
    return "".join(c for c in value if c.isalnum() or c == "-")[:limit]


def _rune(value, limit: int = 40) -> str:
    """Rune names carry colons ("Legend: Alacrity"); _clean would eat them."""
    if not isinstance(value, str):
        return ""
    return "".join(c for c in value if c.isalnum() or c in " .:'&-")[:limit].strip()


def _clean_text(value, limit: int = 160) -> str:
    """A CONDITION, not a name: "when the enemy stacks armour" is a sentence,
    so it keeps sentence punctuation and a sentence-sized budget."""
    if not isinstance(value, str):
        return ""
    # "+" and "=" survive: conditions read "2+ healers", "armour >= 100".
    kept = "".join(c for c in value if c.isalnum() or c in " .,:;'&%()/+=-")
    return " ".join(kept.split())[:limit]


def _agent_text(value, limit: int = 500) -> str:
    """Free text for the site agent: printable, single-spaced and bounded."""
    if not isinstance(value, str):
        return ""
    printable = "".join(c if c.isprintable() else " " for c in value)
    return " ".join(printable.split())[:limit]


def _agent_value(value, depth: int = 0):
    """Bound the trusted context again at the billable endpoint boundary."""
    if depth > 6:
        return None
    if isinstance(value, str):
        return value[:800]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    if isinstance(value, list):
        return [_agent_value(item, depth + 1) for item in value[:20]]
    if isinstance(value, dict):
        return {
            str(key)[:80]: _agent_value(item, depth + 1)
            for key, item in list(value.items())[:40]
        }
    return str(value)[:200]


def build_from_request(body: dict) -> tuple[int, dict]:
    """Validate the request and run the advisor. Returns (status, payload)."""
    if body.get("task") == "compare-builds":
        prompt = body.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT_CHARS:
            return 400, {"error": "a valid build comparison prompt is required"}
        try:
            return 200, judge_build_comparison(prompt)
        except SystemExit as exc:
            return 500, {"error": str(exc)}
        except Exception:  # noqa: BLE001
            _report("compare_builds")
            return 502, {"error": "Build comparison is temporarily unavailable. Please try again later."}

    if body.get("task") == "site-agent":
        question = _agent_text(body.get("question"))
        if not question:
            return 400, {"error": "question is required"}
        context = _agent_value(body.get("context"))
        history = []
        for message in (body.get("history") or [])[:6]:
            if not isinstance(message, dict):
                continue
            role = message.get("role")
            content = _agent_text(message.get("content"), 600)
            if role in {"user", "assistant"} and content:
                history.append({"role": role, "content": content})
        try:
            return 200, answer_site_question(
                question,
                context if isinstance(context, dict) else {},
                history,
            )
        except SystemExit as exc:
            return 500, {"error": str(exc)}
        except Exception:  # noqa: BLE001
            _report("site_agent")
            return 502, {"error": "The site agent is temporarily unavailable. Please try again later."}

    champion = _clean(body.get("champion"))
    if not champion:
        return 400, {"error": "champion is required"}

    # The site and advisor are separate Vercel projects, each with a baked-in
    # items.json. Refuse a mixed release before any model call: otherwise a new
    # item shown by the site is absent from the model pool and "why not" calls
    # misleadingly report it as unknown.
    site_catalog = body.get("itemCatalogVersion")
    if site_catalog and site_catalog != ITEM_CATALOG_VERSION:
        return 409, {
            "error": (
                "the build advisor item catalog is out of date; redeploy the "
                "advisor before serving this site release"
            ),
            "siteCatalogVersion": str(site_catalog)[:64],
            "advisorCatalogVersion": ITEM_CATALOG_VERSION,
        }

    # "Why is CANDIDATE not in this build?" -- a different, deliberately small
    # call, handled before anything else. When this branch was missing the
    # unknown key was silently ignored and a why-not request fell through to a
    # FULL generation: the panel showed nothing (a build has no `answer`
    # field) and the caller paid full model time for it. Local dev never saw
    # the bug because the site spawns the CLI there instead of calling here.
    why = body.get("whyNot")
    if isinstance(why, dict):
        candidate = _slug(why.get("candidate"))
        if not candidate:
            return 400, {"error": "candidate item is required"}
        items = [s for s in (_slug(v) for v in (why.get("items") or [])[:6]) if s]
        runes = [r for r in (_rune(v) for v in (why.get("runes") or [])[:6]) if r]
        # The build's own conditional recommendations. Without these the answer
        # could argue down an item the same page already offers as a swap.
        swaps = [{"item": _slug(r.get("item")),
                  "replaces": _slug(r.get("replaces")),
                  "when": _clean_text(r.get("when"))}
                 for r in (why.get("situational") or [])[:6] if isinstance(r, dict)]
        swap_boots = [{"boots": _slug(r.get("boots")),
                       "when": _clean_text(r.get("when"))}
                      for r in (why.get("situationalBoots") or [])[:4] if isinstance(r, dict)]
        # Everything else the page knows: enemies, role, and the build's own
        # reasons and synergies, so the answer is argued from the same facts
        # the build was.
        enemies_q = [e for e in (_clean(v) for v in (why.get("enemies") or [])[:5]) if e]
        item_reasons = [{"item": _slug(r.get("item")),
                         "reason": _clean_text(r.get("reason")),
                         "synergyWith": [s for s in (_slug(v) for v in (r.get("synergyWith") or [])[:4]) if s]}
                        for r in (why.get("itemReasons") or [])[:6] if isinstance(r, dict)]
        rr = why.get("runeReasons") if isinstance(why.get("runeReasons"), dict) else {}
        rune_reasons = {"keystone": _clean_text(rr.get("keystone")),
                        "minors": [_clean_text(m) for m in (rr.get("minors") or [])[:4]],
                        "flex": _clean_text(rr.get("flex"))}
        cs = why.get("candidateScore") if isinstance(why.get("candidateScore"), dict) else None
        candidate_score = ({"score": cs.get("score"), "reason": _clean_text(cs.get("reason"))}
                           if cs else None)
        try:
            out = why_not(champion, items, _slug(why.get("boots")), runes, candidate,
                          playstyle=_clean(why.get("playstyle")) or "standard",
                          build_bias=_clean(why.get("buildBias")) or "balanced",
                          situational=[s for s in swaps if s["item"]],
                          situational_boots=[b for b in swap_boots if b["boots"]],
                          enemies=enemies_q, role=_clean(why.get("role")) or "",
                          item_reasons=[r for r in item_reasons if r["item"]],
                          rune_reasons=rune_reasons,
                          boots_reason=_clean_text(why.get("bootsReason")),
                          candidate_score=candidate_score,
                          unrestricted_mode=why.get("unrestrictedMode") is True)
        except SystemExit as exc:            # missing API key, unknown champion
            return 500, {"error": str(exc)}
        return 200, out

    mode = "counter" if _clean(body.get("mode")) == "counter" else "studio"
    enemies = _clean_list(body.get("enemies"))

    # Runes and summoners alone, for the caller that needs them before the
    # items: they are entered in champion select and cannot be changed once
    # the game starts, so they are the half of a build with a deadline.
    if _clean(body.get("only")) == "runes":
        try:
            return 200, advise_runes(
                champion=champion,
                role=_clean(body.get("role")),
                enemies=enemies,
                allies=_clean_list(body.get("allies")),
                playstyle=_clean(body.get("playstyle")) or "standard",
                objective=_clean(body.get("objective")) or "balanced",
                mode=mode,
                champion_form=_clean(body.get("championForm")),
                locked_runes=_clean_list(body.get("lockedRunes"), limit=2),
            )
        except SystemExit as exc:
            return 500, {"error": str(exc)}
        except Exception as exc:  # noqa: BLE001
            _report("runes_or_why_not")
            return 502, {"error": "Build generation is temporarily unavailable. Please try again later."}

    if mode == "counter" and not enemies:
        return 400, {"error": "at least one enemy is required for a counter build"}

    # How many times to sample the model before answering. The caller decides,
    # because only the caller knows whether this request is filling an empty
    # cache (worth several samples) or is a repeat (already answered). Clamped
    # here so a forged body cannot bill us for fifty generations.
    try:
        runs = max(1, min(5, int(body.get("runs") or 1)))
    except (TypeError, ValueError):
        runs = 1

    try:
        result = advise_best_of(
            champion=champion,
            role=_clean(body.get("role")),
            enemies=enemies,
            runs=runs,
            allies=_clean_list(body.get("allies")),
            playstyle=_clean(body.get("playstyle")) or "standard",
            objective=_clean(body.get("objective")) or "balanced",
            mode=mode,
            game_phase=_clean(body.get("gamePhase")) or "early",
            damage_path=_clean(body.get("damagePath")) or "standard",
            damage_style=_clean(body.get("damageStyle")) or "auto",
            champion_form=_clean(body.get("championForm")),
            ahead_enemy=_clean(body.get("aheadEnemy")),
            risk_tolerance=_clean(body.get("riskTolerance")) or "medium",
            build_bias=_clean(body.get("buildBias")) or "balanced",
            skill_level=_clean(body.get("skillLevel")) or "average",
            locked_items=_clean_list(body.get("lockedItems"), limit=3),
            locked_runes=_clean_list(body.get("lockedRunes"), limit=2),
            unrestricted_mode=body.get("unrestrictedMode") is True,
            language=_language(body.get("language")),
        )
    except SystemExit as exc:               # missing API key, unknown champion
        return 500, {"error": str(exc)}
    except Exception as exc:                # noqa: BLE001
        # The traceback goes to the function log, never to the caller: it can
        # carry file paths and request detail.
        _report("build")
        return 502, {"error": "Build generation is temporarily unavailable. Please try again later."}

    if isinstance(result, dict) and result.get("error"):
        return 400, result
    return 200, result


def _trace_shape(body: dict) -> tuple[str, list[str], dict]:
    """Name, tags and metadata for the request's Langfuse trace. Only the
    request's game parameters -- never the caller's identity, which this
    function does not have anyway."""
    if body.get("task") == "site-agent":
        return "site_agent", ["site_agent"], {}
    if body.get("task") == "compare-builds":
        return "compare_builds", ["compare_builds"], {}
    if isinstance(body.get("whyNot"), dict):
        why = body["whyNot"]
        return "why_not", ["why_not"], {"champion": _clean(why.get("champion")),
                                        "candidate": _slug(why.get("candidate"))}
    mode = "counter" if _clean(body.get("mode")) == "counter" else "studio"
    kind = "runes" if _clean(body.get("only")) == "runes" else mode
    meta = {
        "champion": _clean(body.get("champion")),
        "role": _clean(body.get("role")),
        "enemies": _clean_list(body.get("enemies")),
        "playstyle": _clean(body.get("playstyle")) or "standard",
        "buildBias": _clean(body.get("buildBias")) or "balanced",
        "runs": body.get("runs") or 1,
    }
    return kind, [kind, *([meta["champion"]] if meta["champion"] else [])], meta


class handler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802  (Vercel/BaseHTTPRequestHandler contract)
        if REQUIRE_SECRET and not ADVISOR_SECRET:
            print("ADVISOR_SECRET is not set; refusing to serve an open billable "
                  "endpoint", file=sys.stderr)
            self._send(503, {"error": "advisor is not configured"})
            return
        if ADVISOR_SECRET and self.headers.get("x-advisor-secret") != ADVISOR_SECRET:
            self._send(401, {"error": "unauthorized"})
            return

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._send(400, {"error": "invalid Content-Length"})
            return
        if length < 0:
            self._send(400, {"error": "invalid Content-Length"})
            return
        if length > MAX_CONTEXT_BODY_BYTES:
            self._send(413, {"error": "request body too large"})
            return

        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send(400, {"error": "invalid JSON body"})
            return
        if not isinstance(body, dict):
            self._send(400, {"error": "body must be a JSON object"})
            return
        if length > MAX_BODY_BYTES and body.get("task") not in ("site-agent", "compare-builds"):
            self._send(413, {"error": "request body too large"})
            return
        if body.get("task") == "compare-builds" and not ADVISOR_SECRET:
            self._send(503, {"error": "advisor is not configured"})
            return

        # Token tally for this request, returned beside the answer so the site
        # can record what each feature costs (see start_usage). Attached to
        # failures too: a generation that failed validation was still billed.
        usage = start_usage()
        name, tags, meta = _trace_shape(body)
        with observability.request_trace(name, tags=tags, metadata=meta,
                                         input=observability.clip(body.get("question"), 2000)
                                         if name == "site_agent" else meta) as trace:
            status, payload = build_from_request(body)
            if isinstance(payload, dict) and usage["calls"]:
                payload["usage"] = usage
            # The root observation's output IS the trace output in SDK v4+.
            trace.update(
                output={"status": status, "calls": usage["calls"],
                        "tokens": {k: usage.get(k, 0) for k in ("input", "output", "thoughts")},
                        "error": payload.get("error") if isinstance(payload, dict) else None},
                level="ERROR" if status >= 500 else ("WARNING" if status >= 400 else None),
                metadata={"status": status, "calls": usage["calls"]},
            )
        self._send(status, payload)
        # After the response, never before it: see observability.flush.
        observability.flush()

    def do_GET(self) -> None:  # noqa: N802
        """Health check: confirms the function booted and found its data."""
        from web import build_advisor as advisor
        self._send(200, {
            "ok": True,
            "champions": len(advisor.CHAMPS),
            "items": len(advisor.ITEMS),
            "itemCatalogVersion": ITEM_CATALOG_VERSION,
            "model": advisor.MODEL,
            "premiumModel": None,
            "hasApiKey": bool(advisor._api_key(advisor.KEY_NAME)),
        })
