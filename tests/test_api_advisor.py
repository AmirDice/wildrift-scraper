"""The Vercel Python function that replaced the subprocess spawn.

The generation itself is not exercised here (it costs a real DeepSeek call);
what matters is that the wrapper validates, sanitises and fails safely, because
it is now a publicly reachable endpoint that spends money.
"""
from __future__ import annotations

import importlib
import io
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
advisor_api = importlib.import_module("api.advisor")


def test_comparison_task_validates_and_returns_the_advisor_verdict(monkeypatch):
    seen = []

    def judge(prompt):
        seen.append(prompt)
        return {"winner": "right", "rightScore": 82}

    monkeypatch.setattr(advisor_api, "judge_build_comparison", judge)
    assert advisor_api.build_from_request({"task": "compare-builds"})[0] == 400
    status, payload = advisor_api.build_from_request({"task": "compare-builds", "prompt": "Two finished loadouts"})
    assert status == 200 and payload == {"winner": "right", "rightScore": 82}
    assert seen == ["Two finished loadouts"]


def post_to_advisor(monkeypatch, body):
    encoded = json.dumps(body).encode()
    request = object.__new__(advisor_api.handler)
    request.headers = {"Content-Length": str(len(encoded)), "x-advisor-secret": "test-key"}
    request.rfile = io.BytesIO(encoded)
    sent = []
    request._send = lambda status, payload: sent.append((status, payload))
    monkeypatch.setattr(advisor_api, "ADVISOR_SECRET", "test-key")
    request.do_POST()
    return sent[0]


def test_agent_accepts_large_site_context_and_preserves_chat_words(monkeypatch):
    def answer(question, context, history):
        assert question == "How do I beat Darius as Garen in lane?"
        assert history == [{"role": "user", "content": "I usually start Trinity Force."}]
        assert len(context["items"]) == 20
        return {"answer": "Watch for his pull."}

    monkeypatch.setattr(advisor_api, "answer_site_question", answer)
    status, payload = post_to_advisor(monkeypatch, {
        "task": "site-agent",
        "question": "How do I beat Darius as Garen in lane?",
        "context": {"items": ["Game data " * 120] * 20},
        "history": [{"role": "user", "content": "I usually start\nTrinity Force."}],
    })
    assert status == 200 and payload["answer"] == "Watch for his pull."


def test_advisor_retains_request_size_limits(monkeypatch):
    status, _ = post_to_advisor(monkeypatch, {"champion": "Garen", "extra": "a" * 17_000})
    assert status == 413
    status, _ = post_to_advisor(monkeypatch, {"task": "site-agent", "context": "a" * 66_000})
    assert status == 413


class TestRequestValidation:
    def test_a_missing_champion_is_rejected_before_any_model_call(self):
        status, payload = advisor_api.build_from_request({})
        assert status == 400
        assert "champion is required" in payload["error"]

    def test_counter_mode_requires_an_enemy(self):
        status, payload = advisor_api.build_from_request(
            {"champion": "Hecarim", "mode": "counter", "enemies": []})
        assert status == 400
        assert "enemy is required" in payload["error"]

    def test_an_unknown_playstyle_is_reported_not_crashed(self, monkeypatch):
        status, payload = advisor_api.build_from_request(
            {"champion": "Hecarim", "role": "Jungle", "playstyle": "nonsense"})
        assert status == 400
        assert "error" in payload

    def test_a_stale_site_catalog_is_rejected_before_any_model_call(self, monkeypatch):
        called = False

        def should_not_run(**_kwargs):
            nonlocal called
            called = True
            return {}

        monkeypatch.setattr(advisor_api, "advise_best_of", should_not_run)
        status, payload = advisor_api.build_from_request({
            "champion": "Hecarim",
            "itemCatalogVersion": "stale-catalog",
        })
        assert status == 409
        assert "catalog is out of date" in payload["error"]
        assert not called

    def test_the_current_site_catalog_reaches_generation(self, monkeypatch):
        monkeypatch.setattr(
            advisor_api, "advise_best_of", lambda **_kwargs: {"items": ["black-cleaver"]})
        status, payload = advisor_api.build_from_request({
            "champion": "Hecarim",
            "itemCatalogVersion": advisor_api.ITEM_CATALOG_VERSION,
        })
        assert status == 200
        assert payload["items"] == ["black-cleaver"]


