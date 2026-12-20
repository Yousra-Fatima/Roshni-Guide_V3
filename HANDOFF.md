# HANDOFF: Karachi Roshni Guide ("Roshini")

Read this first if you are an AI assistant or developer continuing this project. Then read `README.md` and `CONTRIBUTING.md`.

## 1. What the product is
A household-first, bilingual (English / Roman Urdu) Streamlit decision-support app for Karachi (K-Electric) electricity users.
A short wizard asks about usage, outages, roof and priorities. A rules-based engine then recommends a path:
efficiency first, solar assessment, solar + battery review, or no-solar/alternatives. It shows estimated CAPEX, savings and
payback under NEPRA net billing. An optional Groq AI recap only rephrases figures the engine already computed.
It is an educational prototype, not a certified design, a quotation or an official KE bill calculator.
Originally built for a hackathon; original goals are in the team workplan PDF ("Roshini Project Step by Step Team Workplan").

## 2. Current state
- Base project: `karachi_roshni_guide_v18` (v17 + visual polish) plus an offline UI preview (`preview/index.html`). 157 tests (v18 added 28; those 28 plus 67 others were run in a sandbox without Streamlit, the AppTest/voice-UI/AI tests need CI) pass (`python -m pytest`), none touch the network.
- Python 3.11+ (CI uses 3.12). Pinned runtime deps: `streamlit==1.68.0`, `groq==1.7.0`, `gTTS==2.5.4` (see `requirements*.txt`).
- CI: `.github/workflows/ci.yml` runs pytest on every push.
- Deploy target: Streamlit Community Cloud, main file `app.py`; optional secret `GROQ_API_KEY` (never commit it).
- The app works fully without an API key (built-in recap).

## 3. Architecture (see README for the tree)
- `app.py`: entrypoint only; routes between wizard and results; no logic.
- `core/`: pure Python, no Streamlit: enums, message codes, question registry (`questions.py`), report builder, export text.
- `technical/`: energy and sizing maths and the decision engine (`decision_rules.py`).
- `commercial/`: tariff and bill model (`tariff.py`), net billing (`net_billing.py`), CAPEX, badges, bill reconciliation.
- `i18n/`: one catalog per language (`en.py`, `ur.py`); same keys in each (a test enforces parity).
- `services/`: Groq AI recap (`ai_summary.py`), `voice.py` (speech-to-text, answer interpreter + validator, text-to-speech, session budget) and `rate_limit.py` (sliding-window limiter).
- `ui/`: Streamlit only: `theme.css`, wizard, widgets, results, components (thin `st.markdown` wrappers), `visuals.py` (pure HTML builders: stage rail, slab gauge, cutoff timeline, outage meter, KPI cards, info cards; no Streamlit import, unit-tested), `voice.py` (voice bar, pending-answer slot, read-aloud button).
- `data/`: editable JSON (tariffs, prices, appliances) validated by `data/schemas/`; `supplier_quotes.xlsx`.
- `tests/`: unit, schema, i18n parity and an end-to-end AppTest walkthrough.

## 4. Rules that must keep holding
1. The engine never writes sentences. It returns enums and message codes (`msg("warn.x", value=..)`); wording lives only in `i18n/`.
2. Questions are data in `core/questions.py`; add one there plus its `q.<id>.title/help` keys in every `i18n/*.py`.
3. Every data file must pass its schema; set `is_sample_assumption` / `is_verified_quote` honestly (UI badges follow these flags).
4. Do not invent tariff, price or regulation figures. Anything unsourced must be marked as sample data.
5. Do not show unverified claims to users. Only add a regulation fact when its source is recorded.
6. Always run `python -m pytest` before and after a change; add tests for new behaviour.
7. Never commit secrets (`.env`, `.streamlit/secrets.toml` are git-ignored).

## 5. Data status: what is real and what is sample
- Real/sourced: residential import tariff from NEPRA S.R.O. 279(I)/2026 (Annex-C): slabs, fixed charges, adjustments, surcharge,
  1.5% duty, 18% sales tax, Rs 35 TV licence. README states the protected-tier bill model reproduces real KE bills to the paisa
  (verified by the original author; unprotected and lifeline tiers not yet checked against a 2026 bill).
- Sample (flagged in UI by badges): net-billing buyback rate, legacy credit rate, equipment prices, `supplier_quotes.xlsx` rows.
- Quarterly adjustments (`bill_charges`) change every quarter and must be updated from each new bill.

## 6. Net billing: what was decided
- Net billing replaced 1:1 net metering for new applicants under the NEPRA Prosumer Regulations 2026 (reported from 9 Feb 2026).
  Imports are billed at tariff; exports are bought at a lower rate (reported at about Rs 10-11/unit; NEPRA can revise it).
  Contracts are generally 5 years; system size is generally limited to the sanctioned load.
- Agreements signed on or before 9 Feb 2026 may keep old terms until expiry (reported; confirm with KE). This is shown as a caution, not a fact.
- Sources used were news reports (e.g. Dawn); the NEPRA gazette text itself has NOT been checked. Do this before launch.
- Deliberately excluded because they could not be verified: a "25 kW no-concurrence threshold", a "250 kW tier" and a
  "PEC-registered installer" requirement. Do not add them unless a primary source is found.
- The news source link is stored in `data/tariff_data.json` for the team but is NOT shown to app users.

## 7. Decisions already made with the owner
- Household-first MVP; commercial/industrial is future scope.
- Keep the "sample data" wording on rates that are not yet verified (acceptance checklist requires it).
- `preview/index.html` is an offline fallback to show the look and flow only; it uses A-project sample values and carries a banner saying so.
  It is not loaded by the app.

