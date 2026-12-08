# MediRelay Sentinel — Historical No-Login Product Specification (v4)

**Document type:** Product, architecture, engineering, implementation and submission specification  
**Project:** PromptWars × TCU — The Last-Mile Healthcare Crisis  
**Frontend:** React + TypeScript + Vite  
**Backend:** Python + FastAPI  
**Database:** PostgreSQL  
**Primary persona:** Regional Healthcare Supply Coordinator  
**Status:** Historical product/domain reference. The active execution tracker is
[`IMPLEMENTATION_PLAN_FINAL.md`](./IMPLEMENTATION_PLAN_FINAL.md); frozen rules/contracts remain in
`DOMAIN_RULES.md`, `API_CONTRACT.md`, and `DECISIONS.md`.
**Refactored:** 7 December 2026 — no-login direct-entry demo, current-progress-aware execution, accelerated parallel sessions and credit-aware model allocation
**Primary Claude workflow:** Sonnet-first, three-session short bursts, Opus-gated, ownership-controlled and test-evidence driven

---

## 0. Historical context and current authority

> This document preserves the v4 product specification and decisions for historical context. Its
> milestone and parallel-execution instructions are not current work instructions. Use
> `IMPLEMENTATION_PLAN_FINAL.md` for current status and execution order, and the domain/API
> contracts and decisions log for current business rules. The no-login and synthetic-data product
> boundaries remain in force.

This document supersedes the previous no-login v3 plan. It explicitly incorporates the work already reported as complete and starts from the current M3 cleanup/review stage. This document is intentionally detailed. It is designed to be placed in the project repository and used by Claude Code as the authoritative implementation specification.

Recommended files in the repository:

```text
medirelay-sentinel/
├── CLAUDE.md
├── README.md
├── docs/
│   ├── IMPLEMENTATION_PLAN.md          # this v4 document
│   ├── ARCHITECTURE.md                 # create during foundation phase
│   ├── DOMAIN_RULES.md                 # create during foundation phase
│   ├── API_CONTRACT.md                 # create during foundation phase
│   ├── TEST_PLAN.md                    # create during foundation phase
│   └── ASSUMPTIONS_AND_LIMITATIONS.md  # create during foundation phase
├── frontend/
├── backend/
├── scripts/
├── .env.example
├── .gitignore
└── docker-compose.yml
```

### Execution rules

> **No-login product decision (v4):** The app must open directly to Overview. Do not build login/signup/logout, password reset, user profiles, users/roles tables, JWT, RBAC or protected routes. All facilities and operational views are public demo views over synthetic data. State changes are explicitly labelled simulated, require operator confirmation and are permitted only in the demo sandbox. This does not make the prototype suitable for real hospital operations.

1. Read this entire document before implementation. Do not immediately generate the whole application.
2. First inspect the existing repository and report its current state. Do not overwrite useful existing work.
3. Create and agree on the domain model, API contracts, status transitions and file ownership before parallel coding.
4. Implement in vertical slices. A vertical slice is a complete small capability: database/model → service → API → UI → test.
5. Keep all calculations and inventory state transitions on the backend. The frontend presents backend results; it must not invent stock, risk, route or impact numbers.
6. Never allow an LLM to calculate authoritative inventory quantities, bypass constraints, issue SQL, or approve a transaction.
7. Every recommendation must be explainable through structured evidence and reason codes.
8. Every feature must have a test or a documented reason why automated testing is not applicable.
9. Preserve a working application at the end of each milestone.
10. Do not claim a feature is complete until its acceptance criteria and tests pass.

### Scope labels

- **P0 — Mandatory:** required for a credible solution and direct problem-statement alignment.
- **P1 — Differentiator:** implement after P0 is reliable; these features make the project stand out.
- **P2 — Stretch:** implement only if P0 and P1 are complete, tested and integrated.

Do not sacrifice correctness, security, testing or problem-statement alignment to add a P2 feature.

---

# 1. Product definition

## 1.1 Product name and positioning

**MediRelay Sentinel**  
*Predict. Simulate. Optimise. Prevent.*

MediRelay Sentinel is an AI-assisted healthcare medicine supply intelligence platform that connects simulated healthcare-facility inventory records, historical consumption, batch expiry information, supplier lead times and transportation constraints. It predicts possible stockouts, identifies medicine that may expire unused, determines whether stock can safely be redistributed, compares response strategies, recommends procurement when redistribution is insufficient, and explains its recommendations to a coordinator viewing a clearly labelled synthetic demo environment.

It is a **supply-chain decision-support prototype**, not a hospital information system, electronic medical record, clinical decision-support system, or live medicine dispatch platform.

## 1.2 Primary operating persona — no account or login

The interface is designed for a **Regional Healthcare Supply Coordinator** as its visual/product persona, but the hackathon prototype has no user accounts and no authentication.

The application must:
- open directly at `/overview` (or `/`) without a login screen;
- provide direct navigation to all demo views;
- show a persistent `DEMO MODE · SYNTHETIC DATA` indicator;
- use a static contextual label such as `Regional Supply Operations` rather than a user profile/account menu;
- allow an evaluator to inspect facilities, inventory, forecasts, expiry, redistribution, procurement, Digital Twin, Crisis Lab, Copilot and audit views without signing in;
- present transfer/procurement approvals as simulated operator actions, not as verified identity-based authorisations.

Do not implement secondary account personas, role switching, user management or facility-scoped accounts. Facility selection is a data filter, not an identity or permission boundary.

## 1.3 Core promise

The application must answer these questions using application data and deterministic backend logic:

1. Which medicine is at risk of running out, at which facility, and approximately when?
2. What evidence supports that forecast and how reliable is the input data?
3. Which batches are likely to remain unused before expiry?
4. Which facilities could donate the same medicine without breaching their own protected stock?
5. Are the batch, shelf-life, storage and transport constraints satisfied?
6. What quantity can safely be transferred?
7. What alternative strategies exist if one donor is insufficient?
8. When is procurement still required?
9. What happens to the network under a hypothetical supply disruption?
10. What simulated operator action changed a proposal, and what before/after state was recorded?

## 1.4 Main product workflow

```text
Synthetic/validated data
        ↓
Facility, medicine, batch, consumption and supplier records
        ↓
Stockout forecasting + expiry/FEFO projection + anomaly detection
        ↓
Donor/recipient discovery + constraint validation
        ↓
Redistribution strategies + procurement fallback
        ↓
Explainable recommendation and optional scenario simulation
        ↓
Authorised human review and approval
        ↓
Simulated dispatch/receipt + updated inventory ledger
        ↓
Audit trail and measurable before/after results
```

The main judging workflow must be demonstrable end to end without requiring a live LLM API key.

---

# 2. Product scope and priorities

## 2.1 P0 — Mandatory capabilities

1. Public-facing application shell with professional healthcare UI.
2. Synthetic multi-facility dataset with reproducible seed data.
3. Facility and medicine catalogue.
4. Batch-level inventory with expiry and status.
5. Historical consumption records.
6. Supplier and lead-time information.
7. Network dashboard backed by real APIs.
8. Stockout forecasting with data-quality/confidence caveats.
9. Batch-aware expiry / FEFO projection.
10. Constraint-aware redistribution recommendations.
11. Procurement recommendation when redistribution is insufficient.
12. Transfer proposal workflow with explicit demo confirmation and audit logs.
13. AI assistant using approved backend tools, with a non-LLM fallback.
14. Test suite covering the critical business rules.
15. README, `.env.example`, local setup, Docker Compose and final repository compliance.

## 2.2 P1 — Main differentiators

1. Healthcare Network Digital Twin (selective 3D, not a full 3D website).
2. What-if Crisis Simulator with isolated scenario state.
3. Multi-strategy comparison (single donor, multiple donors, transfer + procurement, procurement-only).
4. Explainable decision records with constraint pass/fail reasons.
5. Forecast backtesting and actual-versus-predicted metrics.
6. Demand anomaly detection.
7. Facility equity/underservice indicators, with transparent policy weights.

## 2.3 P2 — Stretch only

- More advanced seasonal forecasting, if the synthetic dataset supports it.
- More advanced route optimisation using a real or clearly labelled simulated distance matrix.
- CSV import is out of scope for the initial no-login demo; use deterministic seed data only.
- Notification centre and simulated email alerts.
- More than one 3D facility/vehicle asset variation.

Do not add microservices, Kafka, Kubernetes, vector databases, multi-agent orchestration frameworks or complex event streaming for this prototype. They do not solve the core requirements and increase integration risk.

---

# 3. Non-negotiable domain rules

These rules apply to the backend, UI, AI tools, simulations, tests and documentation.

## 3.1 Medicine identity and interchangeability

- A medicine must be represented by a canonical catalogue record.
- Match transfers by the same canonical product and presentation: active ingredient, strength, dosage form, route and pack/unit definition as represented in the catalogue.
- Do not assume that two products with the same active ingredient are interchangeable if strength, formulation, route or presentation differs.
- Do not make dosage, treatment or clinical-equivalence recommendations.
- If the dataset lacks a required product attribute, mark the match as unverified and do not silently assume equivalence.

## 3.2 Inventory quantity definitions

Never use the ambiguous word `stock` by itself in calculations or API contracts. Use distinct quantities:

- **On-hand quantity:** physical quantity recorded at the facility.
- **Usable quantity:** on-hand quantity not expired, recalled, quarantined, damaged or otherwise blocked.
- **Reserved quantity:** quantity committed to approved/pending workflows according to the reservation policy.
- **Protected quantity:** minimum amount the facility should retain for its own forecast demand and safety buffer.
- **Available-to-transfer quantity:** maximum eligible quantity that can be offered without violating donor constraints.
- **In-transit quantity:** dispatched in the simulated workflow but not yet received by the recipient.
- **Confirmed inbound quantity:** supplier shipment or transfer with a confirmed status and expected arrival date.
- **Proposed inbound quantity:** unapproved proposal; it must not be counted as guaranteed supply.

A useful initial definition is:

```text
available_to_transfer = max(
    0,
    usable_quantity - reserved_quantity - protected_quantity
)
```

Avoid double-subtracting reservations if the protected-stock calculation already includes them. Document the exact policy and test it.

## 3.3 Batch eligibility

A batch is eligible for use/transfer only when all applicable conditions pass:
- Batch status is active/available.
- Expiry date is after the relevant use/arrival date.
- Batch is not recalled, quarantined, damaged or blocked.
- Required storage conditions can be maintained in the simulated route.
- The projected receiving-facility consumption can use the quantity before expiry, including a configurable receiving buffer.

Expired or blocked batches must never be recommended for redistribution.

## 3.4 Date, time and missing data

- Store timestamps in UTC; store expiry as a date-only value where appropriate.
- Convert for display using the user's/local network timezone setting.
- Use one injected/current-date provider in business services so tests can freeze time.
- Distinguish missing consumption history from a genuine zero-consumption day.
- Do not convert missing values to zero without an explicit data-cleaning rule.
- If demand is zero or undefined, days-of-stock is not a finite number; return `null` with a reason, not infinity or a fake date.
- If supplier lead time is unknown, mark procurement timing as unknown and do not invent an arrival date.

## 3.5 Recommendations are not execution

- A recommendation is advisory.
- A proposal is not approved supply.
- An approved transfer reserves eligible batch quantity.
- A simulated dispatch moves quantity to in-transit.
- A simulated receipt adds quantity to the recipient.
- Label all simulated dispatch/receipt states as simulated. No real logistics or physical intervention is implied.
- A scenario-generated plan cannot modify live inventory.
- If a scenario plan is converted into a live proposal, rerun all constraints against current live records before saving it.

## 3.6 Explainability

Every forecast, expiry risk, redistribution option, procurement recommendation and scenario result must include:
- Input values used.
- Calculation or algorithm version.
- Output values.
- Assumptions.
- Warnings/data limitations.
- Machine-readable reason codes.
- Human-readable explanation generated from verified result fields.

Never use unsupported percentages such as “95% accurate”, “60% wastage reduced” or “guaranteed shortage prevented”. Report measured results only when the test/simulation actually computes them.

---

# 4. System architecture

## 4.1 Architecture style

Use a **modular monolith**:
- One React application.
- One FastAPI application.
- One PostgreSQL database.
- Separately testable backend domain services.
- Optional LLM adapter behind a small interface.
- Optional 3D module loaded only on the Digital Twin page.

Do not split into microservices for the hackathon.

## 4.2 Logical architecture

