"""Streamlit session state for the quiz."""
from __future__ import annotations

from typing import Any

import streamlit as st

from core.answers import answer_fingerprint, default_answers


def initialize_quiz() -> None:
    st.session_state.setdefault("question_index", 0)
    if "quiz_answers" not in st.session_state:
        st.session_state.quiz_answers = default_answers()
    else:  # a newer version may add answer keys; fill gaps without touching existing answers
        for k, v in default_answers().items():
            st.session_state.quiz_answers.setdefault(k, v)
    st.session_state.setdefault("committed_sig", None)
    st.session_state.setdefault("last_report", None)


def answers() -> dict[str, Any]:
    return st.session_state.quiz_answers


def commit_answers(payload: dict[str, Any]) -> None:
    st.session_state.committed_sig = answer_fingerprint(payload)


def is_result_stale(current_payload: dict[str, Any]) -> bool:
    sig = st.session_state.get("committed_sig")
    return bool(sig) and answer_fingerprint(current_payload) != sig


def start_fresh() -> None:
    st.session_state.quiz_answers = default_answers()
    st.session_state.question_index = 0
    st.session_state.committed_sig = None
    st.session_state.last_report = None
