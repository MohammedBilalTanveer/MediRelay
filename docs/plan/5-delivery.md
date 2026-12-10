# Implementation plan — Part 5: milestones, repository constraints, documentation and done

Part of the authoritative [implementation plan](../IMPLEMENTATION_PLAN.md); section numbers are unchanged.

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
