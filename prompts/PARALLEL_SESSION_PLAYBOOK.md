# MediRelay Sentinel — Parallel Session Playbook and Worker Prompts (v2)

**Execution goal:** Use Claude Code parallel sessions only where they reduce elapsed time without creating contract drift, duplicated work or unnecessary quota consumption.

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

## 2. How many sessions should be active?

| Usage situation | Active sessions | Approach |
|---|---:|---|
| Very limited quota | 1 | One Sonnet session; sequential vertical slices |
| Limited quota (recommended) | 2 | Sonnet lead + one Sonnet worker |
| Comfortable quota | 3 | Sonnet lead + backend worker + frontend worker for one bounded wave |
| Avoid | 4+ | Too much duplicated context and integration overhead for this hackathon |

Parallel sessions share the same subscription quota or API account spend. They save wall-clock time, not necessarily total tokens. Check `/usage` before and after a wave.

## 3. Git worktree setup without violating one-remote-branch rule

Check CLI capabilities first:

```bash
claude --help
```

Current Claude Code docs show `claude -w <worktree-name>` for a worktree session. Use the syntax available in the installed version.

From the repo root:

```bash
claude -w backend-core
# In another terminal, only if usage permits:
claude -w frontend-core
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
| Lead | `CLAUDE.md`, `docs/**`, root manifests/lockfiles, shared schemas/types, migrations, auth/core permissions, app bootstrap, integration/release scripts | Do not casually overwrite worker-owned code |
| Worker A — backend | Exact assigned `backend/app/services/**`, `backend/app/algorithms/**`, matching `backend/tests/unit/**` | `frontend/**`, shared contracts, migrations, root manifests, auth/core, unrelated routers |
| Worker B — frontend | Exact assigned `frontend/src/features/**`, pages/components, frontend tests | `backend/**`, API contract, root package/lockfile, shared types unless explicitly assigned |
| Worker C — simulation/3D, later wave | `frontend/src/features/digital-twin/**` and assigned simulator view components only | Backend simulation logic, shared network DTO, root dependencies, unrelated pages |
| Reviewer — read-only | Read source, inspect diffs and tests; produce review report | No production edits. Test-only changes require explicit assignment |

One file, one owner at a time. A worker must stop and request lead approval if it needs to change a shared file.

---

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
- auth/security/core files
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
- authentication enforcement or shared DTOs unless explicitly assigned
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
10. Confirmation is required for consequential approve/reject actions; backend remains authoritative for permission and validation.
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
- security/permission bypass;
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
