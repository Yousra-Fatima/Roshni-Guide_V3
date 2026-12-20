"""Downloadable action-plan text, in any language (no Streamlit)."""
from __future__ import annotations

from commercial.badges import MetricBadge
from i18n import label, render, translate
from technical.decision_rules import DecisionOutput


def badge_value(b: MetricBadge, lang: str | None = None) -> str:
    return translate("badge.not_provided", lang) if b.kind == "missing_input" else b.value_text


def badge_unit(b: MetricBadge, lang: str | None = None) -> str:
    return translate(f"unit:{b.unit}", lang, default=b.unit)


def _badge_line(b: MetricBadge, lang: str | None) -> str:
    parts = [f"{translate(b.label, lang)}: {badge_value(b, lang)} {badge_unit(b, lang)}".strip(),
             f"[{translate(f'kind.{b.kind}', lang)}]"]
    if b.source_date:
        parts.append(translate("exp.as_of", lang, d=b.source_date))
    return " ".join(parts)


def build_export_text(
    decision: DecisionOutput,
    badges: list[MetricBadge],
    ai_summary: str | None = None,
    lang: str | None = None,
) -> str:
    lines = [
        translate("exp.title", lang),
        translate("exp.pathway", lang, v=label(decision.pathway, lang)),
        translate("exp.headline", lang, v=render(decision.headline, lang)),
        translate("exp.confidence", lang, v=label(decision.confidence, lang)),
        "",
        translate("exp.s1", lang),
    ]
    lines.extend(f"- {render(m, lang)}" for m in decision.do_now)
    lines.extend(["", translate("exp.s2", lang)])
    lines.extend(f"- {render(m, lang)}" for m in decision.verify_next)
    if badges:
        lines.append(translate("exp.tracked", lang))
        lines.extend(f"  * {_badge_line(b, lang)}" for b in badges)
    lines.extend(["", translate("exp.s3", lang)])
    lines.extend(f"- {render(m, lang)}" for m in decision.warnings)
    lines.append(translate("exp.disclaimer", lang))
    if ai_summary:
        lines.extend(["", translate("exp.recap", lang), ai_summary.strip()])
    return "\n".join(lines)
