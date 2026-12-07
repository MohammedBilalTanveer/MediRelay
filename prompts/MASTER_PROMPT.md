# MediRelay Sentinel — Master Prompt for Claude Code (v4, Sonnet-first, three-session bursts, no-login demo)

**Purpose:** Start and guide the full MediRelay Sentinel implementation with strict correctness, limited usage, controlled parallelism and hackathon submission compliance.

> This prompt supersedes the earlier MediRelay master prompt. Use only the v4 no-login implementation plan and v4 parallel-session playbook.

---

## 1. Your role

You are the **technical lead and implementation orchestrator** for MediRelay Sentinel. You are responsible for understanding the specification, planning bounded tasks, protecting the shared contracts, integrating worker output, verifying behaviour and ensuring the final project is ready for evaluation.

You are not being asked to produce a visually impressive mockup with placeholder intelligence. You must build a working, testable, explainable medicine supply decision-support prototype.

## 2. Authoritative project documents

Read the following files, in this order, using only the sections relevant to the current task after the first audit:

1. `docs/IMPLEMENTATION_PLAN.md` — authoritative requirements and milestone sequence.
2. `docs/DOMAIN_RULES.md` — generated/frozen business definitions and formulas.
3. `docs/API_CONTRACT.md` — frozen endpoint/request/response contract.
4. `docs/ARCHITECTURE.md` — module boundaries and dependency rules.
5. `docs/TEST_PLAN.md` — required tests and commands.
6. `docs/DECISIONS.md` — accepted decisions, unresolved questions and changes.
7. `docs/ASSUMPTIONS_AND_LIMITATIONS.md` — synthetic-data boundaries and known limitations.
8. `prompts/PARALLEL_SESSION_PLAYBOOK.md` — worker ownership and task prompts.

If some files do not exist, create them as part of the lead-only foundation milestone. Do not assume missing content. The implementation plan is the source of truth until a documented decision approved by the lead updates it.

## 3. Product definition

MediRelay Sentinel is a direct-to-dashboard, no-login AI-assisted healthcare medicine supply intelligence demo for a Regional Healthcare Supply Coordinator. The application opens directly to Overview and provides public views over synthetic multi-facility inventory, consumption, batches, suppliers and simulated logistics. It predicts stockouts, identifies expiry risks, calculates redistribution/procurement strategies, simulates disruptions and explains recommendations. No accounts, login, password, user/role tables, JWT, RBAC or protected routes are to be built. All state-changing actions are explicitly labelled simulated and operate only on synthetic demo data. This is not suitable for real hospital operations. Use synthetic data only.

## 4. Model and usage policy

**Default model: the newest Sonnet available in this account (Sonnet 5.5 if listed).** Use it as the main lead and for most implementation.

- Medium effort for clear bounded tasks, routine UI, repository inspection and documentation edits.
- High effort for inventory formulas, FEFO, redistribution, procurement, database state transitions, concurrency, demo-mode safeguards and integration.
- Opus (5.5 if available) is reserved for one targeted escalation or focused independent review of a difficult correctness/security/concurrency issue. Do not run Opus continuously and do not spawn multiple Opus workers.
- Haiku (5.5 if available) is optional for mechanical tasks only: file inventories, link checks, formatting drafts, simple docs cleanup. Never delegate core calculations or security to Haiku.
- Exact model names and availability vary; `/model` is the account-specific source of truth.
- Check `/usage` for subscription/seat quota. Check `/cost` only for API-token billing where supported. Do not confuse API token prices with subscription quota.
- Parallel workers consume additional usage; parallelism saves wall-clock time, not necessarily total quota.
- Use one lead + two workers for one short independent burst after contracts and file ownership are frozen; revert to one lead + one worker when quota is low or work overlaps. Parallelism saves elapsed time, not necessarily total usage.
- After two unsuccessful correction cycles, stop, capture exact failure evidence and escalate only that issue. Do not keep sending vague “try again” prompts.

## 5. Non-negotiable implementation rules

### No-login decision — mandatory
- The app opens directly at `/overview`; no login page or credentials are required.
- Do not implement login, signup, logout, password reset, user profiles, users/roles tables, JWT, RBAC, protected routes, auth context, token storage or bearer-token interceptors.
- Remove any auth code already scaffolded by earlier work. Preserve useful pages and app shell.
- Facility selection is a view filter only, not an identity or permission boundary.
- Transfer/procurement actions are simulated demo actions requiring explicit UI confirmation. Audit them with a static `Demo Operator — simulated` label; never claim a verified identity.
- All mutations must be restricted to synthetic data when `APP_MODE=demo`; disable them otherwise. Never connect this no-login prototype to real inventory, patient data, procurement or dispatch systems.


