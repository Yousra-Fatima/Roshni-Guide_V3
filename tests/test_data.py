"""Data files must match their schemas, so a bad edit fails CI instead of the live app."""
import json

import pytest

jsonschema = pytest.importorskip("jsonschema")

from core.constants import NET_BILLING_CUTOFF_ISO
from core.paths import APPLIANCES_PATH, PRICES_PATH, SCHEMA_DIR, TARIFF_PATH


@pytest.mark.parametrize("data_path,schema_name", [
    (TARIFF_PATH, "tariff.schema.json"),
    (PRICES_PATH, "prices.schema.json"),
    (APPLIANCES_PATH, "appliances.schema.json"),
])
def test_data_file_matches_schema(data_path, schema_name):
    schema = json.loads((SCHEMA_DIR / schema_name).read_text(encoding="utf-8"))
    jsonschema.validate(json.loads(data_path.read_text(encoding="utf-8")), schema)


def test_code_constant_matches_tariff_cutoff():
    cfg = json.loads(TARIFF_PATH.read_text(encoding="utf-8"))
    assert cfg["net_billing"]["grandfather_cutoff_date"] == NET_BILLING_CUTOFF_ISO
    assert cfg["net_billing_cutoff_date"] == NET_BILLING_CUTOFF_ISO


def test_price_and_tariff_ranges_are_ordered():
    prices = json.loads(PRICES_PATH.read_text(encoding="utf-8"))
    nb = json.loads(TARIFF_PATH.read_text(encoding="utf-8"))["net_billing"]
    for block in (prices["pv_installed_pkr_per_kw_range"], prices["battery_pkr_per_kwh_range"],
                  nb["buyback_pkr_per_kwh"]):
        assert block["low"] <= block["base"] <= block["high"]


def test_appliance_names_are_unique():
    names = [a["name"] for a in json.loads(APPLIANCES_PATH.read_text(encoding="utf-8"))["appliances"]]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("key", ["lifeline", "protected", "unprotected"])
def test_slabs_are_ascending_with_open_last_slab(key):
    slabs = json.loads(TARIFF_PATH.read_text(encoding="utf-8"))["residential_slabs"][key]
    limits = [s["upto_units"] for s in slabs]
    if key == "unprotected":
        assert limits[-1] is None
    bounded = [x for x in limits if x is not None]
    assert bounded == sorted(bounded) and len(set(bounded)) == len(bounded)
    rates = [s["rate_pkr_per_kwh"] for s in slabs]
    assert rates == sorted(rates)


def test_protected_ceiling_constant_matches_tariff_rules():
    from core.constants import PROTECTED_MAX_UNITS
    rules = json.loads(TARIFF_PATH.read_text(encoding="utf-8"))["residential_slabs"]["rules"]
    assert rules["protected"]["max_monthly_units"] == PROTECTED_MAX_UNITS
