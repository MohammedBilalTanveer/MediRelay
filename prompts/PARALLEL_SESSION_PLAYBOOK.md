# MediRelay Sentinel — Parallel Session Playbook and Worker Prompts (v4 — accelerated no-login demo)

**Execution goal:** Use Claude Code parallel sessions only where they reduce elapsed time without creating contract drift, duplicated work or unnecessary quota consumption. **Product invariant:** no login, accounts, password, JWT, RBAC or protected routes; all views open directly over synthetic demo data.

**Default:** Sonnet 5.5 (or newest Sonnet in `/model`) for lead and implementation workers. High effort for business logic. Opus only for a targeted escalation/review. See `docs/IMPLEMENTATION_PLAN.md`, Sections 17–18.

---

## 1. Before launching any worker

The lead session must have frozen and committed:

- `docs/DOMAIN_RULES.md`
- `docs/API_CONTRACT.md`
- `docs/ARCHITECTURE.md`
- core enums/status definitions
- API request/response shapes
- file ownership matrix
- task acceptance criteria
- baseline commands and test setup

Do not start implementation workers if these are incomplete. Otherwise each model will infer a different architecture and the integration cost will outweigh the parallel benefit.

## 1A. No-login implementation rules

- App opens directly at `/overview`; no login/signup/logout/password-reset/profile pages.
- Do not build user/roles tables, JWT, password hashing, auth context, protected routes or bearer-token interceptors.
- Remove existing auth scaffolding without rewriting committed Git history. If auth schema migrations were already applied/committed, use a forward migration to remove unused tables/columns.
- Facility dropdowns are data filters only, never an identity boundary.
- Approval/dispatch/receipt controls are labelled simulated and require explicit confirmation. Audit actor is a static `Demo Operator — simulated` label, not a verified person.
- Backend actions are enabled only for synthetic data under `APP_MODE=demo`; no real integrations or hospital data.
- Assistant tools are read-only; user must use UI confirmation for state-changing demo operations.

## 1B. Exact current work allocation — start with this wave

The owner reports M0, M1, M2, WA-1 forecasting, M3 read APIs, WA-2 expiry work, M3 frontend shell/login pages and local M3 gates/docs have already been created. Verify rather than assume these are complete.

Start these three sessions only after the lead has inspected the repository, frozen file ownership and confirmed no same-file edits:

### Lead — Sonnet 5.5, High

Own repository audit, current-status map, backend no-login cleanup, auth/RBAC removal, preservation of read APIs, demo-mode mutation guard, shared API/domain contracts, migrations, integration and main-branch release checks.

### Worker A — Sonnet 5.5, High

Review existing WA-1 forecasting and WA-2 expiry/FEFO implementations; do not rewrite them if correct. Inspect exact service/test files, add missing edge-case tests, patch only owned engine/test modules and return test evidence. No frontend, shared schema, migrations, auth code, API routers or root dependency edits.

### Worker B — Sonnet 5.5, Medium

Remove frontend login/signup/protected routes/auth context/token handling/profile menu. Route `/` directly to Overview. Preserve useful existing shell/pages and improve the UI to a professional hospital operations style: cool grey/slate canvas, deep navy-blue sidebar, restrained clinical blue/teal accents, muted risk statuses, clear typography, crisp tables, strong loading/error/empty states, responsive layout and WCAG-oriented keyboard/focus/contrast practices. No backend, shared DTO, root lockfile or database edits.

### Integration order

1. Lead first integrates Worker A's forecasting/FEFO changes and reruns backend tests.
2. Lead then integrates Worker B's no-login/UI changes and reruns typecheck, lint, unit tests, build and browser smoke test.
3. Verify there are no auth/JWT/RBAC/users/roles artifacts in active paths or schema.
4. Confirm the demo dashboard and all read pages load without credentials.
5. Only then open the next parallel wave.

## 2. How many sessions should be active? — default to a short 3-session burst

