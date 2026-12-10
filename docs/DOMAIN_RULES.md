# MediRelay Sentinel — Domain Rules (FROZEN v1.0, 2026-12-07)

**Status:** Frozen. Change only through an entry in `docs/DECISIONS.md` approved by the lead.
**Applies to:** backend algorithms/services, API, UI display, AI tools, scenario engine, tests, seed data.
**Derived from:** `docs/IMPLEMENTATION_PLAN.md` sections 0, 6, 7, 8 and 12. Where this file is more specific, this file wins.

**Authentication scope:** D-044 is historical. Under D-070, operational access in both synthetic
and live data modes requires an active server-side session and backend permission/scope checks.
Authentication mechanics are specified in `docs/API_CONTRACT.md` and do not change the calculation
rules below.

Rule IDs (e.g. `Q4`, `R2`) are referenced by tests and code comments.

---

## 0. Conventions

| ID | Rule |
|---|---|
| C1 | Quantities are **integers** in the medicine's `base_unit` (tablet, capsule, vial, sachet, mL bottle, inhaler…). Never floats. |
| C2 | Demand rates (ADC) are Python `Decimal`, unrounded internally. Serialized to JSON as numbers rounded to 2 dp. |
| C3 | Rounding is conservative: **ceil** for requirements, protection, targets, gaps, unmet demand, expiry loss used as a deduction; **floor** for capacities, absorbable units, residual-expiring units, transferable units. `days_of_cover` is display-only, rounded to 1 dp (half-up). |
| C4 | The business date `as_of` comes from one injected `Clock` (`app/core/clock.py`). Services and algorithms never call `date.today()` / `datetime.now()`. Demo/test mode uses the fixed `APP_BUSINESS_DATE`. |
| C5 | Timestamps are UTC `timestamptz`. Expiry, consumption, arrival and business dates are `date`. |
| C6 | Inbound arriving on date *d* is available from the **start** of *d*. Consumption for *d* happens during *d*. |
| C7 | The word "stock" is never used alone in code, schema or API field names. Use the Q-terms below. |
| C8 | **Units are never summed across different medicines.** Cross-medicine KPIs are counts (pairs, batches, facilities), not unit totals. |
| C9 | Every analytics result carries the explainability envelope (§17). |

## 1. Canonical enums

Mirrored exactly in DB check constraints, Pydantic enums and `frontend/src/types/api.ts`.

| Enum | Values |
|---|---|
| `actor_type` | `demo_operator`, `system`, `seed` |
| `created_source` | `demo_ui`, `assistant_read_only`, `seed` |
| `facility_type` | `regional_hospital`, `district_hospital`, `community_health_centre`, `primary_clinic`, `central_store` |
| `facility_status` | `active`, `temporarily_closed`, `inactive` |
| `storage_requirement` | `room_temperature`, `cold_chain` |
| `batch_status` | `available`, `quarantined`, `recalled`, `damaged`, `blocked` |
| `consumption_data_status` | `observed`, `imputed`, `missing` |
| `supplier_status` | `active`, `inactive` |
| `shipment_status` | `planned`, `confirmed`, `delayed`, `received`, `cancelled` |
| `route_status` | `available`, `unavailable` |
| `reservation_status` | `active`, `released`, `consumed` |
| `transfer_status` | `draft`, `proposed`, `approved`, `rejected`, `cancelled`, `dispatched_simulated`, `received_simulated` |
| `procurement_status` | `proposed`, `approved`, `rejected`, `cancelled`, `ordered_simulated`, `received_simulated` |
| `movement_type` | `opening_balance`, `consumption`, `transfer_dispatch`, `transfer_receipt`, `procurement_receipt`, `stock_correction`, `expiry_write_off` |
| `stockout_risk_level` | `critical`, `high`, `medium`, `low`, `unknown` |
| `data_quality_status` | `sufficient`, `limited`, `insufficient` |
| `expiry_assessment_status` | `assessed`, `expired`, `blocked`, `expiry_unknown`, `demand_unknown` |
| `expiry_risk_level` | `high`, `medium`, `low` |
| `expiry_recommended_action` | `keep_segregated`, `write_off`, `verify_expiry_date`, `review_demand_data`, `find_recipient`, `prepare_write_off`, `continue_fefo_use` (E7, D-087) |
| `candidate_status` | `feasible`, `rejected` |
| `procurement_recommendation_status` | `order_recommended`, `no_order_needed`, `not_computable` |
| `scenario_event_type` | `demand_surge`, `supplier_delay`, `facility_outage`, `batch_recall`, `route_disruption` |
| `strategy_code` | `A_SINGLE_DONOR`, `B_MULTI_DONOR`, `C_TRANSFER_PLUS_PROCUREMENT`, `D_PROCUREMENT_ONLY` |

## 2. Medicine identity