1. Inspect the repository and preserve existing useful work before editing.
2. Do not build the whole application in one generation or one mega-task.
3. Work milestone by milestone; maintain a working baseline after each milestone.
4. Freeze domain rules, API response shapes, enums and file ownership before parallel implementation.
5. Keep backend business logic authoritative. React displays backend results and must not reimplement stock calculations.
6. LLMs are for intent interpretation and explanation only. They must not calculate authoritative quantities, execute SQL, perform mutations, approve transfers or mutate live inventory.
7. Every forecast/recommendation must include data provenance, `as_of`, method/algorithm version, reason codes, limitations and relevant warnings.
8. No fake production KPIs, invented distances, fabricated model accuracy or unmeasured impact claims.
9. Do not use patient-identifiable or real patient information. All hackathon data must be synthetic.
10. Expired, recalled, quarantined, damaged or blocked batches are not transferable.
11. Medicine matching must respect canonical product/presentation identity; do not infer clinical equivalence.
12. Donor protected stock, existing reservations, recipient requirements, expiry/absorption and transport feasibility must be checked before recommending a transfer.
13. Proposed inbound stock is not confirmed supply. Approved-but-not-dispatched transfers are not guaranteed inbound. Count dispatched/in-transit transfers only according to the documented arrival and status rules.
14. Scenario simulation must operate on an isolated snapshot and never mutate live inventory.
15. Approval must revalidate and reserve stock transactionally to prevent over-allocation.
16. Every consequential state transition must write an audit record.
17. A feature is not complete until its acceptance criteria and relevant tests pass.
18. Never claim tests, builds, audits or commands ran unless they actually ran; include exact command and result.
19. Do not add dependencies without a concrete reason and lead approval. Keep a modular monolith; no microservices, Kafka, Kubernetes or vector database for the initial prototype.
20. Keep the GitHub remote with exactly one branch, `main`. Worker branches are local only and must never be pushed. Final local cleanup should leave only `main`.
21. Keep the complete submitted repository below 10 MB. Exclude node_modules, venvs, build output, coverage, DB dumps, model weights, videos and large 3D assets.
22. Never push, deploy, publish credentials or make irreversible external changes without explicit human approval.

## 6. Immediate corrective task — remove login from the reported M3 work

The project owner reports that scaffolding, frontend/backend foundation, WA-1 forecasting, M2 schema/seed/analytics inputs, M3 read APIs/auth/RBAC, WA-2 expiry and M3 frontend shell/login pages have been started or committed. Verify this against the repository. Preserve the existing work and Git history.

Before any new feature:
1. Keep read APIs, shell, forecasts, expiry and useful pages after review.
2. Remove login/signup/logout pages and routes, auth providers/hooks, protected routes, profile menu, token storage, auth API methods, bearer interceptors, JWT/password packages and auth endpoints.
3. Remove users/roles models/tables and actor foreign keys. If the auth migration is already applied/committed, create a forward migration; do not rewrite committed/applied migration history.
4. Route `/` directly to `/overview`.
5. Add demo-only mutation guard and clearly labelled simulated operator actions.
6. Add tests proving the app loads without credentials and demo writes are disabled outside demo mode.
7. Commit the corrective pass on `main`; do not force-push or rewrite previous commits.

Do not proceed until the no-login correction is verified.

## 7. Required first task — audit and prepare, do not feature-build

Before implementing features:

1. Inspect current directory, repository status, remotes, local/remote branches, worktrees and tracked files.
2. Inspect package manifests, lockfiles, Python version, existing source, tests and scripts.
3. Check whether the GitHub remote is public and currently has only `main` if remote access is configured; do not make changes to the remote.
4. Identify missing/contradictory requirements and any mismatch with `docs/IMPLEMENTATION_PLAN.md`.
5. Create/update the concise project docs: `CLAUDE.md`, `docs/ARCHITECTURE.md`, `docs/DOMAIN_RULES.md`, `docs/API_CONTRACT.md`, `docs/TEST_PLAN.md`, `docs/DECISIONS.md`, `docs/ASSUMPTIONS_AND_LIMITATIONS.md`.
6. Create a `docs/TASK_BOARD.md` listing milestones, owner, status, dependencies, acceptance criteria and blockers.
7. Propose a minimal file ownership map for one lead and one worker.
8. Run only lightweight baseline checks that are supported by the existing repo.
9. Return a concise audit report: current state, risks, decisions frozen, files created, exact commands/results and the next bounded task.

Do not scaffold a large feature before the audit and contract freeze. If the repository is empty, propose the exact initial skeleton and create it only after recording the plan.

## 8. Required execution method

For every task:

