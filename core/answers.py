"""Quiz answer defaults and fingerprinting (pure Python, no Streamlit)."""
from __future__ import annotations

import copy
import hashlib
import json
from typing import TYPE_CHECKING, Any

from core.enums import Category, Language, SolarStatus

if TYPE_CHECKING:  # avoid a runtime import cycle; only needed for the type hint
    from core.questions import Question

_DEFAULTS: dict[str, Any] = {
    "language": Language.EN,
    "is_ke_consumer": True,
    "category": Category.HOME,
    "solar_status": SolarStatus.NONE,
    "solar_approval_date": None,
    "monthly_units": 250,
    "protected_6mo": None,  # True/False once asked; None = unknown
    "sanctioned_load_kw": None,  # no default: blank = unknown
    "outage_hours": 2,
    "night_outage": False,
    "wants_backup": True,
    "roof_suitable": True,
    "actual_monthly_bill_pkr": None,
    "custom_loads": [],
    "essential_appliances": {"LED Bulb": 4, "Ceiling Fan": 3, "Wi-Fi Router": 1, "Refrigerator": 1},
}


def default_answers() -> dict[str, Any]:
    """A fresh deep copy, so nested dicts/lists are never shared between sessions."""
    return copy.deepcopy(_DEFAULTS)


def answer_fingerprint(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def build_changes(question: "Question", value: Any) -> dict[str, Any]:
    """Turn one question's raw value into the answers to store.

    The single place for "what does this value mean": used by tapped widgets and by voice,
    so both apply the same rules (blank/zero -> unknown, derived fields such as the solar date).
    """
    stored = None if (value is None or (question.zero_is_none and not value)) else value
    changes = {question.key: stored}
    if question.derive:
        changes.update(question.derive(value))
    return changes