| Usage situation | Active sessions | Approach |
|---|---:|---|
| Very limited quota | 1 | One Sonnet session; sequential vertical slices |
| **Recommended first sprint (if one short burst is affordable)** | **3** | **Sonnet lead + backend-review worker + frontend no-login/UI worker** |
| Low remaining quota / overlapping work | 2 | Sonnet lead + one Sonnet worker; alternate workstreams |
| Avoid | 4+ | Too much duplicated context and integration overhead for this hackathon |

Parallel sessions share the same subscription quota or API account spend. They save wall-clock time, not necessarily total tokens. Check `/usage` before and after a wave.

## 3. Git worktree setup without violating one-remote-branch rule

Check CLI capabilities first:

```bash
claude --help
```

Current Claude Code guidance documents `claude --worktree <name>` (some installed versions also support `-w`). Confirm the exact syntax with `claude --help`.

From the repo root:

```bash
claude --worktree backend-review
# In another terminal, only for the same bounded wave:
claude --worktree frontend-no-login-ui
```

Rules:
- The lead creates and commits contracts to `main` before worktrees are created.
- Each worker uses a separate worktree; never have agents concurrently edit one shared checkout.
- Workers do not push. They commit locally and return the commit hash.
- The lead reviews and integrates one worker at a time.
- Worker branches remain local and temporary. Never push worker branches or `git push --all`.
- Remove worker worktrees/branches after integration.
- Final remote must have exactly one branch: `main`; final local checkout should also be cleaned to only `main`.
- If organisers interpret the one-branch rule as “no local temporary branches at any point,” do not use worktrees; run sessions sequentially in the single main checkout.
- Do not copy `.env`, API keys, real data, DB dumps or huge node_modules into worktrees. Workers should use synthetic test configuration and `.env.example`.

After each worker completes:

```bash
git status --short
git worktree list
git branch --list
```

Review the exact diff before integration. After the final cleanup:

```bash
git worktree list
git branch --list
git branch -r
git ls-remote --heads origin
```

Expected remote: only `refs/heads/main`.

## 4. File ownership map

| Owner | Allowed paths | Forbidden / lead-owned paths |
|---|---|---|
| Lead | `CLAUDE.md`, `docs/**`, root manifests/lockfiles, shared schemas/types, migrations, demo-mode config/guard, app bootstrap, integration/release scripts | Do not casually overwrite worker-owned code |
| Worker A — backend | Exact assigned `backend/app/services/**`, `backend/app/algorithms/**`, matching `backend/tests/unit/**` | `frontend/**`, shared contracts, migrations, root manifests, auth/core, unrelated routers |
| Worker B — frontend | Exact assigned `frontend/src/features/**`, pages/components, frontend tests | `backend/**`, API contract, root package/lockfile, shared types unless explicitly assigned |
| Worker C — simulation/3D, later wave | `frontend/src/features/digital-twin/**` and assigned simulator view components only | Backend simulation logic, shared network DTO, root dependencies, unrelated pages |
| Reviewer — read-only | Read source, inspect diffs and tests; produce review report | No production edits. Test-only changes require explicit assignment |

One file, one owner at a time. A worker must stop and request lead approval if it needs to change a shared file.

---

## 4A. Ready-to-paste prompt — Worker A: review WA-1 forecasting and WA-2 expiry/FEFO

