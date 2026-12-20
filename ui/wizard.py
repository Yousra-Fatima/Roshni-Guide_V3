"""Wizard page: one question at a time. Question definitions: core/questions.py."""
from __future__ import annotations

from typing import Any

import streamlit as st

from commercial.tariff import estimated_monthly_bill
from core.constants import PROTECTED_MAX_UNITS
from core.jsonio import load_json
from core.paths import TARIFF_PATH
from core.questions import get_question
from ui.components import (
    render_brand_header,
    render_cutoff_timeline,
    render_outage_meter,
    render_progress,
    render_slab_gauge,
)
from ui.strings import t
from ui.voice import render_voice_bar
from ui.widgets import render_control


ROUGH_BILL_STEPS = ("monthly_units", "protected_history")


def _render_rough_bill(answers: dict[str, Any]) -> None:
    """Live rough bill under the units / history question, so users can sanity-check their inputs."""
    try:
        units = float(answers.get("monthly_units") or 0)
    except (TypeError, ValueError):
        return
    if units <= 0:
        return
    history = answers.get("protected_6mo")
    est = estimated_monthly_bill(
        units, load_json(TARIFF_PATH), _to_float(answers.get("sanctioned_load_kw")),
        history if isinstance(history, bool) else None,
    )
    kw = _to_float(answers.get("sanctioned_load_kw"))
    st.caption(t("ui.rough_bill" if kw is not None else "ui.rough_bill_nofixed", units=f"{units:,.0f}", total=f"{est.total_pkr:,.0f}",
                 energy=f"{est.energy_pkr:,.0f}", fixed=f"{est.fixed_pkr:,.0f}",
                 adjustments=f"{est.adjustments_pkr:,.0f}", taxes=f"{est.taxes_pkr:,.0f}", tier=t(f"tier.{est.tier}")))
    if est.tier == "unprotected" and units <= PROTECTED_MAX_UNITS and not isinstance(history, bool):
        st.caption(t("ui.rough_bill_hint"))


def _to_number(value: Any) -> float | None:
    try:
        return None if value in (None, "") else float(value)
    except (TypeError, ValueError):
        return None


def _render_live_visual(qid: str, answers: dict[str, Any]) -> None:
    """Context gauge under the control: updates as the user changes the answer (taps or voice)."""
    if qid in ("monthly_units", "protected_history"):
        units = _to_number(answers.get("monthly_units"))
        if units and units > 0:
            render_slab_gauge(units)
    elif qid == "solar_status":
        render_cutoff_timeline(answers.get("solar_approval_date"))
    elif qid == "outage_hours":
        hours = _to_number(answers.get("outage_hours"))
        if hours is not None:
            render_outage_meter(hours)


def _to_float(value: Any) -> float | None:
    return None if value in (None, "") else float(value)


def render_wizard_step(steps: list[str], current: dict[str, Any]) -> None:
    idx = min(st.session_state.question_index, len(steps) - 1)
    qid = steps[idx]

    render_brand_header()
    question = get_question(qid)
    render_progress(idx, len(steps), question.stage)

    st.markdown(
        f"""
        <div class="question-panel">
          <div class="question-number">{t("wizard.question", n=f"{idx + 1:02d}")}</div>
          <h1>{t(f"q.{qid}.title")}</h1>
          <p>{t(f"q.{qid}.help")}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="answer-panel">', unsafe_allow_html=True)
    changes = render_control(question, current)
    st.markdown("</div>", unsafe_allow_html=True)
    render_voice_bar(question)

    merged = {**current, **changes}
    _render_live_visual(qid, merged)
    if qid in ROUGH_BILL_STEPS:
        _render_rough_bill(merged)

    st.markdown('<div class="wizard-controls">', unsafe_allow_html=True)
    col_back, col_next = st.columns([1, 1.5])
    with col_back:
        if idx > 0 and st.button(t("btn.back"), use_container_width=True):
            st.session_state.question_index = idx - 1
            st.rerun()
    with col_next:
        label = t("btn.see") if idx == len(steps) - 1 else t("btn.continue")
        if st.button(label, type="primary", use_container_width=True):
            st.session_state.quiz_answers = merged
            st.session_state.question_index = idx + 1
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown(f'<div class="privacy-note">{t("wizard.hint")}</div>', unsafe_allow_html=True)
