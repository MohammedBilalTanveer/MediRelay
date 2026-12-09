# MediRelay Sentinel — Synthetic Seed Data Specification (v1.1, updated 2026-12-10)

Implemented by `backend/scripts/seed_demo_data.py`. Every name, place and number is **fictional**.

## 1. Determinism
- Anchor: business date `D = APP_BUSINESS_DATE` when configured; otherwise the application's current UTC date. `.env.example` sets `APP_BUSINESS_DATE=2026-12-07` for deterministic local demo data. All dates are offsets from D (`D-90 … D+180`).
- Random noise (consumption only) uses `random.Random(20261207)`; iteration order is sorted by facility code, then medicine code, then date.
- The CLI requires `APP_DATA_MODE=synthetic` and `APP_MODE=demo`. By default it replaces the synthetic demo tables in one transaction. With `--if-empty`, it seeds only when the facilities table is empty; if facilities already exist, it leaves the database unchanged. The CLI does not accept `--allow-production` (DECISIONS D-073).
- After seeding, `validate_seed()` asserts: on_hand = Σ movements per batch (I2); reserved = Σ active reservations (T8); no negative quantities; one consumption row per pair/date; every scenario below exists.
- Exact quantities are final in `backend/app/seed/scenarios.py` (worked numbers in its docstring). Forecast outcomes are pinned by `tests/integration/test_seed_scenarios.py` (M2); expiry, redistribution, procurement and simulation outcomes are pinned when those engines land (M5, M6, M9). The **outcome column below is the contract**; quantities shown here are indicative.

## 2. Reference data

**Facilities (7, fictional "Northvale" region, synthetic coordinates)**

| Code | Name | Type | Status | Cold chain |
|---|---|---|---|---|
| NV-RH01 | Northvale Regional Hospital | regional_hospital | active | yes |
| NV-DH02 | Eastbrook District Hospital | district_hospital | active | yes |
| NV-DH03 | Westmere District Hospital | district_hospital | active | yes |
| NV-CHC04 | Riverside Community Health Centre | community_health_centre | active | yes |
| NV-CHC05 | Hillcrest Community Health Centre | community_health_centre | active | **no** |
| NV-PHC06 | Lakeside Primary Clinic | primary_clinic | **temporarily_closed** | yes (D-035) |
| NV-CMS07 | Northvale Central Medical Store | central_store | active | yes |

## 2a. Additional regions (D-060)

Two more fictional regions, generic stock unless listed in §3 (S11–S14). Codes sort after `NV-`, so
every Northvale row (IDs, batch numbers, random draws) is byte-identical to the 7-facility seed.

| Region | Code | Name | Type | Cold chain |
|---|---|---|---|---|
| Southmoor (synthetic) | SM-RH01 | Southmoor General Hospital | regional_hospital | yes |
| Southmoor (synthetic) | SM-DH02 | Harrowgate District Hospital | district_hospital | yes |
| Southmoor (synthetic) | SM-CHC03 | Millbrook Community Health Centre | community_health_centre | yes |
| Southmoor (synthetic) | SM-PHC04 | Fernhill Primary Clinic | primary_clinic | **no** |
| Tidewater (synthetic) | TW-CHC02 | Saltmarsh Community Health Centre | community_health_centre | yes |
| Tidewater (synthetic) | TW-CHC03 | Gullhaven Community Health Centre | community_health_centre | **no** |
| Tidewater (synthetic) | TW-CMS04 | Tidewater Medical Store | central_store | yes |
| Tidewater (synthetic) | TW-DH01 | Kingsport District Hospital | district_hospital | yes |

Routes: complete within each region (12 + 12) plus three inter-region trunk links
(NV-CMS07↔SM-RH01, NV-CMS07↔TW-CMS04, NV-DH02↔TW-DH01) → **72** routes in total. Facilities with no
direct route to a recipient appear as rejected donors (`NO_TRANSPORT_ROUTE`).