| ID | Rule |
|---|---|
| M1 | Matching is by identical `medicine_id` only. One medicine record = one canonical product + presentation (active ingredient, strength, dosage form, route, base unit). |
| M2 | No cross-record equivalence is ever inferred. Same ingredient with a different strength/form/route is a different medicine. No dosage, substitution or clinical-equivalence advice. |
| M3 | A batch or proposal item whose `medicine_id` differs from the proposal's `medicine_id` fails with `MEDICINE_PRESENTATION_MISMATCH`. |
| M4 | A medicine missing `strength`, `dosage_form`, `route` or `base_unit` is `presentation_verified = false` and is excluded from redistribution with `DATA_INSUFFICIENT`. (Seed catalogue columns are NOT NULL; rule protects future imports.) |

## 3. Batch eligibility

| ID | Rule |
|---|---|
| B1 | A batch is **expired on date d** iff `expires_on <= d`. The expiry date itself is unusable (conservative). |
| B2 | A batch is **usable on d** iff `status = available` AND `expires_on` is known AND `expires_on > d`. |
| B3 | Batch **available units** = `on_hand_quantity - reserved_quantity` (DB check: `0 <= reserved_quantity <= on_hand_quantity`). |
| B4 | A batch is **transfer-eligible** for arrival date `A` iff: usable on `as_of`; available units > 0; `expires_on > A + receiving_buffer_days`; and if the medicine is `cold_chain`, the route is `cold_chain_capable` and the recipient `has_cold_chain_storage`. |
| B5 | `quarantined`, `recalled`, `damaged`, `blocked` batches are excluded from usable quantity, projections, transfers and procurement credit **immediately** on status change. |
| B6 | Missing expiry (possible only in algorithm inputs, e.g. inbound without batch data) → never transfer-eligible; reason `EXPIRY_DATE_MISSING`. `inventory_batches.expires_on` is NOT NULL. |

## 4. Quantity definitions (facility *f*, medicine *m*, date *D*)

| ID | Term | Definition |
|---|---|---|
| Q1 | `on_hand_total` | Σ `on_hand_quantity` over all batches, any status. |
| Q2 | `usable_quantity` | Σ `on_hand_quantity` over batches usable on D (B2). |
| Q3 | `reserved_quantity` | Σ `reserved_quantity` over usable batches (outgoing commitments of approved transfers). |
| Q4 | `usable_available_quantity` | `usable_quantity - reserved_quantity`. **The single convention used by dashboard, forecast, expiry, redistribution and procurement.** |
| Q5 | `blocked_quantity` / `expired_quantity` | Σ on-hand of blocked-status batches / of `available` batches expired on D. |
| Q6 | `protected_quantity` | `ceil(adjusted_adc × (replenishment_lead_time_days + safety_buffer_days))`. Computed from demand only; **independent of reservations**. Lead time per L1; unknown → `unknown_lead_time_days` + warning `LEAD_TIME_UNKNOWN`. |
| Q7 | `available_to_transfer` (donor surplus) | `max(0, usable_available_quantity - protected_quantity)`, further limited by R4.10. Reservations are subtracted exactly once (inside Q4). Donor inbound is **not** counted. |
| Q8 | `in_transit_inbound` | Σ items of transfers in `dispatched_simulated` to *f*. |
| Q9 | **qualifying (confirmed) inbound** | Supplier shipments with status `confirmed` or `delayed` (a delayed shipment is confirmed but rescheduled; its current `expected_arrival_date` is used) with `expected_arrival_date >= D`, plus in-transit transfers (Q8) at their `expected_arrival_date`. |
| Q10 | `conditional_inbound` | Transfers in `approved` (not dispatched) to *f*. **Never** counted in baseline calculations; shown separately. |
| Q11 | proposed inbound | `draft`/`proposed` transfers, `planned` shipments, unordered procurement proposals. **Never** counted. |
| Q12 | overdue inbound | `confirmed`/`delayed` shipment with `expected_arrival_date < D` → not counted; warning `INBOUND_OVERDUE`. |

## 5. Demand baseline (`forecast-baseline-1.0.0`)

