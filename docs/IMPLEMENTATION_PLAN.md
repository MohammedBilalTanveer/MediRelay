# MediRelay Sentinel — Refactored Implementation & Execution Plan (v2)

**Document type:** Product, architecture, engineering, implementation and submission specification  
**Project:** PromptWars × TCU — The Last-Mile Healthcare Crisis  
**Frontend:** React + TypeScript + Vite  
**Backend:** Python + FastAPI  
**Database:** PostgreSQL  
**Primary persona:** Regional Healthcare Supply Coordinator  
**Status:** Authoritative build specification — supersedes the earlier implementation plan and prompt pack
**Refactored:** 7 December 2026
**Primary Claude workflow:** Sonnet-first, Opus-gated, low-parallelism, test-evidence driven

---

## 0. How to use this document

> **Version rule:** Use this v2 document and the companion v2 prompt files only. Do not mix instructions from earlier MediRelay documents. In particular, the earlier recommendation to use Opus as the continuously running main model is superseded. Sonnet is the default implementation model; Opus is reserved for targeted escalation/review.

This document is intentionally detailed. It is designed to be placed in the project repository and used by Claude Code as the authoritative implementation specification.

Recommended files in the repository:

```text
medirelay-sentinel/
├── CLAUDE.md
├── README.md
├── docs/
│   ├── IMPLEMENTATION_PLAN.md          # this document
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

MediRelay Sentinel is an AI-assisted healthcare medicine supply intelligence platform that connects simulated healthcare-facility inventory records, historical consumption, batch expiry information, supplier lead times and transportation constraints. It predicts possible stockouts, identifies medicine that may expire unused, determines whether stock can safely be redistributed, compares response strategies, recommends procurement when redistribution is insufficient, and explains its recommendations to authorised personnel.

It is a **supply-chain decision-support prototype**, not a hospital information system, electronic medical record, clinical decision-support system, or live medicine dispatch platform.

## 1.2 Primary user persona

**Regional Healthcare Supply Coordinator**

Responsibilities:
- Monitor stock health across multiple facilities.
- Identify medicine shortages before stock reaches zero.
- Find eligible surplus stock elsewhere in the network.
- Avoid creating a shortage at a donor facility.
- Reduce avoidable expiry and wastage.
- Compare transfer and procurement options.
- Submit actions for authorised human approval.
- Maintain an audit trail of decisions.

Secondary personas:
- **Facility Pharmacist:** maintains the inventory and reviews facility-level risks and transfer requests.
- **Regional Approver / Administrator:** approves or rejects transfers and procurement proposals, manages users and reviews audit history.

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
10. Who reviewed, approved, rejected or changed a recommendation?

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
12. Transfer proposal workflow with role checks and audit logs.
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
- CSV import for authorised facility users.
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
  ├── Authentication / authorisation / validation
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
  ├── facilities / users / roles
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
- JWT library and Argon2 password hashing for demo authentication.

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

### `users`
- `id`
- `email` (unique, normalised)
- `password_hash`
- `display_name`
- `role_id`
- `facility_id` (nullable for regional users)
- `is_active`
- `created_at`, `updated_at`

### `roles`
- `id`
- `code` (`regional_coordinator`, `facility_pharmacist`, `approver`, `admin`)
- `name`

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
- `created_by`, `reviewed_by`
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
- `created_by`, `reviewed_by`
- timestamps

### `scenario_runs`
- `id`
- `name`
- `scenario_type`
- `input_parameters` (validated JSON)
- `baseline_snapshot` (versioned JSON or persisted snapshot reference)
- `simulation_results` (structured JSON)
- `algorithm_version`
- `created_by`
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
- `actor_user_id`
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
7. A “convert to proposal” action must create a new proposal only after revalidating against live current data and permissions.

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
- Only an authorised user can approve/reject.
- Approval reruns all stock, batch, expiry and permission checks inside a database transaction.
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
- Never expose password hashes, secrets or internal stack traces.

## 9.2 Required endpoints

### Health and metadata
- `GET /health` — service readiness (do not leak secrets).
- `GET /api/v1/meta` — app version, demo-mode flag, supported scenario types.

### Authentication / current user
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `POST /api/v1/auth/logout` if token/session strategy requires it.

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
- `POST /api/v1/inventory/import` only if CSV import is implemented and protected.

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
- Use 401 for unauthenticated, 403 for unauthorised, 404 for absent records, 409 for state/concurrency conflicts, 422 for invalid request data and 500 only for unexpected errors.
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

## 10.3 App shell

- Left sidebar around 232–256px on wide desktop; collapsible on narrower screens.
- Top header with page title/breadcrumb, network/date filters, alerts and user menu.
- Main workspace with max-width suited to data tables; avoid excessive whitespace.
- Optional right-side contextual details panel on selected workflows.
- AI Copilot as a collapsible side panel or dedicated route, not a modal that blocks the operational workspace.

## 10.4 Navigation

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

## 10.5 Page specifications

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

Each tool must validate permission, validate its input and return structured output. The model must not be given direct database credentials or arbitrary SQL access.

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
- request explicit authorised user action through the normal UI workflow.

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

# 13. Security specification

## 13.1 Authentication and authorisation

Use secure password hashing (Argon2id via a maintained library) and a well-reviewed JWT/session implementation.

Minimum role rules:
- Regional coordinator: view network-wide data, run analytics and create proposals.
- Facility pharmacist: view/manage only assigned facility records and submit/review permitted requests.
- Approver: approve/reject applicable transfer and procurement proposals.
- Admin: manage synthetic users, facilities and configuration.

Enforce authorisation in backend services/routes, not by hiding frontend controls alone. Every facility-scoped endpoint must verify the user's facility scope.

## 13.2 API and browser security

- Secrets only in environment variables.
- `.env` ignored by Git; `.env.example` contains placeholders.
- CORS allowlist for configured frontend origin(s), not wildcard in deployed configuration.
- Validate all input using Pydantic.
- Enforce request size limits.
- Use parameterised ORM operations; no string-built SQL from user/LLM input.
- Do not expose internal tracebacks in production responses.
- Add rate limits or at least conservative request protection to login and AI endpoints if feasible.
- Use HTTPS in deployed environment.
- Keep dependencies pinned and review vulnerability alerts.
- Treat CSV files as untrusted: validate size, columns, types, row count, encoding and values; never execute formulas or macros.

## 13.3 Demo credentials

If seeded demo accounts are used:
- show a clear demo-mode label;
- use non-sensitive synthetic accounts only;
- do not ship a real/default production password;
- document demo credentials only if the submission needs them;
- ensure role restrictions work.

## 13.4 Audit

Record important events:
- proposal created;
- proposal approved/rejected/cancelled;
- reservation created/released;
- simulated dispatch/receipt;
- procurement approval/rejection/receipt;
- stock correction;
- login failure summary if implemented;
- configuration change.

Audit records should capture actor, action, target, timestamp, reason and relevant before/after state while avoiding secrets.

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
- several historical transfers and approvals;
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
- authentication required where expected;
- role/facility scope enforced;
- invalid IDs and filters handled;
- invalid state transitions rejected;
- approvals create reservations exactly once;
- rejection releases reservations;
- dispatch and receipt update simulated ledger correctly;
- concurrent approvals cannot over-allocate;
- AI tool cannot call an unauthorised tool/action.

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
1. Login as coordinator → see dashboard → open critical forecast → inspect recommendation.
2. Open redistribution → compare candidates → create proposal.
3. Login as approver → review → approve → reservation appears and audit event exists.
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

# 17. Parallel development with Claude Code — controlled, credit-aware execution

Parallelism is a scheduling tool, not a quality shortcut and not a way to get free model work. Every worker makes its own model requests and consumes from the same subscription quota or API budget. Use parallel sessions only when tasks are genuinely independent and their contracts are already fixed.

## 17.1 Recommended operating model

**Default for this project: two active sessions total**

1. **Lead / integration session — Sonnet 5.5:** owns the source of truth, contracts, task assignments, integration, acceptance decisions and final repository compliance.
2. **One implementation worker — Sonnet 5.5:** owns one clearly bounded workstream in its own Git worktree.

When usage is comfortable and task boundaries are stable, temporarily increase to **three active sessions total**: lead + backend worker + frontend worker. Do not run three or more workers continuously. Do not run multiple Opus sessions in parallel.

A third independent reviewer should be started only after implementation is ready for review. It should be read-only by default. A reviewer is valuable because it did not write the code; duplicating the same implementation task across agents is usually wasteful.

## 17.2 Why this is the chosen parallelism level

- A frontend UI shell can be built against a frozen API contract while the backend service is implemented.
- Backend algorithms and frontend component work occupy different file groups.
- The lead can integrate one completed worker at a time.
- More sessions increase token usage and context-gathering overhead; they do not automatically improve correctness.
- Under a tight quota, main + one worker is the preferred configuration. Run the next workstream after the first worker has handed off.

## 17.3 Required lead-only setup before implementation workers start

The lead must complete and commit the following before any implementation worker edits production code:

1. Repository audit and clean `main` baseline.
2. `CLAUDE.md` with concise global rules and exact commands.
3. `docs/ARCHITECTURE.md` with module boundaries and dependency direction.
4. `docs/DOMAIN_RULES.md` with inventory definitions, formulas, statuses, transfer rules and edge cases.
5. `docs/API_CONTRACT.md` with endpoint paths, request/response fields, error format and pagination.
6. `docs/DECISIONS.md` with accepted decisions and unresolved questions.
7. Shared enums and typed contracts needed by both frontend and backend.
8. Minimal app skeleton and a reproducible seed-data specification.
9. File ownership register and worker task tickets.
10. Baseline install, lint, type-check and test commands documented.

If a domain definition or API response is not clear, freeze that decision before parallel implementation. Workers must not invent fields, formulas or new endpoints independently.

## 17.4 Session and worker ownership matrix

| Role | Owns | Must not change without lead approval |
|---|---|---|
| Lead / integrator | `CLAUDE.md`, `docs/**`, root config, shared contracts, migrations, app bootstrap, auth/permissions, integration and release scripts | Must not silently rewrite worker-owned modules; notify owner and create a bounded handoff |
| Backend worker | Explicitly assigned `backend/app/services/**`, `backend/app/algorithms/**`, matching backend unit tests | Frontend, shared schema/contracts, migrations, auth core, root dependency manifests, unrelated services |
| Frontend worker | Explicitly assigned `frontend/src/**` feature/pages/components and corresponding frontend tests | Backend, shared API contract, root lockfiles/package manifest, auth enforcement, other worker-owned features |
| 3D/simulation UI worker (later wave only) | `frontend/src/features/digital-twin/**`, assigned simulator presentation components | Backend simulation rules, shared network DTO, root dependency manifest, unrelated UI |
| QA reviewer | Read-only source review; assigned test-only files after approval; review report | Production code, shared contracts, dependency files, migrations |

**One file has one owner at a time.** Shared files (API schemas, enums, root manifests, migrations, app entrypoints, lockfiles and configuration) are lead-owned. If a worker discovers that a shared file must change, it must stop and send a change request with rationale and proposed diff; it must not edit that file unilaterally.

## 17.5 Dependency-aware work waves

### Wave 0 — Source-of-truth setup (lead only)

Audit repository, freeze domain rules/API contracts, scaffold application and verify a clean baseline. No implementation workers yet.

### Wave 1 — Core vertical slices (main + one worker by default)

- Lead: database models/migrations, Pydantic schemas, shared API contract, app bootstrap and integration skeleton.
- Worker A: implement assigned deterministic domain services (forecasting, expiry/FEFO, redistribution, procurement) and pure unit tests against the frozen domain rules.
- Optional Worker B, only if quota allows: build design system, app shell, navigation and read-only dashboard pages against frozen TypeScript API types and explicit fixtures. No hardcoded operational values in production components.

If only one worker is affordable, run Worker A first, integrate/test it, then run the frontend worker.

### Wave 2 — API wiring and complete P0 flows

- Lead owns or assigns API routers/repositories from frozen schemas.
- Frontend worker wires real TanStack Query calls to the contract; removes development fixtures from production paths.
- Backend worker finishes transfer state transitions, reservation/concurrency checks and procurement proposal rules.
- Lead integrates each worker sequentially and runs the complete vertical-slice tests.

### Wave 3 — P1 differentiators

Only after P0 acceptance:
- Backend worker: isolated scenario simulation service and strategy-comparison endpoint.
- Frontend worker: Crisis Lab and Digital Twin presentation using frozen network/scenario DTOs.
- Keep 3D and backend simulation in separate owned file groups. Do not let 3D start before the network response contract exists.

### Wave 4 — AI Copilot

Implement after deterministic endpoints are stable. Keep this mostly in one session to avoid changing tool contracts in parallel. Use an LLM adapter, strict tool allowlist and deterministic fallback.

### Wave 5 — Independent review and release hardening

Run deterministic tests first. Then use one fresh, read-only reviewer (Sonnet is sufficient for most checklist review). Escalate only critical unresolved reasoning to one Opus review of the exact risky files. Fix findings with tests. Finish repository checks on `main`.

## 17.6 Git worktree workflow and the one-branch submission requirement

The hackathon requirement applies to the submitted public GitHub repository. The remote must contain exactly one branch: `main`. Temporary Claude worktree branches are local development machinery and must **never** be pushed.

Before using worktrees, run `claude --help` and confirm the installed CLI supports `-w`/`--worktree`. Current Claude Code documentation shows the `claude -w <name>` pattern; flags can vary by installed version.

Example:

```bash
# From the repository root; verify command support first.
claude -w backend-core
# In another terminal, only when quota and ownership permit:
claude -w frontend-ui
```

Rules:
1. The lead commits the frozen contracts to `main` before creating workers.
2. Each worker gets a separate worktree and exact file ownership.
3. Workers must not push to GitHub and must not push `--all`.
4. Workers return a local commit hash, changed-file list, exact tests and any contract-change request.
5. The lead reviews the full diff and integrates one worker at a time.
6. After integration, run affected tests on `main`; a worker's report is not a substitute for integration tests.
7. Remove the worktree and temporary local branch after successful integration.
8. Do not copy `.env`, API keys, database dumps or large `node_modules` into worktrees. Use `.env.example`, synthetic test configuration and a shared local test service only when safe.
9. Before submission, verify local and remote branch lists. If the organisers interpret “one branch” to include local branches during development, do not use worktrees; use sequential sessions on `main` instead.

Useful verification:

```bash
git status --short
git branch --list
git branch -r
git worktree list
git ls-remote --heads origin
```

Final expected remote result: one `refs/heads/main`. After all worktrees are removed, final local branch list should also show only `main`.

## 17.7 Worktree environment and secrets

A worktree is a fresh checkout. Gitignored files such as `.env` and installed `node_modules` are not automatically present. Do not add secrets to `.worktreeinclude`. Do not solve missing `.env` by copying a production or personal API key into workers. Tests must run with synthetic values or a fake LLM provider. If local dependencies are absent, run the documented install command in that worker worktree or let the lead run integration checks after merging.

## 17.8 Worker task contract

Every worker prompt must contain all of the following:

- Task ID and owner.
- Exact objective and why it is independent.
- Authoritative documents/sections to read (not “read the whole repo”).
- Exact allowed files/directories.
- Exact forbidden files/directories.
- Frozen domain/API contracts to follow.
- Required behaviour and explicit non-goals.
- Edge cases and failure modes.
- Tests to add and exact commands to run.
- Acceptance criteria.
- No-push/no-deploy rule.
- Completion report format.

A task is not parallel-ready if the lead cannot specify its ownership, contracts and acceptance criteria.

## 17.9 Mandatory worker completion report

Each worker must report concisely:

1. Task ID and outcome: complete / partial / blocked.
2. Files created/changed.
3. Contract/version used.
4. Important behaviour implemented.
5. Exact commands executed and exit status (do not say “tests pass” without evidence).
6. Tests added and test cases covered.
7. Known limitations, assumptions and unimplemented behaviour.
8. Dependency/migration/shared-contract change requests (if any).
9. Local commit hash and confirmation that nothing was pushed.

The lead must reject handoffs that contain unreported contract changes, undocumented hardcoded values or unverified claims.

---

# 18. Claude model selection, effort and quota management — Sonnet-first

This section supersedes every earlier model recommendation in prior MediRelay documents. **Do not run Opus as the always-on main implementation model.** The project's detailed architecture and domain specification already exist; the best use of limited usage is to implement small, testable slices with Sonnet and reserve Opus for rare high-risk review.

## 18.1 Model choice as of 7 December 2026

Anthropic's current documentation lists Claude Sonnet 5.5, Opus 5.5 and Haiku 5.5; model availability and aliases depend on plan/provider. Always check `/model` in the installed Claude Code session. If Sonnet 5.5 is not available, choose the newest Sonnet offered by that account.

| Model | Use in MediRelay | Do not use it for |
|---|---|---|
| **Sonnet (current account version; 5.5 if available)** | Main lead, most implementation, bounded backend/frontend tasks, test writing and routine integration | Untested high-impact decisions; broad, vague tasks |
| **Opus (5.5 if available)** | One targeted review of hard domain/concurrency/security issues; escalation when Sonnet fails after a precise, test-backed retry | Routine components, repetitive edits, every worker, continuous orchestration |
| **Haiku (5.5 if available)** | Simple file inventory, link checks, formatting drafts, small documentation transformations and other mechanical tasks | Core forecasting, FEFO, redistribution, concurrency, security or architecture decisions |
| **Fable / other higher-cost model** | Not required for this project | Routine development; do not select merely because it is the newest/highest tier |

**Default selection:** Sonnet for the main session and implementation workers. Use `/effort medium` for a clearly scoped feature. Use `/effort high` for domain calculations, database state transitions, API/schema changes, security-sensitive code and integration. Avoid `xhigh`/`max` except for a single difficult unresolved audit if the installed account supports it.

## 18.2 Recommended task-to-model matrix

| Task | Model | Effort | Notes |
|---|---|---|---|
| Repository audit and implementation sequencing | Sonnet | Medium | Inspect only relevant files and report evidence |
| Architecture/contracts already specified here | Sonnet | Medium/High | Do not ask Opus to recreate this plan |
| Shared schema/migration changes | Sonnet | High | Lead-owned; test migration/rollback path |
| Stockout forecast | Sonnet | High | Test zero/missing demand and inbound timing |
| FEFO/expiry | Sonnet | High | Test batch projection and no demand double-counting |
| Redistribution eligibility/quantity | Sonnet | High | Must pass donor reserve, batch, expiry and route tests |
| Reservation/concurrent approval | Sonnet | High; Opus if unresolved | Use DB transaction/concurrency tests; one targeted Opus review if needed |
| Procurement | Sonnet | High | Test inbound accounting and pack rounding |
| React dashboard and tables | Sonnet | Medium | Must use typed API responses; no fake live metrics |
| Digital Twin UI | Sonnet | Medium | Only after network DTO and 2D fallback are stable |
| Scenario service | Sonnet | High | Must prove no live-state mutation |
| AI tool integration | Sonnet | High | Backend tools are allowlisted and permission-checked |
| Documentation formatting/link check | Haiku or Sonnet | Low | Lead verifies technical correctness |
| Final read-only requirements review | Sonnet | Medium/High | Use a fresh context, report only evidence-backed defects |
| Final targeted security/concurrency review | Opus only if warranted | High | Give exact files/tests, not the entire repository by default |

## 18.3 Escalation ladder — avoid repeated low-value retries

Use this sequence when a task is difficult:

1. **Sonnet Medium:** execute a narrow task with explicit files, contracts and acceptance criteria.
2. **Run deterministic checks:** inspect exact test failure, type error, traceback or diff. Do not ask another model to guess before capturing evidence.
3. **Sonnet High:** if the first attempt is incomplete, give one precise correction prompt containing the failing output and expected invariant.
4. **Stop after two unsuccessful correction cycles:** do not keep sending “try again” prompts into a long, confused conversation. Save a concise issue note with reproduction, relevant code, failing test and constraints.
5. **Escalate only that issue to Opus:** ask for diagnosis/review of the exact files and failing test, not a rewrite of the entire project.
6. **Implement with Sonnet or the lead:** apply the approved smallest fix and add a regression test.
7. **Verify on `main`:** run the test and broader affected suite.

If the failure is caused by missing requirements, not model capability, update the contract first. A model switch does not repair an ambiguous specification.

## 18.4 Usage depends on sign-in method

Claude Code usage is metered differently depending on how the user signs in:

- **Claude subscription/seat:** usage is drawn from the plan's included quota and rolling limits. Model choice, context length, number of sessions, files read and subagents affect how quickly limits are reached.
- **Anthropic API key:** usage is billed per token to the relevant Console/cloud account. Use `/cost` for session spend where supported.
- **Subscription usage:** use `/usage` to inspect current usage and, where available, the breakdown by subagent/skill/MCP/tool.

Do not convert API price-per-token figures into a claimed number of Claude subscription credits. They are different billing systems.

## 18.5 API price reference (only if using API billing)

As published on the Anthropic pricing pages checked on 7 December 2026; confirm before any spend because prices/model names can change:

| Model | API input price per million tokens | API output price per million tokens |
|---|---:|---:|
| Sonnet 5.5 | $2 | $10 |
| Opus 5.5 | $4 | $20 |
| Haiku 5.5 | From $0.10 | From $0.50 |

Haiku's lowest listed rates apply to prompts up to 100K tokens; higher prompt tiers can cost more. Prompt-cache writes/reads, long-context surcharges and other provider/service charges may change the total. This table does **not** describe Claude Pro/Max subscription quota consumption.

## 18.6 Practical usage commands and session hygiene

Use commands supported by the installed version; check `claude --help` if a command is unfamiliar:

```text
/model          # confirm and change available model
/effort         # inspect/set effort, where supported
/usage          # subscription/plan usage view
/cost           # API-token spend view, when signed in with API billing
/context all    # inspect context loaded in the current session
/compact        # compact a long session when continuing the same task
/clear          # start a genuinely new task with clean conversation history
```

Rules:
- Use `/clear` between unrelated modules after writing a short handoff to `docs/DECISIONS.md` or a task note.
- Use `/compact keep the accepted API contract, current files, failing test and next action` only when continuing the same task. Compaction itself can consume usage; do not compact unnecessarily.
- Keep `CLAUDE.md` concise (target below 100 lines; never turn it into a copy of this plan). Put detailed rules in this plan and path-specific docs.
- Ask workers to read only the exact relevant sections and source files; do not make every worker load the entire 80KB plan.
- Avoid repeating repository-wide scans. Use `git diff --name-only`, targeted grep and specific test paths.
- Do not spawn a reviewer to repeat a test run that deterministic commands already proved. Use the reviewer for independent reasoning and gap detection.
- Stop idle sessions and background agents when their assigned work ends.
- Avoid autonomous long-running loops/background agents; this is a hackathon build, not continuous monitoring.
- Ask for concise reports with exact evidence, not long prose.
- Check `/usage` before and after any parallel wave. If the wave consumes disproportionate usage, return to sequential work.

## 18.7 Recommended budget modes

**Low-usage mode (recommended initially):** one Sonnet lead + one Sonnet worker. Complete one workstream, integrate, then reuse the worker slot for the next task. No always-on reviewer. One final Opus review only if quota permits and high-risk concerns remain.

**Balanced mode:** one Sonnet lead + two Sonnet workers for one short wave after contracts are frozen. Worker A backend; Worker B frontend. Integrate separately, stop both, then continue sequentially.

**Very tight mode:** one Sonnet session only. Build one vertical slice at a time. Use deterministic tests and a small read-only review after P0. This is more predictable and may use less total quota than multiple agents.

Do not use Opus for every task to compensate for poor prompts. Use smaller scope, frozen contracts, exact tests and one escalation only when evidence shows it is necessary.


# 19. Milestone-by-milestone implementation plan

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
6. Add demo users/roles.
7. Add seed script with fixed values/seed.
8. Add integrity validation after seeding.
9. Add reset-demo-data command that is clearly restricted to demo mode.

Acceptance:
- Seed runs repeatedly without duplicate rows or inconsistent totals.
- Inventory quantities reconcile.
- Dates and units are consistent.
- Every mandatory demonstration scenario exists.
- No real patient data exists.

## Milestone 3 — Inventory read APIs and frontend data foundation

Tasks:
1. Implement facilities/medicine/inventory endpoints.
2. Implement filters, sorting and pagination.
3. Implement role/facility scope checks.
4. Add TypeScript API types matching Pydantic schemas.
5. Add TanStack Query hooks and loading/error/empty states.
6. Build app shell, sidebar, header and design tokens.
7. Build facility and inventory pages.

Acceptance:
- UI values come from APIs.
- Search/filter/pagination work.
- Facility-scoped users cannot access another facility.
- UI is keyboard navigable and responsive.

## Milestone 4 — Stockout forecast engine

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
3. Implement approver permissions.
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
4. Add permission checks inside tools.
5. Add contextual facility/medicine/date selection.
6. Add evidence-backed answer formatting.
7. Add timeout/rate-limit/error handling.
8. Add deterministic fallback templates/rule-based intents.
9. Add tests for prompt injection/tool permissions and unavailable provider.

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
4. Audit security and permissions.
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

# 20. Evaluation mapping — make evidence visible to an AI evaluator

The organiser's six focus areas should be explicitly evidenced in code, tests and README. Do not assume an AI evaluator will infer hidden quality. Make the evidence easy to find.

| Evaluation focus | What must exist | Evidence to expose |
|---|---|---|
| Code Quality | Modular architecture, types, naming, domain services, no duplicate formulas | Folder structure, architecture docs, lint/type checks, concise code |
| Security | Auth, RBAC, facility scope, secrets handling, validation, transaction safety, audit | Security section in README, permission tests, `.env.example`, no committed secrets |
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

# 21. Final acceptance checklist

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
- [ ] Role-based access is enforced on backend.
- [ ] Facility scope is enforced.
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