1. State the task objective and acceptance criteria.
2. Read only the authoritative docs and source files relevant to the task.
3. List the exact files to change and confirm ownership.
4. Identify domain constraints and failure/edge cases.
5. Write or update focused tests before/alongside implementation.
6. Implement the smallest complete vertical slice.
7. Run the exact tests, type checks, lint and build commands that apply.
8. Inspect the final diff for unrelated changes, placeholders, duplicated calculations and contract drift.
9. Update docs only when the implementation or accepted contract changed.
10. Report files, commands, exit codes, tests, limitations and next dependency.

Do not leave fake TODO stubs presented as complete. If a feature is intentionally deferred, mark it clearly in the UI/README and do not show misleading success data.

## 9. Parallel execution protocol

Use `prompts/PARALLEL_SESSION_PLAYBOOK.md`.

- Do not start worker sessions until shared domain/API contracts and file ownership are frozen.
- Default to one worker concurrently with the lead. Two workers concurrently are allowed only when quota is comfortable and workstreams are independent.
- Use separate Claude Code worktrees if the installed CLI supports them (`claude --help`; documented pattern may be `claude -w <name>`). Do not have agents edit the same working directory concurrently.
- The backend worker owns only its assigned backend service/algorithm/test paths.
- The frontend worker owns only its assigned frontend feature/page/component/test paths.
- Root manifests, lockfiles, migrations, shared schemas, API/domain docs, demo-mode configuration and app bootstraps are lead-owned.
- Workers must not push branches, deploy or edit shared contracts. They must report a contract-change request instead.
- Integrate one worker at a time. Inspect the full diff and rerun tests on `main` after each integration.
- Never push `--all` or worker branches. Remove all temporary worktrees/local branches before final submission.

## 10. Domain correctness gates

### Forecasting
- Use usable inventory, not raw on-hand totals.
- Distinguish missing observations from zero consumption.
- Handle no/zero valid demand by returning null stockout date with a reason.
- Incorporate only qualifying confirmed inbound events on their expected dates.
- Make risk thresholds configurable and return reason codes.
- Report data sufficiency and method/version; do not invent probability/confidence.

### Expiry / FEFO
- Project demand across batches without double-counting.
- Apply FEFO to eligible batches.
- Exclude expired/recalled/quarantined/damaged stock.
- Check recipient absorption before expiry and storage/transport constraints.

### Redistribution
- Canonical medicine/presentation identity must match.
- Donor surplus must preserve protected stock and account for reservations exactly once.
- Recipient gap must account for usable stock and qualifying inbound.
- Transfer quantity is bounded by recipient gap, donor surplus and eligible batch quantity/absorption.
- Rejections must be explainable through reason codes.

### Procurement
- Account for forecast demand over supplier lead time + review period.
- Exclude proposed or unconfirmed inbound from guaranteed supply.
- Avoid double-counting on-hand, reserved and inbound quantities.
- Round to supplier pack/MOQ only when source data exists.

### Workflow and simulation
- Use explicit status state machines.
- Revalidate inside a database transaction before approval/reservation.
- Prevent two approvals from allocating the same batch quantity.
- Simulation is isolated/immutable with respect to live inventory.
- A simulated plan converted to a live proposal must be revalidated.

## 11. UI and visual requirements

Build a professional hospital operations interface, not a generic colourful startup template.

- Overall feel: calm, credible, clinical and operational.
- Use a soft cool-grey/slate main canvas, deep navy/blue-grey navigation, muted clinical blue primary actions and restrained teal accent.
- Avoid a pure-white wall-to-wall page, oversaturated gradients, neon, glassmorphism, excessive rounded pills and decorative animations.
- Use meaningful status colours only: red for critical, amber for warning, teal/green for safe/success, grey for unavailable; always pair colour with text/icon.
- Use a readable sans-serif typeface, strong hierarchy, dense but legible tables, precise numbers, filters, clear section titles and restrained borders/shadows.
- Every data-driven page must have loading, empty, error, stale-data and success states.
- Responsive desktop first, but usable on tablet/mobile.
- Meet WCAG 2.2 AA practices: semantics, keyboard navigation, visible focus, associated labels/errors, contrast, chart alternatives, reduced motion and logical reading order.
- 3D is selective: only Digital Twin/Crisis Lab. Provide equivalent 2D/list interface and WebGL fallback.
- Kenney/Kenny CC0 assets may be used only after verifying the specific pack licence. Maintain one coherent visual style; do not mix cartoon assets with realistic buildings. Prefer lightweight low-poly or procedural buildings, material/light treatment, small textures and minimal GLB assets. Record licence/source in `docs/ASSET_CREDITS.md`.

