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

### 2026-12-07 — Wave 4: backend-worker ∥ frontend-worker (in progress)
- Model(s): lead Opus 5.5 (session model); `backend-worker` and `frontend-worker` Sonnet subagents in isolated worktrees. Claude Code Agent Teams (experimental) is not available in this desktop session, so isolated-worktree subagents were used instead.
- Active sessions: 3 (lead + 2 workers)
- Task IDs: M6 read side (backend-worker); no-login shell, Overview, Stockout Forecasts, Expiry pages (frontend-worker); docs cleanup (lead)