```text
React + TypeScript + Vite
  ├── Overview / facilities / inventory / forecasts
  ├── Expiry / redistribution / procurement
  ├── Digital Twin / Crisis Lab
  ├── AI Copilot / approvals / audit
  ├── TanStack Query (server state)
  └── React local state / optional Zustand (UI state)
              │ HTTPS JSON REST API
              ▼
FastAPI
  ├── Demo-mode guardrails / validation / request limits
  ├── API routers and response schemas
  ├── Domain services
  │    ├── inventory and batch service
  │    ├── forecasting engine
  │    ├── FEFO/expiry engine
  │    ├── anomaly engine
  │    ├── redistribution engine
  │    ├── optimisation engine
  │    ├── procurement engine
  │    ├── scenario engine
  │    ├── transfer workflow service
  │    ├── audit service
  │    └── AI tool orchestration service
  ├── SQLAlchemy repositories / unit of work
  └── Pydantic schemas
              │
              ▼
PostgreSQL
  ├── facilities / medicines / inventory
  ├── medicines / batches / inventory ledger
  ├── consumption / suppliers / shipments
  ├── reservations / transfer proposals
  ├── procurement proposals / scenario runs
  ├── forecast results / audit logs
  └── demo seed metadata

Optional external LLM: only natural-language intent/explanation; never source of truth.
```

## 4.3 Recommended stack

### Frontend
- React + TypeScript.
- Vite.
- Tailwind CSS.
- shadcn/ui with Radix primitives for accessible UI.
- React Router.
- TanStack Query for API/server state.
- React Hook Form + Zod for forms.
- Recharts for 2D analytics.
- Lucide React for consistent icons.
- React Three Fiber + Three.js + Drei for the optional 3D Digital Twin.
- Vitest + React Testing Library.
- Playwright for critical end-to-end flows.

### Backend
- Python 3.12 or another Python version supported consistently by selected dependencies; pin the version in project tooling.
- FastAPI.
- Pydantic v2.
- SQLAlchemy 2.x.
- Alembic.
- PostgreSQL.
- Pandas + NumPy for data preparation/forecast analysis.
- OR-Tools only for the advanced constrained strategy solver after a correct deterministic baseline exists.
- scikit-learn only if a data-backed anomaly model is justified; rule/statistical anomaly detection is sufficient for the initial release.
- Pytest + HTTPX.
- No authentication packages: no JWT, password hashing, user table, roles table or login UI.

### Development and delivery
- Git + GitHub.
- Docker Compose for local PostgreSQL and optionally backend.
- `.env.example` with placeholders only.
- Ruff (format/lint) and mypy or pyright if configured consistently.
- ESLint + Prettier for frontend.

Avoid adding dependencies without a clear use case. Pin dependencies in lockfiles/requirements and verify React/React Three Fiber major-version compatibility before installing. Use stable releases rather than alpha/beta packages for the submission.

---

# 5. Repository and folder structure

```text
medirelay-sentinel/
├── CLAUDE.md
├── README.md
├── .gitignore
├── .env.example
├── docker-compose.yml
├── docs/
│   ├── IMPLEMENTATION_PLAN.md
│   ├── ARCHITECTURE.md
│   ├── DOMAIN_RULES.md
│   ├── API_CONTRACT.md
│   ├── TEST_PLAN.md
│   ├── ASSUMPTIONS_AND_LIMITATIONS.md
│   └── DECISIONS.md
├── frontend/
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── public/
│   └── src/
│       ├── app/
│       ├── assets/
│       ├── components/
│       │   ├── layout/
│       │   ├── common/
│       │   ├── dashboard/
│       │   ├── inventory/
│       │   ├── forecasts/
│       │   ├── expiry/
│       │   ├── redistribution/
│       │   ├── procurement/
│       │   ├── digital-twin/
│       │   ├── simulator/
│       │   └── copilot/
│       ├── pages/
│       ├── services/
│       ├── hooks/
│       ├── schemas/
│       ├── types/
│       ├── utils/
│       └── tests/
├── backend/
│   ├── pyproject.toml or requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── algorithms/
│   │   └── tests/
│   └── scripts/
└── scripts/
    ├── verify_submission.sh
    ├── seed_demo_data.sh
    └── check_asset_sizes.sh
```

Keep API routers thin. Routers validate and delegate; domain services calculate; repositories handle persistence; schemas validate external data. Avoid circular imports.

---

# 6. Data model and database specification

Use UUID primary keys unless a clear reason favours integer IDs. Add created/updated timestamps where appropriate. Use foreign keys and database constraints. Store quantities as integers in a clearly defined base unit for each medicine presentation. Avoid floating-point arithmetic for medicine units.

## 6.1 Core tables

### `facilities`
- `id`
- `code` (unique)
- `name`
- `facility_type`
- `region`
- `latitude`, `longitude` (synthetic coordinates if not real)
- `priority_tier`
- `storage_capabilities` (structured fields or controlled JSON)
- `status` (`active`, `temporarily_closed`, `inactive`)
- `created_at`, `updated_at`

### `medicines`
- `id`
- `code` (unique)
- `name`
- `active_ingredient`
- `strength`
- `dosage_form`
- `route`
- `base_unit`
- `units_per_pack` (nullable)
- `storage_requirement`
- `is_active`

Do not imply clinical interchangeability based solely on name/ingredient.

### `inventory_batches`
- `id`
- `facility_id`
- `medicine_id`
- `batch_number`
- `manufactured_on` (nullable)
- `expires_on`
- `on_hand_quantity` (integer >= 0)
- `reserved_quantity` (integer >= 0)
- `status` (`available`, `quarantined`, `recalled`, `damaged`, `blocked`)
- `storage_condition_status`
- `source_reference` (synthetic/source record)
- unique constraint appropriate to facility + medicine + batch number
- check `reserved_quantity <= on_hand_quantity`

### `consumption_records`
- `id`
- `facility_id`
- `medicine_id`
- `consumption_date`
- `quantity_consumed` (integer >= 0)
- `data_status` (`observed`, `imputed`, `missing` if represented explicitly)
- `source_type`
- unique key on facility + medicine + date + source where appropriate

### `suppliers`
- `id`
- `code`
- `name`
- `status`

### `supplier_lead_times`
- `id`
- `supplier_id`
- `facility_id` or delivery region
- `medicine_id` or product category if relevant
- `lead_time_days`
- `minimum_order_quantity`
- `pack_size`
- `effective_from`, `effective_to`

### `incoming_shipments`
- `id`
- `supplier_id`
- `facility_id`
- `medicine_id`
- `quantity`
- `expected_arrival_date`
- `status` (`planned`, `confirmed`, `delayed`, `received`, `cancelled`)
- `reference_code`

### `stock_reservations`
- `id`
- `inventory_batch_id`
- `transfer_proposal_id`
- `quantity`
- `status` (`active`, `released`, `consumed`)
- `created_at`, `released_at`

### `transfer_proposals`
- `id`
- `proposal_code`
- `donor_facility_id`
- `recipient_facility_id`
- `medicine_id`
- `status` (`draft`, `proposed`, `approved`, `rejected`, `cancelled`, `dispatched_simulated`, `received_simulated`)
- `proposed_quantity`
- `estimated_transport_days`
- `proposed_arrival_date`
- `decision_summary`
- `algorithm_version`
- `created_source` (`demo_ui`, `assistant_read_only`, `seed`) and `reviewed_by_label` (fixed value such as `Demo Operator — simulated`; never a verified identity)
- `created_at`, `reviewed_at`, `updated_at`

### `transfer_items`
- `id`
- `transfer_proposal_id`
- `inventory_batch_id`
- `quantity`
- `expiry_date_at_proposal`

### `procurement_proposals`
- `id`
- `proposal_code`
- `facility_id`
- `medicine_id`
- `recommended_quantity`
- `supplier_id` (nullable)
- `estimated_lead_time_days` (nullable)
- `status` (`proposed`, `approved`, `rejected`, `ordered_simulated`, `received_simulated`)
- `reason_summary`
- `created_source` (`demo_ui`, `assistant_read_only`, `seed`) and `reviewed_by_label` (fixed value such as `Demo Operator — simulated`; never a verified identity)
- timestamps

### `scenario_runs`
- `id`
- `name`
- `scenario_type`
- `input_parameters` (validated JSON)
- `baseline_snapshot` (versioned JSON or persisted snapshot reference)
- `simulation_results` (structured JSON)
- `algorithm_version`
- `created_source` (`demo_ui` or `seed`)
- `created_at`

### `forecasts`
- `id`
- `facility_id`
- `medicine_id`
- `forecast_date`
- `horizon_days`
- `method`
- `algorithm_version`
- `predicted_demand`
- `days_of_cover` (nullable)
- `projected_stockout_date` (nullable)
- `risk_level`
- `data_quality_status`
- `explanation` / structured diagnostics
- `created_at`

### `audit_logs`
- `id`
- `actor_type` (`demo_operator`, `system`, `seed`)
- `actor_label` (e.g. `Demo Operator — simulated`; not a verified identity)
- `action`
- `entity_type`
- `entity_id`
- `before_state` (redacted structured JSON where appropriate)
- `after_state`
- `reason`
- `created_at`

Audit logs should be append-only through application logic. Do not expose a general API that edits or deletes them.

## 6.2 Indexes and constraints

At minimum consider indexes on:
- `inventory_batches(facility_id, medicine_id)`
- `inventory_batches(expires_on)`
- `consumption_records(facility_id, medicine_id, consumption_date)`
- `incoming_shipments(facility_id, medicine_id, expected_arrival_date, status)`
- `transfer_proposals(status, created_at)`
- `audit_logs(entity_type, entity_id, created_at)`

Use check constraints for non-negative quantities, unique business codes and valid status values. Add pagination to endpoints that can return many rows.

## 6.3 Inventory ledger principle

For a stronger audit trail, record quantity-affecting events in a ledger (`inventory_movements`) rather than silently overwriting stock. A movement can be:
- opening balance / seed adjustment
- consumption
- transfer dispatch
- transfer receipt
- stock correction
- expiry write-off
- recall/quarantine status change (status event, not necessarily a quantity movement)

If time is limited, use `inventory_batches` plus append-only `inventory_movements` for all simulated changes. The current batch quantity must be reconcilable with the movement history.

---

# 7. Core algorithms — precise implementation requirements

Create pure, independently testable functions for calculations. Inject `as_of_date`, lead times and policies rather than calling `date.today()` throughout the code. Use Decimal only where non-integer cost values are needed; stock units remain integers.

## 7.1 Data preparation

For a facility + medicine pair:
1. Load the requested historical window.
2. Identify observed, imputed and missing dates.
3. Do not treat a missing date as zero consumption automatically.
4. Calculate data completeness and warning flags.
5. Ensure no duplicate daily observations are silently summed unless source semantics require it.
6. Reject impossible negative consumption.
7. Use the same canonical unit for all records in a medicine series.

## 7.2 Stockout forecasting (P0)

Initial model: transparent statistical baseline, not an opaque ML model.

Calculate:
- `adc_7`: mean observed daily consumption over the latest 7 calendar days, with a documented missing-day rule.
- `adc_30`: corresponding 30-day mean.
- `adc_90`: optional baseline/seasonality context.
- `adjusted_adc`: a configured weighted blend of valid short- and medium-term means. An initial heuristic may be `0.7 * adc_30 + 0.3 * adc_7`, but make weights configurable and evaluate them through backtesting. If a window is insufficient, use a documented fallback and lower data-quality status.

Days of cover:

```text
if adjusted_adc <= 0 or is undefined:
    days_of_cover = null
    stockout_date = null
    reason = "NO_VALID_POSITIVE_DEMAND_BASELINE"
else:
    days_of_cover = usable_available_quantity / adjusted_adc
```

Do not calculate cover from expired/quarantined/recalled stock. Define whether reservations are excluded from usable available quantity; use the same convention across dashboard and forecast.

For better accuracy, implement a day-by-day projection for the planning horizon:
- Start with usable available stock.
- Apply confirmed inbound shipments/transfers on their expected arrival dates.
- Apply the forecast consumption for each date.
- Record the first date projected available stock becomes insufficient/zero according to the documented stockout convention.
- Count confirmed supplier shipments and dispatched/in-transit transfers only when their expected arrival date is before the relevant need date. Do not count merely approved-but-not-dispatched or proposed transfers as guaranteed supply.

Reorder point baseline:

```text
reorder_point = adjusted_adc * (supplier_lead_time_days + safety_buffer_days)
```

If daily demand variability is sufficient and tested, optionally calculate statistical safety stock. Do not add a complicated formula without data to estimate its parameters.

Risk classification must be configurable and explainable. Example policy:
- `critical`: stockout projected within a very short emergency window OR projected before any confirmed replenishment.
- `high`: days of cover is below lead time + safety buffer.
- `medium`: stock is above reorder point but within the selected monitoring horizon.
- `low`: sufficient cover under the configured horizon.

The exact thresholds must live in configuration/policy, not be scattered magic numbers. Return the threshold values and reason codes used.

Forecast response must include:
- facility + medicine identity
- as-of date and horizon
- current usable available quantity
- observed history length and completeness
- ADC windows and selected forecast rate
- days of cover / projected stockout date (nullable)
- expected confirmed inbound events
- lead-time and safety-buffer values
- risk level and reason codes
- model/method and algorithm version
- limitations/confidence descriptor (do not invent a statistically calibrated probability)