```text
You are Worker A for MediRelay Sentinel. This is an EXISTING-CODE REVIEW AND MINIMAL-FIX task, not a greenfield rewrite.

AUTHORITATIVE SOURCE:
- docs/IMPLEMENTATION_PLAN.md sections 3, 6.2–6.3, 7.1, 7.2 and 7.3
- docs/DOMAIN_RULES.md and docs/TEST_PLAN.md if present
- existing forecast and expiry service modules and their tests

REPORTED STATUS:
- WA-1 forecasting engine has already been implemented.
- WA-2 expiry engine has been implemented in a parallel session and is awaiting review/merge.
Verify this against the repository. Do not assume the report proves correctness.

TASK A — FORECAST REVIEW:
1. Locate the existing forecast implementation and tests.
2. Map code to the documented formula, inputs and assumptions.
3. Check zero demand, missing/incomplete history, confirmed inbound timing, proposed inbound exclusion, negative/invalid quantities, frozen as-of date and risk threshold boundaries.
4. Check that data-quality/confidence is not invented or misrepresented as model accuracy.
5. Add only missing tests and make the smallest necessary fixes.

TASK B — EXPIRY / FEFO REVIEW:
1. Locate the existing expiry/FEFO implementation and worker handoff/commit.
2. Inspect batch eligibility and FEFO ordering.
3. Verify demand is allocated across batches once and is not double-counted.
4. Verify expired, recalled, quarantined, damaged or blocked batches are excluded.
5. Verify residual quantity at expiry is calculated using projected consumption and date boundaries.
6. Add missing tests and make the smallest necessary fixes.

OWNERSHIP:
Allowed: existing forecasting/expiry service files and their directly corresponding unit tests only. First report the exact paths you intend to touch. If actual paths are unclear, ask the lead before editing.
Forbidden: frontend/**, shared schemas/DTOs, database migrations, auth/RBAC cleanup, API routers, root dependency manifests/lockfiles, app bootstrap and unrelated services.

NON-GOALS:
- Do not rebuild either engine if it already passes.
- Do not add ML packages or OR-Tools.
- Do not change the API/domain contract.
- Do not hardcode demo dates or magic values without existing configuration.
- Do not touch login/auth files; the lead owns backend cleanup.

VERIFICATION:
- Run the narrow tests first, then the relevant backend test suite.
- Report exact commands, exit codes and test counts.
- Identify any remaining S0/S1/S2/S3 issue.
- Do not claim accuracy unless a backtest was actually run.

HANDOFF:
Return exact changed files, formula/logic checked, edge cases tested, commands/results, known limitations, contract change requests (normally none), local commit hash and confirmation that nothing was pushed/deployed.
```

## 4B. Ready-to-paste prompt — Worker B: no-login cleanup and professional healthcare UI

```text
You are Worker B for MediRelay Sentinel. Your task is frontend-only: remove all login experiences and improve the existing application shell/pages. Preserve useful completed work; do not rebuild the frontend from scratch.

AUTHORITATIVE SOURCE:
- docs/IMPLEMENTATION_PLAN.md sections 10 and 13
- docs/API_CONTRACT.md and existing TypeScript API types
- existing frontend routes, shell, components, design tokens and page files

REPORTED STATUS:
M3 frontend shell and pages exist, including login pages. Verify exact paths first.

TASK 1 — REMOVE LOGIN COMPLETELY:
- Remove login/signup/logout/password-reset screens and links.
- Remove auth context/providers/hooks, protected route wrappers, token storage, auth client methods, bearer-token interceptors and profile/avatar/account controls.
- Route `/` directly to `/overview` (or render Overview at `/`).
- Keep all demo pages accessible without credentials.
- Do not add role switching, user selector or pretend authentication.

TASK 2 — PROFESSIONAL HOSPITAL UI:
Design direction: credible hospital/regional supply operations platform. Not a generic template, not completely white, not colourful/playful, not neon, not glassmorphic.
- Canvas: cool grey/slate such as #EEF2F4.
- Surfaces: restrained off-white/grey such as #F8FAFB and #E5ECEF.
- Sidebar: deep blue-grey/navy such as #172B3A with a restrained active state.
- Primary action: muted clinical blue such as #2D6B86.
- Secondary accent: muted teal such as #397D7A.
- Critical/warning/success: restrained red/amber/green, always with text and/or icon.
- Typography: Inter or existing readable system font; hierarchy must be consistent.
- Components: clear aligned tables, compact filters, subtle borders, restrained shadows, 8–10px card radius, consistent spacing.
- Header: page title, network/date filters if already available, persistent `DEMO MODE · SYNTHETIC DATA` label. No user avatar/profile/login controls.

FUNCTIONAL REQUIREMENTS:
- Preserve existing useful pages and current API client/types.
- No invented endpoints or production-looking hardcoded KPIs.
- Every API-backed page supports loading, error, empty and success states.
- Make filters work through API query params where endpoints exist.
- Add clear units/date formats and status text; do not use colour alone.
- Responsive layout and keyboard navigation.
- Visible focus states, labelled controls, accessible icon buttons, chart summaries/table alternatives.
- Keep 2D operational pages conventional and fast. Do not add 3D in this task.

OWNERSHIP:
Allowed: exact frontend route/shell/theme/page/component files and corresponding frontend tests. First report the exact paths you intend to touch.
Forbidden: backend/**, shared domain/API contracts, database schema/migrations, root package.json/lockfile, worker A service/test files.
If a new package is required, send a dependency request to the lead; do not edit root dependency files.

TESTS:
- App opens from `/` directly to Overview without credentials.
- Search code/routes for login, signup, protected route, auth provider and token handling; report remaining occurrences and explain any legitimate references.
- Run frontend lint/typecheck/tests/build.
- If Playwright is present, add/run a browser smoke test for direct entry and navigation without login.

HANDOFF:
Exact files changed, route behaviour, design changes, accessibility checks, tests and exit codes, remaining issues and local commit hash. Confirm no backend files, shared contract files, package manifests or remote pushes were touched.
```

