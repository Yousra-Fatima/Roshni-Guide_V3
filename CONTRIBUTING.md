# Contributing: common changes

Always finish with `python -m pytest`. Failures name the exact file/key to fix.

## Add a wizard question
1. Add a `Question(...)` to `QUESTIONS` in `core/questions.py` (kinds: `choice`, `number`, `slider`, `toggle`).
   Use `visible_if` to show it only when relevant; its position in the tuple is its position in the wizard.
2. Add `q.<id>.title` and `q.<id>.help` (plus any `ctl.*` / `opt.*` labels you reference) to **every** file in `i18n/`.
3. Voice works automatically for `choice`, `number`, `slider` and `toggle` questions (it reads your `Question`: options, min/max, `allow_empty`, `zero_is_none`, `derive`). `tests/test_voice.py` is driven by `QUESTIONS`, so it covers the new question too. A new tap-only kind must be added to `UNSUPPORTED_KINDS` in `services/voice.py`.
4. Read the new answer key in `technical/decision_rules.py` (`parse_inputs`). No UI code is needed.

## Add or change an engine sentence
1. Use a new code in the engine: `msg("warn.my_new_rule", value=3.2)`.
2. Add `msg.warn.my_new_rule` to every `i18n/*.py` (placeholders like `{value:.1f}` must match).
The i18n tests render every message the engine can produce in every language.

## Add a language
Create `i18n/<code>.py` (copy `en.py`), register it in `i18n/__init__.py` (`CATALOGS`, `LANGUAGE_NAMES`), add the code to
`core.enums.Language`, add an `opt.<code>` label and an appliance `labels.<code>` in `data/appliance_database.json`.
`scripts/export_translations.py` produces a spreadsheet for translators.

## Add an appliance
Add an entry to `data/appliance_database.json` (copy a neighbour, include `labels`). Schema + tests check it.

## Update tariffs or prices
Edit `data/tariff_data.json` / `data/equipment_prices.json`: update `as_of_date`, `source_*`, and set
`is_sample_assumption` / `is_verified_quote` honestly (the UI badges follow these flags).

## Update residential slab rates
Edit `residential_slabs` in `data/tariff_data.json` (ascending `upto_units`, last slab `null`; each slab has `rate_pkr_per_kwh` and `fixed_pkr_per_kw_month`; `slab_application_by_tier` says whether a tier is billed `incremental` or at ONE slab's rate; protected is incremental), update `as_of_date`
and `source_reference`, then run `pytest`: `tests/test_data.py` and `tests/test_tariff.py` catch ordering mistakes.

## Bill check tolerances
`bill_check` in `data/tariff_data.json` sets how far a user's actual bill may differ from the modelled bill
(energy, fixed, adjustments, surcharge, duty and sales tax). Update `bill_charges` (fuel and quarterly adjustment) from each new bill: NEPRA changes them every quarter. To verify a tier, add a real bill to `tests/test_tariff.py`.