## 7.3 Expiry intelligence and FEFO (P0)

Do not independently subtract the full forecast demand from every batch; that double counts demand.

Use a batch projection:
1. Select active, unexpired, usable batches for one facility + medicine.
2. Sort by earliest expiry date (FEFO).
3. For each day in the projection horizon, add eligible incoming quantities when they arrive (if batch/expiry details are known; otherwise do not treat as a transferable batch).
4. Apply expected facility consumption to the earliest-expiring eligible batch first.
5. At each expiry boundary, any remaining quantity in that batch is projected expiry exposure.
6. Record batches with low shelf-life buffer, expected residual units and reason codes.

The algorithm must handle:
- already expired inventory
- zero/undefined demand
- multiple batches with different expiry dates
- batch blocked/recall status
- confirmed inbound batches with known expiry
- missing expiry date (mark non-transferable/unknown rather than assuming safe)
- demand higher than stock

Expiry recommendations should be based on the projected residual of a batch, not merely “expires within 30 days”. A 30-day warning is useful for filtering, but does not prove wastage.

## 7.4 Demand anomaly detection (P1)

Start with robust statistical rules:
- compare recent daily demand with a rolling baseline;
- use a minimum data count;
- use a minimum absolute and relative deviation to avoid flagging tiny volume noise;
- optionally use a rolling z-score or median absolute deviation;
- account for missing days and known one-off data corrections.

An anomaly means “unusual recorded consumption”, not an outbreak, diagnosis or reason for demand. Show the baseline, observed value, deviation and window.

## 7.5 Redistribution feasibility (P0)

The algorithm should return candidates and rejected candidates with reasons.

For each recipient medicine need:
1. Calculate the recipient gap over the chosen planning horizon, accounting for usable stock and confirmed inbound supply arriving before the relevant date.
2. Identify donor facilities with same canonical medicine/presentation.
3. Compute donor protected stock from the donor's own forecast over its replenishment lead time plus safety buffer.
4. Subtract existing reservations/commitments exactly once.
5. Filter eligible batches by status, expiry, storage and route conditions.
6. Verify expected arrival occurs before the recipient's projected shortage deadline, or explicitly label a later option as non-preventive.
7. Estimate whether the recipient can consume the candidate batch quantity before expiry using its demand projection.
8. Calculate a safe integer transfer quantity.

Base formula:

```text
recipient_gap = max(0, recipient_target_stock - recipient_usable_stock - confirmed_inbound_before_need)
donor_surplus = max(0, donor_usable_stock - donor_protected_stock - reserved_outgoing)
transfer_quantity = min(recipient_gap, donor_surplus, eligible_batch_quantity, recipient_absorption_before_expiry)
```

Do not subtract the same reservations twice. Define `donor_usable_stock` and `donor_protected_stock` so each term is independent.

Candidate rejection reason codes should include:
- `MEDICINE_PRESENTATION_MISMATCH`
- `DONOR_PROTECTED_STOCK_BREACH`
- `NO_ELIGIBLE_BATCH`
- `BATCH_EXPIRES_BEFORE_ARRIVAL`
- `RECIPIENT_CANNOT_CONSUME_BEFORE_EXPIRY`
- `TRANSPORT_EXCEEDS_SHORTAGE_WINDOW`
- `STORAGE_REQUIREMENT_UNSUPPORTED`
- `DONOR_CLOSED_OR_INACTIVE`
- `INSUFFICIENT_TRANSFERABLE_QUANTITY`
- `STOCK_ALREADY_RESERVED`
- `DATA_INSUFFICIENT`

Every rejection should show which validation failed. Avoid hiding rejected options; they are useful for explainability.

## 7.6 Multi-strategy optimisation (P1)

First deliver a deterministic baseline:
- Plan A: single donor.
- Plan B: multiple donors.
- Plan C: partial transfer + procurement.
- Plan D: procurement-only when no transfer is feasible.

Then consider OR-Tools for integer quantity optimisation.

If using an optimiser:
- decision variables represent integer units transferred from donor/batch to recipient;
- enforce donor protected-stock constraints;
- enforce batch available/reserved quantity;
- enforce expiry/transport eligibility;
- satisfy recipient demand/gap as much as possible;
- optionally constrain total transport capacity or budget if the dataset contains those values;
- do not invent cost data.

Use a transparent objective with documented weights, for example:
- minimise unmet critical demand first;
- then minimise late arrivals/transport burden;
- then minimise expiry exposure and procurement requirement;
- include an equity adjustment only when the policy and weights are documented.

If the solver returns infeasible/unknown/time limit, report the solver status and provide a safe deterministic fallback. Do not label a merely feasible solution “optimal”.

## 7.7 Procurement calculation (P0)

For a facility + medicine:

```text
planning_horizon = supplier_lead_time_days + review_period_days
forecast_demand = sum(daily_forecast over planning_horizon)
target_stock = forecast_demand + safety_stock
net_requirement = max(0, target_stock
                          - usable_stock
                          - confirmed_supplier_inbound_before_need
                          - dispatched_in_transit_transfers_before_need)
```

Then round to pack size / minimum order quantity only when supplier data exists. Keep raw requirement and rounded suggested order quantity separate.

Do not subtract proposed or merely approved-but-not-dispatched transfer quantities as guaranteed inbound. Show approved-but-not-dispatched transfers separately as conditional/committed supply, and optionally let the coordinator compare a conditional scenario. Only confirmed supplier shipments and dispatched/in-transit transfers that are expected before the need date may reduce the baseline net requirement. Avoid counting stock already included in `usable_stock` or reserved stock incorrectly.

Return a procurement explanation with assumptions, lead time, forecast demand, usable stock, confirmed inbound and any remaining requirement.

## 7.8 Scenario simulation (P1)

Simulation must be isolated from live inventory.

Recommended design:
1. Build an immutable, validated scenario input snapshot from relevant current data.
2. Apply hypothetical overrides to the snapshot only.
3. Run the same forecast, expiry, redistribution and procurement service functions against the simulated state.
4. Store scenario parameters, baseline result, simulated result, algorithm version and timestamp.
5. Return metric-by-metric comparison and changed recommendations.
6. Do not write simulated batch quantities into live tables.
7. A “convert to proposal” action must create a new demo proposal only after revalidating against the current synthetic demo data and constraints.

Supported P1 scenarios:
- demand increase for selected facility + medicine;
- supplier shipment delay;
- facility temporarily unavailable;
- batch recall/quarantine;
- transport route delay/unavailable.

Use a scenario type allowlist and Pydantic validation. Do not accept arbitrary scenario code or arbitrary database mutations.

---

# 8. Workflow state machines

## 8.1 Transfer proposal lifecycle

```text
DRAFT → PROPOSED → APPROVED → DISPATCHED_SIMULATED → RECEIVED_SIMULATED
              ↘ REJECTED
              ↘ CANCELLED (when allowed by policy)
```

Rules:
- A visible operator must explicitly confirm the simulated approval/rejection in the UI. This is a demo interaction, not identity-based authorisation.
- The backend reruns all stock, batch, expiry and state-transition checks inside a database transaction; it does not perform a demo-mode validation because the prototype intentionally has no login/accounts.
- Approval creates stock reservations; it does not silently decrement on-hand quantity if dispatch is a separate simulated stage.
- An approved-but-not-dispatched transfer is conditional supply for the recipient and must not be counted as guaranteed inbound in the baseline stockout/procurement calculation.
- Simulated dispatch consumes the reserved donor batch quantity and records in-transit stock; only then can it be counted as dispatched/in-transit inbound, subject to expected arrival date.
- Simulated receipt increases recipient batch stock or creates an appropriate received batch record, preserving batch identity and expiry.
- Rejection/cancellation releases reservations where applicable.
- Invalid state transitions return a clear conflict response.
- Every transition writes an audit log.

## 8.2 Procurement proposal lifecycle

```text
PROPOSED → APPROVED → ORDERED_SIMULATED → RECEIVED_SIMULATED
      ↘ REJECTED
      ↘ CANCELLED
```

Clearly label simulated order and receipt actions.

## 8.3 Concurrency protection

At approval/reservation time:
1. Begin database transaction.
2. Lock relevant inventory batch rows or use an equivalent safe concurrency strategy.
3. Reload current quantities and reservations.
4. Revalidate eligibility and remaining quantity.
5. Apply reservation/status transition.
6. Insert audit record.
7. Commit.

Handle serialization/locking conflicts with a safe retry or a user-visible “inventory changed; refresh and review again” response. PostgreSQL row locks such as `SELECT ... FOR UPDATE` can protect rows being allocated; use them deliberately and keep transactions short. See PostgreSQL's transaction and row-locking guidance in the references.

---

# 9. API contract specification

Prefix all routes with `/api/v1`. Keep routers thin and response shapes consistent. Create `docs/API_CONTRACT.md` before parallel frontend/backend work.

## 9.1 Common response conventions

- JSON response.
- Consistent error shape, e.g. `{ "error": { "code": "...", "message": "...", "details": {} } }`.
- Pagination: `items`, `total`, `page`, `page_size` or a documented cursor approach.
- ISO 8601 dates/timestamps.
- IDs are opaque UUIDs.
- Never expose secrets, internal configuration or stack traces. No password or account data exists in this prototype.

## 9.2 Required endpoints

### Health and metadata
- `GET /health` — service readiness (do not leak secrets).
- `GET /api/v1/meta` — app version, demo-mode flag, supported scenario types.

### Public demo and dashboard
- `GET /api/v1/meta` — app version, demo-mode flag, mutation-enabled flag, supported scenario types and data timestamp.
- `GET /api/v1/dashboard/summary`

### Dashboard and facilities
- `GET /api/v1/dashboard/summary`
- `GET /api/v1/facilities`
- `GET /api/v1/facilities/{facility_id}`
- `GET /api/v1/facilities/{facility_id}/inventory-summary`

### Medicine and inventory
- `GET /api/v1/medicines`
- `GET /api/v1/medicines/{medicine_id}`
- `GET /api/v1/inventory` (filters: facility, medicine, status, expiry window, pagination)
- `GET /api/v1/inventory/batches/{batch_id}`
- CSV import is excluded from the no-login MVP. Add it only in a later authenticated production system, not in this hackathon build.

### Analytics
- `GET /api/v1/forecasts/stockout`
- `GET /api/v1/forecasts/stockout/{facility_id}/{medicine_id}`
- `GET /api/v1/expiry/risks`
- `GET /api/v1/anomalies` (P1)

### Redistribution and procurement
- `GET /api/v1/redistribution/options`
- `POST /api/v1/redistribution/optimise`
- `POST /api/v1/transfers`
- `GET /api/v1/transfers`
- `GET /api/v1/transfers/{transfer_id}`
- `POST /api/v1/transfers/{transfer_id}/approve`
- `POST /api/v1/transfers/{transfer_id}/reject`
- `POST /api/v1/transfers/{transfer_id}/dispatch-simulated`
- `POST /api/v1/transfers/{transfer_id}/receive-simulated`
- `GET /api/v1/procurement/recommendations`
- `POST /api/v1/procurement/proposals`
- `POST /api/v1/procurement/{proposal_id}/approve`
- `POST /api/v1/procurement/{proposal_id}/reject`

### Simulation and Digital Twin
- `GET /api/v1/network/overview` — facility nodes and simulated connections for 2D/3D view.
- `POST /api/v1/simulations/run`
- `GET /api/v1/simulations/{scenario_id}`
- `GET /api/v1/simulations/{scenario_id}/comparison`

### AI and audit
- `POST /api/v1/assistant/chat`
- `GET /api/v1/audit-logs`

Do not implement every endpoint as a placeholder returning hard-coded data. If an endpoint is not implemented, do not expose a misleading success response.

## 9.3 API contract rules

- API response fields are defined in Pydantic schemas and mirrored in TypeScript types.
- The frontend may not calculate authoritative values differently from backend calculations.
- Use enums for status and risk values.
- Include `as_of`, `algorithm_version`, `warnings` and `reason_codes` for analytics endpoints where applicable.
- There are no authentication-related 401 responses in this prototype. Use 403 only when demo mutations are disabled by configuration, 404 for absent records, 409 for state/concurrency conflicts, 422 for invalid request data and 500 only for unexpected errors.
- Add request-size limits and CSV row/column validation if importing.

---

# 10. Frontend UX and visual design specification

## 10.1 Design intent

The application must look like a credible regional hospital supply operations platform:
- professional, calm, restrained and information-dense;
- not a generic SaaS template;
- not completely white;
- not colourful, playful, neon, glassmorphic or overly decorative;
- high readability and strong status hierarchy;
- desktop-first for coordinators, responsive down to tablet/mobile;
- clean tables and charts are more important than decoration.

## 10.2 Suggested visual system

Treat these as design tokens to validate in the browser, not unchangeable aesthetic rules:

| Token | Suggested value | Use |
|---|---|---|
| App background | `#EEF2F4` | Main canvas, soft cool neutral |
| Primary surface | `#F8FAFB` | Cards and content panels |
| Secondary surface | `#E5ECEF` | Filter wells and quiet sections |
| Sidebar | `#172B3A` | Deep blue-grey navigation |
| Sidebar active | `#24465A` | Selected navigation |
| Primary | `#2D6B86` | Primary buttons/links |
| Secondary accent | `#397D7A` | Secondary information |
| Main text | `#1F2D36` | Primary typography |
| Muted text | `#62727D` | Secondary text |
| Border | `#D5DEE3` | Dividers and card outlines |
| Critical | `#B54747` | Critical stockout/blocked status |
| Warning | `#B7791F` | Warnings/near expiry |
| Success | `#2F765F` | Feasible/approved/resolved |
| Info | `#477B9A` | Informational indicators |

Use status text and icons as well as colour. Check WCAG contrast. Avoid bright red/green fills over large surfaces.

Typography: Inter or a similarly legible sans-serif. Use consistent heading and body scale. Use tabular numerals for quantities and dates where helpful.

Component style:
- 8–10px card radius; avoid excessive pill-shaped surfaces.
- thin neutral borders; subtle shadows only where needed.
- consistent 8px spacing rhythm.
- tables with sticky headers only when useful, row hover, sort, filter and pagination.
- clear empty, loading, error and stale-data states.
- buttons must have clear action labels and disabled/loading state.
- avoid decorative gradients, glowing neon lines or excessive animation.

## 10.3 Direct-entry no-login experience

- `/` redirects to `/overview` or renders the Overview page directly.
- There is no login, signup, logout, password reset, account page, avatar/profile menu or protected route.
- A first-time visitor sees the complete demo dashboard immediately; do not show onboarding that blocks access.
- The header displays `DEMO MODE · SYNTHETIC DATA`, selected network/date filters and a scenario selector.
- A visible `Reset demo` control may be provided, but it must require confirmation and may only reset the synthetic demo dataset.
- Facility selection is a filter for the data being viewed. It is not a user identity, account or security permission.
- All main navigation routes must be reachable without credentials.

## 10.4 App shell

- Left sidebar around 232–256px on wide desktop; collapsible on narrower screens.
- Top header with page title/breadcrumb, network/date filters, scenario selector, alert summary and persistent `DEMO MODE` indicator. Do not show a demo-mode indicator, profile, login or logout control.
- Main workspace with max-width suited to data tables; avoid excessive whitespace.
- Optional right-side contextual details panel on selected workflows. The app opens directly into Overview and all pages are accessible without account setup.
- AI Copilot as a collapsible side panel or dedicated route, not a modal that blocks the operational workspace.

## 10.5 Navigation

Required pages:
1. Overview / Network Command Center.
2. Facilities.
3. Inventory.
4. Stockout Forecasts.
5. Expiry Intelligence.
6. Redistribution.
7. Procurement.
8. Digital Twin.
9. Crisis Simulation Lab.
10. AI Copilot.
11. Approvals.
12. Audit Trail.

If time is constrained, do not create twelve shallow pages. Build fewer complete workflows and provide navigation to all P0 modules first.

## 10.6 Page specifications

### Overview
- Network-level KPI cards backed by API.
- Critical stockout list with direct links.
- Consumption/forecast chart.
- Facility stock-health distribution.
- Upcoming expiry summary.
- Pending approvals and recent activity.
- All filters must affect API results, not merely change labels.

### Facilities
- Searchable/filterable facility table or cards.
- Detail view with inventory health, at-risk medicines, inbound/outbound transfers and consumption.
- Location may use synthetic coordinates and must be labelled simulated.

### Inventory
- Search by medicine, code, facility and batch.
- Filters for status, expiry window, medicine and facility.
- Show on-hand, usable, reserved, protected and available-to-transfer as distinct values where relevant.
- Batch-level drawer/detail view.
- CSV import only if validation, preview, error report and access control are implemented.

### Stockout Forecasts
- Risk table with facility, medicine, days of cover, projected stockout date, lead time, data sufficiency and risk.
- Detail chart: historical consumption and projected demand/stock.
- Display assumptions and warning banner for insufficient history.
- Provide a link to feasible donor options.

### Expiry Intelligence
- Expiry horizon filters (7/30/60/90 days).
- Batch-level projected residual quantity.
- FEFO projection and demand assumptions.
- Link at-risk batches to eligible recipient search.

### Redistribution
- Recipient need panel.
- Donor candidates with transfer quantity, donor reserve after proposal, batch expiry, route time and reason codes.
- Include rejected candidates and rejection explanation.
- Create proposal only after user review.
- Compare multiple strategies.

### Procurement
- Need, confirmed inbound, approved transfers and net requirement breakdown.
- Supplier lead-time and pack/MOQ information.
- Raw required quantity vs rounded order quantity.
- Explain procurement recommendation.

### Approvals
- Pending proposals with source, recipient, medicine, batch, quantity and rationale.
- Reviewer must see current data and a revalidation result.
- Confirm dialogs for approve/reject/dispatch/receive.
- Do not use one-click destructive actions without clear consequences.

### Audit Trail
- Actor, action, timestamp, entity, status transition and reason.
- Filters and pagination.
- Read-only presentation.

### Digital Twin
- Facility nodes/buildings, labels, status, connections and selectable details.
- 2D fallback or list view.
- Highlight proposed routes from backend transfer recommendations.
- Do not invent distance/time or claim real routing unless data is actually available.

### Crisis Lab
- Select scenario type and input parameters.
- Preview what will be simulated.
- Run against an immutable snapshot.
- Show baseline vs simulated KPIs, facility effects, shortage/exposure changes and recommended strategies.
- Clearly state “simulation only — live inventory unchanged”.
- Allow reset and compare saved runs.

### AI Copilot
- Suggested prompts and contextual scope.
- Tool-backed answers with source details and structured evidence.
- Display when a result is unavailable due to missing data/API key.
- Offer links to relevant page/records.
- No autonomous approval or mutation.

## 10.6 Accessibility requirements

Target WCAG 2.2 AA practices:
- semantic landmarks/headings;
- keyboard access for navigation, dialogs, tables and controls;
- visible focus indicator;
- labels and descriptions for every input;
- accessible names for icon-only buttons;
- sufficient text/background contrast;
- status not conveyed by colour alone;
- charts have summaries or accessible tabular alternatives;
- reduced-motion support;
- logical reading order;
- validation errors are announced and associated with inputs;
- touch targets are sufficiently large;
- 3D controls have an equivalent 2D/list interaction.

Do not claim WCAG certification unless an actual audit was completed.

---

# 11. 3D Digital Twin specification

## 11.1 Use 3D selectively

Use 3D only for the Healthcare Network Digital Twin and optionally the Crisis Lab. Keep inventory, forecasts, approvals, procurement, audit and assistant in conventional 2D UI.

The 3D scene should explain the supply network, not distract from the decision-making.

## 11.2 Visual direction

- Restrained, semi-realistic/isometric regional healthcare network.
- Consistent asset style and scale.
- Modern hospital/clinic/warehouse silhouettes.
- Neutral ground plane and simplified road/network layout.
- Clear building labels and status markers.
- Subtle route lines; no excessive glow/neon.
- Camera controls: pan, zoom, limited orbit; reset camera.
- Click/tap facility to open details.
- Select transfer to highlight donor-to-recipient route.
- Use restrained animation only to illustrate a simulated transfer.

## 11.3 Kenny/Kenney CC0 asset use

Kenney's official support page states that game assets on its asset pages are public-domain/CC0 and can be used commercially without required attribution; still check the licence included with the exact downloaded pack. Do not assume every third-party model is CC0 just because it is hosted in a model library.

Use Kenney assets selectively:
- choose a consistent pack and model style;
- prefer simple building, road, vehicle and environment assets;
- do not combine highly cartoonish props with realistic architecture;
- adjust scale, materials, roughness, lighting and composition consistently;
- if an asset looks too toy-like, replace it with procedural geometry or another verified CC0 asset rather than forcing a mismatched style;
- include a small `docs/ASSET_CREDITS.md` recording asset name, source URL, licence and modifications.

Repository limit is below 10 MB. Do not commit an entire asset bundle. Use only the few optimised assets required. Prefer procedural geometry for hospital/clinic blocks. Compress textures and models; avoid large textures and videos. If an asset is not necessary to communicate the network, omit it.

## 11.4 Technical implementation

- React Three Fiber stable version compatible with installed React major.
- Three.js and Drei.
- Load Digital Twin code and models lazily.
- Use low-poly/medium-detail meshes, instancing where useful and low draw-call count.
- Use baked/simple lighting and compressed assets.
- Limit shadows and post-processing.
- Handle WebGL unavailable/context loss gracefully with a 2D fallback.
- Do not use a huge city model or heavy environment map.
- Keep simulation and route calculations on the backend; the 3D component receives serialised nodes/edges/statuses.

## 11.5 Network data contract

A network overview response should supply:
- facility ID, code, display name, type;
- synthetic x/y or latitude/longitude coordinate;
- status;
- counts of critical/high risk medicines (not patient data);
- surplus indicators if valid;
- connection records with distance/time only if the dataset includes them;
- transfer proposal IDs and status for route highlighting.

Use a single documented coordinate system for the demo. If coordinates are abstract layout positions, label them as a schematic network, not a geographical map.

---

# 12. AI Copilot specification

## 12.1 Principle

The LLM is a language interface and explanation layer. Python services and PostgreSQL remain the source of truth.

## 12.2 Approved tools

Implement narrow, typed tools such as:
- `get_network_summary(filters)`
- `get_stockout_risks(filters)`
- `get_facility_inventory(facility_id, medicine_id)`
- `get_expiry_risks(filters)`
- `find_redistribution_options(recipient_facility_id, medicine_id, horizon)`
- `compare_supply_strategies(request)`
- `get_procurement_plan(facility_id, medicine_id)`
- `run_scenario_simulation(scenario_input)`
- `explain_recommendation(recommendation_id)`

Each tool must validate its input, enforce the tool allowlist and return structured output. The model must not be given direct database credentials or arbitrary SQL access. The assistant is read-only: it may explain and simulate, but cannot create/approve/reject/dispatch proposals or mutate inventory.

## 12.3 Prompt and response rules

System behaviour must require the assistant to:
- identify the selected facility/medicine/filter context;
- ask for missing context only when necessary;
- call a backend tool for factual values;
- cite/identify which facility, medicine and data timestamp the answer uses;
- distinguish estimates from observed values;
- state data-quality limitations;
- not invent stock quantities, delivery times, routes, savings or confidence;
- never diagnose, prescribe or recommend medicine substitutions;
- never approve or execute transfers;
- direct the operator to the relevant UI workflow for any simulated proposal or state-changing action; never claim the operator is authenticated.

## 12.4 Fallback

Core product must work without an LLM key. Provide:
- deterministic suggested queries and filters;
- rule-based intent mapping for the most common commands if simple to implement;
- prewritten explanation templates populated only by backend response fields;
- clear “AI provider unavailable” status.

Do not make the LLM a startup dependency.

## 12.5 API key and privacy

- LLM API key is server-side only.
- Never put provider secrets in React env variables exposed to the browser.
- Set a small request/token limit and handle timeout/rate-limit/provider errors.
- Send only necessary synthetic operational data to the provider.
- Avoid sending full database records or audit logs unless needed.
- Log metadata safely; do not log secrets or full sensitive prompts.

---

# 13. Security, public demo boundary and responsible implementation

## 13.1 Explicit no-login decision

**There is deliberately no login or account system in this hackathon prototype.** This is a direct-to-dashboard demonstration app similar to the FactoryVerse viewing experience.

Do not implement:
- login, registration, logout or password reset pages;
- JWT, cookies for authentication, password hashing or account sessions;
- `users` or `roles` database tables;
- role switching, RBAC, facility-scoped identity or account/profile menus;
- protected-route wrappers or frontend auth context;
- authentication endpoints or bearer-token interceptors.

The first route must render the Overview/Network Command Center directly. All product views are navigable without signing in.

This is a scope decision for a synthetic hackathon demonstration, **not a production security model**. Never connect this no-login prototype to real hospital inventory, patient records, real procurement, real dispatch or operational systems. A real deployment would require a separately designed identity, authentication, authorisation, facility-scoping, audit and governance layer before handling real data or real actions.

## 13.2 Demo-mode safety boundary

