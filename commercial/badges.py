"""Inline unit, source-date, and confidence badge helpers."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

BadgeKind = Literal["verified_quote", "estimate", "missing_input", "stale_data", "sample_data", "user_input"]


@dataclass(frozen=True)
class MetricBadge:
    label: str  # i18n catalog key (e.g. "badge.pv"); plain text also works and is shown as is
    value_text: str
    unit: str
    kind: BadgeKind
    source_date: str | None = None

    def inline_text(self) -> str:
        tag_map = {
            "verified_quote": "Verified quote",
            "estimate": "Estimate",
            "missing_input": "Missing input",
            "stale_data": "Outdated source",
            "sample_data": "Sample data",
            "user_input": "From your answers",
        }
        parts = [f"{self.label}: {self.value_text} {self.unit}".strip(), f"[{tag_map[self.kind]}]"]
        if self.source_date:
            parts.append(f"(as of {self.source_date})")
        return " ".join(parts)


def is_stale(source_date_iso: str | None, max_age_days: int = 90, today: date | None = None) -> bool:
    if not source_date_iso:
        return True
    try:
        parsed = date.fromisoformat(source_date_iso)
    except ValueError:
        return True
    ref = today or date.today()
    return (ref - parsed).days > max_age_days


def format_metric_badge(
    label: str,
    value: float | int | None,
    unit: str,
    *,
    is_quote: bool = False,
    is_missing: bool = False,
    is_sample: bool = False,
    from_user: bool = False,
    is_calculated: bool = False,
    source_date: str | None = None,
    max_age_days: int = 90,
    today: date | None = None,
) -> MetricBadge:
    if is_missing or value is None:
        return MetricBadge(label=label, value_text="Not provided", unit=unit, kind="missing_input")

    formatted = f"{value:,.0f}" if isinstance(value, int) or abs(value) >= 100 else f"{value:,.2f}"
    if from_user:
        return MetricBadge(label=label, value_text=formatted, unit=unit, kind="user_input")
    if is_calculated:
        return MetricBadge(label=label, value_text=formatted, unit=unit, kind="estimate")
    if is_sample:
        return MetricBadge(label=label, value_text=formatted, unit=unit, kind="sample_data", source_date=source_date)
    if is_stale(source_date, max_age_days=max_age_days, today=today):
        kind: BadgeKind = "stale_data"
    elif is_quote:
        kind = "verified_quote"
    else:
        kind = "estimate"

    return MetricBadge(
        label=label,
        value_text=formatted,
        unit=unit,
        kind=kind,
        source_date=source_date,
    )