| ID | Rule |
|---|---|
| F1 | Window `W_N` = the N calendar days `[D-N, D-1]` (ends yesterday; `as_of` day excluded as incomplete). |
| F2 | Each date in a window is **observed** (record with `data_status=observed`), **imputed** (`data_status=imputed`) or **missing** (no record, or `data_status=missing`). Missing is never zero. |
| F3 | Only observed days feed ADC (`use_imputed_in_adc = false`). Imputed days are reported with warning `IMPUTED_DAYS_EXCLUDED`. |
| F4 | DB enforces one record per (facility, medicine, date). If an algorithm input still contains duplicates for a date, that date is treated as missing + warning `DUPLICATE_OBSERVATIONS_EXCLUDED`. Negative quantity → `ValueError` (schemas reject it earlier). |
| F5 | `adc_N = Σ observed quantity in W_N / observed_days_N`, defined only if `observed_days_N >= min_observed_days_N` (7→5, 30→20, 90→60). `adc_90` is context only. |
| F6 | `adjusted_adc`: both `adc_30` and `adc_7` defined → `w30·adc_30 + w7·adc_7` (0.7/0.3), method `weighted_30_7`; only `adc_30` → `adc_30`, method `adc_30_only`, warning `SHORT_WINDOW_INSUFFICIENT`; only `adc_7` → `adc_7`, method `adc_7_only`, warning `MEDIUM_WINDOW_INSUFFICIENT`; neither → **undefined**, reasons `INSUFFICIENT_DEMAND_HISTORY`, `NO_VALID_POSITIVE_DEMAND_BASELINE`. Defined and `= 0` → reasons `ZERO_OBSERVED_DEMAND`, `NO_VALID_POSITIVE_DEMAND_BASELINE`. |
| F7 | `completeness_N = observed_days_N / N`. `data_quality_status`: **sufficient** = method `weighted_30_7` and `completeness_30 >= 0.9`; **limited** = adjusted_adc defined otherwise; **insufficient** = undefined. No probability or confidence percentage is ever reported. |
| F8 | Forecast daily demand for every projected day = `adjusted_adc` (flat baseline). Scenario `demand_surge` multiplies it. |

## 6. Inventory projection (`projection-1.0.0`) — the single engine

Used by forecast, expiry, redistribution, procurement, strategies and scenarios. Pure function.

**Inputs:** `as_of` D, horizon H days, lots (usable batches: `lot_key`, `units = on_hand - reserved`, `expires_on`), inbound events (`date`, `units`, `expires_on | null`, source), daily demand rate `r >= 0`.

**For each day d = D … D+H-1, in this order:**
1. **Arrivals:** inbound arriving on d becomes a new lot. Inbound with unknown expiry is a lot treated as non-expiring within the horizon, consumed **last**, and never transfer-eligible.
2. **Expiry:** every lot with `expires_on <= d` is removed; its remaining units are recorded as expiry residual `(lot, d, units)`.
3. **Consumption:** consume `r` from lots in FEFO order (earliest `expires_on` first; ties by `lot_key`; unknown expiry last). The unconsumed part of `r` is `unmet_d`.

**Outputs:** per-day `{date, opening_available, arrivals, expired, consumed, unmet, closing_available}`; per-lot `consumed` and `residual`; `stockout_date` = first d with `unmet_d > 0` (null if none); `total_unmet`; `total_expired_residual`.

| ID | Rule |
|---|---|
| P1 | Lots hold `Decimal` internally. Reported residual units → floor; unmet totals → ceil. |
| P2 | Expiry is applied before consumption (B1). |
| P3 | If `r` is undefined the projection is not run; callers return their documented unknown status. |
| P4 | Demand is never subtracted from each batch independently (no double counting); FEFO consumption is the only allocation of demand to lots. |

## 7. Stockout forecast (`forecast-baseline-1.0.0`)

| ID | Rule |
|---|---|
| S1 | `days_of_cover = usable_available_quantity / adjusted_adc` if `adjusted_adc > 0`, else `null` with F6 reasons. Headline metric only (excludes inbound and expiry). |
| S2 | `projected_stockout_date` = projection `stockout_date` over `effective_horizon_days = max(horizon_days, lead_time_for_risk + safety_buffer_days)` including Q9 inbound and expiry. `days_until_stockout = stockout_date - D`. Null if none, or if adc undefined/zero. |
| S3 | `lead_time_for_risk` = L1 lead time; unknown → `unknown_lead_time_days` + warning `LEAD_TIME_UNKNOWN`. |
| S4 | `reorder_point = ceil(adjusted_adc × (lead_time_for_risk + safety_buffer_days))` (informational). |
| S5 | **Risk classification, first match wins:** **unknown** — adjusted_adc undefined (`INSUFFICIENT_DEMAND_HISTORY`; add `ZERO_USABLE_STOCK` if Q4 = 0). **critical** — `days_until_stockout <= critical_window_days` (`STOCKOUT_WITHIN_CRITICAL_WINDOW`) or `days_until_stockout < lead_time_for_risk` (`STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE`). **high** — `days_until_stockout <= lead_time_for_risk + safety_buffer_days` (`STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER`). **medium** — stockout projected within the effective horizon (`STOCKOUT_WITHIN_HORIZON`) or `usable_available_quantity < reorder_point` (`BELOW_REORDER_POINT`). **low** — otherwise (`NO_STOCKOUT_WITHIN_HORIZON`, plus `ZERO_OBSERVED_DEMAND` when applicable). |
| S6 | Severity order for sorting: critical > high > medium > unknown > low; then `days_until_stockout` ascending (nulls last); then facility code, medicine code. |

## 8. Supplier option selection

| ID | Rule |
|---|---|
| L1 | Primary supplier option for (*f*, *m*) on D: `supplier_lead_times` rows for that facility + medicine whose supplier is `active` and `effective_from <= D <= effective_to (or null)`. Choose minimum `lead_time_days`; tie → supplier code ascending. None → lead time unknown. |

