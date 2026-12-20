"""Voice controls (Streamlit only). Logic lives in services/voice.py; wording in i18n/.

Applying a spoken answer: Streamlit does not allow changing a widget's value after it is drawn,
so the answer goes into a pending slot, the page reruns, and `apply_pending_voice()` (called at
the top of app.py, before any widget exists) writes it to `quiz_answers` and drops that
question's widget key so the control redraws from the saved answer.
"""
from __future__ import annotations

import hashlib

import streamlit as st

from core.questions import Question, get_question
from services import voice as svc
from ui.strings import current_language, t

PENDING = "_voice_pending"
NOTE = "_voice_note"  # (question_id, "ok" | "warn", text), shown until the next recording
LAST_AUDIO = "_voice_last_audio"
BUDGET = "_voice_budget"


def voice_enabled() -> bool:
    return svc.voice_available()


def _budget() -> svc.SessionBudget:
    return st.session_state.setdefault(BUDGET, svc.SessionBudget())


def apply_pending_voice() -> None:
    """Call in app.py after initialize_quiz() and before anything is drawn."""
    pending = st.session_state.pop(PENDING, None)
    if not pending:
        return
    q = get_question(pending["qid"])
    st.session_state.quiz_answers.update(pending["changes"])
    st.session_state.pop(f"q_{q.id}", None)  # the control redraws from the saved answer
    st.session_state[NOTE] = (q.id, "ok", t("voice.applied", text=pending["heard"]))


def _error_text(err: svc.VoiceError, q: Question) -> str:
    if err.code == "out_of_range":
        return t("voice.err.out_of_range", text=err.heard or "…", lo=f"{q.min:g}", hi=f"{q.max:g}")
    if err.code == "not_understood":
        return t("voice.err.not_understood", text=err.heard or "…")
    return t(f"voice.err.{err.code}") if err.code in {
        "busy", "limit", "too_short", "too_long", "unsupported"} else t("voice.err.busy")


def _process_recording(q: Question, audio: bytes) -> None:
    try:
        st.session_state[BUDGET] = _budget().take_answer()
        with st.spinner(t("voice.working")):
            result = svc.answer_by_voice(q, audio)
    except svc.VoiceError as err:
        st.session_state[NOTE] = (q.id, "warn", _error_text(err, q))
        return
    st.session_state[PENDING] = {"qid": q.id, "changes": result.changes, "heard": result.heard}
    st.rerun()


def listen_button(text: str, *, key: str, label_key: str = "voice.listen") -> None:
    """Read `text` aloud (cached). If speech is unavailable, say so and leave the text on screen."""
    if not st.button(t(label_key), key=key, use_container_width=True):
        return
    try:
        st.session_state[BUDGET] = _budget().take_read()
        with st.spinner(t("voice.working")):
            mp3 = svc.speak(text, current_language())
    except svc.VoiceError:
        st.caption(t("voice.err.limit"))
        return
    if mp3:
        st.audio(mp3, format="audio/mp3", autoplay=True)
    else:
        st.caption(t("voice.err.tts"))


def render_voice_bar(q: Question) -> None:
    """Collapsible 'Answer by voice' bar under a question. Hidden without a key or for tap-only questions."""
    if not voice_enabled() or not svc.supports(q):
        return
    note = st.session_state.get(NOTE)
    note = note if note and note[0] == q.id else None
    with st.expander(t("voice.bar"), expanded=note is not None):
        if note:
            (st.success if note[1] == "ok" else st.warning)(note[2])
        listen_button(f"{t(f'q.{q.id}.title')}. {t(f'q.{q.id}.help')}", key=f"vl_{q.id}")
        recording = st.audio_input(t("voice.record"), key=f"vi_{q.id}")
        if recording is not None:
            data = recording.getvalue()
            digest = hashlib.sha256(data).hexdigest()
            if st.session_state.get(LAST_AUDIO) != digest:  # reruns keep the old clip; process each clip once
                st.session_state[LAST_AUDIO] = digest
                _process_recording(q, data)
        st.caption(t("voice.privacy"))
