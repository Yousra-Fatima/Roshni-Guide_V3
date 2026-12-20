"""Drive the real Streamlit app (no browser): answer every question, reach the results page."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _fresh() -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    return at


def _click(at: AppTest, label_start: str) -> None:
    button = next(b for b in at.button if b.label.startswith(label_start))
    button.click().run()
    assert not at.exception, at.exception


def _walk_to_results(at: AppTest, cont: str, see: str, max_steps: int = 20) -> None:
    for _ in range(max_steps):
        labels = [b.label for b in at.button]
        if any(l.startswith(see) for l in labels):
            _click(at, see)
            return
        _click(at, cont)
    raise AssertionError("never reached the last question")


def test_english_happy_path_reaches_results_and_restart_works():
    at = _fresh()
    assert any("STEP 1 OF" in m.value for m in at.markdown)
    assert any("stage-dots" in m.value for m in at.markdown)  # milestone chips under the progress bar
    _walk_to_results(at, "Continue", "See recommendation")
    text = " ".join(m.value for m in at.markdown)
    assert "DECISION SUMMARY" in text and "WHY THIS PATH" in text
    assert len(at.metric) >= 3
    assert any(b.label.startswith("Start fresh") for b in at.button)
    _click(at, "Start fresh")
    assert any("STEP 1 OF" in m.value for m in at.markdown)


def test_roman_urdu_switches_the_whole_page_immediately():
    at = _fresh()
    at.radio(key="q_language").set_value("ur").run()
    assert not at.exception
    assert any("QADAM 1" in m.value for m in at.markdown)
    _walk_to_results(at, "Aage barhein", "Mashwara dekhein")
    text = " ".join(m.value for m in at.markdown)
    assert "FAISLE KA KHULASA" in text and "YEH RAASTA KYUN" in text
    assert "msg." not in text and "badge." not in text


def test_commercial_connection_gets_the_scope_boundary_result():
    at = _fresh()
    _click(at, "Continue")  # language -> ke
    _click(at, "Continue")  # ke -> category
    at.radio(key="q_category").set_value("commercial").run()
    _click(at, "Continue")  # answers are saved on Continue; the household questions are then skipped
    text = " ".join(m.value for m in at.markdown)
    assert "ENERGY MANAGEMENT" in text.upper()
