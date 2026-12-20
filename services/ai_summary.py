"""Optional plain-language recap written by a Groq-hosted model (free tier key).

Design rules
- The deterministic engine owns every number. The model only rephrases a fixed
  facts dictionary and is told never to change or invent figures.
- The app must never fail because of the AI: no key, no network, a rate limit or
  a bad reply all fall back to a built-in recap.
- Successful replies are cached, so Streamlit re-runs and repeat visitors with
  identical answers do not consume the free-tier rate limit. Failures are NOT
  cached, so the next re-run can try again.
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from typing import Any

import streamlit as st

from core.enums import Language
from i18n import label, render
from services.rate_limit import RateLimiter

log = logging.getLogger(__name__)

# OpenAI's open-weight model served by Groq. Alternative: "openai/gpt-oss-20b" (faster, lighter).
DEFAULT_MODEL = "openai/gpt-oss-120b"
CACHE_TTL_SECONDS = 6 * 60 * 60
# Groq's free tier allows roughly 30 requests/minute; stay well under it across all visitors.
_LIMITER = RateLimiter(max_calls=20, per_seconds=60)
MAX_NEW_RECAPS_PER_SESSION = 6  # distinct answer sets one visitor may send to the model

LANGUAGE_RULES = {
    Language.EN.value: "Write in clear, simple English.",
    Language.UR.value: (
        "Write in Roman Urdu: everyday spoken Urdu written in English letters, "
        "the way people in Karachi text each other (for example 'Aap ke ghar ke liye...'). "
        "Do not use Urdu script. Keep numbers, units and the words kW, kWh, PKR, NEPRA and K-Electric as they are."
    ),
}

SYSTEM_PROMPT = (
    "You explain a pre-computed household electricity and solar recommendation for Karachi, Pakistan, "
    "to a non-expert. Rules: use ONLY the facts in the user message; never change, re-round, add or "
    "invent numbers, prices, dates or rules; do not promise savings or outage backup; if the facts "
    "list warnings, mention the most important one; 4 to 6 short sentences, plain text with no "
    "headings or bullet points; end with one practical next step. {language_rule}"
)


@dataclass(frozen=True)
class Recap:
    text: str
    source: str  # "ai" | "offline" (no key configured) | "fallback" (AI failed)


def _secret(name: str) -> str:
    """Read from Streamlit secrets first, then environment variables."""
    try:
        value = st.secrets[name]
        if value:
            return str(value).strip()
    except Exception:  # no secrets.toml, or key missing
        pass
    return os.getenv(name, "").strip()


def build_facts(decision: Any, net_billing: Any = None, capex_pkr: float | None = None) -> dict[str, Any]:
    """Collapse engine output into the only facts the model is allowed to use (always English)."""
    en = Language.EN.value
    facts: dict[str, Any] = {
        "pathway": label(decision.pathway, en),
        "headline": render(decision.headline, en),
        "confidence": label(decision.confidence, en),
        "daily_usage_kwh": decision.daily_kwh,
        "indicative_solar_kw": decision.indicative_pv_kw,
        "indicative_battery_kwh": decision.indicative_battery_kwh,
        "essential_load_kw": decision.essential_load_kw,
        "warnings": [render(w, en) for w in decision.warnings[:3]],
    }
    if capex_pkr:
        facts["indicative_capex_pkr"] = round(capex_pkr)
    if net_billing is not None:
        facts["estimated_annual_savings_pkr"] = net_billing.annual_savings_pkr
        facts["simple_payback_years"] = net_billing.payback_years
    return facts


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False, max_entries=500)
def _llm_recap(facts_json: str, language: str, model: str) -> str:
    """Call Groq. Raises on any failure so that failures are never cached."""
    from groq import Groq  # imported lazily so the app still starts without the package

    if not _LIMITER.allow():  # only reached on a cache miss; failures are never cached
        raise RuntimeError("local rate cap reached")

    client = Groq(api_key=_secret("GROQ_API_KEY"), timeout=20.0, max_retries=1)
    response = client.chat.completions.create(
        model=model,
        temperature=0.3,
        # gpt-oss models "think" first and those tokens count toward the limit, so keep
        # reasoning low and the limit generous or the visible recap can come back empty.
        max_completion_tokens=1500,
        extra_body={"reasoning_effort": "low"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT.format(language_rule=LANGUAGE_RULES.get(language, LANGUAGE_RULES[Language.EN.value]))},
            {"role": "user", "content": f"Facts (JSON):\n{facts_json}"},
        ],
    )
    text = (response.choices[0].message.content or "").strip()
    if not text:
        raise ValueError("Groq returned an empty recap")
    return text


def _session_allows(facts_json: str) -> bool:
    """Cap how many different answer sets one session can send to the model."""
    try:
        seen: set[str] = st.session_state.setdefault("ai_seen_facts", set())
    except Exception:
        return True
    if facts_json in seen:
        return True
    if len(seen) >= MAX_NEW_RECAPS_PER_SESSION:
        return False
    seen.add(facts_json)
    return True


def get_recap(facts: dict[str, Any], language: str, offline_text: str) -> Recap:
    if not _secret("GROQ_API_KEY"):
        return Recap(offline_text, "offline")
    model = _secret("GROQ_MODEL") or DEFAULT_MODEL
    facts_json = json.dumps(facts, sort_keys=True, default=str)
    if not _session_allows(facts_json):
        return Recap(offline_text, "fallback")
    try:
        text = _llm_recap(facts_json, str(language), model)
        return Recap(text, "ai")
    except Exception as exc:  # network, auth, rate limit, empty reply...
        log.warning("AI recap failed (%s: %s); using built-in recap", type(exc).__name__, exc)
        return Recap(offline_text, "fallback")