## 9. Expiry intelligence (`fefo-projection-1.0.0`)

| ID | Rule |
|---|---|
| E1 | Projection (§6) runs for `window_days + 1` days so expiries on the last day are captured. `window_days ∈ {7, 30, 60, 90}`, default 90. Listed batches: those with `expires_on <= D + window_days` (plus already-expired and blocked batches with on-hand > 0). |
| E2 | Per batch: `on_hand`, `reserved`, `available`, `expires_on`, `days_to_expiry`, `projected_consumed_before_expiry` (floor), `projected_residual_at_expiry` (floor), `assessment_status`, `risk_level`, reason codes. |
| E3 | `assessment_status`: **expired** — `expires_on <= D`, residual = on-hand, `BATCH_EXPIRED`, write-off candidate; **blocked** — non-available status, `BATCH_RECALLED` / `BATCH_QUARANTINED` / `BATCH_DAMAGED` / `BATCH_BLOCKED`, excluded from projection; **expiry_unknown** — `EXPIRY_DATE_MISSING`; **demand_unknown** — adc undefined, residual null, `INSUFFICIENT_DEMAND_HISTORY`; **assessed** — otherwise. |
| E4 | `risk_level` (assessed only): **high** = residual > 0 and `days_to_expiry <= expiry_high_risk_days` (30); **medium** = residual > 0 and later; **low** = residual = 0. Reasons `PROJECTED_RESIDUAL_AT_EXPIRY` / `NO_PROJECTED_RESIDUAL`. Zero demand with sufficient history is a valid projection (residual = available). |
| E5 | Reserved units are excluded from the projection (they leave via an approved transfer) and are not expiry exposure at this facility. |
| E6 | Expiry risk is the projected residual, never "expires within N days" alone. |
| E7 | `recommended_action` (advice only; nothing is executed or reserved): **blocked** → `keep_segregated`; **expired** → `write_off`; **expiry_unknown** → `verify_expiry_date`; **demand_unknown** → `review_demand_data`; **assessed** with residual 0 → `continue_fefo_use`; assessed with residual > 0 → `prepare_write_off` when `days_to_expiry <= dispatch_handling_days + receiving_buffer_days` (no recipient can accept it even over a zero-day route, B4/R4.7), else `find_recipient` (search with R8). Local FEFO use continues in every assessed case. (D-087) |

## 10. Redistribution (`redistribution-1.0.0`)

Request: `recipient_facility_id`, `medicine_id`, `horizon_days` H (7–90, default 30).

| ID | Rule |
|---|---|
| R1 | Recipient baseline projection (§6) over H with recipient usable lots and Q9 inbound → `recipient_stockout_date`. |
| R2 | `recipient_gap = ceil(total_unmet over [D, D+H))`. This is the plan formula `max(0, target - usable - confirmed_inbound_before_need)` with `target = H days of demand`, refined to respect inbound timing and expiry losses. adc undefined → no candidates, `DATA_INSUFFICIENT`. Gap 0 → no candidates, `NO_RECIPIENT_GAP`. |
| R3 | Donor universe: every facility ≠ recipient holding ≥ 1 batch of `medicine_id` in any status (so blocked/closed donors appear as rejected with reasons). |
| R4 | **Per-donor checks** (all failing codes are listed; any failure → `rejected`): **1** donor `active` else `DONOR_CLOSED_OR_INACTIVE`. **2** route donor→recipient exists else `NO_TRANSPORT_ROUTE`; route `available` else `TRANSPORT_ROUTE_UNAVAILABLE`. **3** donor adjusted_adc defined else `DATA_INSUFFICIENT`. **4** cold-chain medicine needs `route.cold_chain_capable` and `recipient.has_cold_chain_storage` else `STORAGE_REQUIREMENT_UNSUPPORTED`. **5** `estimated_arrival_date A = D + dispatch_handling_days + route.transit_days`. **6** donor surplus (Q7) = 0 → `DONOR_PROTECTED_STOCK_BREACH`. **7** no B4-eligible batch → `STOCK_ALREADY_RESERVED` if all usable batches are fully reserved, `BATCH_EXPIRES_BEFORE_ARRIVAL` if all expire before `A + receiving_buffer_days`, else `NO_ELIGIBLE_BATCH`. **8** `addressable_gap = ceil(Σ unmet_d for A <= d < D+H)`; `A >= D+H` → `TRANSPORT_EXCEEDS_SHORTAGE_WINDOW`. **9** Allocation over eligible batches in FEFO order: `absorbable_b = floor(units of b the recipient would consume in [A, expires_on_b - receiving_buffer_days))` from the recipient projection including lots already allocated in this candidate; `take_b = min(remaining_need, available_b, absorbable_b, remaining_surplus)`. All `absorbable_b = 0` → `RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY`. **10** Donor post-transfer safety: the donor projection over `donor_lead_time + safety_buffer_days` days with the allocation removed must not have more unmet demand than the donor baseline over the same window; otherwise the quantity is reduced to the largest integer q whose FEFO allocation capped at q passes (monotonic → binary search). q = 0 → `DONOR_PROTECTED_STOCK_BREACH`. **11** q = 0 for any other reason → `INSUFFICIENT_TRANSFERABLE_QUANTITY`. |
| R5 | Feasible candidate (q > 0): `PARTIAL_COVERAGE` if q < addressable_gap. `is_preventive = recipient_stockout_date is null OR A <= recipient_stockout_date`; non-preventive feasible candidates carry warning `TRANSPORT_EXCEEDS_SHORTAGE_WINDOW` and are never described as shortage-preventing. |
| R6 | Candidate fields: donor, route, transit days, arrival date, `is_preventive`, `transfer_quantity`, batch allocations, `donor_usable_available_before`, `donor_protected_quantity`, `donor_surplus`, `donor_usable_available_after`, `units_rescued_from_expiry` (donor baseline expiry residual − post-transfer residual), status, reason codes, warnings. Invariant: `donor_usable_available_after >= donor_protected_quantity`. |
| R7 | Ranking: feasible first — `is_preventive` desc, `transfer_quantity` desc, arrival asc, `units_rescued_from_expiry` desc, donor code asc. Rejected after, by donor code. |
| R8 | Recipient search for one at-risk batch (expiry page): evaluate each other facility as recipient with R1–R5 restricted to that single batch. |

