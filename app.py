"""Karachi Roshni Guide — Streamlit entrypoint. Thin on purpose: logic lives in core/, UI in ui/."""
from __future__ import annotations

import streamlit as st

from core.questions import visible_questions
from core.report import build_report
from ui.components import render_footer
from ui.results import render_results
from ui.state import answers, commit_answers, initialize_quiz, is_result_stale, start_fresh
from ui.strings import current_language
from ui.theme import apply_theme
from ui.voice import apply_pending_voice
from ui.wizard import render_wizard_step

st.set_page_config(page_title="Karachi Roshni Guide", page_icon="☀️", layout="centered")
apply_theme()
initialize_quiz()
apply_pending_voice()  # a spoken answer is written here, before any widget is drawn

current = answers()
steps = visible_questions(current)

if st.session_state.question_index >= len(steps):
    # Results are computed once per "See recommendation" click and then reused, so editing
    # answers elsewhere shows a "stale" warning instead of silently changing the page.
    if st.session_state.last_report is None or st.session_state.committed_sig is None:
        st.session_state.last_report = build_report(current)
        commit_answers(current)
    render_results(
        st.session_state.last_report,
        is_stale_draft=is_result_stale(current),
        language=current_language(),
        on_restart=start_fresh,
    )
else:
    render_wizard_step(steps, current)

render_footer()