Scenarios: S11 SM-CHC03 × AMX critical (donor SM-RH01 feasible, SM-DH02 protected) · S12 TW-CHC02
× PCM critical (donors TW-CMS04, TW-DH01) · S13 SM-DH02 × ORS critical · S14 TW-DH01 × OXY critical,
TW-CMS04 holds 300 OXY expiring D+35. Two extra demand anomalies (SM-RH01 × PCM, TW-CMS04 × IBU).
Resulting totals: 15 facilities, 271 forecast pairs, 15 critical, 4 high, 5 medium.

**Medicines (20)** — each row is one canonical presentation (M1):
AMX-500-CAP amoxicillin 500 mg capsule · AMX-250-SUS amoxicillin 250 mg/5 mL suspension (bottle) · PCM-500-TAB paracetamol 500 mg tablet · PCM-120-SYR paracetamol 120 mg/5 mL syrup (bottle) · MET-500-TAB metformin 500 mg tablet · AML-5-TAB amlodipine 5 mg tablet · ENA-5-TAB enalapril 5 mg tablet · ORS-SACH oral rehydration salts sachet · ZNC-20-DTB zinc 20 mg dispersible tablet · INS-HUM-100 human insulin 100 IU/mL vial (**cold chain**) · OXY-10-INJ oxytocin 10 IU/mL ampoule (**cold chain**) · CRO-1G-INJ ceftriaxone 1 g vial · SAL-100-INH salbutamol 100 mcg inhaler · ALU-20-120 artemether/lumefantrine 20/120 mg tablet · FEF-TAB ferrous sulfate + folic acid tablet · MGS-500-INJ magnesium sulfate 500 mg/mL ampoule · RL-500-INF Ringer's lactate 500 mL bag · OMP-20-CAP omeprazole 20 mg capsule · GEN-40-INJ gentamicin 40 mg/mL ampoule · IBU-400-TAB ibuprofen 400 mg tablet.

**Suppliers (4):** SUP-A Northvale Pharma Distributors (lead ~14 d) · SUP-B Meridian Medical Supplies (~21 d) · SUP-C Coldline Biologicals (cold chain, ~10 d, pack 10, MOQ 50) · SUP-D Harbor Generics (**inactive**).

**Routes:** directed routes between all 7 facilities (42), 1–3 transit days from synthetic `distance_km`, cold-chain capable except routes touching NV-CHC05; **NV-DH02 → NV-CHC05** is `unavailable` (D-035).

**Seeded attribution (D-044 historical context):** seeded history continues to use `actor_type=seed`
with the label `Seed history — simulated`; the loader's own audit row uses `actor_type=system`
(`System`); seeded transfers have `created_source=seed`. These static labels identify synthetic
seed history, not authenticated user actions. D-070 separately requires authenticated access to
operational routes and APIs.

**Consumption:** 90 days (`D-90 … D-1`) per seeded pair; base daily rate × deterministic ±15 % noise, integers ≥ 0; specific pairs override this (below).

## 3. Mandatory demo scenarios (plan §14.2) → seeded state → expected outcome

