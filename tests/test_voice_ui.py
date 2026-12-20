"""Voice in the real app (AppTest): hidden without a key, and a spoken answer lands in the right control."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import ui.results  # noqa: F401  (imported first so tests can patch it)
from core.answers import default_answers
from core.enums import Category, Language
from core.questions import visible_questions
from services.ai_summary import Recap

APP = str(Path(__file__).resolve().parent.parent / "app.py")
STEPS = visible_questions(default_answers())


def _app() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    return at


def _click(at, label_start):
    next(b for b in at.button if b.label.startswith(label_start)).click().run()
    assert not at.exception, at.exception


def _go_to(at, qid):
    for _ in range(STEPS.index(qid)):
        _click(at, "Continue")


def _bar_labels(at):
    return [e.label for e in at.expander]


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Reaching the results page must never call Groq, even with a (fake) key set."""
    monkeypatch.setattr("ui.results.get_recap", lambda facts, lang, offline: Recap(offline, "offline"))

    def boom(*a, **k):
        raise AssertionError("network call attempted in a test")
    monkeypatch.setattr("services.voice._client", boom)
    monkeypatch.setattr("services.ai_summary._llm_recap", boom)


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")


@pytest.fixture
def without_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)


def test_no_key_no_voice_bar(without_key):
    at = _app()
    assert not any("voice" in l.lower() for l in _bar_labels(at))
    _go_to(at, "monthly_units")
    assert not any("voice" in l.lower() for l in _bar_labels(at))


def test_with_key_bar_shows_on_supported_questions_but_not_the_appliance_picker(with_key):
    at = _app()
    assert any("Answer by voice" in l for l in _bar_labels(at))
    _go_to(at, "essential_appliances")
    assert not any("Answer by voice" in l for l in _bar_labels(at))


def test_spoken_number_lands_in_the_number_box(with_key):
    at = _app()
    _go_to(at, "monthly_units")
    assert at.number_input(key="q_monthly_units").value == 250
    at.session_state["_voice_pending"] = {"qid": "monthly_units", "changes": {"monthly_units": 480}, "heard": "four eighty units"}
    at.run()
    assert not at.exception, at.exception
    assert at.number_input(key="q_monthly_units").value == 480
    assert at.session_state["quiz_answers"]["monthly_units"] == 480
    assert any("four eighty units" in s.value for s in at.success)
    _click(at, "Continue")  # the spoken answer survives Continue like a tapped one
    assert at.session_state["quiz_answers"]["monthly_units"] == 480


def test_spoken_choice_overrides_a_previous_tap_and_changes_the_flow(with_key):
    at = _app()
    _go_to(at, "category")
    at.radio(key="q_category").set_value(Category.INDUSTRIAL).run()  # user tapped something first
    at.session_state["_voice_pending"] = {"qid": "category", "changes": {"category": Category.COMMERCIAL}, "heard": "shop"}
    at.run()
    assert not at.exception, at.exception
    assert at.radio(key="q_category").value == Category.COMMERCIAL
    # commercial shortens the wizard to 3 questions right away, so this is already the last step
    assert any(b.label.startswith("See recommendation") for b in at.button)
    _click(at, "See recommendation")
    assert "ENERGY MANAGEMENT" in " ".join(m.value for m in at.markdown).upper()


def test_spoken_blank_clears_an_optional_number(with_key):
    at = _app()
    _go_to(at, "sanctioned_load")
    at.number_input(key="q_sanctioned_load").set_value(7.5).run()
    at.session_state["quiz_answers"]["sanctioned_load_kw"] = 7.5
    at.session_state["_voice_pending"] = {"qid": "sanctioned_load", "changes": {"sanctioned_load_kw": None}, "heard": "don't know"}
    at.run()
    assert at.number_input(key="q_sanctioned_load").value is None


def test_spoken_language_switch_re_renders_in_roman_urdu(with_key):
    at = _app()
    at.session_state["_voice_pending"] = {"qid": "language", "changes": {"language": Language.UR}, "heard": "urdu"}
    at.run()
    assert not at.exception, at.exception
    assert any("QADAM 1" in m.value for m in at.markdown)
    assert any("Awaaz se jawab" in l for l in _bar_labels(at))  # the bar itself is translated


def test_error_note_is_shown_until_the_question_changes(with_key):
    at = _app()
    _go_to(at, "monthly_units")
    at.session_state["_voice_note"] = ("monthly_units", "warn", "I heard “x”, but …")
    at.run()
    assert any("I heard" in w.value for w in at.warning)
    _click(at, "Continue")
    assert not any("I heard" in w.value for w in at.warning)  # note belongs to its own question


def test_recap_read_aloud_button_calls_speech_with_the_recap(with_key, monkeypatch):
    spoken = []
    monkeypatch.setattr("ui.results.get_recap", lambda facts, lang, offline: Recap("Recap text here.", "ai"))
    monkeypatch.setattr("services.voice.speak", lambda text, lang: spoken.append((text, str(lang))) or b"ID3")
    at = _app()
    for _ in range(len(STEPS)):
        if any(b.label.startswith("See recommendation") for b in at.button):
            _click(at, "See recommendation")
            break
        _click(at, "Continue")
    _click(at, "🔊 Read my recap")
    assert spoken == [("Recap text here.", "en")]


def test_recap_has_no_read_aloud_without_a_key(without_key, monkeypatch):
    monkeypatch.setattr("ui.results.get_recap", lambda facts, lang, offline: Recap("Recap text here.", "offline"))
    at = _app()
    for _ in range(len(STEPS)):
        if any(b.label.startswith("See recommendation") for b in at.button):
            _click(at, "See recommendation")
            break
        _click(at, "Continue")
    assert not any("Read my recap" in b.label for b in at.button)


def test_error_texts_cover_every_voice_error_code():
    from services.voice import VoiceError
    from ui.voice import _error_text
    from core.questions import get_question
    import i18n

    q = get_question("monthly_units")
    for code in ("not_understood", "out_of_range", "busy", "limit", "too_short", "too_long", "unsupported"):
        text = _error_text(VoiceError(code, "hello"), q)
        assert text and "voice.err" not in text and "{" not in text, code
    assert "0" in _error_text(VoiceError("out_of_range", "x"), q) and "10000" in _error_text(VoiceError("out_of_range", "x"), q)
