# Implementation plan — Part 2: stack, backend, data model, algorithms and API

Part of the authoritative [implementation plan](../IMPLEMENTATION_PLAN.md); section numbers are unchanged.

## 4. Technology stack and dependency policy

### 4.1 Frontend

- React + TypeScript + Vite.
- Tailwind CSS.
- shadcn/ui and Radix UI primitives where helpful.
- React Router.
- TanStack Query for backend/server state.
- Recharts for charts.
- React Hook Form + Zod for form handling/validation if needed.
- Lucide React for consistent icons.
- Three.js + React Three Fiber + Drei for Digital Twin only.
- Vitest + React Testing Library.
- Playwright for key end-to-end workflows.

### 4.2 Backend

- Python (use the version already supported by the repository; avoid unnecessary version churn).
- FastAPI.
- Pydantic.
- SQLAlchemy.
- Alembic.
- PostgreSQL.
- Pandas and NumPy for analytics.
- OR-Tools only after deterministic constraints and tests are correct.
- Pytest and HTTPX for tests.

### 4.3 Optional LLM

- One server-side LLM provider integration, configured through environment variables.
- Tool/function calling to approved backend services only.
- No API key in frontend source, browser storage or committed files.
- Core application calculations must function with no LLM key.

### 4.4 Dependency discipline

Do not introduce microservices, Kafka, Kubernetes, Celery, Redis, vector databases, multiple agent frameworks or heavy state libraries unless a measured requirement justifies them. Prefer a modular monolith. Before adding a dependency, document its purpose and why existing tools are insufficient.

---

## 5. Backend architecture and suggested structure

```text
backend/
  app/
    main.py
    api/v1/
      dashboard.py
      facilities.py
      medicines.py
      inventory.py
      forecasts.py
      expiry.py
      redistribution.py
      procurement.py
      simulations.py
      assistant.py
      activity.py
    models/
    schemas/
    services/
      forecasting_engine.py
      expiry_engine.py
      fefo_engine.py
      redistribution_engine.py
      procurement_engine.py
      optimisation_engine.py
      simulation_engine.py
      network_engine.py
      assistant_engine.py
    db/
      database.py
      seed.py
    core/
      config.py
      errors.py
    tests/
  alembic/
  requirements.txt
```

Both data modes require the approved-account, server-side session and role/scope authorization
implemented under D-068/D-070; do not replace it with a fake frontend-only security model.

Use clean separation:

- API routers: HTTP input/output and dependency wiring.
- Schemas: validated requests/responses.
- Models: persistence and relationships.
- Services: domain calculations and decisions.
- Database layer: session/transaction handling.
- Tests: independent business logic and endpoint validation.

No large business calculation should live directly inside route handlers.

---

## 6. Database model and domain definitions

### 6.1 Required tables

| Entity | Key fields and purpose |
|---|---|
| `facilities` | id, name, type, region/location, coordinates (optional), status, storage capabilities |
| `medicines` | id, code, name, active ingredient, strength, formulation, route, unit, category |
| `inventory_batches` | id, facility_id, medicine_id, batch_number, quantity_on_hand, manufacture_date, expiry_date, condition, storage_class, batch_status |
| `consumption_records` | id, facility_id, medicine_id, date, quantity_consumed, source/quality flag |
| `suppliers` | id, name, region, contact/demo fields, active status |
| `supplier_lead_times` | supplier_id, medicine_id or category, expected_days, variability/assumption |
| `incoming_shipments` | id, facility_id, medicine_id, batch or planned batch reference, quantity, expected_arrival, status |
| `transport_lanes` | origin_facility_id, destination_facility_id, estimated_days, distance (optional), route_status, storage capability |
| `stock_reservations` | id, facility_id, medicine_id, batch_id, quantity, linked_proposal_id, status |
| `transfer_proposals` | id, donor_id, recipient_id, medicine_id, status, proposed_at, decision_at, explanation, simulation flag |
| `transfer_items` | proposal_id, batch_id, quantity, expected_arrival, item status |
| `procurement_proposals` | id, facility_id, medicine_id, supplier_id, quantity, estimated_arrival, status, explanation |
| `simulation_runs` | id, scenario_type, input_snapshot, result_snapshot, created_at, status |
| `activity_events` | id, event_type, entity_type, entity_id, timestamp, summary, metadata, demo_actor |

Add constraints, foreign keys and indexes for frequent filters and joins. Quantities should use appropriate numeric/integer types and explicit units. Use date types for expiry/manufacture dates and timezone-aware timestamps (UTC) for events.