## 11. Strategy comparison (`strategy-baseline-1.0.0`, P1 baseline)

| ID | Rule |
|---|---|
| ST1 | **A_SINGLE_DONOR** = top-ranked feasible candidate. **B_MULTI_DONOR** = greedy over ranked feasible candidates; each next donor is re-evaluated with the recipient projection including earlier allocations and the remaining gap; each donor used at most once. **C_TRANSFER_PLUS_PROCUREMENT** = B's transfers + procurement (§12) for the remainder, treating B's transfers as hypothetical inbound at their arrival dates. **D_PROCUREMENT_ONLY** = §12 baseline. |
| ST2 | Metrics per plan: `total_transfer_units`, `donors_used`, `latest_arrival_date`, `projected_unmet_units_after`, procurement raw/suggested quantity and arrival date (null if lead time unknown), `expiry_units_rescued`, `is_preventive`, reason codes. No cost metrics (no cost data exists). |
| ST3 | Recommended plan: lowest `projected_unmet_units_after`, then fewest procurement units, then fewest donors, then earliest `latest_arrival_date`. Solver label `deterministic_baseline` — never called "optimal". Multi-donor totals never exceed any donor's surplus or batch availability. |

## 12. Procurement (`procurement-1.0.0`)

| ID | Rule |
|---|---|
| PR1 | Lead time L from L1. Unknown → L = `unknown_lead_time_days` for quantity only, `estimated_arrival_date = null`, warning `LEAD_TIME_UNKNOWN`. |
| PR2 | `planning_horizon_days = L + review_period_days`. |
| PR3 | `forecast_demand = ceil(adjusted_adc × planning_horizon_days)`; `safety_stock = ceil(adjusted_adc × safety_buffer_days)`; `target_stock = forecast_demand + safety_stock`. |
| PR4 | `qualifying_inbound` = Q9 events with `D <= expected_arrival_date < D + planning_horizon_days`. |
| PR5 | `projected_expiry_loss = ceil(total expiry residual within the planning horizon)` from the §6 projection (stock that expires unused is not supply). |
| PR6 | `net_requirement = max(0, target_stock - usable_available_quantity - qualifying_inbound + projected_expiry_loss)`. |
| PR7 | `conditional_inbound` (Q10) is shown separately with `net_requirement_if_conditional_received = max(0, net_requirement - conditional_inbound)`. It never replaces the baseline. |
| PR8 | Rounding only with supplier data: `pack = pack_size or 1`, `moq = minimum_order_quantity or 0`; net 0 → suggested 0; else `suggested = ceil(max(net, moq) / pack) × pack` (`PACK_ROUNDING_APPLIED`, `MOQ_APPLIED` when they change the value). No supplier option → suggested = raw, supplier fields null, warning `SUPPLIER_PACK_DATA_UNAVAILABLE`. Raw and suggested are always both returned. |
| PR9 | `stockout_before_supplier_arrival` = S2 stockout date exists and `< D + L` (L known) → `PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT` (UI points to redistribution). |
| PR10 | adc undefined → `not_computable`, quantities null, `INSUFFICIENT_DEMAND_HISTORY`. Net > 0 → `order_recommended`; else `no_order_needed`. `estimated_arrival_date = D + L` assumes the order is placed on D. |

## 13. Transfer workflow

