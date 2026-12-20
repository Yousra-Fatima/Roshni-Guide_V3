"""Streamlit-side translation helpers: thin wrappers that default to the quiz language.

    t("btn.back")                  UI text in the current language
    t("wizard.step", n=1, total=9) with {placeholders} filled
    topt(value)                    label for an option value (enum id) or appliance name
    tr(thing)                      engine output: a Msg sentence or a Pathway/Confidence member
All text lives in i18n/<lang>.py.
"""
from __future__ import annotations

from enum import Enum
from typing import Any

import streamlit as st

import i18n
from core.enums import Language
from core.messages import Msg
from technical.load_calculations import appliance_label

LANGUAGES = tuple(Language)


def current_language() -> str:
    try:
        lang = st.session_state.get("quiz_answers", {}).get("language", Language.EN)
    except Exception:
        lang = Language.EN
    return str(lang) if str(lang) in i18n.CATALOGS else i18n.DEFAULT_LANGUAGE


def t(key: str, lang: str | None = None, **fmt: Any) -> str:
    return i18n.translate(key, lang or current_language(), **fmt)


def topt(value: Any, lang: str | None = None) -> str:
    lang = lang or current_language()
    key = f"opt.{value}"
    if i18n.has(key):
        return i18n.translate(key, lang)
    return appliance_label(str(value), lang)


def tr(item: Msg | Enum, lang: str | None = None) -> str:
    lang = lang or current_language()
    return i18n.render(item, lang) if isinstance(item, Msg) else i18n.label(item, lang)
