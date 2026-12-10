# MediRelay Sentinel — Consolidated Authoritative Implementation Plan

## Current execution status

This is the single authoritative plan, consolidating the detailed v4 product specification and
the final submission-upgrade requirements. Follow it together with `docs/DOMAIN_RULES.md`,
`docs/API_CONTRACT.md` and `docs/DECISIONS.md`. Current verification evidence is maintained in
`docs/PROJECT_STATE.md` and `docs/TEST_MATRIX.md`.

**Updated 2026-12-10.** The audit began from a clean `main` at
[`e816709`](https://github.com/MohammedBilalTanveer/MediRelay/commit/e8167098819e47eb0c7236beffabb2cdeffb07d2),
matching `origin/main`. The latest hosted CI,
[run 48408059147](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48408059147),
succeeded for that exact commit on a push event (2026-12-09 UTC). This reconciliation is
uncommitted and documentation-only; no application code, database, deployment or hosted service
was changed.

- **Backend:** 545 tests passed in 284.74 seconds; OpenAPI freshness, Ruff lint/format and Mypy passed.
- **Frontend:** 189 tests passed across 25 files; ESLint, TypeScript, Prettier and production build passed.
- **Playwright/accessibility:** 37 tests passed in 7.1 minutes; axe reported zero violations on 22 routes; responsive checks passed on 29 routes at six viewport sizes.
- **Dependency/secret scans:** Python/npm audits, tracked environment-file checks and Gitleaks passed. PR-only dependency review was skipped because this was a push.
- **Manual checks (owner-reported):** the project owner reports hosted smoke testing and keyboard, screen-reader and contrast reviews complete. These were not independently repeated; the exact route checklist and device/assistive-technology details were not retained.
- **Boundaries:** CI used disposable PostgreSQL and synthetic data, not the hosted application database. No production capacity, clinical validity, penetration-test result or WCAG certification is established.

The Overview route split is part of the committed `e816709` source and is covered by this CI run.
Its exact local/CI build sizes and the unmeasured total `/overview` route assets are documented in
`docs/PERFORMANCE_BASELINE.md`.

| Verification area | Latest hosted CI evidence (2026-12-09 UTC; exact `e816709`) |
|---|---|
| Backend CI | Passed: 545 tests in 284.74 seconds, Ruff, Ruff format, Mypy and OpenAPI freshness |
| Frontend CI | Passed: 189 tests across 25 files, ESLint, TypeScript, Prettier and production build |
| Playwright/accessibility | Passed: 37 tests; 22 axe routes with zero reported violations; 29 responsive routes at six viewports |
| Dependency/secret scans | Python/npm audits, tracked environment-file check and Gitleaks passed |
| Pull request dependency review | Skipped because this successful run was triggered by a push |
| Authentication in both data modes | Implemented; automated coverage passed in the hosted backend/frontend/E2E suites |
| Accessibility | Automated and owner-reported manual provenance is recorded in `docs/ACCESSIBILITY_AUDIT.md`; no certification is claimed |
| Production boundaries | Hosted smoke test is owner-reported; production persistence/restart, capacity and clinical validation remain unverified |

Hosted browser testing used a disposable PostgreSQL database and synthetic seed. Automated axe
and responsive checks do not replace manual assistive-technology testing. No production database
was accessed or reset in this audit.

## Repository-wide remediation (2026-12-10, branch `quality-hardening`, pushed to `main`)

Findings S1-S7, C1-C8, T1-T2, A1, P1 and E1 from `docs/ENGINEERING_AUDIT_REPORT.md` were addressed
in small commits (D-075 to D-079). Exact command results, commit context and deferred items are in
`docs/REPOSITORY_REMEDIATION_REPORT.md`. D-080 to D-087 followed. The latest push (`a3c3e9f`) passed
hosted CI run 48530791374.

## Code-quality remediation status (2026-12-09)

Code-quality remediation was verified on the local worktree based on `aef5749`. The hosted
workflow on that commit verifies only the committed base, not later local or efficiency edits.

| Phase | Status | Evidence / remaining work |
|---|---|---|
| 0. Baseline inspection | Complete | Clean `main` baseline at `aef57493`; reviewed the remediation plan, source, tests, contracts, current branch and uncommitted status before editing |
| 1. Frontend trust boundaries | Implemented and verified | Generated OpenAPI snapshot checked in CI; Ajv validated responses (replaced by an eval-free validator in D-077); key-level contract drift tests; shared enum/numeric URL parsers; strict `ActionError` guard |
| 2. Backend type clarity | Implemented and verified | Procurement date uses `date`; redistribution carries expiry through an internal eligible-batch type with no expiry ignores |
| 3. Route typing and optional improvements | Implemented and verified | Lazy loader constrains the named export to `ComponentType`; lock protects lazy DB initialization and has an 8-thread test; no arbitrary coverage threshold added |
| 4. Documentation provenance | Updated | `PROJECT_STATE.md` and `TEST_MATRIX.md` distinguish latest branch head, application-source CI revision, hosted runs and current local changes |
| 5. Full verification and final review | Complete | Backend: 498 tests; frontend: 166 tests; Playwright: 28 tests; configured type/lint/format/build checks passed. `git diff --check` passed and the final diff was reviewed |

Coverage tooling/thresholds were not added: current configuration has no coverage runner or baseline,
and the remediation plan cautions against arbitrary thresholds. Large modules/test files were not
split solely due to size.

## Efficiency optimization status (2026-12-09)

Phase 0 is complete on source commit `9579739589d5ebbe5e62617ba6d96f99ecbad502`. The reproducible
baseline is recorded in `docs/PERFORMANCE_BASELINE.md`; it includes pure analytics timings,
PostgreSQL API timings/query counts, frontend chunk sizes, traced Python allocations and a
5,000-pair `cProfile` hotspot report. No hosted or unknown database was used.

| Phase | Status | Evidence / next implementation |
|---|---|---|
| 0. Inspection and baseline | Complete | Clean commit; 339 unit and 159 integration backend tests; 166 frontend tests; local API and build baselines captured |
| 1. Dashboard shared pair inputs | Complete | `build_dashboard_summary()` now loads pair inputs once; focused integration regression passed |
| 2. Forecast/procurement/demand reuse | Complete | Procurement and expiry helpers reuse scenario forecast/demand; wrapper-equivalence tests passed |
| 3. Scenario indexing | Complete | Per-medicine pairs and targeted inbound/batch/route event indexes added |
| 4. FEFO optimization | Deferred after profiling | Microbenchmark showed no improvement; implementation reverted and projection tests passed |
| 5. Redistribution profiling/optimization | Complete with measured local cache | `_donor_safety()` caches exact quantity projections within one candidate evaluation |
| 6. Filtering/pagination | Audited; no change justified | Existing SQL scope and global sorting remain correct; no missing index evidence |
| 7. Frontend performance | Audited; no change justified | Chunks unchanged and route/Digital Twin lazy-loading remains intact |
| 8. Benchmarking/tooling | Complete | p95 reporting added; pure, API, memory and cProfile evidence recorded |
| 9. Runtime instrumentation | Deferred | Not needed for the measured local bottleneck set and would add logging overhead |
| 10. CI regression checks | Deferred | Stable baselines exist, but no brittle host-dependent thresholds added |
| 11. Documentation/final verification | Complete | Performance baseline, project state, test and implementation status reconciled |

### Dashboard loading follow-up (2026-12-09)

The measured dashboard path was doing a second stockout forecast for each procurement pair and
hydrating full ORM entities when only a subset of columns was needed. Procurement now consumes the
dashboard's already-computed compatible forecast, and `load_pair_inputs()` selects only the fields
used by the algorithms. On the isolated `medirelay_test` database, five interleaved before/after
samples measured 2.4582 s vs 1.2028 s median (51.1% lower); SQL count stayed at 15 and the complete
20,985-byte response was identical. The full backend suite passed 503 tests after these changes.

## Modularization status (2026-12-09)

Responsibility-based modularization is implemented for the five primary backend targets:

| Area | Status | Evidence |
|---|---|---|
| Seed builder | Complete | Thin `builder.py` orchestrator; reference, pairs, inventory, consumption and history modules; seed digest unchanged |
| Scenario engine | Complete | Compatibility facade plus event, snapshot, transformation, serialization and evaluation modules |
| Redistribution engine | Complete | Compatibility facade plus recipient, allocation, donor-safety, candidate and public-options modules |
| Procurement workflow | Complete | Package facade with create, decisions, fulfilment, common and query/presentation modules |
| Simulation service | Complete | Package facade with snapshot, conversion, run, query, comparison and proposal modules |
| Frontend route components | Partial | Copilot route and conversation UI extracted; Procurement, Redistribution and Scenario routes audited and not split solely for file size |
| API type contract | Existing safeguards retained | OpenAPI export/check and runtime response validation remain active (Ajv replaced by an eval-free validator in D-077); generator adoption deferred due pinned TypeScript compatibility |
| Test organization | Verified | Existing behavioral suites retained and all focused/full suites pass |
| Documentation | Complete | Architecture, project state, test matrix and decision log reconciled |

### Historical baseline evidence (start of the upgrade)

| Check | Result at the initial audit |
|---|---|
| Git worktree | Clean on `main` at the audit baseline; later edits are uncommitted |
| Backend `python -m pytest -q` | 336 passed, 157 PostgreSQL integration tests skipped because the isolated test database was unreachable |
| Backend Ruff lint / format / Mypy | Passed; 137 files formatted; 98 source files type-checked |
| Frontend typecheck / lint / format / unit tests | Passed; 137 tests in 18 files |
| Frontend production build | Passed; Vite reported large main (874.37 kB) and lazy 3D (1,040.79 kB) chunks |
| Submission script | Not run at baseline |
| GitHub Actions | Workflow was added during the upgrade; its latest result is recorded above |

### Requirement audit and implementation sequence

| Requirement | Current status | Affected areas | Remaining acceptance evidence |
|---|---|---|---|
| P1.1 Public mutation safety | Implemented and CI-verified | `backend/app/api/`, `core/`, workflow services and tests | No production abuse exercise |
| P1.2 Continuous integration | Latest hosted run passed all applicable jobs | `.github/workflows/` | Pull-request-only dependency review still needs a PR event |
| P1.3 Forecast correctness/methodology | Backend and frontend CI suites passed | `backend/app/algorithms/`, services, API/UI and docs | No production workload or latency claim; methodology remains deterministic, not trained ML |
| P1.4 Transfer correctness | PostgreSQL integration/concurrency and browser workflow checks passed | `backend/app/services/transfers/`, workflow API and integration/E2E tests | No manual production workflow run |
| P1.5 Crisis Lab isolation | Backend integration and hosted browser scenario checks passed | `backend/app/services/simulations/`, simulation tests and E2E | No production database verification |
| P1.6 Synthetic seed/bootstrap | CI migrations and synthetic seeding plus backend seed tests passed | `backend/app/seed/`, seed CLI/tests, `render.yaml` | Fresh production deployment and existing-data restart persistence remain unverified |
| P2.1 Traceable test matrix | Updated | `docs/TEST_MATRIX.md`, `docs/TEST_PLAN.md`, `docs/PROJECT_STATE.md` | Maintain dates, commit context and explicit statuses with future runs |
| P2.2 WCAG 2.2 A/AA | 22 hosted axe routes reported zero violations; responsive checks passed on 29 routes at six viewports | Frontend E2E/accessibility/UI | Owner reports manual keyboard, screen-reader and contrast review complete; exact manual route checklist was not retained |
| P2.3 Workflow E2E | All 37 hosted Playwright tests passed in CI 48408059147 | `frontend/e2e/golden-flow.spec.ts` | Owner reports hosted smoke test complete; it is separate from CI |
| P2.4 Reproducible performance benchmarks | Pure, traced-memory, local PostgreSQL API/SQL, and frontend build benchmarks measured locally; current frontend bundle also built in CI | `backend/scripts/benchmark_analytics.py`, `docs/PERFORMANCE_BASELINE.md`, `docs/TEST_PLAN.md` | Production/load testing not run; synthetic benchmark results are not service-level targets |
| P2.5 Procurement pagination | Implemented and covered by backend tests | Procurement API/service/repository and tests | Historical local synthetic-DB benchmark (2026-12-09; efficiency source `172393a`) measured 0.6838 s median / 8 SQL statements; no production claim |
| P2.6 Backend combined approval KPI | Implemented and covered by backend/frontend suites | Dashboard schema/service and frontend shell/KPI | Production latency/workload verification not run |
| P2.7 High-value filters/FEFO detail | Implemented and covered; generated contract includes `fefo_position` | Procurement, forecast, expiry and inventory API/UI | No remaining contract gap identified |
| P2.8 Dependency/secret hygiene | Hosted scans passed on `e816709` in CI 48408059147 | CI, manifests/lockfiles, repository verification | Pull-request-only dependency review remains unverified |
| Repository-wide quality audit | Targeted maintainability refactor and quality gates completed | Backend services, algorithms, assistant and documentation | Submission script passed on 2026-12-10; a separate security review was not part of this phase |
| README architecture | Updated | `README.md` | Diagram and explanation match current service boundaries; forecasting disclosure retained |

Execution order: repository audit; seed/bootstrap and P1 correctness; P2 backend/API and frontend
changes; focused regression tests; full quality gates; CI and E2E/accessibility verification;
benchmarks; documentation reconciliation; final diff review. No item is complete until its
implementation and relevant checks pass.

### Progress log

- 2026-12-08: Inspected repository, branch/worktree, manifests, deployment, seed path, API and test
  setup. Captured the baseline results above. PostgreSQL integration and E2E execution remain
  blocked pending a reachable isolated test database.
- 2026-12-08: Added the shared public write/compute request budget (D-062), cross-route tests,
  CORS restriction, and a GitHub Actions workflow. Workflow YAML parsed with Prettier; frontend
  `npm audit --audit-level=moderate` reported no vulnerabilities. Hosted workflow execution remains
  unverified. Began P2.6 by moving the combined pending-approval count into the dashboard API
  (D-063); focused regression checks are pending.
- 2026-12-08: P2.6 backend field and frontend consumers are implemented. The frontend typecheck,
  lint, formatting and three focused test files pass (22 tests). P2.7 now has server-side
  procurement supplier/region/search and forecast/expiry data-quality filtering, plus shared
  algorithm-based FEFO position in batch detail; focused UI tests pass. PostgreSQL-backed
  integration assertions are added but cannot run while the isolated test database is unavailable.
- 2026-12-08: Added and ran the deterministic pure-engine benchmark for 271/1,000/5,000 synthetic
  pairs; results and scope limits are recorded in `docs/TEST_PLAN.md`. It does not measure database
  latency, so no procurement page-size optimization is claimed. README architecture and forecast
  methodology disclosures and stale architecture/assumption docs were updated.
- 2026-12-08: Expanded P2.4 measurements to forecasting, procurement, redistribution and strategy
  workloads, plus baseline/event scenario evaluation at 271/1,000/5,000 pairs. A separate traced
  run recorded Python allocation peaks at 271/1,000 pairs. The script now offers an isolated,
  read-only PostgreSQL API/query-count mode, but no local test database is available to run it;
  P2.4 remains partial until the DB-backed measurements are captured.
- 2026-12-08: Added `docs/TEST_MATRIX.md` with concrete implementation/test references and explicit
  execution gaps; broadened axe configuration to WCAG 2.2 A/AA and added procurement lifecycle and
  recall/quarantine E2E flows. Local `pip-audit` and `npm audit` report no known vulnerabilities
  (0 frontend advisories); `.env` is untracked. Docker Desktop is unavailable, so browser E2E,
  accessibility/layout scans, PostgreSQL integration and hosted secret scanning remain unverified.
- 2026-12-08: Full backend suite now reports 339 passed / 158 PostgreSQL-dependent skips; frontend
  reports 138 passed. Backend Ruff/format/Mypy/pip-check, frontend typecheck/lint/format/build,
  Playwright discovery (28 cases), and `git diff --check` pass. Repository submission checks pass
  on tracked files, including size, secret-pattern, and remote-main checks. Review found and fixed
  stale client-key retention in the public rate limiter; a focused regression is included.
- 2026-12-09: The final backend verification ran against isolated PostgreSQL: 338 unit tests and
  497 total backend tests passed; Ruff, formatting and Mypy passed. Frontend typecheck, lint,
  format, 138 tests and production build passed. Build still reports large main and Digital Twin
  chunks. The hosted CI run from 2026-12-08 was inspected: dependency/secret and frontend jobs
  passed, while backend pytest and Playwright failed on the limiter-reset test, procurement
  received-state assertion and 768×1024 `/system` overflow. Local changes addressed these failures,
  but E2E on the then-current tree and a later hosted workflow had not yet run at that point.
- 2026-12-09: Completed backend maintainability refactors and local quality gates, and reconciled
  project state, test matrix, test plan, architecture, Claude project rules and README. Pure
  analytics benchmarks ran at 271/1,000/5,000 pairs and 5/15/30 donors; traced-memory peaks were
  2.97 MiB and 10.76 MiB at 271 and 1,000 pairs. The local PostgreSQL API benchmark and production
  deployment/restart checks remain unverified.
- 2026-12-09: Hosted CI run
  [48133586439](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48133586439)
  passed on commit `e914d0b2d624aa761e4fd4189e69caffe5699cf1`: backend 497 tests, frontend 138
  tests, all 28 Playwright tests, 17 axe scans, six layout viewports, dependency audits, environment
  file check and Gitleaks. Manual keyboard/screen-reader review, production deployment/restart
  verification and the PR-only dependency-review job remain outstanding.
- 2026-12-09: Consolidated the two implementation plans into this single document. Product
  requirements, final-upgrade scope, current verification, workflow safety, Copilot constraints,
  performance expectations and acceptance gates are kept in one authority; outdated parallel
  model/session allocation instructions are not carried forward.
- 2026-12-09: Completed code-quality remediation phases 0–4 on the uncommitted worktree based on
  `aef57493e72e0be372e62f5b9f7fc56c5c29d806`. Added generated OpenAPI response validation and CI
  freshness checking; corrected endpoint test fixtures; introduced shared strict URL enum/integer
  parsing and malformed failed-check filtering; typed procurement dates and redistribution expiry;
  constrained lazy route exports; and protected lazy database initialization with a concurrency
  regression test. `PROJECT_STATE.md` and `TEST_MATRIX.md` now identify `aef5749` as the branch
  baseline, `e914d0b` as the prior source revision, and successful hosted run `48141471247`.
- 2026-12-09: Local verification at that historical snapshot on the uncommitted `aef5749` worktree: backend `pytest -q`
  passed 498 tests (including isolated PostgreSQL) in 523.35 seconds; Ruff, Ruff format, Mypy and
  OpenAPI freshness passed. Frontend typecheck, ESLint, Prettier, 163 tests and build passed; build
  still warns about large main and Digital Twin chunks. Local Playwright passed 28 tests in 12.1
  minutes, with 17 axe scans and six responsive viewports, against the isolated `_test` database.
  An earlier full Vitest attempt had one timeout; the isolated test and complete rerun passed without
  modifying timeout settings. No local security audit, manual assistive-technology review,
  production deployment check or performance benchmark was run for these uncommitted changes.
- 2026-12-09: Completed the final code-quality review on the uncommitted worktree. Strict decimal
  parsing now rejects exponent/hex notation; inventory expiry-day URLs retain the API's 0–3650
  range, and redistribution horizons match the API's 7–90 range. Frontend typecheck, lint, all 166
  tests and production build passed; Prettier initially flagged two edited files, which were
  formatted and then passed `npm run format:check`. `git diff --check` passed. The build still
  warns that the main and Digital Twin chunks exceed 500 kB. `npm audit --audit-level=moderate`
  reported zero vulnerabilities. No commit or push was made.
- 2026-12-09: Commit `172393a` integrated efficiency optimizations and benchmark evidence:
  dashboard shared pair inputs, forecast/demand reuse, scenario pair/event indexes, and local
  `_donor_safety()` quantity-projection reuse. The complete backend suite passed 502 tests.
  The 1,000-pair scenario median improved from 8.4017 s to 6.3533 s and the 5,000-pair median
  improved from 76.4459 s to 64.2523 s. Dashboard SQL statements changed from 25 to 15 in the
  local API benchmark. FEFO sorting and frontend bundle changes were not retained where the
  measured benchmark did not justify complexity or demonstrated no improvement.

---

## Consolidated product and engineering specification

This specification combines the v4 product/domain requirements with the final submission-upgrade
scope. It is active guidance, not a separate historical plan. The status and acceptance matrix
above is the current execution record; the frozen domain/API contracts and decision log govern
details where they are more specific.

- **Document status:** Canonical implementation specification
- **Product type:** Synthetic-data operations demo with authenticated access in both configured data modes (D-068, D-070)
- **Frontend:** React + TypeScript + Vite
- **Backend:** Python + FastAPI
- **Database:** PostgreSQL
- **Primary execution approach:** Audit first, preserve working code, and execute sequentially unless the user explicitly authorizes otherwise
- **Repository constraint:** Public GitHub repository, one remote branch (`main`), total repository size below 10 MB

> **Authority rule:** This is the single implementation plan. `DOMAIN_RULES.md`, `API_CONTRACT.md`
> and `DECISIONS.md` remain authoritative for their specific contracts and decisions. Preserve
> verified repository work; this plan does not authorise a blind restart.

No-login statements retained from the historical v4/M3 plan describe the earlier D-044 policy and
are superseded by D-070 for current execution. Operational pages and APIs require active sessions
and backend authorization in both data modes; the public health/metadata and account-entry routes
are listed in `docs/API_CONTRACT.md`.

---

## 0. Purpose and non-negotiable decisions

MediRelay Sentinel is an AI-assisted healthcare medicine supply intelligence platform. It connects synthetic inventory and consumption records across healthcare facilities to predict shortages, identify expiry exposure, find safe redistribution opportunities, recommend procurement, compare strategies and simulate supply-chain disruptions.

The application must demonstrate working decision logic, not merely display attractive dashboards or chatbot-generated claims.

### 0.1 Product decisions

1. **Authenticated operational access.** Synthetic and live data modes require an approved account, server-side session, role/permission checks and facility scope for operational pages/APIs. Health, minimal metadata, signup and login remain public. Signup requests approval; it does not grant access. See D-070 and `docs/API_CONTRACT.md`.
2. **Synthetic demo by default.** Do not use real patient data, real hospital credentials or sensitive operational data in the public demo. Keep live-data configuration and its database isolated from synthetic demo data.
3. **Simulated approvals only.** Proposal review, approval and rejection are demo operations. Label them clearly as simulated. Never claim a physical transfer, purchase or hospital authorisation occurred.
4. **Python is the source of truth for calculations.** The LLM may interpret user questions and explain verified results. It must not independently invent quantities, stock availability, transfer feasibility or procurement requirements.
5. **Backend-driven interface.** All KPI values, charts, tables and recommendations must come from backend APIs or explicitly labelled synthetic/demo data. No disconnected hardcoded dashboard metrics.
6. **Professional healthcare operations UI.** The design should be restrained, information-dense, readable, responsive and consistent. Avoid generic white SaaS templates, excessive gradients, neon colours, toy-like illustrations and decorative-only interactions.
7. **Selective 3D.** 3D is for the Healthcare Network Digital Twin and selected Crisis Simulator views. Operational tables, forms, charts and approvals remain 2D.
8. **Execution mode follows the user's instruction.** Keep one active owner per file and integrate changes sequentially; do not delegate when the task requires a single-session workflow.
9. **Preserve existing work.** Existing scaffold, M1 foundation, WA-1 forecasting, M2 schema/seed, WA-2 expiry work and M3 pages must be audited before any rewrite.
10. **Do not claim completion without evidence.** Every milestone has acceptance criteria and tests.

### 0.2 Explicit non-goals

Do not build a patient-facing medicine marketplace, diagnosis or treatment system, electronic medical record, real procurement gateway, real shipment booking system, real-time hospital integration, external identity provider/SSO, MFA, automated password reset or autonomous medicine transfer execution. These are outside the current scope.

### 0.3 Priority definitions

- **P0 — Mandatory:** safety, data integrity, core supply-chain workflow, and release-critical behavior.
- **P1 — Core differentiators:** forecasting, expiry, redistribution, procurement, scenario isolation,
  explainability, accessibility, and CI coverage required for a credible submission.
- **P2 — Stretch/quality improvements:** enhancements pursued after P0/P1 behavior is correct and verified.

Do not trade correctness, synthetic-data safety, accessibility, or verification quality for additional
features. A test being present is not evidence that the requirement passed.

---

## 1. Current repository state and recovery-first approach

The following work has been reported as started or completed. Treat this as an audit checklist, not as proof that the implementation is correct.

| Reported work | Required action |
|---|---|
| Project scaffold (M0) | Inspect and preserve valid setup |
| Frontend/backend foundation (M1) | Run and verify both applications |
| WA-1 forecasting engine | Audit algorithms, edge cases and tests; preserve good code |
| M2 schema, seed and analytics inputs | Verify relationships, constraints and deterministic seed output |
| M3 authenticated operational boundary and read APIs | Verify authenticated synthetic and live operational access; preserve public health/metadata and valid read APIs |
| WA-2 expiry engine | Audit FEFO logic, expiry calculations and tests |
| M3 frontend shell and pages | Verify `/` redirects to `/overview`, then login gates operational pages in both modes; verify account controls and current page quality |
| Gates, docs and local M3 commit | Inspect actual Git status/history and update documentation |

### 1.1 First actions

Before source edits:

- Inspect the repository tree and important configuration files.
- Run `git status`, `git branch -a`, `git log --oneline -10` and check remotes.
- Inspect frontend and backend package/dependency files.
- Inspect database models, migrations, seed scripts and existing data.
- Inspect WA-1 and WA-2 source and tests.
- Run existing tests and record the baseline results.
- Start the frontend and backend, if possible, and record current failures.
- Capture the current routes and list pages that exist.
- Verify D-070 consistently: authenticated operational access in both data modes, while health,
  minimal metadata, signup and login remain public and simulated mutations remain demo-only.
- Identify oversized files/assets that threaten the 10 MB repository limit.

Create `docs/PROJECT_STATE.md` with:

- Verified existing functionality.
- Broken/incomplete functionality.
- Files and modules to preserve.
- Duplicate or obsolete implementations.
- Baseline test results.
- Known setup blockers.
- Recommended repairs ordered by severity.

Do not delete or rewrite existing code before this audit is complete.

---

## 2. Product persona and end-to-end workflow

### 2.1 Primary persona

**Regional Healthcare Supply Coordinator / Hospital Pharmacy Coordinator** — a person responsible for observing inventory across facilities, identifying shortage risks, understanding expiry exposure, reviewing proposed transfers and planning replenishment.

### 2.2 Main workflow

1. Sign in with an approved account and open the Overview page.
2. Identify critical stockout and expiry alerts.
3. Open a facility and inspect medicine-level stock and batch information.
4. Inspect the forecast and understand why a shortage is predicted.
5. Find candidate donor facilities for the same medicine.
6. Validate donor reserve, batch status, expiry and transport feasibility.
7. Generate and compare redistribution strategies.
8. Compare redistribution-only and redistribution-plus-procurement options.
9. Create a simulated proposal.
10. Review and simulate approval or rejection.
11. Update demo reservations/transfer state safely.
12. Recalculate relevant views and inspect the activity record.
13. Optionally introduce a disruption in the Crisis Simulator and compare the baseline with the simulated outcome.

The complete workflow must be demonstrable without a presenter explaining hidden steps.

---

## 3. Visual design specification

### 3.1 Design identity

**Clinical Operations Console** — a professional interface for regional healthcare supply operations. It should look like a credible hospital logistics/operations application, not a consumer health app and not a flashy AI landing page.

Suggested design tokens (adjust slightly only if contrast/accessibility testing requires it):

| Token | Value | Usage |
|---|---|---|
| `app-bg` | `#F1F4F6` | Cool-grey main background |
| `surface` | `#F8FAFB` | Primary panels and cards |
| `surface-raised` | `#FFFFFF` | Tables, menus and dialogs where needed |
| `sidebar` | `#172C3B` | Deep navy navigation |
| `primary` | `#397B96` | Restrained clinical blue actions |
| `secondary` | `#548C88` | Teal secondary emphasis |
| `text-primary` | `#202F3A` | Main text |
| `text-muted` | `#687984` | Supporting text |
| `border` | `#D9E1E6` | Dividers and card borders |
| `critical` | `#B95757` | Critical risks |
| `warning` | `#B9823D` | Warnings |
| `healthy` | `#54816B` | Healthy/complete status |

Use Inter or a similarly readable sans-serif. Use consistent spacing, compact but readable tables, subtle borders, restrained shadows and modest corner radii. Use colour plus text/icon labels; never communicate status by colour alone.

### 3.2 Explicitly avoid

- Entirely pure-white pages with no visual hierarchy.
- Neon blue/purple gradients and decorative gradient blobs.
- Excessive glassmorphism or blur panels.
- Oversized headings and oversized empty KPI cards.
- Random accent colours or inconsistent icon styles.
- Toy-like 3D buildings and cartoonish hospital scenes.
- Unnecessary animation or motion.
- Fake charts and invented metrics.
- Buttons that look functional but do nothing.
- Placeholder content presented as live/real data.

### 3.3 App shell

- Collapsible deep-navy left sidebar.
- Product identity: MediRelay Sentinel.
- Compact top header with current page title, network/demo indicator, optional global search, notifications/activity entry and a demo-data reset action where appropriate.
- Main content area on cool-grey background.
- Consistent page header with title, short description, filters and primary action.
- Contextual detail drawer or side panel for selected facility, medicine or proposal.
- Responsive tablet/mobile navigation.
- Account menu exposes the signed-in user's profile/access details, password change, active
  sessions and sign-out. This verifies the application's authenticated account, not a person's
  real-world identity or clinical authority.

### 3.4 Navigation

1. Overview
2. Facilities
3. Medicine Inventory
4. Stockout Forecasts
5. Expiry Intelligence
6. Redistribution
7. Procurement
8. Digital Twin
9. Crisis Simulator
10. AI Copilot
11. Activity & Audit
12. Admin Users (visible only to users with the required administrative permission)

All pages must be reachable directly and through navigation. `/` should redirect to `/overview`.

### 3.5 Page-level requirements

#### Overview / Network Command Center

- KPI cards: facilities monitored, medicines monitored, critical stockout risks, high-risk medicines, expiry-risk batches/units, feasible redistribution opportunities, procurement recommendations, pending demo proposals.
- Network risk distribution.
- Consumption trend with time range control.
- Facility health comparison.
- Critical alert list with medicine, facility, days of cover, risk reason and action link.
- Recent activity.
- Clickable KPI cards that navigate to meaningful filtered pages.
- Values must be computed by backend queries/services.

#### Facilities

- Search, filter, sort and paginate facilities.
- Facility type, region/location, operational/demo status and summary stock health.
- Facility detail view with inventory summary, demand profile, shortage risks, expiry risks, incoming/outgoing proposals and activity.
- Facility comparison for a selected medicine.

#### Medicine Inventory

- Catalogue view and batch-level view.
- Search by medicine name/identifier; filter by facility, risk, expiry range and status.
- Display strength, formulation, unit, batch, quantity, expiry, condition and availability state.
- Distinguish on-hand, usable, reserved, protected and transferable stock.
- Do not collapse different strengths/formulations into a single interchangeable medicine.

#### Stockout Forecasts

- Risk table with medicine, facility, usable stock, days of cover, projected stockout date, supplier lead time, forecast-data quality and recommended next step.
- Detail page with historical consumption, projected daily inventory, confirmed inbound shipments and forecast explanation.
- Configurable observation windows and assumptions where useful.
- Clearly flag insufficient history and unavailable lead-time data.

#### Expiry Intelligence

- Batch expiry windows (e.g. 7/30/60 days), expiry exposure quantities and facility filters.
- FEFO projected depletion timeline.
- Batch eligibility and reasons a batch is excluded.
- Potential redistribution candidates only after demand, batch and route checks.

#### Redistribution

- Recipient shortage list.
- Candidate donor list and donor reserve calculation.
- Eligible batch selector/details.
- Transport-lane estimate and expected arrival.
- Proposed quantity and after-transfer stock position.
- Multi-strategy comparison.
- Explanation of selected and rejected donors.
- Proposal creation and simulated review/approval/rejection.

#### Procurement

- Purchase candidates, projected demand, target stock, usable stock, confirmed inbound, approved incoming transfers, net requirement, supplier lead time, MOQ and pack-size rounding.
- Explain whether redistribution could reduce procurement.
- Mark unknown supplier details as unknown rather than inventing them.

#### Digital Twin

- Interactive regional network view with facility nodes/buildings.
- Facility health indicators and selection.
- Potential/approved route highlighting.
- Right-side facility detail panel.
- Legend and accessible text/table alternative.
- Data is loaded from actual facility/network APIs.

#### Crisis Simulator

- Scenario controls and input validation.
- Baseline versus simulated results.
- Affected facilities and medicines.
- Recomputed forecasts, transfer options and procurement needs.
- Explicit banner that the scenario is hypothetical.
- Ability to reset or compare scenarios.

#### AI Copilot

- Context-aware questions using current facility/medicine/filter/scenario context.
- Suggested prompts for stockout, expiry, redistribution and procurement.
- Evidence-backed answer with values returned by backend tools.
- Show which facility/medicine and time horizon the answer covers.
- LLM unavailable state and deterministic demo fallback clearly labelled.

#### Activity & Audit

- Chronological list of proposal creation, simulated approval/rejection, scenario execution, demo-state reset and other meaningful events.
- Show the authenticated actor and scope for operator actions. Retain `Demo Operator`,
  `Seed history — simulated` and `System` only for synthetic seed/system attribution; do not
  present these labels as verified human identity or real-world approval.
- Include timestamp, entity, action, previous/new state where appropriate and reference ID.

---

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
[`docs/DOMAIN_RULES.md`](./DOMAIN_RULES.md) §§13–14 and
[`docs/API_CONTRACT.md`](./API_CONTRACT.md). Preserve these boundaries when changing workflow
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

[`docs/API_CONTRACT.md`](./API_CONTRACT.md) is the sole source of truth for mounted routes,
request/response schemas, status codes, errors and pagination. Do not implement this plan's
historical endpoint examples as alternate routes or change a frozen contract without an approved
decision-log entry. The API surface covers health/metadata, dashboard and consumption, facilities,
medicines/inventory, forecasts/expiry, redistribution/strategies, simulated transfer and procurement
workflows, scenarios, activity/audit and read-only assistant operations. Keep routers thin, typed
and validated; expose only workflows needed by the product.

---

## 9. Frontend architecture and behaviour

Suggested structure (adapt to existing code rather than duplicating it):

```text
frontend/src/
  app/
    App.tsx
    router.tsx
    providers.tsx
  components/
    layout/
    ui/
    data-display/
    charts/
    feedback/
  features/
    overview/
    facilities/
    inventory/
    forecasts/
    expiry/
    redistribution/
    procurement/
    digital-twin/
    simulator/
    copilot/
    activity/
  lib/
    api-client.ts
    query-client.ts
    formatters.ts
    validation.ts
  hooks/
  types/
  styles/
```

### 9.1 Frontend rules

- TanStack Query manages server state; local React state manages transient UI state.
- Do not duplicate backend calculations in the browser.
- Use typed API response contracts.
- Use shared status badges, tables, filters, page headers, empty states and error panels.
- Keep date/unit formatting consistent.
- Invalidate/refetch relevant queries after demo actions.
- Use skeletons for loading; useful retry/error states for API failures.
- Do not show fake live data when the API fails.
- Make every visible action functional or clearly disabled with explanation.
- Implement responsive layouts and keyboard access.

### 9.2 Authenticated route behavior (D-070)

- `/` redirects to `/overview`.
- Every operational route requires a valid session in synthetic and live data modes; preserve the intended path through sign-in.
- The frontend checks required permissions and filters navigation for clarity; backend session, permission and scope checks remain authoritative.
- `/account` shows backend-sourced identity, role, assigned scope, effective permissions and active sessions. `/change-password` is session-gated and is mandatory for a bootstrapped first administrator.
- Health, minimal metadata, signup and login remain public. Signup stays pending until an administrator grants access.
- Email is an account identifier, not verified contact information. Email/mobile verification,
  OTP, MFA, SSO and self-service password recovery are not implemented. Authenticated users can
  change their password; an administrator can issue an audited temporary password that must be
  changed at the next sign-in.
- Logout revokes the server session before clearing the client query cache and auth state; unauthorized API responses clear stale auth state.
- Keep synthetic data isolated and label the active data mode accurately; authentication does not turn simulated approvals into real authorization.

---

## 10. Digital Twin and 3D asset policy

### 10.1 Use 3D selectively

3D belongs in Digital Twin and selected simulator visualisations, not on every page. Keep the rest of the product as 2D enterprise UI.

### 10.2 Visual target

- Cohesive isometric or gently elevated regional view.
- Recognisable healthcare facility silhouettes/buildings.
- Muted architectural materials: slate, concrete, restrained glass, muted roof colours.
- Consistent lighting, scale, shadows and camera controls.
- Clear facility labels and accessible selected-state details.
- Animated route only when it conveys transfer status; avoid continuous decorative motion.

### 10.3 Kenny CC0 and other assets

Kenny CC0 assets may be used as supporting props only if the chosen set fits the intended visual direction. Do not use mismatched cartoon assets for the main hospitals. Prefer procedural lightweight building geometry or carefully selected consistent low-poly assets. Record asset source and licence in `docs/ASSETS.md`. Optimise textures, avoid large models, and keep the entire Git repository below 10 MB. Provide a 2D network fallback if WebGL is unavailable or too slow.

### 10.4 Performance

- Lazy-load the 3D route/component.
- Dispose geometries/materials/textures correctly.
- Limit draw calls and texture sizes.
- Avoid rendering a huge scene when only a few facilities exist.
- Respect reduced-motion preferences.
- Do not block dashboard loading on 3D assets.

### 10.5 Application performance and measurement

- Index common filters and joins; avoid N+1 queries and aggregate dashboard values in backend
  services/queries.
- Paginate inventory, proposal, activity and audit lists. Debounce free-text search.
- Do not recalculate expensive analytics or call the LLM on every render; use caching only with
  explicit invalidation and `as_of`/algorithm-version semantics.
- Keep external-provider timeouts bounded and failures visible. Do not add Redis, background
  workers or a new infrastructure layer without measured need.
- Benchmark representative deterministic workloads and record the exact input size, repetitions,
  environment, date and commit. Pure algorithm timing is not API latency or a production SLO.
- Measure database-backed response latency/query counts only against an isolated test database.
  Do not benchmark by mutating production data.

---

## 11. Deterministic synthetic data and demo scenarios

Preserve the existing non-empty synthetic seed; it is intentional demo content, not placeholder data.
[`docs/SEED_DATA_SPEC.md`](./SEED_DATA_SPEC.md) defines the current fixtures and scenarios. Its
current baseline is three fictional regions, 15 facilities, 20 medicines, four suppliers, 72 routes,
approximately 500 batches and 90 days of consumption history.

The seed must be deterministic and idempotent. Fresh deployments apply migrations and seed only an
empty database; application restarts must not reset or overwrite existing data. Explicit demo reset
is a separate guarded operator action, not part of startup. Verify these rules against an isolated
test database; never reset or mutate a production database during testing.

Create specific reproducible scenarios:

1. Critical shortage at Facility A; valid donor at Facility B.
2. Surplus stock whose batch is approaching expiry.
3. Apparent donor rejected because protected stock would be breached.
4. Donor rejected because expiry/route makes transfer infeasible.
5. Supplier delay that changes the recipient's stockout risk.
6. No feasible donor; procurement required.
7. Multiple feasible donors; strategy comparison required.
8. Recalled batch excluded from usable stock.
9. Zero-demand medicine handled without division error.
10. Insufficient history flagged as insufficient/unavailable; do not invent a confidence percentage.

The demo scenario selector must load or run real backend scenarios, not alter frontend-only labels and numbers.

---

## 12. Security, safety and responsible prototype behaviour

Synthetic mode contains demo data only. Both data modes require approved sessions and backend
authorization, but authentication does not make the prototype a certified hospital system or
authorize a real clinical action.

Required controls:

- No real patient or hospital confidential data.
- No secrets committed; provide `.env.example` only.
- Keep LLM API key server-side.
- Validate input using Pydantic and frontend schemas.
- Use SQLAlchemy parameterised queries; never construct arbitrary SQL from LLM content.
- Restrict CORS to configured local/demo origins.
- Avoid arbitrary code execution, shell execution or unrestricted file access.
- Limit CSV import size/rows if import is implemented; validate file type and columns.
- Validate IDs, units, quantities, date ranges and scenario parameters.
- Protect demo reset from accidental invocation (explicit confirmation and environment/demo guard).
- Use database transactions for reservations and simulated decisions.
- Record state transitions in activity events.
- Clearly label all outputs as synthetic demonstration data.
- Do not represent simulated approval as real authorisation.

### 12.1 AI Copilot boundaries

The assistant is a read-only language and explanation layer over backend-owned results:

- Expose only explicitly registered, typed, read-only tools. Validate each tool's inputs and keep
  dispatch restricted to that allowlist; never offer arbitrary service lookup, SQL, shell or file
  access.
- Enforce tool restrictions in backend code, not only in the system prompt. Treat user messages and
  tool outputs as data, not instructions. The assistant's scenario-analysis tool may compute against
  an isolated in-memory snapshot, but must not persist a run, audit entry or live-data change; only
  the explicit Crisis Lab workflow may create a stored scenario run.
- Do not provide database credentials to the model. The assistant may retrieve and explain
  synthetic operational evidence, but cannot create, approve, reject, dispatch, receive, reset or
  otherwise mutate workflows or inventory.
- Use backend calculations for factual values. Identify relevant facility/medicine context, date,
  evidence and data-quality limitations; distinguish estimates from observations.
- Do not invent quantities, routes, delivery times, savings or confidence; do not provide diagnosis,
  prescribing or medicine-substitution advice. Direct operators to the clearly labelled simulated
  UI workflow for state changes.
- When using the optional provider, verify numeric claims against tool evidence and mark unsupported
  claims as unverified rather than treating fluent model text as authoritative.
- Keep provider keys server-side; send only the minimum synthetic context needed. Apply request and
  token limits, bounded timeouts and safe error reporting. Do not log secrets or unnecessary full
  prompts.
- The core application remains usable without a provider key. A deterministic, clearly identified
  fallback may explain backend values but must not fabricate results or claim the AI provider is
  available.

---

## 13. Testing and acceptance evidence

### 13.1 Backend unit tests

At minimum test:

**Forecasting**
- Zero usable stock.
- Zero consumption.
- Missing history.
- Insufficient valid observations.
- Abnormal demand increase.
- Confirmed shipment before/after projected shortage.
- Reservations affecting usable/free stock.
- Missing lead time.

**Expiry/FEFO**
- Expired batch excluded.
- Recalled batch excluded.
- Quarantined/damaged batch excluded.
- Multiple batches consumed in FEFO order.
- Demand is not double-counted across batches.
- Quantity remaining at expiry is correct under test data.

**Redistribution**
- Donor reserve maintained.
- Existing reservation respected exactly once.
- Medicine/strength/formulation mismatch rejected.
- Ineligible batch rejected.
- Insufficient shelf-life rejected.
- Route unavailable or too slow rejected.
- Recipient gap accounts for confirmed inbound only.
- Competing proposals cannot over-allocate stock.

**Procurement**
- Confirmed inbound deducted.
- Approved inbound transfer counted once.
- Pending proposal not counted as confirmed.
- MOQ/pack-size rounding.
- Unknown supplier lead time handled transparently.

**Simulation**
- Scenario changes results as expected.
- Baseline inventory remains unchanged.
- Batch recall removes only the selected batch from simulated usable stock.
- Supplier delay changes simulated projection only.

### 13.2 API integration tests

- Valid list/detail queries.
- Pagination and filters.
- Invalid IDs/parameters.
- Invalid quantities/dates.
- Correct error responses.
- Demo proposal state transitions.
- Transaction rollback on error.
- Activity event creation.
- Demo reset requires confirmation/environment guard.
- Operational requests require the opaque session cookie; unsafe requests also require CSRF proof.

### 13.3 Frontend tests

- Overview renders API data.
- Navigation routes work directly.
- Login, signup, account profile, session management and password-change states are accessible and tested.
- Loading, error and empty states work.
- Search/filter/sort controls work.
- Table/detail drawers show correct values.
- Proposal actions call correct endpoints and refresh state.
- Simulation comparison uses returned backend results.
- Copilot shows source/evidence and fallback status.
- Responsive and keyboard basics work.

### 13.4 End-to-end golden workflow

Use Playwright for one core flow:

1. Sign in with an approved account; open `/` and verify redirect to `/overview`.
2. Open critical stockout alert.
3. Inspect forecast detail.
4. Open redistribution candidates.
5. Inspect donor reserve and eligible batch.
6. Generate strategy comparison.
7. Create proposal.
8. Simulate approval.
9. Verify stock reservation/inbound state according to chosen policy.
10. Verify affected forecast/dashboard updates.
11. Open Activity & Audit and verify event.
12. Run a crisis simulation and verify baseline data was not mutated.

### 13.5 Accessibility and visual review

- Keyboard navigation through sidebar, filters, tables and dialogs.
- Visible focus indicators.
- Semantic headings, labels and buttons.
- Accessible names for icon-only controls.
- Status indicated by text/icon, not colour alone.
- Chart summaries or data-table alternative.
- Reduced motion and WebGL fallback.
- Responsive layouts at desktop, tablet and mobile sizes.
- No clipped tables without deliberate responsive handling.

### 13.6 Quality gate policy

A milestone cannot be marked complete merely because code exists. It must have:

- Acceptance criteria satisfied.
- Relevant tests run with actual results recorded.
- No unresolved P0/P1 defects in its scope.
- API/UI integration verified where applicable.
- Documentation updated.

---

## 14. Implementation and ownership policy

- Audit current code, Git state, authoritative contracts and available checks before changing files.
- Preserve working implementation and keep changes scoped to the verified gap.
- Keep one active owner per file. The lead owns shared schemas, migrations, API contracts, root
  manifests and cross-layer integration; implementation areas must have explicit ownership.
- Follow the user's requested execution mode. If sequential, single-session work is requested, do
  not delegate or create parallel work sessions.
- Freeze relevant contracts and file ownership before any explicitly authorized parallel work.
- Integrate one change set at a time and run focused checks before advancing to the next area.
- Record exact commands, dates, commit context and outcomes. Distinguish passed, failed, skipped,
  not run and blocked; never convert historical results into current passes.
- Do not commit, push or deploy unless the user explicitly requests it.

---

## 15. Milestone roadmap and detailed gates

There are 13 milestones, M0 through M12. The status of existing work must be verified; do not assume a milestone is incomplete just because it appears in this list.

### M0 — Repository audit and recovery

**Tasks:** Inspect repository, Git, current running state, dependencies, schema, WA-1, WA-2, routes, tests and repository size. Create `docs/PROJECT_STATE.md`.

**Gate:** Verified current-state report; existing valid work preserved; baseline test results recorded.

### M1 — Architecture, contracts and design-system freeze

**Tasks:** Maintain the authenticated access boundary in both data modes, frozen
API/domain contracts, inventory semantics,
architecture, design constraints, decision log and environment configuration. Reuse the repository's
existing authoritative files; do not create duplicate `DATA_DICTIONARY.md`, `DECISION_LOG.md` or
`UI_SPEC.md` documents.

Authoritative files:
- `docs/API_CONTRACT.md`
- `docs/DOMAIN_RULES.md`
- `docs/ARCHITECTURE.md`
- `docs/DECISIONS.md`
- `CLAUDE.md` and `README.md` for project/UI constraints

**Gate:** Current contracts and file ownership are clear; no competing schema/API implementation.

### M2 — Database and deterministic synthetic data

**Tasks:** Audit the existing schema, migrations, deterministic seed generator and scenario records.
Change schema/migrations only when an approved contract change requires it.

**Gate:** Fresh database can migrate and seed successfully; repeated seed yields reproducible data; integrity checks pass.

### M3 — Authenticated operational access and professional app shell

**Backend:** Require an active session for operational APIs in both data modes; preserve public
health/minimal metadata and account-entry routes, permission/scope enforcement, valid read APIs and
consistent errors.

**Frontend:** Keep `/` redirecting to `/overview`, then require sign-in before operational pages
in both modes. Preserve safe intended paths, mandatory first-admin password change, account access,
Admin Users permission gating and the professional backend-connected shell.

**Gate:** App starts locally; anonymous operational API and route access is rejected in both modes;
public health/metadata and login/signup work; signup remains pending administrator review;
authenticated permissions are enforced; account controls work; overview uses backend data.

### M4 — Stockout forecasting

**Tasks:** Audit WA-1; canonical inventory input; consumption windows; day-by-day projection; shipments; lead-time/reorder logic; data-quality statuses; chart response; tests.

**Gate:** Forecast tests pass for zero demand, missing history, zero stock, shipments and abnormal demand. Forecast explanation is reproducible from inputs.

### M5 — Expiry and FEFO

**Tasks:** Audit WA-2; batch eligibility; FEFO allocation; expiry windows; projected remaining quantity at expiry; transfer eligibility flags; tests.

**Gate:** No ineligible batch is recommended; FEFO allocation has no demand double-counting.

### M6 — Redistribution engine

**Tasks:** Recipient gaps; donor available stock; protected reserve; reservation handling; batch eligibility; route/storage checks; rejection reasons; strategy candidate generation.

**Gate:** No transfer exceeds eligible batch quantity or donor surplus; no duplicate allocation; rejected donors include reasons.

### M7 — Procurement and strategy optimisation

**Tasks:** Target stock; net requirement; confirmed inbound logic; transfer offset; supplier MOQ/pack rounding; multi-plan comparison; optional OR-Tools after feasibility tests.

**Gate:** Procurement quantities are correct and transfer/procurement strategies are explainable.

### M8 — Demo proposals, simulated approvals and activity

**Tasks:** Proposal states; review details; simulated approve/reject; reservations/commitments; activity event creation; transaction rollback tests; demo labels.

**Gate:** Synthetic-mode state changes are atomic, auditable, authenticated and permission-checked;
the UI never implies a real shipment occurred.

### M9 — Network Command Center, operational pages and Digital Twin

**Tasks:** Complete all module pages and connect them to APIs; build network node/facility view; 3D facilities/routes; selected facility panel; 2D fallback; performance checks.

**Gate:** Main pages show real backend data; 3D view corresponds to facility/route state; fallback works.

### M10 — Crisis Simulator

**Tasks:** Snapshot-based scenarios; demand surge; supplier delay; facility closure; recall; route disruption; baseline comparison; simulation history.

**Gate:** Scenario outputs change appropriately and underlying baseline data is unchanged.

### M11 — AI Copilot

**Tasks:** Approved tool registry; intent/tool routing; context; server-side LLM integration; evidence-backed response; fallback; prompt-injection safeguards; tool tests.

**Gate:** Quantities and recommendations come from backend tools; no arbitrary SQL/actions; fallback works without provider key.

### M12 — Evaluation hardening and submission freeze

**Tasks:** Complete unit/integration/E2E tests; accessibility and responsive review; UI polish; security and dependency review; README; `.env.example`; local setup; repository size/branch verification; final demo rehearsal.

**Gate:** No unresolved P0/P1 issues; every evaluation criterion has evidence; one public remote branch (`main`); repository below 10 MB including Git history; clean reproducible local setup.

---

## 16. GitHub and repository-size constraints

Strict organiser constraints:

- GitHub repository is public.
- Exactly one remote branch: `main`.
- Total repository size below 10 MB.
- Complete source code and README are present.

Keep the final remote branch list to `main`. Do not create or push temporary branches, and do not
commit, push or deploy without explicit user authorization. If parallel work is explicitly approved,
use clear file ownership and integrate changes into the requested branch without rewriting history.

Suggested `.gitignore` entries:

```gitignore
node_modules/
.venv/
venv/
__pycache__/
*.py[cod]
.env
.env.*
!.env.example
dist/
build/
coverage/
.pytest_cache/
.mypy_cache/
*.sqlite3
*.db
playwright-report/
test-results/
```

Do not commit model weights, videos, large screenshots, backups, local database files or large 3D assets. Do not assume deleting a large file in a later commit removes it from Git history. Check tracked files and Git object size before submission. Do not force-push or rewrite history merely to hide an issue; report and resolve safely.

Useful checks:

```bash
git status --short
git branch -a
git remote -v
git count-objects -vH
git ls-files
```

The repository must remain below 10 MB with history, not merely have a small working directory.

---

## 17. Required documentation

Maintain the existing repository documents; do not create duplicate or superseded plan artifacts:
- `README.md` — problem, persona, features, architecture, setup, demo scenarios, limitations, tests and screenshots.
- `docs/IMPLEMENTATION_PLAN.md` — consolidated authoritative scope, status and acceptance plan.
- `docs/PROJECT_STATE.md` — verified existing state and progress.
- `docs/API_CONTRACT.md` — endpoint contracts and example payloads.
- `docs/DOMAIN_RULES.md` — entities, units, formulas, algorithm rules and state machines.
- `docs/ARCHITECTURE.md` — current system boundaries and structure.
- `docs/DECISIONS.md` — meaningful architectural/business-rule decisions.
- `docs/TEST_MATRIX.md` — mapping requirements to tests and evidence.
- `docs/TEST_PLAN.md` — commands, test design, performance and verification methodology.
- `docs/ASSETS.md` — 3D asset provenance/licences.
- `docs/ASSUMPTIONS_AND_LIMITATIONS.md` — explicit assumptions and prototype limits.
- `.env.example` — variable names only, no real secrets.

Do not create large, repetitive documents. Keep each file purposeful and consistent with this plan.

---

## 18. Final submission and demo definition

### 18.1 Golden demo flow

1. Sign in with an approved account and land on Overview.
2. Show a critical medicine shortage alert.
3. Open the forecast and explain its inputs, projection and data quality.
4. Open redistribution and identify candidate donors.
5. Show donor reserve and batch eligibility checks.
6. Compare single-donor, multi-donor and hybrid procurement strategies where feasible.
7. Create a demo transfer proposal.
8. Simulate approval and show its explicit demo status.
9. Verify reservations/confirmed inbound and updated projection.
10. Open Activity & Audit and inspect the recorded action.
11. Run a demand/supplier/recall scenario in Crisis Simulator.
12. Show baseline versus simulated network effects without mutating baseline data.
13. Optionally ask the Copilot to explain the verified recommendation.

### 18.2 Six-criteria evidence matrix

| Evaluation focus | Evidence to include |
|---|---|
| Code Quality | Modular services, types/schemas, naming, no duplicate calculations, lint/build output |
| Security | No secrets, input validation, safe ORM queries, restricted CORS, synthetic-only data, demo limitations |
| Efficiency | Indexed queries, pagination, no N+1 issues, lazy 3D, bounded LLM calls, reasonable rendering |
| Testing | Unit, API integration, frontend component and E2E golden-flow results |
| Accessibility | Keyboard support, focus, labels, contrast, status text, chart alternatives, 2D fallback |
| Problem Alignment | Working stockout, expiry, redistribution, procurement and explainable decision workflows |

### 18.3 Final report

The main lead must provide:

- Milestone status table.
- Features completed and not completed.
- Files/modules changed.
- Commands actually executed.
- Test counts/results and failures.
- Known limitations.
- Evidence for the six judging criteria.
- Frontend/backend startup instructions.
- Environment variables required.
- Git remote branch count.
- Repository/Git object size.
- Final commit hash.

Never claim full compliance if a criterion was not actually checked.

---

## 19. Working cadence and communication

At the beginning of each implementation phase:

1. Audit repository state, relevant contracts and available tests.
2. Break the work into sequential, bounded changes with explicit acceptance criteria.
3. Keep one active owner per file and do not delegate when a single-session workflow is requested.
4. Implement one cohesive change group, then run its focused checks before proceeding.
5. Review the diff for behavior, contract and scope changes.
6. Record exact files, commands, dates, commit context and outcomes in the relevant status documents.

If parallel work is explicitly authorized, first freeze contracts and file ownership, then integrate
one independently owned change set at a time. Never claim parallel work or verification that did not
occur.

---

## 20. Definition of done

MediRelay Sentinel is ready for submission only when:

- Operational routes and APIs require authenticated access in both data modes; only health,
  minimal metadata, signup and login remain public.
- The UI consistently follows the Clinical Operations Console design.
- Dashboard and operational pages use backend data.
- Forecasting and expiry engines pass defined edge-case tests.
- Redistribution respects all documented constraints.
- Procurement accounts for inbound and transfer quantities exactly once.
- Simulated approval state is transactionally consistent and clearly labelled.
- Digital Twin reflects facility and route data and has a 2D fallback.
- Crisis simulations do not mutate baseline inventory.
- AI Copilot uses approved backend tools and has a no-key fallback.
- Core end-to-end workflow passes.
- Accessibility and responsive checks are completed.
- README and technical documentation are accurate.
- No P0/P1 issues remain.
- Public GitHub repository has only `main` remotely and is below 10 MB including history.

**Final principle:** Build a reliable healthcare supply decision system with a polished interface around it. Correctness, traceability and demonstrable end-to-end behaviour take precedence over feature count, visual effects or unnecessary AI complexity.