| ID | Rule |
|---|---|
| T1 | Transitions: create → `proposed` (P0 API never creates `draft`; value reserved). `proposed → approved | rejected | cancelled`; `approved → dispatched_simulated | cancelled`; `dispatched_simulated → received_simulated`. Terminal: `rejected`, `cancelled`, `received_simulated`. Anything else → 409 `INVALID_STATE_TRANSITION`, no side effects. Repeating a transition is rejected the same way (no double effects). |
| T2 | **Create** re-runs R4 for the named donor and batch items: batch belongs to donor, M3, B4, item ≤ batch available, Σ ≤ donor surplus (incl. R4.10), Σ ≤ recipient addressable gap, item ≤ absorbable. Failure → 422 `PROPOSAL_VALIDATION_FAILED` with reason codes. Creation does **not** reserve. Stores evidence snapshot, `decision_summary`, `algorithm_version`. Audit `TRANSFER_PROPOSED`. |
| T3 | **Simulated approve** (demo action, `APP_MODE=demo` else 403 `DEMO_ACTIONS_DISABLED`; D-044), one transaction: lock transfer row `FOR UPDATE`, status must be `proposed`; lock item batches `FOR UPDATE ORDER BY id`; re-run all T2 checks on current data → failure 409 `REVALIDATION_FAILED` (status unchanged); insert `stock_reservations` (`active`) per item and increment `batch.reserved_quantity`; set `approved`, `reviewed_by_label = "Demo Operator — simulated"`, `reviewed_at`; audit `TRANSFER_APPROVED` + `RESERVATION_CREATED`; commit. Lock wait > `lock_timeout_ms` → 409 `CONCURRENT_MODIFICATION` ("inventory changed; refresh and review again"). |
| T4 | **Simulated reject** (demo action): `proposed → rejected`, reason required (3–500 chars). No reservations exist. Audit `TRANSFER_REJECTED`. |
| T5 | **Cancel** (demo action): `proposed | approved → cancelled`, reason required; from `approved` release reservations (`released`, `released_at`, decrement `reserved_quantity`). Audit `TRANSFER_CANCELLED` (+ `RESERVATION_RELEASED`). |
| T6 | **Dispatch (simulated)** (demo action): `approved → dispatched_simulated`. Lock batches; each batch must still be `available` and not expired on D else 409 `REVALIDATION_FAILED`; reservation `active → consumed`; `on_hand -= qty`, `reserved -= qty`; movement `transfer_dispatch` (−qty); `dispatched_at`; `expected_arrival_date = D + route.transit_days`. Audit `TRANSFER_DISPATCHED_SIMULATED`. |
| T7 | **Receive (simulated)** (demo action): `dispatched_simulated → received_simulated`. Per item: if the recipient has a batch with the same (medicine, batch_number) it must have the same `expires_on` (else 409 `BATCH_IDENTITY_CONFLICT`) and `on_hand += qty`; else create a batch with the same batch number, expiry and manufacture date, `source_reference = proposal_code`. Movement `transfer_receipt` (+qty). Audit `TRANSFER_RECEIVED_SIMULATED`. Not date-gated (simulation). |
| T8 | Invariants: `0 <= reserved_quantity <= on_hand_quantity` (DB check); `batch.reserved_quantity = Σ active reservations` (tested); one active reservation per (transfer, batch) (partial unique index). |

## 14. Procurement workflow

| ID | Rule |
|---|---|
| PW1 | `proposed → approved | rejected | cancelled`; `approved → ordered_simulated | cancelled`; `ordered_simulated → received_simulated`. Other transitions → 409 `INVALID_STATE_TRANSITION`. |
| PW2 | Create (demo action, `created_source = demo_ui`): quantity ≥ 1; stores the engine recommendation + evidence; warning `QUANTITY_DIFFERS_FROM_RECOMMENDATION` if different. Audit `PROCUREMENT_PROPOSED`. |
| PW3 | Simulated approve/reject (demo action). Reject/cancel need a reason. |
| PW4 | Order (simulated demo action): requires a supplier with known lead time; creates an `incoming_shipments` row (`confirmed`, `expected_arrival_date = D + lead_time`, `reference_code = proposal_code`). From then on it is Q9 inbound. |
| PW5 | Receive (simulated demo action): body `{batch_number, expires_on > D, manufactured_on?}`; shipment → `received`; new batch; movement `procurement_receipt` (+qty). |
| PW6 | Every transition writes an audit record. |

## 15. Inventory ledger and batch status

| ID | Rule |
|---|---|
| I1 | Every change to `on_hand_quantity` writes an `inventory_movements` row (`batch_id`, `movement_type`, `quantity_delta`, `reference_type`, `reference_id`, `actor_user_id`, `business_date`, `created_at`). |
| I2 | Invariant: `batch.on_hand_quantity = Σ quantity_delta` of its movements. The seed writes `opening_balance` movements. |
| I3 | Reservations and status changes are not movements; they are audited (`RESERVATION_*`, `BATCH_STATUS_CHANGED`). |
| I4 | Batch status change (demo action) requires a reason. Returning a `recalled` batch to `available` is not allowed (409 `INVALID_STATE_TRANSITION`). |
| I5 | Audit logs are append-only through application code; no API edits or deletes them. |

