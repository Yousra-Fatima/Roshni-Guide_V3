"""The AI recap must never break the app, and must only be given engine facts."""
from unittest.mock import patch

from core.answers import default_answers
from core.enums import Language
from services import ai_summary
from services.rate_limit import RateLimiter
from technical.decision_rules import evaluate_household_pathway

OFFLINE = "offline text"
FACTS = {"pathway": "Solar Assessment"}


def test_no_key_uses_offline_text_and_never_calls_llm():
    with patch.object(ai_summary, "_secret", return_value=""), patch.object(ai_summary, "_llm_recap") as llm:
        recap = ai_summary.get_recap(FACTS, Language.EN, OFFLINE)
    assert (recap.text, recap.source) == (OFFLINE, "offline")
    llm.assert_not_called()


def test_key_present_returns_ai_text():
    with patch.object(ai_summary, "_secret", return_value="k"), patch.object(ai_summary, "_llm_recap", return_value="AI text"):
        recap = ai_summary.get_recap({"pathway": "unique-1"}, Language.UR, OFFLINE)
    assert (recap.text, recap.source) == ("AI text", "ai")


def test_llm_failure_falls_back_instead_of_crashing():
    with patch.object(ai_summary, "_secret", return_value="k"), patch.object(ai_summary, "_llm_recap", side_effect=RuntimeError("429 rate limit")):
        recap = ai_summary.get_recap({"pathway": "unique-2"}, Language.EN, OFFLINE)
    assert (recap.text, recap.source) == (OFFLINE, "fallback")


def test_facts_are_english_engine_numbers_only():
    d = evaluate_household_pathway(default_answers())
    facts = ai_summary.build_facts(d, None, 383900.0)
    assert facts["indicative_solar_kw"] == d.indicative_pv_kw
    assert facts["indicative_capex_pkr"] == 383900
    assert facts["pathway"] == "Solar Assessment"  # English text, whatever the UI language
    assert all(isinstance(w, str) for w in facts["warnings"])
    assert "custom_loads" not in str(facts)  # user free-text never reaches the model


def test_roman_urdu_rule_is_in_the_prompt():
    rule = ai_summary.LANGUAGE_RULES[Language.UR.value]
    assert "Roman Urdu" in rule and "Do not use Urdu script" in rule


def test_session_cap_limits_distinct_answer_sets(monkeypatch):
    monkeypatch.setattr(ai_summary.st, "session_state", {}, raising=False)
    monkeypatch.setattr(ai_summary, "MAX_NEW_RECAPS_PER_SESSION", 2)
    assert ai_summary._session_allows("a") and ai_summary._session_allows("b")
    assert not ai_summary._session_allows("c")  # third distinct set is refused
    assert ai_summary._session_allows("a")  # repeats are free (served from cache)


def test_rate_limiter_blocks_bursts_then_recovers():
    now = [0.0]
    limiter = RateLimiter(max_calls=2, per_seconds=60, clock=lambda: now[0])
    assert limiter.allow() and limiter.allow()
    assert not limiter.allow()
    now[0] = 61.0
    assert limiter.allow()


def test_live_call_path_with_a_fake_groq_client(monkeypatch):
    """Exercise the real request code (limits, prompt, empty-reply guard) without network."""
    import sys, types

    calls = {}

    class FakeCompletions:
        def create(self, **kw):
            calls.update(kw)
            msg = types.SimpleNamespace(content="  Fake recap.  ")
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    class FakeGroq:
        def __init__(self, **kw):
            self.chat = types.SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setitem(sys.modules, "groq", types.SimpleNamespace(Groq=FakeGroq))
    monkeypatch.setattr(ai_summary, "_secret", lambda name: "k")
    monkeypatch.setattr(ai_summary, "_LIMITER", RateLimiter(1, 60))
    call = ai_summary._llm_recap.__wrapped__
    assert call('{"a": 1}', "ur", "m") == "Fake recap."
    assert "Roman Urdu" in calls["messages"][0]["content"] and calls["extra_body"] == {"reasoning_effort": "low"}
    try:
        call('{"a": 1}', "ur", "m")  # second call exceeds the 1/min cap
        assert False, "limiter should refuse"
    except RuntimeError as exc:
        assert "rate cap" in str(exc)