## 8. Roadmap (in priority order)
1. ~~**Voice assistant**~~ **DONE in v17** (see section 8a).
2. **Business diagnostics** (from "Roshni-Guide-Final", `core/ke_diagnostics.py`): maximum-demand floor, power-factor exposure, time-of-use.
   Add `commercial/business_diagnostics.py`, constants in tariff JSON with schema, messages in both catalogs, tests; mark as sample until sourced.
3. ~~**Visual polish**~~ **DONE in v18** (see section 8b).

## 8a. Voice assistant: what was built and the defaults chosen
Chosen by the assistant while building (the owner had not answered the open questions): change any of them freely.
- One interpreter driven by `core.questions.Question`; shared answer rules live in `core.answers.build_changes` (taps and voice use the same function).
- Plain code first (digits incl. Urdu digits, yes/no words); the model (`GROQ_MODEL`, not Llama) only handles number words and free-form choices. Every result is validated; failures become friendly messages.
- Whisper model: `whisper-large-v3-turbo` (`GROQ_STT_MODEL` overrides). Language is auto-detected.
- Roman Urdu speech: default = gTTS English voice with the Indian accent (`co.in`); `VOICE_URDU_TTS=script` converts to Urdu script via the model and uses the Urdu voice. NOT yet judged by ear.
- Limits: 20 calls/min per service (separate limiters), 15 spoken answers and 30 read-alouds per visitor.
- Consent: the privacy line only (no tick box); recording requires an explicit tap plus the browser's mic prompt.
- gTTS failure: read-aloud shows a short "audio not available" note; text stays on screen; tapping is unaffected.
- A spoken answer is written to `quiz_answers` immediately (taps are saved on Continue), so it can change the question list at once (e.g. "commercial" shortens the wizard).
- Not built: voice for the appliance picker, follow-up Q&A by voice, voice for business questions (those need roadmap item 2).

## 8b. Visual polish: what was ported from Roshni-Guide-Final ("A") and what was left out
Rebuilt in B's style (not copied): each piece takes its wording from the catalogs and its numbers from B's constants.
- **Stage rail**: four milestone chips (Connection / Solar / Usage / Backup) under the progress bar. Each `Question` has a `stage` (data in `core/questions.py`, `STAGES`); a test keeps stages from going backwards.
- **Live visuals under a question** (`ui/wizard.py::_render_live_visual`): slab gauge (units vs `PROTECTED_MAX_UNITS`) on the units and 6-month questions; net-metering cutoff timeline (`NET_BILLING_CUTOFF_ISO`, highlights the side of the user's `solar_approval_date`, "on or before" = legacy, same as the quiz) on the solar question; outage battery meter on the outage question (its "high" tier is the engine's `LONG_OUTAGE_HOURS`; the amber tier at 1 hour is a display choice in `visuals.py`, not a rule).
- **Results**: the three net-billing figures are KPI cards; engine warnings are amber info cards. Trust badges still use `st.metric` (the smoke test counts them).
- **CSS**: only the used pieces were added to `ui/theme.css`, mapped to B's tokens, with phone rules and the existing reduced-motion rule.
- **Left out on purpose**: A's time-of-use clock, fixed-floor preview, power-factor gauge and business KPI cards (they belong to roadmap item 2, business diagnostics), A's hero, tariff constants and hard-coded English wording.
- Cutoff timeline wording says the rule is "reported, not checked by us against the official text" (matches section 6).
- Roman Urdu for the new `viz.*`, `stage.*`, `kpi.sub.*` keys was drafted by an AI assistant: include in the native-speaker review.
- Not run in the build sandbox: `streamlit run` and AppTest (no Streamlit installed there). The HTML was checked by rendering the real builders with the real `theme.css` in Chromium at 900 px and 390 px (no horizontal scroll). Look at the live app once on a phone.

## 9. Open items before any public launch
- Replace sample buyback, legacy credit and equipment prices with sourced, dated figures; collect at least 3 supplier quotes.
- Check net-billing facts against the NEPRA gazette text and KE's portal.
- Verify unprotected and lifeline tiers against a 2026 bill.
- Have a native speaker proofread `i18n/ur.py` (`python scripts/export_translations.py > translations.csv`).
- Test voice with a real microphone on a phone (English, Urdu, Roman Urdu; Android Chrome and iPhone Safari): never tested with real audio. Compare `VOICE_URDU_TTS` english vs script by ear.
- Confirm the Whisper model name still exists on Groq (`console.groq.com/docs/speech-to-text`); gTTS can be blocked on Streamlit Cloud.
- Confirm `streamlit==1.68.0` installs on Streamlit Cloud.

## 10. Known caveats
- Roman Urdu text was drafted by an AI assistant.
- Savings use an average effective rate; slab tariffs often make the true avoided rate higher, so estimates are conservative.
- Battery sizing assumes selected essentials run for the whole outage (conservative).
- Version history before v14 was done in separate chats; if behaviour looks surprising, trust the tests and `README.md`.

## 11. How to run
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
streamlit run app.py
python -m pytest
```

## 12. Prompt to give the next AI
```
I'm continuing a Streamlit project (Karachi Roshni Guide). The zip and HANDOFF.md are attached.
Read HANDOFF.md, README.md and CONTRIBUTING.md first. Follow the existing structure and rules,
do not rewrite working modules, run `python -m pytest` before and after each change, and add tests.
Do not invent tariff, price or regulation figures; mark anything unsourced as sample data.
Task: <ONE specific task from the roadmap>.
Before writing code, give a 5-bullet plan and list anything unclear.
```
