"""Pure HTML builders for the live gauges, stage rail, KPI cards and info cards.

No Streamlit import: every function returns an HTML string, so it is unit-tested without the UI.
All wording comes from the i18n catalogs through the `tt` translator passed in (`tt(key, **fmt)`);
dynamic text is escaped. Styles live in ui/theme.css. Thresholds below are display tiers only,
not regulation figures (the protected limit and the cutoff date come from core.constants).
"""
from __future__ import annotations

import html
import math
from datetime import date
from typing import Callable, Sequence

from core.constants import NET_BILLING_CUTOFF_ISO, PROTECTED_MAX_UNITS
from core.questions import STAGES
from technical.decision_rules import LONG_OUTAGE_HOURS

Translator = Callable[..., str]

MODERATE_OUTAGE_HOURS = 1.0  # display tier only: from here the meter turns amber (red from LONG_OUTAGE_HOURS)
NEAR_LIMIT_MARGIN = 20  # units: "close to the line" zone below the protected limit
OUTAGE_CELLS = 6  # battery cells; each lit cell is ~2 hours


def _esc(value: object) -> str:
    return html.escape(str(value))


def _flat(markup: str) -> str:
    """Strip indentation/blank lines so Markdown never turns the HTML into a code block."""
    return "\n".join(line.strip() for line in markup.splitlines() if line.strip())


def stage_index(stage: str) -> int:
    return STAGES.index(stage) if stage in STAGES else 0


def stage_chips_html(stage: str, tt: Translator) -> str:
    current = stage_index(stage)
    chips = []
    for i, name in enumerate(STAGES):
        cls = "stage-chip done" if i < current else "stage-chip active" if i == current else "stage-chip"
        state = ' aria-current="step"' if i == current else ""
        chips.append(f'<div class="{cls}"{state}><span class="sd"></span><span class="sc-txt">{_esc(tt("stage." + name))}</span></div>')
    return _flat(f'<div class="stage-dots">{"".join(chips)}</div>')


def slab_gauge_html(units: float, tt: Translator, limit: int = PROTECTED_MAX_UNITS) -> str:
    """Live gauge: this month's units against the protected limit."""
    units = max(0.0, float(units))
    scale_max = max(350, int(limit * 1.75))
    fill = min(100.0, units / scale_max * 100.0)
    pin = limit / scale_max * 100.0
    delta = int(round(abs(units - limit)))
    if units > limit:
        tone, badge, note = "alert", tt("viz.slab.above", n=delta, limit=limit), tt("viz.slab.note_above", limit=limit)
        bar = "linear-gradient(90deg,#E89B2D 0%,#EF4444 100%)"
    elif units >= limit - NEAR_LIMIT_MARGIN:
        tone, badge, note = "warn", tt("viz.slab.near", n=delta, limit=limit), tt("viz.slab.note_near", limit=limit)
        bar = "linear-gradient(90deg,#14A08F 0%,#E89B2D 100%)"
    else:
        tone, badge, note = "safe", tt("viz.slab.below", n=delta, limit=limit), tt("viz.slab.note_below", limit=limit)
        bar = "linear-gradient(90deg,#10B981 0%,#14A08F 100%)"
    label = f"{tt('viz.slab.title')}: {badge}"
    return _flat(f"""
    <div class="viz-card" role="img" aria-label="{_esc(label)}">
      <div class="viz-head">
        <span class="viz-title">{_esc(tt("viz.slab.title"))}</span>
        <span class="viz-badge vb-{tone}">{_esc(badge)}</span>
      </div>
      <div class="viz-bar-track">
        <div class="viz-bar-fill" style="width:{fill:.1f}%;background:{bar};"></div>
        <div class="viz-threshold-pin" style="left:{pin:.1f}%;"></div>
      </div>
      <div class="viz-scale">
        <span>{_esc(tt("viz.kwh", n=0))}</span>
        <span class="viz-scale-pin" style="left:{pin:.1f}%;">▲ {_esc(tt("viz.kwh", n=limit))}</span>
        <span>{_esc(tt("viz.kwh", n=f"{scale_max}+"))}</span>
      </div>
      <div class="viz-note">{_esc(note)}</div>
    </div>
    """)


