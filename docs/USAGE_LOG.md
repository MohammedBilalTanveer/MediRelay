# Usage Log

One entry per meaningful parallel wave (see `docs/MODEL_USAGE_PLAYBOOK.md` §10).

```text
Date/time:
Model(s) used:
Effort:
Active sessions:
Task IDs:
Usage before (/usage or /cost):
Usage after:
Files integrated:
Tests run:
Was parallelism worth it? yes/no and why:
Next action:
```

## Entries

### 2026-12-07 — M0 audit and project lock
- Model(s): Opus 5.5 (session model chosen by user; playbook default for lead is Sonnet)
- Active sessions: 1 (lead only, no workers)
- Task IDs: M0
- Usage before/after: not recorded (check `/usage` in the app)
- Files: CLAUDE.md, docs/*, prompts/*, scripts/verify_submission.sh, root config
- Parallelism: none (M0 is lead-only by design)
- Next action: M1 foundation (lead-only)

### 2026-12-07 — M1 full-stack foundation
- Model(s): Opus 5.5 (session model; no workers)
- Active sessions: 1 (lead only)
- Task IDs: M1
- Usage before/after: not recorded
- Files: backend app skeleton (core, db, schemas, api, algorithms enums/types), Alembic baseline, docker-compose, frontend scaffold + system status page, tests, docs
- Tests run: backend pytest (unit + integration on Postgres), ruff, mypy; frontend typecheck, lint, format:check, vitest, build; live smoke test in the preview browser
- Parallelism: none (M1 is lead-only by design)
- Next action: M2 schema + seed (lead) — WA-1 can start in parallel

### 2026-12-07 — Wave 1: lead M2 + Worker A WA-1 (parallel)
- Model(s): lead Opus 5.5 (session model); Worker A Sonnet (subagent, isolated git worktree)
- Active sessions: 2 (lead + 1 worker)
- Task IDs: M2, WA-1
- Usage before/after: not recorded (subagent reported ~124k tokens, 26 tool calls, ~5 min)
- Files integrated: WA-1 `algorithms/{inventory,demand,projection,forecasting}.py` + 4 unit test files (fast-forward 266799c); lead M2 schema, migration, seed, repository, tests
- Tests run: worker reported unit suite 144 passed, ruff, mypy; lead re-ran the unit suite on `main` after the merge (144 passed) and the full M2 gate
- Parallelism worth it? Yes: disjoint files, zero merge conflicts, and the lead used the merged engine to pin seed outcomes in the same milestone
- Next action: M3 auth/RBAC + read APIs + app shell

### 2026-12-07 — Wave 2/3: M3 read APIs, v4 no-login pivot, WA-2, WA-R1, WB-1
- Model(s): lead Opus 5.5 (session model); workers Sonnet (subagents, isolated git worktrees)
- Active sessions: up to 3 (lead + Worker A + Worker B)
- Task IDs: M3, WA-2, v4 no-login correction (D-044), M4 API, WA-R1, WB-1, M5 API
- Usage before/after: not recorded
- Files integrated: WA-2 `algorithms/expiry.py` (cd8dfc6); WA-R1 rounding fix (9492ca0, cherry-picked); WB-1 facilities/inventory pages (e8cc1e3); lead: migration `0003_remove_auth`, forecast/expiry/dashboard APIs, frontend contract types
- Tests run: backend 272 passed + ruff/format/mypy clean on `main` after M5 API (d981ab2)
- Parallelism worth it? Yes for WA-R1/WB-1 (disjoint files). Worker B needed a mid-task redirect when the no-login decision landed.
- Next action: Wave 4 (backend-worker M6 read APIs ∥ frontend-worker no-login shell + Overview/Forecasts/Expiry UI)

### 2026-12-07 — Wave 4: backend-worker ∥ frontend-worker
- Model(s): lead Opus 5.5 (session model); `backend-worker` and `frontend-worker` Sonnet subagents in isolated worktrees. Claude Code Agent Teams (experimental) is not available in this desktop session, so isolated-worktree subagents were used instead.
- Active sessions: 3 (lead + 2 workers)
- Task IDs: M6 read side (backend-worker); no-login shell, Overview, Stockout Forecasts, Expiry pages (frontend-worker); docs cleanup (lead)
- Usage: backend-worker ~260k tokens / 67 tool calls / ~15 min; frontend-worker ~111k tokens / 29 tool calls / ~6 min (subagent reports)
- Files integrated: frontend-worker 10e9f4e → c3d216c (no-login shell, Overview, Stockout Forecasts list/detail, Expiry); backend-worker 3 commits → dbbb0c1, fb37e5a, 120d3be (redistribution + procurement engines and read APIs)
- Lead fixes on integration: removed a forecasts filter not in API_CONTRACT §3.7 (1f2fab4); Overview grid overflow on narrow screens (29c4298); D-047/D-048 recorded
- Tests run on `main` after both merges: backend 339 passed, ruff/format/mypy clean; frontend typecheck, lint, format:check, 47 tests, build all pass; browser smoke test of /, /overview, /forecasts, forecast detail, /expiry against the live API
- Parallelism worth it? Yes: disjoint backend/frontend files, zero merge conflicts; the lead did docs cleanup while workers ran
- Next action: M6 UI (redistribution options + procurement recommendations pages), then M7 simulated approvals with the demo guard

### 2026-12-08 — Upgrade plan U0–U11 (existing website upgrade)
- Model(s): lead Opus 5.5 (session model); Worker A (Overview U2), backend D-058 worker and Worker B (U3–U8) as Sonnet subagents in isolated worktrees, integrated by cherry-pick one at a time.
- Active sessions: up to 3 (lead + 2 workers) at once.
- Usage: Worker B ~172k tokens / 86 tool calls / ~25 min (subagent report). Worker A and the D-058 worker figures were not carried into this log.
- Files integrated: U0–U1 shell/sidebar/shared components (`02b77cd`); U9–U10 (`b5ab5a0`); U2 Overview (`4c2973f`); D-058 API (`ce7d6a6`); U3–U8 pages (`b540f1c`…`4c32161`).
- Lead work on `main`: route-level lazy loading (`4f1a23a`); Procurement 1366 px gate + Crisis Lab 390 px overflow (`8649084`); axe label-in-name and focusable scroll widgets (`0b8b04b`); E2E golden flow + axe (`ef737ae`); D-059 seeded transfer detail crash (`6120a13`); in-shell route error boundary + six-viewport layout spec (`293c757`).
- Tests run on `main`: backend 489 passed, ruff/format/mypy clean; frontend typecheck, lint, format:check, 135 tests, build; Playwright E2E (see `PROJECT_STATE.md`); `verify_submission.sh` all PASS.
- Parallelism worth it? Yes: Worker B's page files were disjoint from the lead's shared components; zero cherry-pick conflicts. Worker B could not open a browser, so layout acceptance was verified by the lead afterwards (it found the Procurement 1366 px gap).
- Next action: user reviews and pushes `main`.