- `APP_MODE=demo` is the only supported mode for state-changing demo actions.
- Use synthetic seeded data only; no real patient, staff, supplier credential or live inventory data.
- All transfer/procurement actions must be labelled `Simulated` or `Demo` in both UI and API output.
- The UI action must require an explicit confirmation dialog showing medicine, quantity, donor, recipient and consequences.
- The backend must revalidate all domain constraints and perform transaction-safe updates/reservations; no identity/role demo-mode validation is claimed.
- Record `actor_type=demo_operator` and `actor_label=Demo Operator — simulated`; this is a static demo label, not a verified person.
- The assistant is read-only and cannot mutate proposal or inventory state.
- No real external dispatch, procurement, email, SMS or hospital-system integration is allowed.
- Provide a demo reset action with a clear confirmation; it may only reset the synthetic dataset and must be disabled outside `APP_MODE=demo`.
- If `APP_MODE` is not `demo`, state-changing demo endpoints must be disabled and return a documented `403 DEMO_ACTIONS_DISABLED` response. Read-only pages may remain available.
- Add conservative request-size limits and rate limits to public mutation, scenario and AI endpoints if deployed publicly.
- Do not store browser tokens or identity claims because no authenticated session exists.

## 13.3 API and browser security

- Secrets only in server-side environment variables.
- `.env` ignored by Git; `.env.example` contains placeholders only.
- CORS allowlist for configured frontend origin(s), not wildcard in deployed configuration.
- Validate all input using Pydantic and bound all list lengths, quantities, scenario parameters and request bodies.
- Use parameterised ORM operations; no string-built SQL from user/LLM input.
- Do not expose internal tracebacks in API responses.
- Restrict scenario types to an explicit enum/allowlist; never execute user-supplied code.
- Use HTTPS in deployed environment.
- Keep dependencies pinned and review vulnerability alerts.
- CSV import is out of scope for this no-login MVP. If added in a future version, it must have size, type, row, encoding and content validation.
- Configure public demo endpoints so they can only operate on the isolated synthetic demo dataset.

## 13.4 Audit and simulated actor labelling

Record important events:
- demo proposal created;
- simulated approval/rejection/cancellation;
- reservation created/released;
- simulated dispatch/receipt;
- simulated procurement approval/order/receipt;
- demo data reset;
- scenario created/run.

Audit records should capture `actor_type`, `actor_label`, action, target, timestamp, reason and relevant before/after state. Do not claim the static actor label identifies or authenticates a real person. Audit logs must be append-only through application logic; do not expose a general API that edits or deletes them.

---

# 14. Synthetic dataset and demo scenarios

## 14.1 Dataset size

Recommended initial seed:
- 6–8 facilities;
- 15–25 medicine catalogue products;
- 60–100 inventory batches;
- 90 days of historical consumption per selected facility/product pair;
- 3–5 suppliers;
- 10–15 incoming shipments;
- several historical simulated transfers and decisions;
- at least one example for every important risk/constraint.

Keep the dataset deterministic, compact and generated by a seed script. Use a fixed random seed if any random generation is used.

## 14.2 Mandatory demo scenarios

1. Critical shortage at Facility A; eligible donor at Facility B.
2. Donor appears to have surplus but protected reserve blocks full transfer.
3. Batch nearing expiry at one facility; another facility can consume it before expiry.
4. Batch expires before transport/receiving buffer; candidate must be rejected.
5. Supplier delivery is delayed; risk changes and procurement/redistribution are recalculated.
6. No feasible donor; procurement-only recommendation.
7. Multiple donors; compare one-donor and multi-donor plans.
8. Medicine recall; batch becomes unavailable immediately in all relevant calculations.
9. Missing/insufficient demand history; forecast is marked low-confidence/unavailable, not invented.
10. Two simultaneous transfer proposals compete for the same stock; over-allocation is prevented.

## 14.3 Demo data quality

- Make stock, batch quantities and consumption reconcile.
- Do not have a batch total that exceeds facility on-hand quantity.
- Ensure consumption is in the medicine's canonical base unit.
- Use consistent dates and time zones.
- Add explicit labels indicating that facilities, locations and records are simulated.
- Seed scenario records with known expected calculation results so tests can assert them.

---

# 15. Testing and verification plan

Testing is a release gate, not a final decoration.

## 15.1 Backend unit tests

Test pure algorithms independently:
- forecast with complete history;
- forecast with missing history;
- forecast with all-zero demand;
- demand spike;
- inbound shipment before/after predicted stockout;
- protected stock calculation;
- FEFO across two or more batches;
- expired/recall/quarantine batch exclusion;
- recipient absorption before expiry;
- supplier lead time unavailable;
- pack-size rounding and minimum order quantity;
- simulation leaves live inventory unchanged;
- scenario result is deterministic for fixed input/as-of date.

## 15.2 API integration tests

- correct status codes and response schemas;
- no login is required to load the app or access the demo views;
- demo mutation endpoints are disabled when `APP_MODE` is not `demo`;
- invalid IDs and filters handled;
- invalid state transitions rejected;
- approvals create reservations exactly once;
- rejection releases reservations;
- dispatch and receipt update simulated ledger correctly;
- concurrent approvals cannot over-allocate;
- AI tool cannot call a mutation tool or perform state-changing actions.

## 15.3 Frontend tests

- loading, empty, error and success states;
- filters and search actually change fetched results;
- tables show backend response values;
- forms show validation messages;
- approvals require confirmation;
- AI responses show evidence and unavailable-provider fallback;
- scenario run shows simulation-only warning;
- 3D fallback appears when WebGL is unavailable;
- keyboard navigation and accessible names work.

## 15.4 End-to-end tests (Playwright)

At least these flows:
1. Open `/` directly → dashboard loads without login → open critical forecast → inspect recommendation.
2. Open redistribution → compare candidates → create a demo proposal.
3. Open proposal review → confirm the clearly labelled simulated approval → reservation appears and audit event is recorded with the static demo-operator label.
4. Simulate dispatch and receipt → recipient/donor inventory updates correctly.
5. Run demand-surge scenario → compare baseline vs simulation → live inventory remains unchanged.
6. Recall a batch → it disappears from usable/transferable inventory.

## 15.5 Quality gates

Before declaring a milestone complete:
- backend tests pass;
- frontend tests pass;
- type checking passes;
- lint/format checks pass;
- app starts with documented local commands;
- no hard-coded operational metrics in UI;
- critical workflow can be completed from UI;
- no unhandled console errors;
- no secrets in repository;
- repository size check passes at final release.

Aim for strong coverage of critical domain services; a numeric coverage target is only meaningful if the tests exercise meaningful behaviour. Do not write shallow tests merely to inflate coverage.

---

# 16. Efficiency and performance

- Use SQL indexes for common filters and joins.
- Avoid N+1 queries; aggregate dashboard values in backend queries/services.
- Paginate inventory and audit tables.
- Cache forecasts only with a clear invalidation strategy; include `as_of` and algorithm version.
- Recalculate relevant analytics after inventory movements/reservations/shipments change.
- Do not run the optimiser or LLM on every page render.
- Debounce free-text search.
- Use lazy loading for routes and 3D module.
- Optimise images/models and avoid huge assets.
- Use React memoisation only where measured/needed; do not overuse it.
- Use bounded timeouts and graceful error handling for external APIs.
- Do not introduce Redis/background workers unless the current implementation demonstrably needs them.

---

# 17. Parallel development with Claude Code — accelerated, controlled and credit-aware

The owner explicitly wants parallel sessions to reduce elapsed build time. This plan therefore uses **three active sessions total during short, independent implementation waves**: one lead plus two workers. This is the recommended speed-balanced mode, not a permanent always-on setup. Parallel workers make additional model calls and can consume more total quota; they save wall-clock time only when their work is genuinely independent.

## 17.1 Operating modes

| Mode | Active sessions total | Model allocation | Use |
|---|---:|---|---|
| **Recommended speed-balanced burst** | **3** | Lead Sonnet + Worker A Sonnet + Worker B Sonnet | Independent backend and frontend tasks with frozen contracts; run in short waves, then stop workers |
| Credit-conservative | 2 | Lead Sonnet + one Sonnet worker | When quota is low, work is only partly independent, or integration needs attention |
| Emergency low-usage | 1 | One Sonnet lead | When quota is nearly exhausted or tasks modify shared files |
| Specialist review | 2 briefly | Lead Sonnet + one Opus reviewer | Only for an unresolved high-severity algorithm/security/concurrency issue or a focused final audit |
| Avoid | 4+ active by default | Multiple models/sessions | High context duplication, increased usage, merge conflicts and coordination cost |

**Do not interpret three sessions as three workers.** The recommended burst is one lead and two workers. Stop each worker as soon as its ticket is complete. Do not leave idle sessions open.

## 17.2 Current immediate parallel wave — use this first

The owner reported this current state:
- M0 scaffold completed.
- M1 frontend/backend foundation completed.
- WA-1 forecasting engine implemented.
- M2 schema, seed data and analytics inputs implemented.
- M3 backend includes authentication, RBAC and read APIs.
- WA-2 expiry engine is awaiting review/merge.
- M3 frontend shell and pages exist, including login pages.
- Gates, documentation and a local M3 commit exist.

These are reported statuses, not independently verified facts. The lead must inspect the repository and tests first. **Do not rebuild completed foundations or blindly overwrite working modules.**

Run this bounded three-session wave after the lead completes a brief repository audit and freezes file ownership:

| Session | Model / effort | Exact current task | Ownership boundary |
|---|---|---|---|
| **Lead / integrator** | Sonnet 5.5 High | Audit repository; remove backend auth/JWT/RBAC/user-role schema/API; retain and verify read APIs; establish no-login demo-mode boundary; own shared contracts, migrations and integration; maintain task board | Backend auth/security files, shared schemas/contracts, migrations, app bootstrap, docs and root configuration. Do not edit Worker A service/test files or Worker B presentation files during their assigned work. |
| **Worker A — engine reviewer** | Sonnet 5.5 High | Independently review existing WA-1 forecasting and WA-2 expiry/FEFO implementations against the implementation plan; run existing tests; add missing boundary tests; fix only defects within assigned forecast and expiry service/test files; report what is complete vs unsupported | Forecasting and expiry/FEFO service modules and their isolated unit tests only. No shared schema, migrations, API routers, frontend, root dependencies or unrelated services. |
| **Worker B — frontend no-login + visual quality** | Sonnet 5.5 Medium; High only for complex data-state interactions | Preserve useful shell/pages, remove login/signup/auth context/protected routes/token/profile UI, route `/` directly to Overview, implement the professional healthcare design system, make existing pages use current read APIs where contracts exist, add loading/error/empty states and UI tests | Assigned `frontend/src/**` shell, routing, design tokens, login removal and current M3 pages/tests only. No backend, shared DTO/contracts, root package/lockfile or database edits. |

Lead must create a short task ticket and provide each worker only relevant specification sections and exact paths. If audit shows file overlap, narrow the ticket or sequence it; do not allow both sessions to modify the same file.

### Current wave completion gates

The lead may integrate Worker A and Worker B separately. Do not merge both outputs simultaneously or skip review.

**Gate A — WA-1 / WA-2:**
- Forecast output handles zero demand, missing/incomplete history, confirmed inbound timing and data sufficiency.
- No fake confidence/accuracy values are emitted.
- Expiry/FEFO projection does not double-count demand across batches.
- Expired, recalled, quarantined and damaged batches are excluded.
- Test output is recorded with exact commands and exit codes.

**Gate B — no-login M3:**
- `/` opens Overview directly with no credential prompt.
- No login/signup/logout/password reset/profile UI remains.
- No auth context, JWT, RBAC, protected routes, bearer interceptor, auth endpoints, user/role table or user/role migration remains in the active schema.
- Existing useful read APIs and views are preserved.
- `DEMO MODE · SYNTHETIC DATA` is visible.
- Mutating demo actions are clearly labelled simulated and disabled when `APP_MODE` is not demo.
- UI has professional healthcare styling and no hardcoded operational KPI values on live paths.

## 17.3 The lead's required setup before launching workers

The lead does not need to re-scaffold work that already exists. Inspect and verify first. Before implementation workers edit production code, the lead must:
1. Check `git status`, current branch, recent commit and worktree list.
2. Inspect the actual frontend/backend folder structure.
3. Identify completed, partial, untested and broken items in `docs/TASK_BOARD.md` (create if absent).
4. Freeze the API/data contracts already in use; record any required changes.
5. Create/update `docs/DOMAIN_RULES.md`, `docs/API_CONTRACT.md`, `docs/ARCHITECTURE.md` and `docs/DECISIONS.md` only where absent or stale.
6. Assign exact file ownership and task IDs.
7. Record baseline test/lint/typecheck/build commands.
8. Verify the no-login scope and ensure no real data or secret is needed.

Do not make every worker reread the full plan. Point to specific sections and exact source files.

## 17.4 File ownership and conflict prevention

