"""Stage rail, live gauges, KPI and info cards: logic, escaping, and wording in both languages."""
import re

import pytest

import i18n
from core.constants import NET_BILLING_CUTOFF_ISO, PROTECTED_MAX_UNITS
from core.enums import Language, SolarStatus
from core.questions import QUESTIONS, STAGES, get_question
from technical.decision_rules import LONG_OUTAGE_HOURS
from ui import visuals as v

LANGS = [Language.EN.value, Language.UR.value]


def _tt(lang):
    return lambda key, **fmt: i18n.translate(key, lang, **fmt)


# ---- stages are data on the questions ----
def test_every_question_has_a_known_stage_and_stages_never_go_backwards():
    order = [STAGES.index(q.stage) for q in QUESTIONS]
    assert order == sorted(order)
    assert set(q.stage for q in QUESTIONS) == set(STAGES)  # no empty milestone on the rail


@pytest.mark.parametrize("lang", LANGS)
def test_stage_labels_exist_in_every_language(lang):
    for s in STAGES:
        assert i18n.has(f"stage.{s}", lang)


def test_stage_chips_mark_done_active_and_upcoming():
    html = v.stage_chips_html("usage", _tt("en"))
    assert html.count("stage-chip done") == 2 and html.count("stage-chip active") == 1
    assert html.index("Connection") < html.index("Solar") < html.index("Usage") < html.index("Backup")
    assert 'aria-current="step"' in html
    assert v.stage_chips_html("connection", _tt("en")).count("stage-chip done") == 0
    assert v.stage_chips_html("unknown", _tt("en")).count("stage-chip active") == 1  # falls back to the first


# ---- slab gauge ----
@pytest.mark.parametrize("units,tone", [(0, "safe"), (150, "safe"), (180, "warn"), (200, "warn"), (201, "alert"), (5000, "alert")])
def test_slab_gauge_tone_follows_the_protected_limit(units, tone):
    html = v.slab_gauge_html(units, _tt("en"))
    assert f"viz-badge vb-{tone}" in html
    assert f"{PROTECTED_MAX_UNITS}" in html


def test_slab_gauge_bar_is_capped_and_pin_is_placed():
    html = v.slab_gauge_html(99999, _tt("en"))
    assert "width:100.0%" in html
    pin = PROTECTED_MAX_UNITS / max(350, int(PROTECTED_MAX_UNITS * 1.75)) * 100
    assert f"left:{pin:.1f}%" in html


def test_slab_gauge_wording_counts_units_exactly():
    assert "5 units above 200" in v.slab_gauge_html(205, _tt("en"))
    assert "50 units below 200" in v.slab_gauge_html(150, _tt("en"))
    assert "10 units left before 200" in v.slab_gauge_html(190, _tt("en"))


# ---- cutoff timeline, consistent with the quiz's own derived dates ----
def test_cutoff_timeline_highlights_the_side_of_the_users_agreement():
    on = v.cutoff_timeline_html(_tt("en"), NET_BILLING_CUTOFF_ISO)  # "on or before" keeps old terms
    assert on.count("cz-active") == 1 and "cz-legacy cz-active" in on
    after = v.cutoff_timeline_html(_tt("en"), "2026-02-10")
    assert "cz-new cz-active" in after and "cz-legacy cz-active" not in after
    for neutral in (None, "", "not-a-date"):
        assert "cz-active" not in v.cutoff_timeline_html(_tt("en"), neutral)


def test_cutoff_timeline_matches_what_each_solar_answer_derives():
    derive = get_question("solar_status").derive
    expected = {SolarStatus.BEFORE: "cz-legacy cz-active", SolarStatus.AFTER: "cz-new cz-active", SolarStatus.NONE: None}
    for status, marker in expected.items():
        html = v.cutoff_timeline_html(_tt("en"), derive(status)["solar_approval_date"])
        assert (marker in html) if marker else ("cz-active" not in html)


# ---- outage meter ----
@pytest.mark.parametrize("hours,tier,lit", [(0, "low", 0), (0.5, "low", 1), (1, "moderate", 1), (2.9, "moderate", 2),
                                            (LONG_OUTAGE_HOURS, "high", 2), (12, "high", 6), (24, "high", 6)])
def test_outage_meter_tiers_and_cells(hours, tier, lit):
    assert v.outage_tier(hours) == tier
    html = v.outage_meter_html(hours, _tt("en"))
    assert html.count('class="bat-cell on-') == lit
    assert html.count("bat-cell") == v.OUTAGE_CELLS


def test_outage_high_tier_is_the_engines_long_outage_rule():
    assert v.outage_tier(LONG_OUTAGE_HOURS - 0.01) != "high" and v.outage_tier(LONG_OUTAGE_HOURS) == "high"
    assert f"{LONG_OUTAGE_HOURS:g} or more hours" in v.outage_meter_html(5, _tt("en"))


# ---- cards: escaping and structure ----
def test_cards_escape_dynamic_text():
    evil = '<script>alert(1)</script>'
    assert "<script>" not in v.kpi_grid_html([(evil, evil, evil)])
    assert "<script>" not in v.info_cards_html([evil])
    assert "&lt;script&gt;" in v.info_cards_html([evil])


def test_kpi_grid_tones_and_info_card_kinds():
    html = v.kpi_grid_html([("a", "1", "x"), ("b", "2", "y"), ("c", "3", "z")], ["safe", "", "gold"])
    assert html.count("kpi-card") == 3 and "kpi-card kpi-safe" in html and "kpi-card kpi-gold" in html
    assert "info-card-warn" in v.info_cards_html(["x"], "warn") and "info-card-tip" in v.info_cards_html(["x"], "tip")


def test_builders_return_no_blank_or_indented_lines():
    # blank lines / 4-space indents turn HTML into a Markdown code block in Streamlit
    for html in (v.slab_gauge_html(150, _tt("en")), v.cutoff_timeline_html(_tt("en"), "2026-02-10"),
                 v.outage_meter_html(4, _tt("en")), v.kpi_grid_html([("a", "1", "b")]), v.stage_chips_html("solar", _tt("en"))):
        assert all(line == line.strip() and line for line in html.splitlines())


# ---- wording: both languages, nothing left unformatted or untranslated ----
@pytest.mark.parametrize("lang", LANGS)
def test_all_builders_render_cleanly_in_every_language(lang):
    tt = _tt(lang)
    outputs = [v.stage_chips_html(s, tt) for s in STAGES]
    outputs += [v.slab_gauge_html(u, tt) for u in (50, 190, 400)]
    outputs += [v.cutoff_timeline_html(tt, d) for d in (None, "2026-02-09", "2026-02-10")]
    outputs += [v.outage_meter_html(h, tt) for h in (0, 2, 8)]
    for html in outputs:
        text = re.sub(r"<[^>]+>", " ", html)
        assert not re.search(r"\{\w*\}", text), text  # unformatted placeholder
        assert not re.search(r"\b(viz|stage|kpi)\.[a-z_.]+", text), text  # raw catalog key shown to the user


def test_new_texts_differ_between_languages():
    keys = [k for k in i18n.CATALOGS["en"] if k.startswith(("viz.", "kpi.sub", "stage."))]
    same = [k for k in keys if i18n.CATALOGS["en"][k] == i18n.CATALOGS["ur"][k]]
    # only the language-neutral ones (units/labels borrowed from English) may match
    assert set(same) <= {"viz.kwh", "stage.connection", "stage.solar", "stage.backup"}