class TestSanitising:
    def test_shell_and_markup_characters_are_stripped(self):
        assert advisor_api._clean("Hec$(rm -rf /)arim") == "Hecrm -rf arim"
        assert advisor_api._clean("<script>alert(1)</script>") == "scriptalert1script"

    def test_legitimate_champion_names_survive(self):
        for name in ("Kai'Sa", "Dr. Mundo", "Nunu & Willump", "Vel'Koz",
                     "Master Yi", "Lee Sin"):
            assert advisor_api._clean(name) == name

    def test_input_length_is_capped(self):
        assert len(advisor_api._clean("A" * 500)) == 40

    def test_lists_are_capped_and_emptied_of_junk(self):
        assert advisor_api._clean_list(["Ashe", "", "  ", "Jinx"]) == ["Ashe", "Jinx"]
        assert len(advisor_api._clean_list([f"Champ{i}" for i in range(20)])) == 5
        assert advisor_api._clean_list("not a list") == []
        assert advisor_api._clean_list([{"nested": "object"}]) == []

    def test_locks_are_capped_to_the_advisor_limits(self):
        assert len(advisor_api._clean_list(["a", "b", "c", "d", "e"], limit=3)) == 3
        assert len(advisor_api._clean_list(["a", "b", "c"], limit=2)) == 2


class TestFailureHandling:
    def test_an_advisor_exception_becomes_a_502_without_leaking_a_traceback(
            self, monkeypatch, capsys):
        def explode(**_kwargs):
            raise RuntimeError("deepseek 500: upstream on fire")
        monkeypatch.setattr(advisor_api, "advise_best_of", explode)

        status, payload = advisor_api.build_from_request(
            {"champion": "Hecarim", "role": "Jungle"})
        assert status == 502
        assert payload["error"] == (
            "Build generation is temporarily unavailable. Please try again later.")
        assert "upstream on fire" not in payload["error"]
        # The detail goes to the log, not the response.
        assert "Traceback" not in payload["error"]
        assert "Traceback" in capsys.readouterr().err

    def test_a_missing_api_key_is_a_500_not_a_crash(self, monkeypatch):
        def no_key(**_kwargs):
            raise SystemExit("DEEPSEEK_API_KEY is not set")
        monkeypatch.setattr(advisor_api, "advise_best_of", no_key)

        status, payload = advisor_api.build_from_request(
            {"champion": "Hecarim", "role": "Jungle"})
        assert status == 500
        assert "DEEPSEEK_API_KEY" in payload["error"]

    def test_a_successful_build_passes_straight_through(self, monkeypatch):
        monkeypatch.setattr(advisor_api, "advise_best_of",
                            lambda **_kwargs: {"items": ["black-cleaver"]})
        status, payload = advisor_api.build_from_request(
            {"champion": "Hecarim", "role": "Jungle"})
        assert status == 200
        assert payload["items"] == ["black-cleaver"]


