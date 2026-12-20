"""Lightweight 3-equation monthly energy-balance ledger checks."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class MonthlyEnergyRow:
    month: str
    generation_kwh: float = 0.0
    load_kwh: float = 0.0
    direct_solar_use_kwh: float = 0.0
    battery_charge_input_kwh: float = 0.0
    battery_to_load_kwh: float = 0.0
    battery_losses_kwh: float = 0.0
    change_in_stored_energy_kwh: float = 0.0
    export_kwh: float = 0.0
    curtailed_solar_kwh: float = 0.0
    grid_import_kwh: float = 0.0
    outage_unserved_energy_kwh: float = 0.0


def generation_balance_error(row: MonthlyEnergyRow) -> float:
    return abs(
        row.generation_kwh
        - (
            row.direct_solar_use_kwh
            + row.battery_charge_input_kwh
            + row.export_kwh
            + row.curtailed_solar_kwh
        )
    )


def battery_balance_error(row: MonthlyEnergyRow) -> float:
    return abs(
        row.battery_charge_input_kwh
        - (
            row.battery_to_load_kwh
            + row.battery_losses_kwh
            + row.change_in_stored_energy_kwh
        )
    )


def load_balance_error(row: MonthlyEnergyRow) -> float:
    return abs(
        row.load_kwh
        - (
            row.direct_solar_use_kwh
            + row.battery_to_load_kwh
            + row.grid_import_kwh
            + row.outage_unserved_energy_kwh
        )
    )


def ledger_balance_error(rows: Iterable[MonthlyEnergyRow]) -> float:
    return max(
        (
            max(
                generation_balance_error(row),
                battery_balance_error(row),
                load_balance_error(row),
            )
            for row in rows
        ),
        default=0.0,
    )