## 5. Worker A — Backend domain engines (Sonnet 5.5, High)

```text
You are Worker A for MediRelay Sentinel. Your task is limited to implementing the backend domain services named in the task ticket. You are not the project architect or integrator.

READ ONLY THESE AUTHORITATIVE SOURCES FIRST:
- docs/IMPLEMENTATION_PLAN.md sections 3, 6, 7 and 8 as relevant to your assigned engine
- docs/DOMAIN_RULES.md
- docs/API_CONTRACT.md only if your task includes an assigned router
- docs/TEST_PLAN.md
- the specific existing model/schema/repository/service files imported by your assigned module

TASK:
[Insert one engine only: forecasting OR expiry/FEFO OR redistribution OR procurement OR simulation]

OBJECTIVE:
Implement the smallest complete, deterministic and independently testable service that matches the frozen domain rules. Do not implement several engines in one task unless the lead explicitly assigns them together.

FILE OWNERSHIP:
Allowed:
- [Exact assigned service/algorithm files]
- [Exact assigned backend unit test files]
Forbidden:
- frontend/**
- docs/API_CONTRACT.md and docs/DOMAIN_RULES.md
- migrations/**, shared models/schemas, root requirements/lockfiles
- demo-mode/config/core files
- any other worker-owned service

IMPLEMENTATION RULES:
1. Inspect the existing module and follow its conventions. Do not create duplicate services or a second source of truth.
2. Use pure functions where practical. Inject as-of date, thresholds and policy settings; do not scatter calls to the system clock.
3. Use integer quantities for medicine units. Validate non-negative quantities and canonical medicine/presentation matching.
4. Treat missing history differently from zero consumption.
5. Return structured results with method/version, input values, warnings and machine-readable reason codes where applicable.
6. Enforce batch status, expiry, reservations, donor protected stock, transport and receipt/absorption constraints relevant to the assigned engine.
7. Do not use an LLM or arbitrary SQL to perform business calculations.
8. Do not hardcode synthetic dashboard results in the service.
9. Do not add dependencies or edit shared schema; submit a change request if needed.
10. Do not alter API contracts unilaterally.

REQUIRED EDGE CASES:
- zero on-hand/usable stock;
- missing and zero demand history;
- expired/recalled/quarantined/damaged batch;
- insufficient donor surplus;
- reserve breach;
- reservations/committed quantities;
- late transport;
- duplicate or missing inbound events;
- no feasible donor;
- fixed as-of date for deterministic tests.

TEST REQUIREMENTS:
- Add unit tests for normal, boundary and invalid cases.
- Include regression tests for every bug found.
- Run the smallest relevant test file, then the relevant service test folder.
- Report exact commands, output summary and exit code. Do not say “passed” if command did not run.

DO NOT:
- push any branch;
- deploy anything;
- edit unrelated files;
- silently change a formula or enum;
- claim unimplemented functionality is complete.

FINAL REPORT:
Task status; behaviour delivered; exact files; tests/commands and exit codes; domain assumptions; known limitations; shared-contract/dependency change requests; local commit hash; confirmation no push occurred.
```