## 16. Scenario simulation (`scenario-1.0.0`, P1)

| ID | Rule |
|---|---|
| SC1 | Build an immutable `NetworkSnapshot` (frozen dataclasses/tuples) from live data at D in a read-only transaction: facilities, routes, usable lots, Q9 inbound, demand rates per pair. |
| SC2 | 1–5 typed events applied to a **copy**: `demand_surge {facility_id, medicine_id, multiplier 1.1–5.0}`; `supplier_delay {shipment_id, delay_days 1–90}`; `facility_outage {facility_id}` (not a donor, its routes unavailable, its own demand continues); `batch_recall {batch_id}`; `route_disruption {route_id, mode: unavailable | delay, extra_days 1–30}`. No other types, no free-form code, no DB writes to live tables. |
| SC3 | The same §6–§12 engines run on baseline and scenario snapshots for every (facility, medicine) pair with batches or consumption, horizon 7–90 (default 30). |
| SC4 | Comparison: pair counts by risk level, newly critical/high pairs, total projected unmet units **per medicine**, expiry residual units per medicine, procurement requirement per medicine, per-facility risk deltas, and a recommended action for each changed pair. |
| SC5 | `scenario_runs` stores inputs, the compact snapshot JSON and its SHA-256, results, `algorithm_version`, `created_by`. |
| SC6 | Same live state + same D + same input → identical results (hash-equal). Live-table checksums are unchanged by a run (tested). |
| SC7 | Converting a scenario recommendation into a live proposal re-runs T2 against live data; scenario numbers are never copied as truth. |

## 17. Explainability envelope

Every analytics result includes: `as_of`, `algorithm_version`, `inputs` (values used), outputs, `policy` (thresholds used), `assumptions[]`, `warnings[{code, message}]`, `reason_codes[]`, `limitations[]`. Human-readable explanations are rendered by templates from these fields only — never free-generated numbers.

## 18. Reason code registry

| Group | Codes |
|---|---|
| Demand | `INSUFFICIENT_DEMAND_HISTORY`, `ZERO_OBSERVED_DEMAND`, `NO_VALID_POSITIVE_DEMAND_BASELINE`, `SHORT_WINDOW_INSUFFICIENT`, `MEDIUM_WINDOW_INSUFFICIENT`, `DUPLICATE_OBSERVATIONS_EXCLUDED`, `IMPUTED_DAYS_EXCLUDED` |
| Forecast | `STOCKOUT_WITHIN_CRITICAL_WINDOW`, `STOCKOUT_BEFORE_REPLENISHMENT_POSSIBLE`, `STOCKOUT_WITHIN_LEAD_TIME_AND_BUFFER`, `STOCKOUT_WITHIN_HORIZON`, `BELOW_REORDER_POINT`, `NO_STOCKOUT_WITHIN_HORIZON`, `ZERO_USABLE_STOCK`, `LEAD_TIME_UNKNOWN`, `INBOUND_OVERDUE`, `CONFIRMED_INBOUND_APPLIED` |
| Batch / expiry | `BATCH_EXPIRED`, `BATCH_RECALLED`, `BATCH_QUARANTINED`, `BATCH_DAMAGED`, `BATCH_BLOCKED`, `EXPIRY_DATE_MISSING`, `PROJECTED_RESIDUAL_AT_EXPIRY`, `NO_PROJECTED_RESIDUAL` |
| Redistribution | `MEDICINE_PRESENTATION_MISMATCH`, `DONOR_PROTECTED_STOCK_BREACH`, `NO_ELIGIBLE_BATCH`, `BATCH_EXPIRES_BEFORE_ARRIVAL`, `RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY`, `TRANSPORT_EXCEEDS_SHORTAGE_WINDOW`, `STORAGE_REQUIREMENT_UNSUPPORTED`, `DONOR_CLOSED_OR_INACTIVE`, `INSUFFICIENT_TRANSFERABLE_QUANTITY`, `STOCK_ALREADY_RESERVED`, `DATA_INSUFFICIENT`, `NO_TRANSPORT_ROUTE`, `TRANSPORT_ROUTE_UNAVAILABLE`, `NO_RECIPIENT_GAP`, `PARTIAL_COVERAGE` |
| Procurement | `SUPPLIER_PACK_DATA_UNAVAILABLE`, `PROCUREMENT_CANNOT_ARRIVE_BEFORE_STOCKOUT`, `PACK_ROUNDING_APPLIED`, `MOQ_APPLIED`, `QUANTITY_DIFFERS_FROM_RECOMMENDATION` |

| Anomaly / backtest / equity | `DEMAND_SPIKE`, `DEMAND_DROP`, `ANOMALY_BASELINE_INSUFFICIENT`, `BACKTEST_INSUFFICIENT_HISTORY`, `UNDERSERVED_FACILITY` |

API error codes (not reason codes) are listed in `docs/API_CONTRACT.md` §1.