### 6.2 Stock terminology — do not conflate these values

- **On-hand stock:** Physical quantity recorded at a facility.
- **Usable stock:** On-hand units that are not expired, recalled, quarantined, damaged or otherwise ineligible.
- **Reserved stock:** Units committed to a pending/approved demo workflow according to the reservation policy.
- **Protected stock:** Minimum donor reserve required to protect the donor facility's own projected demand and safety buffer.
- **Confirmed inbound:** Supply with confirmed status and a usable expected arrival estimate.
- **Pending proposed inbound:** A proposal not yet approved; it must not be counted as guaranteed supply.
- **Available-to-transfer:** Eligible usable stock after deducting reservations and protected stock, without double subtraction.

Define one canonical inventory-position service used by forecasts, redistribution and procurement. Do not independently reimplement stock semantics in each module.

### 6.3 Reservation state policy

Document exactly when a proposal reserves inventory. Recommended demo behaviour:

- Draft proposal: no reservation.
- Submitted/pending proposal: either reserve temporarily or explicitly do not reserve; choose one policy and implement consistently.
- Simulated approved proposal: reserve/commit donor quantity and create an approved inbound transfer record for recipient, with expected arrival.
- Rejected/cancelled proposal: release any reservation.
- Delivered simulation (if implemented): decrement donor on-hand and increment recipient on-hand in one atomic transaction; otherwise keep it as approved/in-transit and do not claim delivery.

Never count the same quantity in both usable free stock and reserved/confirmed inbound calculations.

---

## 7. Core algorithms and correctness rules

### 7.1 Stockout forecasting

Start with an explainable baseline; do not begin with an opaque ML model.

Definitions:

- `ADC_7`: average daily consumption over the latest valid seven-day observation window.
- `ADC_30`: average daily consumption over the latest valid thirty-day observation window.
- A configurable blend can begin as `ADC = 0.7 * ADC_30 + 0.3 * ADC_7` when both windows have sufficient valid observations. Document this as a baseline heuristic, not a universal optimum.
- If one window is insufficient, use the valid window with an explicit lower data-quality level. If both are insufficient, return insufficient-history status rather than fabricating a forecast.
- If demand is zero, do not divide by zero or invent a finite stockout date.

Simplified days-of-cover metric:

`days_of_cover = usable_stock / adjusted_adc` when adjusted ADC > 0.

For the primary projected stockout result, implement a daily inventory projection:

1. Start from current usable stock after applicable reservations.
2. Add confirmed inbound quantities on their expected arrival dates only.
3. Subtract forecast daily consumption.
4. Allocate consumption to eligible batches using FEFO where batch-level expiry is relevant.
5. Identify the first day projected available stock becomes insufficient/zero, using a clearly documented stockout definition.
6. Preserve the daily projection for charting and explanation.

Reorder point should account for demand during supplier lead time plus safety stock. If demand variability is supported, safety stock may use a documented service-level/variability formula; otherwise use a configurable fixed safety-days assumption and label it.

Handle zero stock, zero consumption, missing observations, abnormal consumption, missing lead times, delayed shipments, and stock already reserved. Show forecast data quality and assumptions. Do not display fabricated confidence percentages.

### 7.2 Expiry and FEFO

Implement one facility-medicine chronological consumption simulation:

1. Identify eligible batches and their quantities/expiry dates.
2. Sort eligible batches by expiry date (FEFO).
3. Project consumption across time using the forecast demand series.
4. Deplete the earliest-expiring eligible batch first.
5. Respect expiry dates, stock status and storage compatibility.
6. Record remaining quantity when a batch reaches expiry.
7. Aggregate potential expiry exposure without counting the same demand against multiple batches.

Expired, recalled, quarantined, damaged or otherwise unusable stock is never transferable. A transfer candidate must remain usable through estimated transport and any documented minimum remaining shelf-life rule. Make the rule configurable and transparent.

### 7.3 Redistribution feasibility

For a facility/medicine, define donor available stock from the canonical inventory-position service:

`donor_surplus = max(0, usable_stock - protected_stock - applicable_reserved_stock)`

Only subtract reserved stock once. If `usable_stock` already excludes reserved units in the canonical representation, do not subtract it again.

Recipient gap:

`recipient_gap = max(0, target_stock - usable_stock - confirmed_inbound - other confirmed eligible supply)`

Transfer quantity:

`transfer_qty = min(recipient_gap, donor_surplus, eligible_batch_quantity, route_capacity_if_known)`

Validate all of the following:

