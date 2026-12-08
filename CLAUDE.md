# MediRelay Sentinel — Claude Code Project Rules (v4)

## Source of truth
- Follow `docs/IMPLEMENTATION_PLAN.md` (v4) and the current `docs/DOMAIN_RULES.md`, `docs/API_CONTRACT.md`, `docs/ARCHITECTURE.md`, `docs/TEST_PLAN.md`, `docs/TEST_MATRIX.md`, `docs/PROJECT_STATE.md` and `docs/DECISIONS.md`.
- If a required contract file is missing/stale, the lead must create/update it before parallel implementation.
- Do not rebuild work already present. Audit first and preserve useful code.
- Use `docs/PROJECT_STATE.md` and `docs/TEST_MATRIX.md` for current verification status. Every reported result must state its execution date and commit context; historical CI outcomes must not be presented as current passes.

## Product scope — no login
- `/` opens directly to `/overview`; no login, signup, logout, password reset, profile, users/roles table, JWT, RBAC, protected route, auth provider or bearer-token interceptor.
- All data is synthetic demo data. Display `DEMO MODE · SYNTHETIC DATA` persistently.
- Transfer/procurement approvals are simulated operator actions, not verified identity authorisations. Mutations only operate when `APP_MODE=demo`; never connect to real hospital data/systems.

## Engineering rules
- Python/FastAPI owns all authoritative stock, forecast, expiry, FEFO, redistribution, procurement and simulation calculations.
- React displays typed API data; do not hardcode operational KPIs or duplicate business rules.
- LLM may interpret intent and explain backend results. It must not calculate stock quantities, execute SQL, or create/approve/dispatch transactions.
- Exclude expired, recalled, quarantined and damaged batches from usable/transferable stock.
- Preserve donor protected stock, reservations, inbound status and transport/shelf-life constraints.
- Scenario runs use isolated snapshots and must not mutate the live demo ledger.
- No feature is complete without relevant tests and exact command results.

## Parallel execution
- Default short burst: one Sonnet lead + two Sonnet workers (backend + frontend) only after contracts/file ownership are frozen.
- Low quota or overlapping files: one lead + one worker or sequential sessions.
- One active owner per file. Lead owns shared schemas, migrations, API contracts, root manifests and integration.
- Workers do not push/deploy. Integrate one worker at a time and test on `main`.
- Sonnet is default. Opus is reserved for one targeted unresolved S0/S1 review; Haiku only for mechanical documentation tasks.

## UI requirements
- Professional hospital operations aesthetic: cool grey/slate canvas, deep navy/blue-grey navigation, muted clinical blue/teal accents, restrained risk colours.
- Not pure-white everywhere, not colourful/playful, no neon, excessive gradients or glassmorphism.
- Clear hierarchy, readable dense tables, meaningful loading/empty/error states, responsive layout and keyboard/focus/contrast accessibility.
- 2D fallback is mandatory for Digital Twin; 3D is selective and lazy-loaded.

## Git/submission
- Public GitHub repository; final remote has only `main`; repository under 10 MB.
- Never push temporary worktree branches. Finalize/clean worktrees and verify remote branch list.
- Never commit `.env`, API keys, `node_modules`, virtualenvs, build outputs, coverage or large model/video assets.
- Use small commits; do not rewrite existing project history or force-push.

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
A task is complete only when acceptance criteria are met, relevant tests actually ran, the final diff was reviewed, docs were updated if needed, and the report lists exact files and command results. Never claim unrun checks passed. Frozen rule docs: `docs/DOMAIN_RULES.md`, `docs/API_CONTRACT.md`; changes need a `docs/DECISIONS.md` entry.
