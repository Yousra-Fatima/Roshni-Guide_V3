"""One renderer per question kind. Questions are declared in core/questions.py."""
from __future__ import annotations

from typing import Any, Callable

import streamlit as st

from core.answers import build_changes
from core.questions import Question
from technical.load_calculations import load_appliance_database
from ui.strings import current_language, t, topt


def _apply_live(question: Question, widget_key: str) -> Callable[[], None]:
    def callback() -> None:  # runs before the rerun, so the whole page switches at once
        st.session_state.quiz_answers[question.key] = st.session_state[widget_key]
    return callback


def _choice(q: Question, current: dict[str, Any], title: str) -> Any:
    values = [v for v, _ in q.options]
    labels = dict(q.options)
    cur = current.get(q.key, values[0])
    key = f"q_{q.id}"
    lang = current_language()  # bound once, so the label function is stable for this render
    return st.radio(
        title, values, index=values.index(cur) if cur in values else 0,
        format_func=lambda v: t(labels[v], lang), key=key, label_visibility="collapsed",
        on_change=_apply_live(q, key) if q.live else None,
    )


def _number(q: Question, current: dict[str, Any]) -> Any:
    is_float = any(isinstance(x, float) for x in (q.min, q.max, q.step))
    cast = float if is_float else int
    if q.allow_empty:  # starts blank; blank means "unknown" and comes back as None
        saved = current.get(q.key)
        return st.number_input(
            t(q.label_key), min_value=cast(q.min), max_value=cast(q.max),
            value=None if saved in (None, "") else cast(saved), step=cast(q.step),
            placeholder=t("ctl.leave_blank"), key=f"q_{q.id}",
        )
    value = st.number_input(
        t(q.label_key), min_value=cast(q.min), max_value=cast(q.max),
        value=cast(current.get(q.key) or q.default), step=cast(q.step), key=f"q_{q.id}",
    )
    _show_unit(q, value)
    return value


def _slider(q: Question, current: dict[str, Any]) -> Any:
    value = st.slider(t(q.label_key), min_value=int(q.min), max_value=int(q.max),
                      value=int(current.get(q.key) or q.default), key=f"q_{q.id}")
    _show_unit(q, value)
    return value


def _show_unit(q: Question, value: Any) -> None:
    if q.unit_key:
        st.markdown(f'<div class="range-value">{value} <span>{t(q.unit_key)}</span></div>', unsafe_allow_html=True)


def _toggle(q: Question, current: dict[str, Any]) -> bool:
    return st.checkbox(t(q.label_key), value=bool(current.get(q.key, q.default)), key=f"q_{q.id}")


def _appliances(current: dict[str, Any]) -> dict[str, Any]:
    items = {a["name"]: a for a in load_appliance_database()["appliances"]}
    saved = current.get("essential_appliances") or {}
    lang = current_language()
    picked = st.multiselect(
        t("ctl.ess_pick"), list(items), default=[n for n in saved if n in items],
        format_func=lambda n: topt(n, lang), key="q_ess",
    )
    chosen: dict[str, int] = {}
    for name in picked:
        chosen[name] = int(st.number_input(
            t("ctl.ess_count", name=topt(name), watts=items[name]["watts"]), min_value=1, max_value=20,
            value=int(saved.get(name) or items[name].get("default_qty", 1)), key=f"q_ess_{name}",
        ))

    st.markdown(t("ctl.custom_head"))
    saved_custom = current.get("custom_loads") or []
    custom: list[dict[str, Any]] = []
    for slot in range(3):
        prev = saved_custom[slot] if slot < len(saved_custom) else {}
        c1, c2, c3 = st.columns([2.2, 1.2, 1])
        name = c1.text_input(
            t("ctl.custom_name"), value=prev.get("name", ""), key=f"q_cn_{slot}",
            placeholder=t("ctl.custom_placeholder"), label_visibility="collapsed" if slot else "visible",
        )
        watts = c2.number_input(
            t("ctl.watts_each") if slot == 0 else t("ctl.watts"), min_value=0, max_value=5000,
            value=int(prev.get("watts") or 0), step=10, key=f"q_cw_{slot}",
        )
        qty = c3.number_input(t("ctl.qty"), min_value=1, max_value=20, value=int(prev.get("qty") or 1), key=f"q_cq_{slot}")
        valid = bool(name.strip()) and watts > 0
        motor = st.checkbox(t("ctl.motor"), value=bool(prev.get("motor", False)), key=f"q_cm_{slot}") if valid else False
        if valid:
            custom.append({"name": name.strip()[:40], "watts": int(watts), "qty": int(qty), "motor": bool(motor)})
    st.caption(t("ctl.custom_caption"))
    return {"essential_appliances": chosen, "custom_loads": custom}


def render_control(q: Question, current: dict[str, Any]) -> dict[str, Any]:
    """Draw the control for `q`; return the answer changes it produced."""
    if q.kind == "appliances":
        return _appliances(current)
    if q.kind == "choice":
        value = _choice(q, current, t(f"q.{q.id}.title"))
    elif q.kind == "number":
        value = _number(q, current)
    elif q.kind == "slider":
        value = _slider(q, current)
    elif q.kind == "toggle":
        value = _toggle(q, current)
    else:
        raise ValueError(f"unknown question kind: {q.kind}")
    return build_changes(q, value)
