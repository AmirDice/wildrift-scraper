"""Build Studio uses the free Gemini project for every generation path."""
from types import SimpleNamespace

import pytest

from web import build_advisor as advisor
from web.advisor import env as advisor_env
from web.build_comparison import judge_build_comparison
from web.site_agent import answer_site_question


BUILD_CALL = advisor._call


class ModelCallCaptured(BaseException):
    """Stop when the build is about to send its first model request."""


@pytest.mark.parametrize("kind", ["beginner", "advanced", "enemy_team", "runes", "why_not"])
def test_build_routes_require_and_pass_the_free_key(monkeypatch, kind):
    monkeypatch.setattr(advisor_env, "_from_file", lambda name: "")
    monkeypatch.setenv("GEMINI_API_KEY", "paid-key")
    monkeypatch.setenv("GOOGLE_API_KEY", "fallback-key")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "other-provider-key")
    monkeypatch.delenv("GEMINI_FREE_API_KEY", raising=False)
    monkeypatch.setattr(advisor, "_call", BUILD_CALL)

    def capture(prompt, *, model, thinking_level, api_key):
        assert api_key == "free-key"
        assert model == "gemini-3.5-flash-lite"
        raise ModelCallCaptured

    monkeypatch.setattr(advisor, "_gemini_call", capture)
    if kind == "beginner":
        def generate():
            return advisor.advise("Annie", "Mid", [])
    elif kind == "advanced":
        def generate():
            playstyle = next(style for style in advisor.available_playstyles("Kayn")
                             if style != "standard")
            return advisor.advise("Kayn", "Jungle", [], playstyle=playstyle,
                                  champion_form="rhaast", unrestricted_mode=True)
    elif kind == "enemy_team":
        def generate():
            return advisor.advise("Annie", "Mid", ["Fizz"], mode="counter", playstyle="adaptive")
    elif kind == "runes":
        def generate():
            return advisor.advise_runes("Annie", "Mid", ["Fizz"], mode="counter")
    else:
        def generate():
            return advisor.why_not("Annie", [], "", [], "thornmail")

    with pytest.raises(SystemExit, match="GEMINI_FREE_API_KEY is not set"):
        generate()
    monkeypatch.setenv("GEMINI_FREE_API_KEY", "free-key")
    with pytest.raises(ModelCallCaptured):
        generate()


def test_gemini_sdk_receives_flash_lite_and_the_explicit_free_key(monkeypatch):
    from contextlib import nullcontext

    from google import genai

    def unexpected_fallback():
        pytest.fail("build generation looked up a fallback credential")

    def generate_content(*, model, contents, config):
        assert model == "gemini-3.5-flash-lite"
        assert contents == "prompt"
        assert config.temperature == 0
        assert config.thinking_config.thinking_level == "HIGH"
        return SimpleNamespace(text='{"ok": true}')

    def client(*, api_key):
        assert api_key == "free-key"
        return SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))

    monkeypatch.setattr(advisor, "_gemini_key", unexpected_fallback)
    monkeypatch.setattr(advisor.observability, "generation", lambda **kwargs: nullcontext())
    monkeypatch.setattr(genai, "Client", client)
    assert BUILD_CALL("free-key", "prompt", thinking_level="high") == {"ok": True}


@pytest.mark.parametrize(("generate", "level", "expected"), [
    (lambda: answer_site_question("How should I play?", {}), "low",
     {"answer": "Test answer", "evidence": [], "followUps": [], "model": "gemini-3.5-flash-lite"}),
    (lambda: judge_build_comparison("Compare these builds"), "medium", {"winner": "left"}),
])
def test_agent_and_comparison_use_flash_lite_and_only_the_free_key(monkeypatch, generate, level, expected):
    monkeypatch.setattr(advisor_env, "_from_file", lambda name: "")
    monkeypatch.setenv("GEMINI_API_KEY", "paid-key")
    monkeypatch.setenv("GOOGLE_API_KEY", "fallback-key")
    monkeypatch.setenv("AGENT_MODEL", "gemini-other-model")
    monkeypatch.delenv("GEMINI_FREE_API_KEY", raising=False)

    def fake_completion(prompt, *, model, system, thinking_level, api_key):
        assert model == "gemini-3.5-flash-lite"
        assert api_key == "free-key"
        assert thinking_level == level
        assert "Wild Rift" in system
        return {"answer": "Test answer"} if level == "low" else {"winner": "left"}

    monkeypatch.setattr(advisor, "_gemini_call", fake_completion)
    with pytest.raises(SystemExit, match="GEMINI_FREE_API_KEY is not set"):
        generate()
    monkeypatch.setenv("GEMINI_FREE_API_KEY", "free-key")
    assert generate() == expected
