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