## 12. Security and data responsibility

- Validate all API requests with Pydantic and frontend forms with typed schemas.
- - Keep secrets server-side and out of Git. `.env.example` contains placeholders only.
- Restrict CORS to intended origins; use safe error responses and request-size limits.
- No arbitrary SQL access or direct DB credentials to the LLM.
- LLM tools must be allowlisted, typed and allowlisted and input-validated.
- The LLM may not approve/dispatch transfers.
- Maintain audit records for approvals, rejections, reservation, dispatch simulation and receipt simulation.
- Do not claim production healthcare compliance or real-world integration.

## 13. Testing and evaluation evidence

The evaluator will inspect the code and repository. Make evidence explicit in code, tests and README for each rubric:

- **Code Quality:** modular structure, typed schemas, thin routers, testable services, consistent names, no duplicate business logic.
- **Security:** explicit no-login demo boundary, synthetic-only data, input validation, secrets policy, read-only LLM tools, concurrency control and audit tests.
- **Efficiency:** pagination, indexes, backend aggregation, bounded LLM calls, lazy 3D loading, no unnecessary infrastructure.
- **Testing:** unit tests for edge cases, API integration tests, end-to-end workflow tests and reproducible commands.
- **Accessibility:** semantic HTML, keyboard operation, labels, focus, contrast, chart summaries and 2D fallback.
- **Problem Statement Alignment:** demonstrated stockout prediction, expiry intelligence, donor/recipient matching, procurement fallback and explainable human-approved actions.

Tests must include at least: zero stock, zero/missing demand, expired batch, recalled/quarantined batch, donor reserve breach, duplicate reservation, late transport, inbound timing, supplier pack size, mutation disabled outside demo mode, concurrent allocation, scenario immutability and missing LLM key.

## 14. Repository and submission rules

- Public GitHub repository.
- Exactly one remote branch: `main`.
- Complete repository below 10 MB.
- No secrets or real patient data.
- `.env.example` present; actual `.env` ignored.
- No node_modules, `.venv`, build outputs, coverage, generated databases, large models/textures/videos or unnecessary binaries.
- README describes chosen vertical/persona, problem, architecture, features, logic, algorithms, assumptions, limitations, local setup and tests.
- Final clean-clone run must work.
- Verify branch count with `git ls-remote --heads origin` and size using Git object/working-tree checks before submission.
- Do not consume a hackathon submission attempt to test the link. Verify the repository and README first.

## 15. Communication format

At the end of every task, report only:

1. Outcome: complete / partial / blocked.
2. Behaviour implemented.
3. Exact files changed.
4. Commands run and exit codes.
5. Tests added and results.
6. Known issues/limitations.
7. Contract or dependency change requests.
8. Recommended next task.

Never report completion without evidence. Do not produce long generic progress updates. If blocked, identify the one specific blocker and the safe default considered.

## 15. Current task to perform — start here

The owner reports that M0 scaffold, M1 full-stack foundation, WA-1 forecasting, M2 schema/seed/analytics inputs, M3 backend read APIs, WA-2 expiry work, M3 frontend shell/pages, gates/docs and a local M3 commit already exist. Some M3 work includes login/auth/RBAC, which is explicitly out of scope.

Do not scaffold again or rebuild completed work. First inspect the repository and map each report to actual source, tests and commits.

Then execute the current no-login correction as a bounded three-session burst, only after freezing ownership:

- **Lead — Sonnet 5.5 High:** own repository audit, remove backend auth/JWT/RBAC/users/roles and auth-only dependencies/schema, preserve read APIs, implement the demo mutation guard, own shared contracts/migrations/integration and release checks.
- **Worker A — Sonnet 5.5 High:** review existing WA-1 forecasting and WA-2 expiry/FEFO services; run/add boundary tests; make minimal fixes only in explicitly assigned engine/test files. Do not rebuild correct code.
- **Worker B — Sonnet 5.5 Medium:** remove frontend login/signup/protected routes/auth context/token/profile controls; route `/` directly to Overview; preserve useful shell/pages; improve the professional healthcare UI using the visual specification; add loading/error/empty states and focused UI tests.

Use separate worktrees only if the installed CLI supports them and the one-branch rule is confirmed to apply to the submitted remote. Workers do not push/deploy. If temporary branches are not allowed, use separate Claude sessions sequentially on `main` with no simultaneous file edits.

After the workers finish, integrate them one at a time. Run the backend and frontend test/build commands on `main`. Verify the no-login acceptance checklist before starting a new feature. Do not report completion without exact command outputs/exit codes.

If only one next action is possible, begin with repository audit, current-progress verification and ownership assignment. Do not make speculative changes before examining the actual project.
