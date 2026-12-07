# MediRelay Sentinel — Claude Code Project Rules

## Source of truth (read only the sections relevant to the task)
- Specification: `docs/IMPLEMENTATION_PLAN.md`
- Frozen domain rules, formulas, enums, reason codes: `docs/DOMAIN_RULES.md` (rule IDs like `Q4`, `R2`)
- Frozen API shapes: `docs/API_CONTRACT.md`
- Module boundaries + data model: `docs/ARCHITECTURE.md`
- Test commands + edge-case matrix: `docs/TEST_PLAN.md`
- Accepted decisions / open questions: `docs/DECISIONS.md`
- Seed scenarios: `docs/SEED_DATA_SPEC.md` · Milestones, tickets, ownership: `docs/TASK_BOARD.md`
- Limitations: `docs/ASSUMPTIONS_AND_LIMITATIONS.md` · Worker prompts: `prompts/PARALLEL_SESSION_PLAYBOOK.md`

## Model and usage
- Default to the newest available Sonnet. Medium effort for bounded work; High for domain logic, migrations, security, concurrency, integration.
- Opus only for one targeted unresolved high-risk review. Default to lead + one worker. Log parallel waves in `docs/USAGE_LOG.md`.

## Non-negotiable rules
- Backend owns all authoritative stock, forecast, expiry, transfer and procurement calculations. Algorithms in `backend/app/algorithms/` are pure (no DB, no IO, no clock).
- LLM is never the source of truth, never executes SQL, never approves/mutates inventory.
- Synthetic data only; no patient data. Scenario runs never mutate live inventory.
- Every recommendation carries evidence, reason codes and limitations (DOMAIN_RULES §17).
- Never sum units across different medicines. Never call `date.today()` in services — use the injected Clock.
- Do not invent metrics, routes, model accuracy or completed tests.
- No secrets in Git; `.env.example` only. No new dependencies or contract changes without a `docs/DECISIONS.md` entry.
- Workers edit only assigned files, never push, and report exact commands + exit codes.
- Remote GitHub repo must end with exactly one branch: `main`. Repo must stay below 10 MB.

## Commands
- Before work: `git status --short`, `git branch --list`, `git worktree list`.
- Database: `docker compose up -d db` (host port 5433; Docker Desktop must be running).
- Backend (from `backend/`, Windows venv path):
  - `.venv/Scripts/python -m pytest tests/unit -q` · `.venv/Scripts/python -m pytest -q`
  - `.venv/Scripts/python -m ruff check .` · `.venv/Scripts/python -m ruff format --check .` · `.venv/Scripts/python -m mypy app`
  - `.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000`
- Frontend (from `frontend/`): `npm run typecheck` · `npm run lint` · `npm run test` · `npm run build`
- Submission/size: `bash scripts/verify_submission.sh`; before final submission also `git ls-remote --heads origin`, `git count-objects -vH`.

## Completion standard
A task is complete only when acceptance criteria are met, relevant tests actually ran, the final diff was reviewed, docs were updated if needed, and the report lists exact files and command results. Never claim unrun checks passed.
