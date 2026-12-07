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