- Same exact medicine product, strength and formulation unless an explicit validated equivalence rule exists (default: no substitution).
- Batch is in usable status and not recalled/quarantined/damaged/expired.
- Remaining shelf life meets transit and recipient-use constraints.
- Donor remains above protected stock after transfer.
- Existing reservations and commitments are respected.
- Route exists and is available.
- Estimated transport duration fits the recipient's shortage deadline.
- Required storage conditions are compatible with transport lane and recipient facility.
- The recipient can reasonably consume the transferred amount before expiry.
- Transfer quantity is a whole valid unit/pack as defined by the medicine.

Return structured rejection reasons for every infeasible donor. Do not silently discard candidates.

### 7.4 Multi-strategy comparison

Generate and compare, where feasible:

- Single donor.
- Multiple donors.
- Partial redistribution plus procurement.
- Procurement-only when redistribution is infeasible.

Use deterministic, documented feasibility first. A ranking score can include urgency, shortage coverage, arrival time, donor reserve margin, expiry suitability, procurement requirement, route cost if available and fairness policy. Do not imply an objective optimum unless an optimiser solved the formal model.

OR-Tools is optional after the deterministic feasibility model is tested. Use integer quantities and return solver status. Never label an infeasible or merely feasible result as proven optimal.

### 7.5 Procurement

Calculate target stock using forecast demand over lead time plus a configurable review/planning horizon and safety stock.

`net_requirement = max(0, target_stock - usable_stock - confirmed_inbound - approved_incoming_transfers)`

Ensure the approved incoming transfer quantity is not also included in confirmed inbound, which would double-count it.

Apply supplier minimum order quantities and pack-size rounding only when those values exist. If supplier data is unavailable, label the recommendation as an estimate and do not invent supplier details.

### 7.6 Crisis simulation isolation

Every simulation must operate against a snapshot/copy of the required baseline inputs. Scenario adjustments may modify only the simulation state.

Supported scenarios:

- Demand surge (configurable percentage, medicine and facility).
- Supplier delay (shipment or supplier lane and delay days).
- Facility closure (facility unavailable; define inventory access policy explicitly).
- Batch recall/quarantine (exclude selected batch).
- Transport lane disruption (route unavailable or additional duration).

Re-run the same validated forecast, expiry, redistribution and procurement services against the simulated state. Show baseline and simulated outcomes. Do not update original batches, shipments, proposals or facility records as a side effect of simulation.

### 7.7 Explainability

Every recommendation should expose structured evidence:

- Input values used.
- Relevant data window.
- Key calculations.
- Constraint checks passed.
- Constraint checks failed for rejected candidates.
- Assumptions.
- Data quality warnings.
- Expected outcome and limitations.

The LLM may turn this evidence into readable language, but it cannot alter the underlying result.

### 7.8 Simulated workflow state and transaction invariants

The authoritative allowed transitions and detailed invariants are in
[`docs/DOMAIN_RULES.md`](../DOMAIN_RULES.md) §§13–14 and
[`docs/API_CONTRACT.md`](../API_CONTRACT.md). Preserve these boundaries when changing workflow
code:

| Workflow | Allowed lifecycle |
|---|---|
| Transfer | `proposed → approved / rejected / cancelled`; `approved → dispatched_simulated / cancelled`; `dispatched_simulated → received_simulated` |
| Procurement | `proposed → approved / rejected / cancelled`; `approved → ordered_simulated / cancelled`; `ordered_simulated → received_simulated` |

Approval must revalidate current live data inside a database transaction. Lock the proposal first,
then donor batches in deterministic ID order; reserve stock only after validation. Dispatch consumes
the reservation exactly once, receipt records the corresponding synthetic movement, and cancellation
releases any active reservation. Invalid or repeated transitions fail without side effects. Every
successful transition is audited; lock conflicts and stale inventory return the contract-defined
conflict errors. These actions remain simulated and do not constitute verified real-world or
clinical authorization; authenticated operator permissions and actor attribution still apply.

---

## 8. API contract

[`docs/API_CONTRACT.md`](../API_CONTRACT.md) is the sole source of truth for mounted routes,
request/response schemas, status codes, errors and pagination. Do not implement this plan's
historical endpoint examples as alternate routes or change a frozen contract without an approved
decision-log entry. The API surface covers health/metadata, dashboard and consumption, facilities,
medicines/inventory, forecasts/expiry, redistribution/strategies, simulated transfer and procurement
workflows, scenarios, activity/audit and read-only assistant operations. Keep routers thin, typed
and validated; expose only workflows needed by the product.

---