---

## 6. Worker B — React professional hospital UI (Sonnet 5.5, Medium; High for complex interactions)

```text
You are Worker B for MediRelay Sentinel. Implement only the assigned React frontend scope using frozen API contracts. Your goal is a polished, professional hospital operations interface, not a generic dashboard mockup.

READ FIRST:
- docs/IMPLEMENTATION_PLAN.md sections 10 and 11 only for the assigned page
- docs/API_CONTRACT.md
- docs/ARCHITECTURE.md frontend section
- the existing frontend app shell, design tokens, API client, shared components and TypeScript API types

TASK:
[Insert exact pages/components to implement]

OWNERSHIP:
Allowed:
- [Exact frontend/src paths]
- [Exact corresponding component test paths]
Forbidden:
- backend/**
- docs/DOMAIN_RULES.md or docs/API_CONTRACT.md
- root package manifest or lockfile
- demo-mode guardrails or shared DTOs unless explicitly assigned
- other frontend feature owned by another worker

VISUAL DIRECTION:
- Calm, credible healthcare operations UI.
- Soft cool-grey/slate content canvas, deep navy/blue-grey sidebar, muted clinical blue primary action, restrained teal accent.
- Not wall-to-wall pure white; no neon, saturated gradients, glassmorphism or excessive decorative rounding.
- Red/amber/green status colors only when meaningful and always paired with text/icon.
- Readable typography, clear hierarchy, dense but legible data tables, restrained borders/shadows.
- Consistent spacing, alignment, number formatting and date formatting.
- Build desktop-first but responsive layouts.

FUNCTIONAL REQUIREMENTS:
1. Use React + TypeScript and existing project conventions.
2. Use TanStack Query for server state and the existing typed API client.
3. Match API_CONTRACT.md exactly. Do not invent endpoints, field names or response values.
4. Keep authoritative inventory, stockout, expiry, transfer and procurement calculations on the backend.
5. Do not hardcode live-looking KPIs, stock, risk scores or transfer results.
6. If an endpoint is not integrated yet, keep fixtures isolated under tests/story fixtures and label any development-only mock clearly. Do not ship fake data as live.
7. Every data page must support loading, empty, error, stale-data and success states.
8. Filters must change query parameters and displayed results.
9. Every KPI/alert must navigate to meaningful filtered details.
10. Confirmation is required for consequential approve/reject actions; backend remains authoritative for demo-mode validation, domain constraints and transaction safety; no identity-based permission is claimed.
11. Use semantic HTML, labels, keyboard navigation, visible focus and accessible status text.
12. Charts require accessible summaries or tabular alternatives.
13. No icon-only button without an accessible name.
14. Do not add packages or modify lockfiles; send dependency request to lead.
15. Add tests for critical page interactions.

ACCEPTANCE:
- UI displays API contract fields with correct status/units.
- No duplicated business calculations in components.
- All data states are handled.
- Key workflows can be operated with keyboard.
- UI remains readable at required breakpoints.
- Tests and relevant typecheck pass.

GIT:
No push, no deployment, no shared-contract edits. Commit only assigned work in your worktree.

FINAL REPORT:
Pages/components; exact files; endpoints/types consumed; accessibility decisions; test commands/results; known gaps; local commit hash; confirmation no push occurred.
```