| Role | Owns | Must not change without lead approval |
|---|---|---|
| Lead | Shared contracts, API schemas, enums, migrations, app bootstrap, demo-mode guard, root manifests/lockfiles, cross-module integration, task board and release scripts | Do not silently rewrite worker-owned modules. Request a handoff or create a new bounded ticket. |
| Worker A — backend engines | Explicitly assigned forecasting/expiry/redistribution/procurement/simulation service directories and matching tests | Frontend, shared schemas, migrations, API routers, root manifests, auth removal, unrelated services. |
| Worker B — frontend | Explicitly assigned `frontend/src/features/**`, pages, components and matching UI tests | Backend, shared DTOs, API contract, root package files/lockfiles, migrations, demo-mode backend guard. |
| Worker C — later 3D/simulation UI | `frontend/src/features/digital-twin/**` and assigned visual simulator files after DTO freeze | Backend simulation logic, shared DTOs, root dependency files, unrelated pages. |
| QA reviewer | Read-only source review; report and optional isolated test-only changes if specifically assigned | Production code, schema/contracts, dependency files, migrations and deployment. |

**One file has exactly one active owner at a time.** The lead owns shared files. Workers must send a change request rather than directly changing a shared file.

## 17.5 Later dependency-aware parallel waves

### Wave 0 — Audit and no-login cleanup

- Lead: inspect repo, remove backend auth/RBAC, preserve read APIs, own migrations/contracts and demo-mode guard.
- Worker A: review/fix existing forecasting and FEFO services with tests.
- Worker B: no-login frontend cleanup and professional app shell/pages.

### Wave 1 — P0 intelligence and data UI

Run once current M3 gates pass and API contracts are stable:
- Lead: integrate/read API contract, database consistency, dashboard aggregates and vertical-slice acceptance.
- Worker A: implement/review redistribution feasibility and procurement calculations, with pure unit tests.
- Worker B: build inventory, stockout, expiry, redistribution and procurement UI against frozen TypeScript DTOs. Use API data; development fixtures stay in tests only.

### Wave 2 — transaction workflow

- Lead: own endpoint orchestration, transaction boundaries, reservation policy, migration changes and final integration.
- Worker A: implement transfer/procurement state transition service and concurrency-focused tests in assigned service files only.
- Worker B: implement Approvals and Audit views using frozen endpoints and confirmation dialogs. No identity/role claims; label operator action simulated.

If Worker A requires a shared model/migration change, it sends a change request. Lead implements the change or assigns a separate ticket after the current wave.

### Wave 3 — simulation and Digital Twin

Only after P0 flows are accepted:
- Lead: freeze `NetworkDTO` and `ScenarioResultDTO`, own simulator API and cross-module integration.
- Worker A: implement isolated deterministic scenario simulation service and tests against immutable snapshots.
- Worker B or Worker C: build Crisis Lab UI and 2D/3D Digital Twin using frozen DTOs. Build the 2D fallback first; lazy-load 3D.

Do not run 3D UI and simulator backend against an invented contract.

### Wave 4 — AI Copilot

Use one primary session for tool contract and integration, with at most one worker for isolated chat UI. Keep the tool list read-only. LLM does not create, approve, reject or dispatch transfers. Implement fallback before the optional live provider.

### Wave 5 — QA, security and release

- First run deterministic tests and build commands.
- Use one fresh Sonnet session as read-only reviewer of bounded changed files and evaluation evidence.
- Use Opus only if a P0/P1 issue remains ambiguous or unresolved after a precise Sonnet correction.
- Lead fixes defects, reruns regressions and freezes the submission.

## 17.6 Worktree / one-branch submission rule

The hackathon rule requires the submitted public GitHub repository to contain one branch. Prefer Claude Code's isolated worktrees for parallel development only if the rules concern the submitted remote branches, not every temporary local worktree branch. **If organisers interpret one branch as including local branches during development, do not use worktrees; use sequential sessions on `main`.**

Before using worktrees, check `claude --help` for `--worktree` support. Official Claude Code guidance describes `claude --worktree <name>`; syntax may vary by version.

Example:

```bash
claude --worktree backend-engines
claude --worktree frontend-ui
```

Rules:
1. Lead commits frozen contracts to `main` before workers start.
2. Each worker gets an isolated worktree and exact ownership.
3. Workers must not push to GitHub, deploy or create remote branches.
4. Workers return local commit hash, changed-file list, tests and contract-change requests.
5. Lead reviews and integrates one worker at a time.
6. Run affected tests on `main` after integration.
7. Remove temporary worktrees and local branches after successful integration if permitted.
8. Never copy production `.env`, API credentials or patient/real inventory data to worktrees.
9. Before submission verify `git ls-remote --heads origin` shows only `main`.

## 17.7 Worker task contract

Every task must include:
- Task ID and severity (S0–S3).
- Model and effort setting.
- Exact objective and why independent.
- Authoritative document sections (not “read everything”).
- Exact allowed and forbidden paths.
- Frozen input/output contracts and assumptions.
- Required behaviour and explicit non-goals.
- Edge cases and failure modes.
- Tests and exact commands.
- Acceptance criteria.
- No-push/no-deploy rule.
- Handoff format and stop condition.

## 17.8 Severity, priority and model effort are different

Use these definitions consistently:

| Severity | Meaning | Response |
|---|---|---|
| **S0 — Blocker** | Data integrity failure, login reintroduced, unsafe/invalid transfer, live data mutated by simulation, secret exposed, repo rule broken | Stop merge/release immediately; lead must resolve before any dependent work |
| **S1 — Critical** | Incorrect forecast/FEFO/procurement calculation, donor reserve breach, invalid state transition, important API contract mismatch, broken critical path | Fix before milestone acceptance; Sonnet High, Opus only if unresolved |
| **S2 — Major** | Feature incomplete, significant UI/data-state problem, missing required test, accessibility blocker | Fix before claiming feature complete; Sonnet Medium/High depending on complexity |
| **S3 — Minor** | Visual polish, copy, small non-blocking enhancement | Fix only after P0/P1; Sonnet Medium or Haiku Low for mechanical docs |

Product priority labels remain P0 (mandatory), P1 (differentiator) and P2 (stretch). Severity describes defect impact. Model effort (Low/Medium/High) describes reasoning depth. Do not confuse them.

## 17.9 Mandatory worker completion report

Each worker returns:
1. Task ID and status: complete / partial / blocked.
2. Exact files changed.
3. Contract version used.
4. Behaviour implemented and non-goals preserved.
5. Exact command(s) run and exit code.
6. Test names and important cases covered.
7. Known limitations and assumptions.
8. Shared-contract/migration/dependency change requests.
9. Local commit hash and explicit confirmation: no push, no deploy.
10. Suggested severity of any remaining defect.

Lead rejects handoffs without evidence or with silent scope expansion.

# 18. Claude model selection, severity and credit allocation — Sonnet-first, parallel by design

This section is the authoritative model policy for v4. The user has limited Claude usage and wants faster completion with parallel sessions. Use Sonnet as the default engineering model. Use Opus only for targeted specialist review. Parallel sessions accelerate wall-clock completion but are not free; each session/subagent makes its own model calls and can increase total quota use.

## 18.1 Current model availability and recommendation

As checked against Anthropic's official model documentation on 7 December 2026, the current lineup includes Claude Sonnet 5.5, Claude Opus 5.5, Claude Haiku 5.5 and Claude Fable 5.2. Exact availability depends on plan, region and Claude Code version. Use `/model` in the user's account as the final source of truth.

**Main model: latest Sonnet available (Sonnet 5.5 if shown).** It is the speed/capability/cost balance for most well-scoped coding tasks. Keep the primary orchestration session on Sonnet.

| Model | Assign to | Avoid for |
|---|---|---|
| **Sonnet 5.5 / newest available Sonnet** | Main lead, backend and frontend workers, implementation, integration, debugging, test writing, most reviews | Vague tasks without tests/contracts; unreviewed high-risk state changes |
| **Opus 5.5** | One targeted specialist review of a hard S0/S1 issue: concurrent inventory allocation, non-obvious FEFO/forecast correctness, security boundary, difficult integration failure | Routine React components, documentation, every worker or continuous main session |
| **Haiku 5.5** | File inventory, simple docs formatting, link checking, small mechanical extraction/summarisation | Forecast/FEFO/redistribution/procurement logic, DB concurrency, security design, architecture |
| **Fable 5.2** | Not needed for this hackathon build | Routine work; its higher cost is not justified by the current bounded plan |

## 18.2 Model, effort and severity matrix

Severity and effort are not the same. A defect can be S0 but require a short fix; a complex P2 UI refinement can require medium effort. Assign both separately.

| Task | Severity if wrong | Model | Effort |
|---|---|---|---|
| Repository audit and cleanup | S0 for branch/secret/auth boundary violations | Sonnet | Medium/High |
| No-login route and removal of auth artifacts | S0 | Lead Sonnet | High |
| Database schema/migration/inventory ledger | S0/S1 | Lead Sonnet | High |
| Forecasting calculations | S1 | Sonnet worker | High |
| Expiry/FEFO calculations | S1 | Sonnet worker | High |
| Redistribution quantities/eligibility | S0/S1 | Sonnet worker | High |
| Procurement/inbound accounting | S1 | Sonnet worker | High |
| Concurrent reservation/approval | S0 | Sonnet first; one Opus escalation only if unresolved | High |
| Read API endpoints and DTO mapping | S1 | Sonnet | Medium/High |
| Professional 2D dashboard UI | S2 | Sonnet | Medium |
| 3D Digital Twin presentation | S2 | Sonnet | Medium |
| Scenario simulation immutability | S0 | Sonnet; Opus if test evidence reveals unresolved risk | High |
| AI Copilot tool allowlist | S0/S1 | Sonnet | High |
| Accessibility and empty/error states | S2 | Sonnet | Medium |
| README formatting and link checks | S3 | Haiku or Sonnet | Low |
| Independent final review | S0–S2 findings | Fresh Sonnet | Medium/High |
| Focused unresolved security/concurrency audit | S0/S1 | Opus | High (one review) |

## 18.3 Exact assignment for active work

**Lead — Sonnet 5.5 High:** audit repo, preserve existing work, remove backend auth/RBAC, own shared contracts/migrations/demo guard, integrate, maintain main and run release gates.

**Worker A — Sonnet 5.5 High:** review/repair WA-1 forecasting and WA-2 expiry/FEFO in isolated service/test paths; later take redistribution/procurement, then simulation service.

**Worker B — Sonnet 5.5 Medium:** remove frontend login and protected-route UI; build a restrained, polished healthcare shell and pages against exact contracts; later take read-only data pages, approvals/audit UI, then Digital Twin/Crisis Lab UI.

**Haiku — optional and short-lived:** documentation formatting/link inventory only. Do not start a permanent Haiku worker.

**Opus — not a regular session:** use only after a precise Sonnet attempt, actual failing evidence and one targeted correction leave a high-severity defect unresolved. Opus returns a diagnosis/recommended minimal fix; Sonnet/lead applies and tests it.

## 18.4 Usage and billing distinctions

- Claude subscription / seat: inspect `/usage`; limits and relative consumption vary by plan, model, effort, context, tools, agents and concurrent sessions.
- Anthropic API billing: use `/cost` where supported and the API Console billing view. API prices are per token and do not translate into subscription message/usage limits.
- Do not promise a fixed “credits saved” percentage or convert API price into subscription quota.

As listed in Anthropic's official model overview on 7 December 2026, base API pricing is approximately:

| Model | Input / million tokens | Output / million tokens |
|---|---:|---:|
| Sonnet 5.5 | $2 | $10 |
| Opus 5.5 | $4 | $20 |
| Haiku 5.5 | From $0.10 | From $0.50 |

These are API prices only. Prompt caching, prompt size tiers, long context and provider billing can alter cost. Verify live pricing before API spend.

## 18.5 Effort settings

- **Low:** formatting, simple docs, file inventory, small mechanical edits.
- **Medium:** ordinary frontend components, CRUD/read APIs, routine debugging, bounded integration.
- **High:** forecasts, FEFO, redistribution, procurement, data migrations, transactions, demo-mode safeguards, scenario isolation, AI tool safety and final integration.
- **XHigh/Max:** avoid by default; one targeted unresolved S0/S1 diagnosis only if the account supports it and High failed.

Do not set every session to the highest effort. Use High for backend correctness and Medium for ordinary UI. The task contract and tests matter more than escalating effort indiscriminately.

## 18.6 Session and context hygiene

Check current CLI support before using commands:

```text
/model          # available models
/effort         # inspect/change effort if supported
/usage          # subscription usage
/cost           # API spend where supported
/context all    # inspect current context
/compact        # continue same task with compressed context
/clear          # start a distinct task with fresh context
```

Rules:
1. Keep root `CLAUDE.md` short (target under 100 lines); put detailed information in `docs/`.
2. Give each worker only relevant plan sections and assigned paths.
3. Avoid whole-repository scans repeated by every worker.
4. Capture task handoff before `/clear` or stopping a worker.
5. Use `/compact` only when continuing the same task; compaction itself can use tokens.
6. Check `/usage` before and after each three-session burst.
7. Stop workers after handoff; idle sessions are not useful.
8. Never ask three agents to implement the same component as a “comparison”; it duplicates usage and creates selection work.
9. One correction cycle with exact failure evidence is expected. After a second unsuccessful correction, stop and diagnose/escalate rather than prompt-looping.