def cutoff_timeline_html(tt: Translator, chosen_iso: str | None = None, cutoff_iso: str = NET_BILLING_CUTOFF_ISO) -> str:
    """Timeline around the net-billing cutoff; highlights the side the user's agreement date falls on."""
    legacy = new = False
    badge, tone = tt("viz.cutoff.badge_info", date=cutoff_iso), "info"
    if chosen_iso:
        try:
            if date.fromisoformat(chosen_iso) <= date.fromisoformat(cutoff_iso):  # "on or before" keeps old terms
                legacy, badge, tone = True, tt("viz.cutoff.badge_legacy"), "safe"
            else:
                new, badge, tone = True, tt("viz.cutoff.badge_new"), "warn"
        except ValueError:
            pass
    return _flat(f"""
    <div class="viz-card">
      <div class="viz-head">
        <span class="viz-title">{_esc(tt("viz.cutoff.title"))}</span>
        <span class="viz-badge vb-{tone}">{_esc(badge)}</span>
      </div>
      <div class="cutoff-track">
        <div class="cutoff-zone cz-legacy{" cz-active" if legacy else ""}">{_esc(tt("viz.cutoff.legacy", date=cutoff_iso))}</div>
        <div class="cutoff-pin">{_esc(cutoff_iso)}</div>
        <div class="cutoff-zone cz-new{" cz-active" if new else ""}">{_esc(tt("viz.cutoff.new", date=cutoff_iso))}</div>
      </div>
      <div class="viz-note">{_esc(tt("viz.cutoff.note"))}</div>
    </div>
    """)


def outage_tier(hours: float) -> str:
    return "high" if hours >= LONG_OUTAGE_HOURS else "moderate" if hours >= MODERATE_OUTAGE_HOURS else "low"


def outage_meter_html(hours: float, tt: Translator) -> str:
    """Big hours figure with a battery meter; the 'high' tier matches the engine's long-outage rule."""
    hours = max(0.0, float(hours))
    tier = outage_tier(hours)
    tone = {"high": "alert", "moderate": "warn", "low": "safe"}[tier]
    lit = max(1 if hours > 0 else 0, min(OUTAGE_CELLS, math.ceil(hours / 2)))
    cells = "".join(f'<span class="bat-cell{f" on-{tone}" if i < lit else ""}"></span>' for i in range(OUTAGE_CELLS))
    limit = f"{LONG_OUTAGE_HOURS:g}"
    note = tt(f"viz.outage.note_{tier}", limit=limit)
    label = f"{tt('viz.outage.title')}: {tt('viz.outage.' + tier)}, {hours:g} {tt('unit.hours_day')}"
    return _flat(f"""
    <div class="viz-card" role="img" aria-label="{_esc(label)}">
      <div class="viz-head">
        <span class="viz-title">{_esc(tt("viz.outage.title"))}</span>
        <span class="viz-badge vb-{tone}">{_esc(tt("viz.outage." + tier))}</span>
      </div>
      <div class="outage-hero">
        <div><span class="outage-num">{hours:g}</span> <span class="outage-unit">{_esc(tt("unit.hours_day"))}</span></div>
        <div class="battery-shell" aria-hidden="true">{cells}</div>
      </div>
      <div class="viz-note viz-note-center">{_esc(note)}</div>
    </div>
    """)


def kpi_grid_html(items: Sequence[tuple[str, str, str]], tones: Sequence[str] | None = None) -> str:
    """Cards of (label, value, sub). Optional tone per card: '', 'gold', 'safe' or 'danger'."""
    cards = []
    for i, (label, value, sub) in enumerate(items):
        tone = (tones[i] if tones and i < len(tones) else "")
        cls = f"kpi-card kpi-{tone}" if tone else "kpi-card"
        cards.append(
            f'<div class="{cls}"><div class="kpi-label">{_esc(label)}</div>'
            f'<div class="kpi-value">{_esc(value)}</div><div class="kpi-sub">{_esc(sub)}</div></div>'
        )
    return _flat(f'<div class="kpi-grid">{"".join(cards)}</div>')


def info_cards_html(texts: Sequence[str], tone: str = "warn") -> str:
    """Stacked cards. tone 'warn' = amber with '!', 'tip' = mint with a tick."""
    mark = "!" if tone == "warn" else "✓"
    cards = [
        f'<div class="info-card info-card-{tone}" style="animation-delay:{i * 0.07:.2f}s;">'
        f'<span class="ic-badge icb-{tone}" aria-hidden="true">{mark}</span><div>{_esc(text)}</div></div>'
        for i, text in enumerate(texts)
    ]
    return _flat("".join(cards))