| # | Scenario | Seeded state (indicative) | Expected outcome (pinned by tests) |
|---|---|---|---|
| 1 | Critical shortage with eligible donor | NV-CHC04 × AMX-500-CAP: ~150 usable, ADC ~60. NV-DH02 holds ~4 000, ADC ~90, route 1 day. | CHC04 `critical`; DH02 `feasible`, `is_preventive=true`, quantity ≤ DH02 surplus. |
| 2 | Protected reserve blocks full transfer | NV-CHC05 × PCM-500-TAB gap ~2 800. NV-DH03 ~2 000 usable / protected ~1 470. NV-RH01 ~3 000 usable / protected > usable. | DH03 `feasible` + `PARTIAL_COVERAGE`; RH01 `rejected` `DONOR_PROTECTED_STOCK_BREACH`. |
| 3 | Near-expiry batch another facility can use | NV-RH01 × OXY-10-INJ batch expiring ~D+28 with projected residual; NV-DH02 low on oxytocin. | RH01 batch expiry `high`; recipient-options lists DH02 `feasible`, NV-CHC05 `STORAGE_REQUIREMENT_UNSUPPORTED`. |
| 4 | Batch expires before transport + buffer | NV-DH03 × MET-500-TAB only batch expires ~D+6; recipient NV-DH02. | DH03 `rejected` `BATCH_EXPIRES_BEFORE_ARRIVAL`. |
| 5 | Supplier delay changes risk | NV-DH02 × MET-500-TAB ~300 usable, ADC ~50, confirmed SUP-A shipment ~1 500 at ~D+4; one other shipment already `delayed`. | Baseline not critical; `supplier_delay` scenario (+20 d) → `critical`, procurement/redistribution recomputed. |
| 6 | No feasible donor → procurement only | NV-DH03 × INS-HUM-100 ~20 usable, ADC ~6. Holders: RH01 (protected), PHC06 (closed), CMS07 (stock fully reserved by an approved transfer). | All donors rejected (`DONOR_PROTECTED_STOCK_BREACH`, `DONOR_CLOSED_OR_INACTIVE`, `STOCK_ALREADY_RESERVED`); strategy D recommended; SUP-C pack/MOQ rounding shown. |
| 7 | Multiple donors | NV-RH01 × CRO-1G-INJ gap ~1 100; DH02, CHC04, CMS07 each with partial surplus. | Plan A partial; Plan B covers more; B totals ≤ each donor surplus. |
| 8 | Recall | NV-DH02 × SAL-100-INH one batch `recalled`; E2E recalls NV-CMS07 × AMX-500-CAP batch live. | Recalled batches excluded from usable, expiry projection and candidates. |
| 9 | Missing / zero history | NV-CHC05 × ZNC-20-DTB: 3 observed days in 30. NV-CHC04 × ENA-5-TAB: 30 observed zero days. NV-RH01 × AML-5-TAB: 4 imputed days. | ZNC `unknown`/`insufficient`; ENA `low` + `ZERO_OBSERVED_DEMAND`, cover null; AML `IMPUTED_DAYS_EXCLUDED`. |
| 10 | Competing proposals for the same stock | NV-CMS07 × ALU-20-120 batch with ~600 available; two `proposed` transfers of ~400 each (to CHC04 and CHC05). | First approval succeeds; second → 409 `REVALIDATION_FAILED`; reserved ≤ on_hand. |

**Additional coverage seeded:** expired-but-on-hand batch (NV-CHC04 × ORS-SACH, expired D-3) · quarantined batch (NV-RH01 × RL-500-INF) · overdue confirmed shipment (NV-CHC05 × PCM-500-TAB, D-2 → `INBOUND_OVERDUE`) · `planned` shipment (not counted) · no supplier lead time (NV-CHC05 × MGS-500-INJ → `LEAD_TIME_UNKNOWN`) · AMX-250-SUS stocked at NV-DH02 (never offered for AMX-500-CAP needs) · history: 2 `received_simulated`, 1 `rejected`, 1 `approved` (reservation + conditional inbound), 1 `dispatched_simulated` (in-transit inbound to NV-CHC04 × PCM-500-TAB), all with matching movements and audit rows.

## Version history

- **v1.1 (2026-12-10):** Reconciled the documented date anchor and CLI safety conditions with
  current configuration and `seed_demo_data.py`; see DECISIONS D-073. Seed scenarios and expected
  domain outcomes are unchanged.

## 4. Demand anomalies (D-052)

Four generic pairs carry one deliberate spike and one drop each (`app/seed/scenarios.py::DEMAND_ANOMALIES`):
the noisy quantity of the drop day is moved onto the spike day and the drop day becomes `0`.
Both days lie in days-ago 8–30, so the 7-, 30- and 90-day window totals — and every forecast,
risk level and pinned outcome above — are unchanged. Expected `/api/v1/anomalies` result: exactly
these 8 rows (4 `DEMAND_SPIKE`, 4 `DEMAND_DROP`).

| Facility | Medicine | Spike (days ago) | Drop (days ago) |
|---|---|---|---|
| NV-RH01 | ORS-SACH | 12 | 19 |
| NV-DH03 | AMX-500-CAP | 9 | 23 |
| NV-DH02 | IBU-400-TAB | 15 | 26 |
| NV-CMS07 | FEF-TAB | 20 | 10 |