## 19. Policy defaults (`app/core/policy.py`; returned in `policy` of every analytics response)

| Key | Default | Notes |
|---|---|---|
| `adc_weight_30` / `adc_weight_7` | 0.7 / 0.3 | F6; to be evaluated by backtesting (P1) |
| `min_observed_days_7` / `_30` / `_90` | 5 / 20 / 60 | F5 |
| `sufficient_completeness_30` | 0.9 | F7 |
| `use_imputed_in_adc` | false | F3 |
| `safety_buffer_days` | 7 | Q6, S2, PR3 |
| `critical_window_days` | 7 | S5 |
| `forecast_horizon_days` | 30 (7–180) | S2 |
| `unknown_lead_time_days` | 30 | Q6, S3, PR1 — a policy threshold, never an arrival date |
| `review_period_days` | 7 | PR2 |
| `receiving_buffer_days` | 7 | B4, R4.9 |
| `dispatch_handling_days` | 1 | R4.5 |
| `expiry_high_risk_days` | 30 | E4 |
| `expiry_window_days` | 90 (7/30/60/90) | E1 |
| `redistribution_horizon_days` | 30 (7–90) | R1 |
| `lock_timeout_ms` | 5000 | T3 |
| `max_scenario_events` | 5 | SC2 |

## 20. Demand anomalies (`anomaly-mad-1.0.0`, D-052)

| ID | Rule |
|---|---|
| A1 | Evaluated days: each day `d` in `[D-30, D-1]` whose record is `observed` (never `imputed`/`missing` — data gaps are not spikes). Baseline for `d` = observed quantities in `[d-28, d-1]`; at least 14 baseline days are required, otherwise `d` is skipped. A pair with no evaluable day contributes a warning `ANOMALY_BASELINE_INSUFFICIENT` and no rows. |
| A2 | `baseline_median` = median of the baseline; `mad` = median of `|x - baseline_median|`; scale = `max(mad, 1)` base unit (avoids division by zero on flat series); `robust_z = 0.6745 × (observed - baseline_median) / scale`. |
| A3 | Flag when `|robust_z| >= 3.5` (Iglewicz–Hoaglin). Positive → `DEMAND_SPIKE`, negative → `DEMAND_DROP`. `deviation_abs = observed - baseline_median`; `deviation_pct = deviation_abs / baseline_median × 100` (null when median = 0). Rounded to 2 dp for display only. |
| A4 | Impact: per flagged pair, `projected_stockout_date` (live forecast) and `projected_stockout_date_without_anomalies` (same engine with the flagged days treated as `missing`). Anomalies never modify stored data or the live forecast. |
| A5 | Order: date descending, then `|robust_z|` descending, then facility/medicine code. No clinical, outbreak or causal inference is made or implied. |

## 21. Forecast backtest (`backtest-rolling-1.0.0`, D-052)

| ID | Rule |
|---|---|
| BT1 | Rolling origins `o ∈ {D-56, D-49, …, D-7}` (8 weekly origins), horizon 7 days. For each origin the demand baseline is recomputed with `as_of = o` from records before `o` only (no look-ahead). Forecast for each day in `[o, o+7)` = the method's ADC. |
| BT2 | Methods compared: `weighted_30_7` (policy weights, F6), `adc_30_only`, `adc_7_only`. Actuals = `observed` days only; imputed/missing days are skipped. Origins where the method's ADC is undefined are skipped. |
| BT3 | Per method and per pair: `MAE = mean(|actual - forecast|)`; `WAPE = Σ|actual - forecast| / Σ actual × 100` (null when Σ actual = 0); `evaluated_points`. Network aggregates pool points per method (units are never summed across medicines for any other purpose; WAPE is a ratio per point pool). |
| BT4 | Pairs with fewer than 7 evaluated points are excluded and counted under `BACKTEST_INSUFFICIENT_HISTORY`. Results describe the synthetic dataset only; no real-world accuracy claim. |

## 22. Resource equity diagnostic (`equity-diagnostic-1.0.0`, D-052)

| ID | Rule |
|---|---|
| EQ1 | Per facility: `critical_pairs`, `high_pairs` (live forecast), `share_of_network_critical_high_pct` (its critical+high pairs ÷ network critical+high pairs × 100), `priority_tier` (seeded), `transfers_received` / `transfers_sent` = proposals with status `approved`, `dispatched_simulated` or `received_simulated` created in the last `lookback_days` (default 30, 7–90), `inbound_pending` = proposals `proposed` with this facility as recipient. Counts only; units are never summed across medicines. |
| EQ2 | `underserved = true` with `UNDERSERVED_FACILITY` when the facility has ≥ 1 critical pair, `transfers_received = 0`, and at least one other facility with fewer critical pairs has `transfers_received ≥ 1`. |
| EQ3 | Diagnostic only: equity never changes R4 feasibility, R7 ranking, ST3 plan choice or any quantity. No demographic or clinical priority data exists or is inferred. |