---

## 7. Worker C — Crisis Lab and Digital Twin UI (later wave only; Sonnet 5.5, Medium)

Do not start this worker until the backend scenario/network DTOs are frozen and P0 is accepted.

```text
You are Worker C for MediRelay Sentinel. Build the visualisation layer for the existing backend network and simulation contracts. Do not invent simulation logic.

READ:
- docs/IMPLEMENTATION_PLAN.md sections 10, 11 and 7.8
- docs/API_CONTRACT.md network and simulation endpoints
- docs/DOMAIN_RULES.md scenario isolation rules
- existing frontend API client and design system

TASK:
Implement only the Digital Twin / Crisis Lab frontend presentation using the frozen DTOs.

ALLOWED FILES:
- frontend/src/features/digital-twin/**
- explicitly assigned simulator presentation components and tests

FORBIDDEN:
- backend/**
- shared network/scenario DTOs
- root dependency files
- unrelated dashboard pages

REQUIREMENTS:
1. Implement the 2D fallback/list representation first.
2. Add Three.js + React Three Fiber only if already approved and version-compatible with the installed React major.
3. Use lightweight procedural facility geometry and only a few verified Kenney/Kenny CC0 assets where appropriate.
4. Do not assume every asset pack hosted online is CC0; verify the exact pack licence and record it.
5. Do not commit large GLB/GLTF bundles, high-resolution textures, videos or full packs. Observe the <10 MB repository constraint.
6. Visual style: restrained isometric/semi-realistic low-poly, coherent material/scale/lighting, not childish/cartoonish, no neon overload.
7. Facility status, route and transfer values must come from API data.
8. Do not calculate transport time or optimiser results in the browser.
9. 3D is lazy-loaded and must fail gracefully when WebGL is unavailable.
10. Respect reduced-motion preference and provide keyboard/list selection equivalent.
11. Scenario result must be clearly labelled simulated and must not mutate live inventory.

TESTS:
Test 2D fallback, selected facility, route selection, loading/error states, no WebGL and scenario comparison display.

No shared contract changes, no root dependency edits, no push/deploy. Return exact files and test evidence.
```

---

## 8. QA reviewer — read-only independent review (Sonnet; Haiku only for trivial checks)

```text
You are an independent, read-only reviewer. You did not implement the feature and must compare only the changed files against the supplied task/spec.

SCOPE:
[Exact changed files and relevant spec sections]

DO NOT EDIT CODE. DO NOT EXPAND SCOPE. Skip style preferences unless they affect usability or maintainability.

Check only evidence-backed issues:
- missing requirement or acceptance criterion;
- incorrect calculation or boundary case;
- security/demo-mode boundary bypass;
- data-integrity or concurrency defect;
- mock/hardcoded data shown as live;
- missing test for stated behaviour;
- accessibility blocker;
- unnecessary dependency/performance issue.

For each finding return:
- severity P0/P1/P2/P3;
- exact file/function/line;
- evidence/reproduction;
- expected vs actual behaviour;
- smallest fix;
- regression test.

Do not praise generically. Do not invent hypothetical defects unsupported by code. Return at most the 10 most relevant findings and a brief verdict for each evaluation criterion.
```

---

## 9. Lead integration prompt

```text
Integrate this worker handoff only: [TASK ID / WORKER / COMMIT].

Before integration:
1. Check current branch is main and working tree state is understood.
2. Inspect worker commit, full diff, changed paths and dependency changes.
3. Verify no forbidden files/shared contracts were changed.
4. Compare implementation with the exact acceptance criteria and domain rules.

Integrate one worker at a time. Resolve conflicts against frozen contracts. Then run:
- relevant unit tests;
- affected API/integration tests;
- frontend typecheck/lint/tests if affected;
- build if affected;
- full critical workflow test when a vertical slice is complete.

Do not trust worker claims; inspect command output. Do not push. Commit integration to main only after checks pass. If checks fail, report exact failure and do not integrate the next worker until resolved.
```

