"""Translation lookup (pure Python, no Streamlit).

One catalog file per language (`i18n/en.py`, `i18n/ur.py`), same keys in each.
To add a language: add `i18n/<code>.py`, register it in CATALOGS and LANGUAGE_NAMES,
add the code to core.enums.Language. tests/test_i18n.py checks that every key and
placeholder exists in every language; `scripts/export_translations.py` writes a
side-by-side CSV for translators.

Lookup order: requested language -> English -> the key itself (visible, never a crash).
"""
from __future__ import annotations

from enum import Enum
from typing import Any

from core.enums import Confidence, Language, Pathway
from core.messages import Msg
from i18n import en, ur

DEFAULT_LANGUAGE = Language.EN.value
CATALOGS: dict[str, dict[str, str]] = {Language.EN.value: en.CATALOG, Language.UR.value: ur.CATALOG}
LANGUAGE_NAMES: dict[str, str] = {Language.EN.value: "English", Language.UR.value: "Roman Urdu"}

_ENUM_PREFIX: dict[type[Enum], str] = {Pathway: "pathway", Confidence: "confidence"}


def has(key: str, lang: str | None = None) -> bool:
    return key in CATALOGS.get(str(lang or DEFAULT_LANGUAGE), CATALOGS[DEFAULT_LANGUAGE])


def translate(key: str, lang: str | None = None, *, default: str | None = None, **fmt: Any) -> str:
    lang = str(lang) if lang in CATALOGS else DEFAULT_LANGUAGE
    text = CATALOGS[lang].get(key) or CATALOGS[DEFAULT_LANGUAGE].get(key)
    if text is None:
        return default if default is not None else key
    if not fmt:
        return text
    try:
        return text.format(**fmt)
    except (KeyError, IndexError, ValueError):
        return text  # a bad template must never take the page down; tests catch it


def render(message: Msg, lang: str | None = None) -> str:
    """Text of an engine message in the requested language."""
    return translate(f"msg.{message.code}", lang, default=message.code, **message.args)


def label(value: Enum, lang: str | None = None) -> str:
    """Display text for a Pathway / Confidence member."""
    return translate(f"{_ENUM_PREFIX[type(value)]}.{value.value}", lang, default=str(value.value))
