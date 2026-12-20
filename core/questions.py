"""The wizard as data. To add a question: add one `Question` here, add its
`q.<id>.title` / `q.<id>.help` text in every i18n catalog. No UI code changes needed
for the standard kinds (choice, number, slider, toggle)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable, Literal, Mapping

from core.constants import NET_BILLING_CUTOFF_ISO, PROTECTED_MAX_UNITS
from core.enums import Category, Language, SolarStatus

Kind = Literal["choice", "number", "slider", "toggle", "appliances"]


def _always(_: Mapping[str, Any]) -> bool:
    return True


def _is_home(a: Mapping[str, Any]) -> bool:
    return a.get("category", Category.HOME) == Category.HOME


def _wants_backup(a: Mapping[str, Any]) -> bool:
    return _is_home(a) and bool(a.get("wants_backup"))


def _home_only(a: Mapping[str, Any]) -> bool:
    return _is_home(a)


def _protected_possible(a: Mapping[str, Any]) -> bool:
    """Only households at or below the protected ceiling can be protected, so only they are asked."""
    try:
        units = float(a.get("monthly_units") or 0)
    except (TypeError, ValueError):
        return False
    return _is_home(a) and 0 < units <= PROTECTED_MAX_UNITS


def _solar_dates(status: Any) -> dict[str, Any]:
    cutoff = date.fromisoformat(NET_BILLING_CUTOFF_ISO)
    if status == SolarStatus.BEFORE:
        return {"solar_approval_date": cutoff.isoformat()}
    if status == SolarStatus.AFTER:
        return {"solar_approval_date": (cutoff + timedelta(days=1)).isoformat()}
    return {"solar_approval_date": None}


@dataclass(frozen=True)
class Question:
    id: str
    kind: Kind
    key: str  # answer key this question writes
    options: tuple[tuple[Any, str], ...] = ()  # (stored value, label catalog key)
    label_key: str | None = None  # visible control label (number/slider/toggle)
    min: float | None = None
    max: float | None = None
    step: float | None = None
    default: Any = None
    unit_key: str | None = None  # show the big live value with this unit text
    allow_empty: bool = False  # number box starts blank; blank = unknown (stored as None)
    zero_is_none: bool = False  # store None instead of 0 (optional numeric answers)
    live: bool = False  # apply immediately (language switch re-renders in place)
    derive: Callable[[Any], dict[str, Any]] | None = None  # extra answers computed from this one
    visible_if: Callable[[Mapping[str, Any]], bool] = _always
    stage: str = "connection"  # progress-rail stage (one of STAGES); must not go backwards along QUESTIONS


STAGES = ("connection", "solar", "usage", "backup")  # progress-rail milestones, in order


QUESTIONS: tuple[Question, ...] = (
    Question("language", "choice", "language", live=True,
             options=((Language.EN, "opt.en"), (Language.UR, "opt.ur")),
             stage="connection"),
    Question("ke", "choice", "is_ke_consumer", options=((True, "opt.ke.yes"), (False, "opt.ke.no")),
             stage="connection"),
    Question("category", "choice", "category",
             options=((Category.HOME, "opt.home"), (Category.COMMERCIAL, "opt.commercial"),
                      (Category.INDUSTRIAL, "opt.industrial")),
             stage="connection"),
    Question("roof_suitable", "choice", "roof_suitable", visible_if=_home_only,
             options=((True, "opt.roof.yes"), (False, "opt.roof.no")),
             stage="solar"),
    Question("sanctioned_load", "number", "sanctioned_load_kw", visible_if=_home_only,
             label_key="ctl.sanctioned", min=1.0, max=100.0, step=0.5, default=None, allow_empty=True,
             stage="solar"),
    Question("solar_status", "choice", "solar_status", visible_if=_home_only, derive=_solar_dates,
             options=((SolarStatus.NONE, "opt.no_solar"), (SolarStatus.BEFORE, "opt.solar_before"),
                      (SolarStatus.AFTER, "opt.solar_after")),
             stage="solar"),
    Question("monthly_units", "number", "monthly_units", visible_if=_home_only,
             label_key="ctl.units", min=0, max=10000, step=10, default=0, unit_key="unit.kwh_month",
             stage="usage"),
    Question("protected_history", "choice", "protected_6mo", visible_if=_protected_possible,
             options=(("unsure", "opt.prot.unsure"), (True, "opt.prot.yes"), (False, "opt.prot.no")),
             stage="usage"),
    Question("monthly_bill", "number", "actual_monthly_bill_pkr", visible_if=_home_only,
             label_key="ctl.bill", min=0, max=1000000, step=500, default=0, zero_is_none=True,
             stage="usage"),
    Question("outage_hours", "slider", "outage_hours", visible_if=_home_only,
             label_key="ctl.outage", min=0, max=24, step=1, default=0, unit_key="unit.hours_day",
             stage="backup"),
    Question("night_outage", "toggle", "night_outage", visible_if=_home_only,
             label_key="ctl.night", default=False,
             stage="backup"),
    Question("wants_backup", "toggle", "wants_backup", visible_if=_home_only,
             label_key="ctl.backup", default=True,
             stage="backup"),
    Question("essential_appliances", "appliances", "essential_appliances", visible_if=_wants_backup,
             stage="backup"),
)

_BY_ID = {q.id: q for q in QUESTIONS}


def get_question(question_id: str) -> Question:
    return _BY_ID[question_id]


def visible_questions(answers: Mapping[str, Any]) -> list[str]:
    return [q.id for q in QUESTIONS if q.visible_if(answers)]