## 18.7 Recommended budget policy

**Start with one three-session burst** for the already-started work: lead Sonnet High + Worker A Sonnet High + Worker B Sonnet Medium. Record usage before/after.

If usage cost is tolerable and the time saved is real, repeat three-session bursts for independent backend/frontend work.

If usage drops sharply, use lead + one worker and alternate backend/UI tasks. If usage is very low, continue one Sonnet lead session and do not use Opus unless an S0/S1 defect justifies it.

Parallelism is a time optimisation, not a quota optimisation. The best outcome is the fewest model calls needed to pass tests and deliver a correct vertical slice.

Official references (verify current availability/pricing before use):
- https://platform.claude.com/docs/en/models/overview
- https://support.claude.com/en/articles/14554000-claude-code-power-user-tips
- https://support.claude.com/en/articles/14552983-models-usage-and-limits-in-claude-code

# 19. Current repository status and immediate correction

The following progress was reported by the project owner on 7 December 2026. These are reported statuses, not independently verified by this document; the lead session must confirm them against the repository, tests and Git history.

| Reported work | Disposition in v4 |
|---|---|
| M0 scaffold project | Preserve; inspect and verify only. |
| M1 frontend/backend foundation | Preserve; verify the app still starts after no-login changes. |
| WA-1 forecasting engine | Preserve; review acceptance tests and API/data dependencies. |
| M2 schema, seed and analytics inputs | Preserve useful schema/seed work; remove any users/roles schema introduced only for login. |
| M3 backend auth, RBAC and read APIs | Keep the read APIs; remove auth endpoints, JWT/security dependencies, user/role models and RBAC/facility-scope logic. |
| WA-2 expiry engine | Review tests and merge only after FEFO/expiry acceptance criteria pass. |
| M3 frontend shell and login pages | Preserve the shell and useful views; delete login/signup pages, protected routes, auth context, token storage, profile menu and login navigation. Root must open Overview directly. |
| Gates, docs and local M3 commit | Preserve history; add a new corrective commit. Do not rewrite or force-push existing history. |

## 19.1 Immediate no-login correction task — do this before the next feature

1. Inspect the exact current tree and `git status`; do not assume the report is complete.
2. Search the repository for `login`, `logout`, `signup`, `password`, `JWT`, `auth`, `RBAC`, `users`, `roles`, `ProtectedRoute`, `AuthProvider`, bearer-token interceptors and role checks.
3. Remove login/signup/logout pages and routes; route `/` directly to `/overview`.
4. Remove auth context/providers/hooks, protected-route wrappers, token storage, auth API client methods, bearer-token interceptors and user/profile menu elements.
5. Remove auth endpoints from FastAPI and delete unused auth dependencies from manifests/lockfiles.
6. Remove `users` and `roles` models and any `created_source`, `reviewed_by_label` or `actor_label` foreign keys. Replace audit attribution with clearly labelled static demo metadata (`actor_type`, `actor_label`); do not invent a verified identity.
7. If an auth migration has not been applied or shared, remove it cleanly. If it has been applied to the current database or is part of committed history, do not rewrite that migration; create a forward Alembic migration that removes the unused auth tables/columns. For a disposable synthetic local database, a documented reset/reseed is acceptable after confirming no useful data will be lost.
8. Replace role-based approval with a visible confirmation action labelled `Simulate approval` / `Simulate rejection`. Backend domain constraints and transaction safety remain mandatory; the action is not identity-authorised.
9. Add `APP_MODE=demo` and a demo mutation guard. Mutation/reset endpoints must only work against seeded synthetic data when demo mode is enabled. If demo actions are disabled, return `403 DEMO_ACTIONS_DISABLED`.
10. Update UI copy, README, tests, docs and screenshots so no login or role-based functionality is claimed.
11. Run backend tests, frontend typecheck/lint/tests and a browser smoke test proving the app opens directly without credentials.
12. Commit the corrective work on `main`. Do not delete or rewrite the existing M3 commit.

**Do not continue to a new feature until this correction passes.** It is a scope correction to existing work, not a reason to rebuild the foundation.

---

## 19.2 Exact next execution sequence for the reported current repository state

Do not restart M0/M1/M2 or rebuild the working forecast/expiry engines. Use this sequence after the repository audit:

| Order | Owner | Model / effort | Action | Gate |
|---:|---|---|---|---|
| 1 | Lead | Sonnet Medium | Verify reported files, tests, active branch, local M3 commit, dependency versions and worktree state. Create/refresh `docs/TASK_BOARD.md`. | Existing work is mapped to actual code and commit evidence. |
| 2A | Lead | Sonnet High | Remove backend auth/JWT/RBAC/users/roles while preserving read APIs. Apply a forward migration if needed; protect demo mutations with `APP_MODE=demo`. | No auth artefacts remain in active code/schema. |
| 2B | Worker A | Sonnet High | Review WA-1 forecast implementation and WA-2 expiry/FEFO handoff; add missing tests and fix defects only in owned engine files. | Forecast/FEFO gates pass with exact test evidence. |
| 2C | Worker B | Sonnet Medium | Remove login/protected routes/profile UI; route directly to Overview; preserve shell/pages; implement professional design tokens and high-quality dashboard states. | App opens without credentials and visual shell meets UI checklist. |
| 3 | Lead | Sonnet High | Integrate Worker A first, run engine regression tests. Integrate Worker B next, run frontend typecheck/tests/build and browser smoke test. | No regression; M3 no-login gates pass. |
| 4 | Lead + Worker A + Worker B | Sonnet | Freeze API/DTO contracts and start M4–M6 work in independent backend and frontend scopes. | Real API data flows through complete P0 vertical slices. |
| 5 | Lead + workers | Sonnet | Complete approval/ledger, then simulator/network DTO, then Digital Twin/Crisis Lab UI. | Simulation is isolated from live demo ledger; routes and metrics reflect API. |
| 6 | Lead | Sonnet High | Integrate AI Copilot using read-only tools and deterministic fallback. | Main workflows work without LLM key. |
| 7 | Fresh reviewer; Opus only if needed | Sonnet Medium/High; targeted Opus High | Independent rubric review, critical issue escalation, final regression and repository freeze. | Evidence exists for all six evaluation criteria. |

### Important integration ordering

- Worker A and Worker B can work in parallel only after the lead freezes the current ownership list and API types.
- Integrate one worker at a time. Do not ask a worker to merge another worker's output.
- Do not add the 3D package before the existing React version and package tree are checked.
- Do not spend time on the AI Copilot while core P0 calculations are failing.
- If the reported WA-1/WA-2 code is already correct and fully tested, accept it after review; do not rewrite it just to create work.

## 19.3 Milestone ownership, model, effort and severity matrix

This matrix lets the lead dispatch the right work to the right session. It is a planning guide; the lead must confirm actual file boundaries after repository inspection.

| Milestone | Primary owner | Supporting session | Model / effort | Default severity if incorrect | Parallelism |
|---|---|---|---|---|---|
| M0 Repository audit/project lock | Lead | None | Sonnet Medium | S0 for secrets/branch/repo rule violations | Sequential |
| M1 Full-stack foundation | Lead | Frontend/backend worker only for separate app setup | Sonnet Medium | S1 | Sequential until contracts freeze |
| M2 Schema and deterministic seed | Lead | Optional read-only data QA | Sonnet High | S0/S1 | Avoid parallel schema edits |
| M3 No-login shell + read APIs | Lead | Worker A engines; Worker B frontend | Lead Sonnet High; A High; B Medium | S0 for login/auth left active, S1 for API mismatch | Three-session short burst |
| M4 Stockout forecast | Worker A | Lead owns API integration; Worker B forecast UI | A Sonnet High; B Sonnet Medium | S1 | Backend and UI parallel after DTO freeze |
| M5 Expiry/FEFO | Worker A | Worker B expiry UI | A Sonnet High; B Sonnet Medium | S1 | Separate backend/UI file groups |
| M6 Redistribution/procurement | Worker A | Worker B redistribution/procurement UI | A Sonnet High; B Sonnet Medium; lead contract owner | S0/S1 | Parallel after domain/API freeze |
| M7 Approval/ledger workflow | Lead owns state contracts/integration | Worker A service/tests; Worker B Approvals/Audit UI | Sonnet High for backend; Medium for UI | S0 | Three-session short burst, separate ownership |
| M8 Digital Twin | Lead owns network DTO; Worker B owns scene | Worker A optional network service tests | Sonnet Medium; High only for data mapping defects | S2 | Parallel after NetworkDTO freeze |
| M9 Crisis Simulator | Worker A backend | Worker B Crisis Lab UI; lead owns scenario contracts | A Sonnet High; B Sonnet Medium | S0 for live-state mutation | Parallel after immutable-snapshot contract |
| M10 AI Copilot | Lead | Optional Worker B isolated chat UI | Sonnet High; Opus only if hard tool-safety flaw | S0/S1 | Mostly sequential to protect tool contract |
| M11 Evaluation hardening | Lead | Fresh Sonnet reviewer; Opus targeted only if needed | Sonnet Medium/High; Opus High | S0–S2 | Independent read-only review |
| M12 Submission freeze | Lead | Haiku optional for link/format scan | Sonnet Medium; Haiku Low | S0 for repo/branch/size/secret violations | Sequential |

**Severity definitions:** S0 = stop merge/release; S1 = fix before milestone acceptance; S2 = fix before feature completion; S3 = polish after P0. Product priority P0/P1/P2 is independent of defect severity. Effort Low/Medium/High is independent of both.

# 20. Milestone-by-milestone implementation plan

## Milestone 0 — Repository audit and project lock

**Lead only. Do not spawn implementation workers yet.**

Tasks:
1. Inspect current repository state, current branch and tracked files.
2. Identify any existing code/assets worth preserving.
3. Confirm public GitHub repository and `main` branch.
4. Add a size/asset policy.
5. Create this plan, a concise `CLAUDE.md`, architecture/domain/API docs and decisions log.
6. Select stable dependency versions compatible with one another.
7. Establish environment variables and local startup command.
8. Decide the exact synthetic scenarios and deterministic seed strategy.

Acceptance:
- No destructive changes.
- All contracts are documented.
- No worker has started implementation against undefined fields.
- A clean baseline commit exists on `main`.

## Milestone 1 — Full-stack foundation

Tasks:
1. Scaffold Vite React TypeScript frontend.
2. Scaffold FastAPI backend.
3. Add PostgreSQL Compose service and health check.
4. Add SQLAlchemy engine/session and Alembic migration baseline.
5. Add Pydantic settings/config.
6. Add `/health` endpoint and frontend API client.
7. Add CORS for local frontend origin.
8. Add lint, format, typecheck and test commands.
9. Verify fresh clone setup.

Acceptance:
- Frontend starts.
- Backend starts.
- PostgreSQL is reachable.
- Health endpoint works.
- No secret is required to start the core application.
- Tests/lint commands are documented.

## Milestone 2 — Domain schema and deterministic demo data

Tasks:
1. Implement tables/models and migrations.
2. Add medicine catalogue and facilities.
3. Add batch-level stock.
4. Add 90-day consumption data.
5. Add supplier lead times and shipments.
6. Do not create users/roles tables; verify no authentication schema exists.
7. Add seed script with fixed values/seed.
8. Add integrity validation after seeding.
9. Add reset-demo-data command that is clearly restricted to demo mode.

Acceptance:
- Seed runs repeatedly without duplicate rows or inconsistent totals.
- Inventory quantities reconcile.
- Dates and units are consistent.
- Every mandatory demonstration scenario exists.
- No real patient data exists.

## Milestone 3 — Inventory read APIs and frontend data foundation (no login)

Tasks:
1. Implement facilities/medicine/inventory endpoints.
2. Implement filters, sorting and pagination.
3. Verify read APIs expose only synthetic demo data; no account/facility identity scoping is implemented.
4. Add TypeScript API types matching Pydantic schemas.
5. Add TanStack Query hooks and loading/error/empty states.
6. Build app shell, sidebar, header and design tokens.
7. Build facility and inventory pages.
8. Route `/` directly to `/overview`; remove any login page, auth provider, protected route, profile menu or token handling.

Acceptance:
- UI values come from APIs.
- Search/filter/pagination work.
- App opens directly to Overview with no credentials.
- No login/account/JWT/RBAC/profile UI or auth API remains.
- Facility selector filters data only; it is not an identity boundary.
- UI is keyboard navigable and responsive.

## Milestone 4 — Stockout forecast engine

If WA-1 forecast implementation already exists, do not duplicate it. Review the existing service against the acceptance criteria below, add only missing tests/fixes, and record the verified status in `docs/TASK_BOARD.md`.

