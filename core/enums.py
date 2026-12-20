"""Stable identifiers for every categorical value.

Logic and storage use these IDs; display text comes from the i18n catalogs
(`opt.<id>`, `pathway.<id>`, `confidence.<id>`). Never compare against display text.
"""
from enum import StrEnum


class Language(StrEnum):
    EN = "en"
    UR = "ur"  # Roman Urdu (Urdu written in English letters)


class Category(StrEnum):
    HOME = "home"
    COMMERCIAL = "commercial"
    INDUSTRIAL = "industrial"


class SolarStatus(StrEnum):
    NONE = "no_solar"
    BEFORE = "solar_before"  # agreement signed on/before the net-billing cutoff
    AFTER = "solar_after"


class Pathway(StrEnum):
    EFFICIENCY_FIRST = "efficiency_first"
    SOLAR_ASSESSMENT = "solar_assessment"
    SOLAR_BATTERY = "solar_battery"
    FUTURE_SCOPE = "future_scope"


class Confidence(StrEnum):
    INDICATIVE = "indicative"
    LOW_MISSING = "low_missing"
    LOW_BILL_GAP = "low_bill_gap"
    LOW_SCOPE = "low_scope"


class BillingRegime(StrEnum):
    NET_BILLING = "net_billing"
    GRANDFATHERED = "grandfathered"
    UNKNOWN_EXISTING = "unknown_existing"