---

## 10. Opus escalation prompt (use only when necessary)

Use one targeted Opus review only when Sonnet has had a precise task, relevant source, failing test/evidence and one correction attempt but a high-risk issue remains unresolved.

```text
You are a specialist reviewer for one unresolved high-risk MediRelay issue. Do not redesign the entire application.

ISSUE:
[Describe exact invariant and observed failure]

AUTHORITATIVE RULES:
[Paste exact relevant rules from docs/DOMAIN_RULES.md]

FILES:
[Exact file paths]

TEST / FAILURE EVIDENCE:
[Exact failing test, traceback or output]

TASK:
Diagnose the smallest correct fix. Identify whether the issue is a specification ambiguity, incorrect implementation, test defect or concurrency/data-model limitation. Do not edit unrelated code. Do not add dependencies unless strictly required.

Return:
1. Root cause with code evidence.
2. Correct invariant/formula/state transition.
3. Smallest proposed patch.
4. Regression test cases.
5. Risks and migration implications.
6. Whether the existing contract must change.

Do not claim tests passed. The lead will implement/verify the fix.
```

---

## 10A. Model, effort and severity rules

- Main lead: newest Sonnet available (Sonnet 5.5 if listed), Medium normally and High for schema/domain/integration/no-login boundary.
- Worker A backend algorithms: Sonnet High.
- Worker B frontend/UI: Sonnet Medium; High only for complex interactions or integration defects.
- Worker C 3D/Crisis Lab (later, after DTO freeze): Sonnet Medium.
- QA reviewer: fresh Sonnet Medium/High, read-only.
- Haiku: optional low-risk mechanical documentation/link checks only.
- Opus: one targeted High-effort review only for unresolved S0/S1 algorithm, security, data integrity or concurrency defects after one precise correction cycle. Do not assign Opus to every worker.

Severity levels: S0 blocker (stop merge/release), S1 critical (must fix before milestone acceptance), S2 major (must fix before feature completion), S3 minor (polish). Product priority P0/P1/P2 and model effort Low/Medium/High are separate labels.

## 11. Standard worker task ticket

Use for any additional task:

```text
TASK ID:
OWNER:
MODEL / EFFORT:
OBJECTIVE:
WHY INDEPENDENT:
AUTHORITATIVE DOCS / EXACT SECTIONS:
ALLOWED FILES:
FORBIDDEN FILES:
FROZEN CONTRACTS:
REQUIRED BEHAVIOUR:
NON-GOALS:
DOMAIN EDGE CASES:
TESTS TO ADD:
COMMANDS TO RUN:
ACCEPTANCE CRITERIA:
DEPENDENCY / CONTRACT CHANGE REQUEST PROCESS:
NO-PUSH / NO-DEPLOY RULE:
FINAL REPORT FORMAT:
```

---

## 12. Usage-control checklist before every parallel wave

- [ ] `/model` confirms the intended model.
- [ ] `/effort` is no higher than the task needs.
- [ ] `/usage` recorded before the wave (subscription), or `/cost` noted (API billing).
- [ ] The lead has frozen required contracts and exact file ownership.
- [ ] Each worker task is independent and has measurable acceptance criteria.
- [ ] Workers will not read the entire repository unnecessarily.
- [ ] No worker needs a real API key or production data.
- [ ] No worker can push or deploy.
- [ ] Only one or two implementation workers are active.
- [ ] Integration owner and integration window are clear.
- [ ] Stop the worker when the task report is complete.

**Default rule:** if a task cannot be isolated cleanly, do it sequentially in the lead session rather than creating a costly/conflicting parallel worker.