Tasks:
1. Implement data preparation and completeness diagnostics.
2. Implement ADC calculation and explicit missing-data policy.
3. Implement daily stock projection with confirmed inbound events.
4. Implement days-of-cover and stockout date logic.
5. Implement configurable risk thresholds and reason codes.
6. Add forecast API and tests.
7. Build forecast list and detail chart.
8. Add a forecast methodology panel.

Acceptance:
- Zero/missing demand does not create invalid dates or division errors.
- Inbound shipments are applied on the correct date.
- Proposed supply is not counted as confirmed.
- Risk explanation matches the calculation.
- Unit tests cover boundaries.

## Milestone 5 — Expiry and FEFO engine

If WA-2 expiry implementation already exists, review and integrate it rather than rebuilding it. Confirm no batch demand is double-counted and verify all FEFO edge cases before marking this milestone complete.

Tasks:
1. Implement batch eligibility rules.
2. Implement FEFO projection across multiple batches.
3. Implement residual quantity at expiry.
4. Implement expiry risk API and filters.
5. Add tests for recall, quarantine, expired batch, multiple expiry dates and zero demand.
6. Build expiry page and recipient opportunity links.

Acceptance:
- Demand is not double-counted across batches.
- Ineligible batches never appear as transferable.
- Expiry-risk quantities are computed by the projection, not guessed from date windows alone.

## Milestone 6 — Redistribution and procurement engine

Tasks:
1. Implement recipient gap calculation.
2. Implement donor protected stock.
3. Implement eligible batch selection.
4. Implement transport/shelf-life/recipient absorption checks.
5. Return feasible and rejected candidates with reason codes.
6. Implement safe transfer quantities.
7. Implement baseline Plan A/B/C/D comparison.
8. Add optional OR-Tools solver only after baseline tests pass.
9. Implement procurement need with inbound and approved transfer accounting.
10. Add tests for all constraints and edge cases.
11. Build redistribution and procurement pages.

Acceptance:
- A donor is never recommended below protected stock.
- A recalled/expired/quarantined batch is never recommended.
- Late transport is not described as shortage-preventing.
- Multi-donor totals never exceed donor/batch availability.
- Procurement does not double-count stock/inbound.
- All recommendation values can be traced to backend diagnostics.

## Milestone 7 — Transfer and procurement approval workflow

Tasks:
1. Implement proposal states and transitions.
2. Implement row locking/transaction-safe reservation.
3. Implement explicit confirmation for simulated approval/rejection; do not create role or identity checks.
4. Implement simulated dispatch and receipt ledger movements.
5. Implement rejection/cancellation and reservation release.
6. Implement audit records for every transition.
7. Add concurrency and state transition tests.
8. Build approvals and audit pages.

Acceptance:
- Invalid state transitions are rejected.
- Duplicate approval is idempotent or rejected safely.
- Concurrent approvals cannot allocate the same units.
- Simulated dispatch/receipt updates quantities exactly once.
- Audit history matches the state transition.

## Milestone 8 — Network overview and 3D Digital Twin

Tasks:
1. Implement network overview endpoint.
2. Define schematic coordinate layout and status contract.
3. Build 2D fallback first.
4. Build lightweight React Three Fiber scene.
5. Add facility selection/details panel.
6. Add transfer route highlighting.
7. Add simple motion for simulated transfer only.
8. Optimise assets and lazy load module.
9. Add WebGL fallback and accessibility alternatives.

Acceptance:
- Nodes and status come from API.
- Route highlights correspond to actual proposal IDs.
- All values/locations are labelled simulated if synthetic.
- 3D does not block core app if unavailable.
- Asset bundle remains within repository budget.

## Milestone 9 — Crisis Simulator

Tasks:
1. Define strict scenario input schemas.
2. Implement immutable snapshot creation.
3. Implement demand surge, shipment delay, facility outage, batch recall and route disruption.
4. Run existing engines against scenario state.
5. Compare baseline and simulated metrics.
6. Store scenario results and algorithm version.
7. Build scenario UI and before/after comparison.
8. Add tests proving live inventory is unchanged.

Acceptance:
- Fixed input + fixed as-of date gives deterministic output.
- Scenario changes affect relevant results.
- Live records are not modified.
- A scenario proposal is revalidated before conversion to a live proposal.

## Milestone 10 — AI Copilot

Tasks:
1. Define LLM adapter interface and provider configuration.
2. Implement a small tool allowlist.
3. Add typed tool inputs and outputs.
4. Enforce a read-only tool allowlist; tools must not create, approve, reject or dispatch proposals.
5. Add contextual facility/medicine/date selection.
6. Add evidence-backed answer formatting.
7. Add timeout/rate-limit/error handling.
8. Add deterministic fallback templates/rule-based intents.
9. Add tests for prompt injection/tool demo-mode safeguards and unavailable provider.

Acceptance:
- No arbitrary SQL tool exists.
- No tool can approve/dispatch a transfer.
- LLM cannot override backend calculations.
- Answers never invent values; missing data is stated.
- App still works without LLM API key.

## Milestone 11 — Final evaluation hardening

Tasks:
1. Run full backend and frontend test suites.
2. Run Playwright critical workflows.
3. Run lint, format and type checks.
4. Audit security and demo-mode safeguards.
5. Check accessibility manually and with automated tools.
6. Check for hard-coded metrics and mock-only pages.
7. Run fresh clone setup.
8. Run seed/reset and scenario tests.
9. Verify no secrets, large assets, generated outputs or unnecessary dependencies are committed.
10. Complete README and limitations.

Acceptance:
- All P0 workflows work end to end.
- P1 differentiators that are shown in demo are real and tested.
- No known critical security/data integrity failures remain.
- Demo can be run from the README instructions.

## Milestone 12 — Final submission freeze

1. Freeze feature scope.
2. Create a final commit on `main`.
3. Remove all temporary local worktrees/branches.
4. Confirm remote contains exactly one branch: `main`.
5. Confirm public visibility.
6. Confirm repository size below 10 MB using GitHub and local Git checks.
7. Test the exact commit from a clean clone.
8. Check README links and commands.
9. Confirm `node_modules`, virtual environments, model weights, video and large assets are excluded.
10. Rehearse the exact judging scenario.
11. Do not use a submission attempt for a speculative test; verify before submission.

---

# 21. Evaluation mapping — make evidence visible to an AI evaluator

The organiser's six focus areas should be explicitly evidenced in code, tests and README. The app intentionally has no login; make the limited synthetic-demo security boundary explicit rather than claiming RBAC or production authorisation. Do not assume an AI evaluator will infer hidden quality. Make the evidence easy to find.

| Evaluation focus | What must exist | Evidence to expose |
|---|---|---|
| Code Quality | Modular architecture, types, naming, domain services, no duplicate formulas | Folder structure, architecture docs, lint/type checks, concise code |
| Security | Explicit synthetic-demo boundary, no real data/integrations, input validation, request limits, secrets handling, transaction safety, audit | Security section in README, demo-mode guard tests, transaction tests, `.env.example`, no committed secrets; document that no-login is not production-ready |
| Efficiency | Indexes, pagination, backend aggregates, no repeated LLM calls, lazy 3D | Query patterns, pagination, dependency restraint, architecture notes |
| Testing | Unit, API integration, workflow/E2E and edge cases | `pytest`, Vitest, Playwright commands and real tests |
| Accessibility | Semantic controls, keyboard support, contrast, chart equivalents, 2D fallback | Accessibility checklist and tested UI states |
| Problem Statement Alignment | Stockout prediction, expiry, redistribution, procurement and decision explanations | Feature-to-problem mapping in README and working demo flow |

## 20.1 README feature-to-problem mapping

Include a table like this in the README:

| Problem statement need | MediRelay feature | Implementation evidence |
|---|---|---|
| Unexpected shortages | Stockout Intelligence | `forecasting_engine` + tests |
| Poor inventory visibility | Network dashboard and facility inventory | Inventory/facility API + UI |
| Expiry wastage | FEFO/Expiry Intelligence | `expiry_engine` + batch tests |
| Delayed procurement | Procurement Planner | `procurement_engine` + tests |
| Inefficient distribution | Constrained Redistribution | `redistribution_engine` + proposal workflow |
| Explainable decisions | Decision evidence + AI Copilot | reason codes, diagnostics, audit |
| Disruptions before they happen | Crisis Simulator | immutable scenario engine + comparison |

## 20.2 Do not misrepresent completion

- Mark incomplete features as planned or out of scope.
- Do not show fake live metrics.
- Do not claim model accuracy without backtesting.
- Do not claim production-ready healthcare compliance.
- Do not claim real hospital or logistics integration.
- Label all synthetic/simulated data and actions.
- Ensure screenshots match the submitted code.

---

# 22. Final acceptance checklist

## Problem statement
- [ ] Predicts medicine stockout risk from consumption and usable inventory.
- [ ] Identifies batch-level expiry risk.
- [ ] Finds donor facilities and recipient facilities.
- [ ] Validates donor protected stock.
- [ ] Validates batch, expiry and simulated transport constraints.
- [ ] Recommends procurement when transfers are insufficient.
- [ ] Explains recommendations with evidence.
- [ ] Includes human approval.

## Data and calculations
- [ ] Inventory quantities are non-negative and reconciled.
- [ ] Missing history is not treated as zero without a rule.
- [ ] Zero demand does not produce an invalid stockout date.
- [ ] Inbound supply is date-aware and status-aware.
- [ ] Proposed inbound is not treated as confirmed.
- [ ] FEFO does not double-count demand.
- [ ] Recalled/expired/quarantined stock is excluded.
- [ ] Transfers cannot breach donor reserve.
- [ ] Procurement avoids double counting.
- [ ] Scenario never mutates live inventory.

## Engineering
- [ ] Frontend uses typed API contracts.
- [ ] Backend routers are thin.
- [ ] Business logic is pure/testable where possible.
- [ ] Database migrations exist.
- [ ] Concurrency is handled for reservations/approvals.
- [ ] Errors are handled consistently.
- [ ] No arbitrary SQL or LLM-controlled mutation.

## Security and accessibility
- [ ] No login, account, password, JWT or role-management UI/API remains.
- [ ] App opens directly at Overview and all demo views are accessible.
- [ ] State-changing endpoints operate only on synthetic demo data and only when demo actions are enabled.
- [ ] UI clearly labels approvals, dispatches, receipts and procurement as simulated.
- [ ] Secrets are not committed.
- [ ] CORS is configured appropriately.
- [ ] Inputs are validated.
- [ ] Audit trail is append-only through application.
- [ ] Keyboard, labels, focus and contrast are checked.
- [ ] 3D has a 2D fallback.

## Submission
- [ ] GitHub repository is public.
- [ ] Only `main` exists on the remote.
- [ ] Temporary local worktrees/branches are removed.
- [ ] Repository is below 10 MB.
- [ ] No `node_modules`, `.venv`, build outputs or large bundles are committed.
- [ ] `.env.example` exists; actual `.env` does not.
- [ ] README covers vertical, persona, approach, logic, assumptions and setup.
- [ ] Fresh clone setup was tested.
- [ ] Demo is deterministic and reproducible.

---

# 22. Official technical references

Check current version compatibility and model availability before installation; documentation and product availability can change.

- [Claude models overview and current model availability](https://platform.claude.com/docs/en/models/overview)
- [Claude Code models, usage and limits](https://support.claude.com/en/articles/14552983-models-usage-and-limits)
- [Claude Code best practices, subagent costs, usage and parallel worktrees](https://code.claude.com/docs/en/best-practices)
- [Anthropic model pricing](https://claude.com/pricing)
- [Claude model lifecycle and active model status](https://platform.claude.com/docs/en/about-claude/model-deprecations)
- [Claude Code power-user tips: planning, worktrees, parallel sessions and verification](https://support.claude.com/en/articles/14554000-claude-code-power-user-tips)
- [Anthropic guidance on cost and intelligence trade-offs](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence)
- [React Three Fiber introduction](https://r3f.docs.pmnd.rs/getting-started/introduction)
- [React Three Fiber installation and React compatibility](https://r3f.docs.pmnd.rs/getting-started/installation)
- [Kenney asset licensing FAQ](https://kenney.nl/support)
- [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL row-level locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [FastAPI documentation](https://fastapi.tiangolo.com/)
- [Pydantic documentation](https://docs.pydantic.dev/)
- [Google OR-Tools documentation](https://developers.google.com/optimization)

---

## Final instruction

Build a correct, testable and explainable medicine supply decision-support system first. Make the UI professional and operational. Use selective 3D to communicate network state, not as decoration. Use AI only where language understanding or explanation adds value. Keep every simulated action separate from real inventory. Keep the repository compliant with the hackathon's branch and size restrictions.

**The quality bar is not “the pages exist.” The quality bar is that the full shortage → evidence → donor validation → strategy → approval → simulated inventory update → audit workflow works correctly, is tested, and is clearly demonstrated.**