class TestDeploymentShape:
    def test_the_function_can_import_the_advisor_from_the_repo_root(self):
        """It sits in api/ while the advisor is in web/, so sys.path matters."""
        assert callable(advisor_api.advise_best_of)

    def test_the_advisor_function_config_asks_for_a_long_enough_timeout(self):
        """Read from scripts/deploy_advisor.py, the config's source of truth.

        It used to live in a root vercel.json.advisor file whose values were
        applied by hand in the Vercel dashboard; deploy_advisor.py replaced
        both by writing the real vercel.json into its staging directory, and
        the file was removed in the 2026-08-07 cleanup. (It was never named
        vercel.json: a repo-root vercel.json breaks the SITE project's build.)
        """
        from scripts.deploy_advisor import VERCEL_CONFIG
        fn = VERCEL_CONFIG["functions"]["api/advisor.py"]
        # The TS route's own timeout is 240s; the function must outlast it.
        assert fn["maxDuration"] >= 240
        # No `runtime` key on purpose. Vercel detects Python from the .py
        # extension, and `runtime` is only valid for COMMUNITY runtimes -- a
        # value like "python3.12" fails config validation and breaks the build.
        assert "runtime" not in fn, (
            "drop `runtime`: Python is detected from the extension, and setting "
            "it fails Vercel config validation")

    def test_no_vercel_json_sits_at_the_repo_root(self):
        """The one that breaks the site project's deployment.

        Proven twice: commit 6ec257b's version, and again on 2026-07-27 with a
        functions-only version, both of which failed the site deployment at
        config time. Anything that recreates this file re-breaks the site.
        """
        assert not (ROOT / "vercel.json").exists(), (
            "a repo-root vercel.json fails the site project's build; the advisor's "
            "settings belong in vercel.json.advisor and the Vercel dashboard")

    def test_the_advisor_bundle_carries_what_it_imports_and_nothing_heavy(self):
        """requirements.txt IS the advisor bundle, against a 250MB ceiling.

        Two failures this guards, and both have happened:

        Too much -- it once carried streamlit, pandas, opencv and numpy, none of
        which the function imports, which would very likely have breached the
        limit on the first deploy.

        Too little -- slimming it to `requests` alone left out google-genai,
        which the Gemini provider imports. The deployed function would have
        raised ModuleNotFoundError on its first generation, and only in
        production, because locally the package is installed anyway.
        """
        text = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        listed = {line.split(">=")[0].split("==")[0].strip().lower()
                  for line in text.splitlines()
                  if line.strip() and not line.strip().startswith("#")}
        # sentry-sdk and langfuse: error tracking and LLM tracing (both
        # imported by api/advisor.py, both no-ops without their keys).
        required = {"requests", "google-genai", "sentry-sdk", "langfuse"}
        assert required <= listed, (
            f"the advisor imports these but the bundle does not install them: "
            f"{sorted(required - listed)}")
        assert listed <= required, (
            f"unexpected packages in the advisor bundle: {sorted(listed - required)}. "
            "Scraper and Streamlit deps belong in requirements-scrape.txt.")

    def test_the_body_size_cap_is_small(self):
        """This endpoint spends money, so it should not accept large payloads."""
        assert advisor_api.MAX_BODY_BYTES <= 32_768

    def test_item_catalogs_and_fight_engine_are_release_complete(self):
        """One release must carry the same items through UI, model and engine."""
        from scripts.deploy_advisor import validate_catalogs

        manifest = validate_catalogs()
        assert manifest["itemCount"] >= manifest["activeItemCount"]
        assert manifest["catalogVersion"] == advisor_api.ITEM_CATALOG_VERSION


class TestPatch73ItemsEverywhere:
    """The ten 7.3 items that exposed the split advisor deployment."""

    def test_new_items_reach_catalog_model_prompt_and_fight_engine(self):
        import json

        from scripts.apply_patch_7_3_items import NEW_ITEMS
        from web.advisor import itemmeta, prompt
        from web.build_advisor import ITEMS

        slugs = {row["slug"] for row in NEW_ITEMS}
        frontend = {
            row["slug"]
            for row in json.loads(
                (ROOT / "web-next" / "src" / "data" / "items.json")
                .read_text(encoding="utf-8"))
        }
        base = json.loads((ROOT / "data" / "item_engine.json").read_text(encoding="utf-8"))
        overrides = json.loads(
            (ROOT / "data" / "item_engine_overrides.json").read_text(encoding="utf-8"))

        assert slugs <= set(ITEMS)
        assert slugs <= frontend
        assert slugs <= set(itemmeta.completed_items())
        assert slugs <= (set(base) | set(overrides))

        block = prompt.item_pool_block(sorted(slugs))
        for slug in slugs:
            assert slug in block
        assert "NEW-THIS-PATCH" in block

    def test_bork_is_marked_as_conditional_antitank_in_item_pool(self):
        from web.advisor import prompt

        block = prompt.item_pool_block(["blade-of-the-ruined-king"])
        assert "CONDITIONAL-ANTITANK" in block
        assert "Drain slow is one proc per 30s" in block
