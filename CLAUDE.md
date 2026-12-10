# MediRelay Sentinel — Claude Code Project Rules (v5)

## Source of truth
- Follow the consolidated authoritative `docs/IMPLEMENTATION_PLAN.md` and the current `docs/DOMAIN_RULES.md`, `docs/API_CONTRACT.md`, `docs/ARCHITECTURE.md`, `docs/TEST_PLAN.md`, `docs/TEST_MATRIX.md`, `docs/PROJECT_STATE.md` and `docs/DECISIONS.md`.
- If a required contract file is missing or stale, update it before implementation.
- Do not rebuild work already present. Audit first and preserve useful code.
- Use `docs/PROJECT_STATE.md` and `docs/TEST_MATRIX.md` for current verification status. Every reported result must state its execution date and commit context; historical CI outcomes must not be presented as current passes.

## Product scope — authenticated operational access
- `/` redirects to `/overview`; unauthenticated users are sent to `/login` in both synthetic and live data modes. Health, minimal metadata, signup and login remain public.
- Use opaque server-side sessions in HttpOnly cookies, CSRF validation, role/permission and facility/organization scope checks. Backend authorization is authoritative; frontend route gating is UX only. Do not introduce JWTs or bearer-token authentication.
- Signup requests remain pending until an administrator activates and assigns access. The first administrator is provisioned with `backend/scripts/bootstrap_admin.py` and must change the temporary password.
- Keep `ALLOW_ADMIN_BOOTSTRAP=false` except for the one-time bootstrap command; never leave the opt-in enabled in deployment configuration.
- Administrators manage pending signup, account status, roles and facility memberships through the protected Admin Users page/API. Require a reason for lifecycle actions and preserve audit attribution.
- Synthetic data remains the default; show `DEMO MODE · SYNTHETIC DATA` persistently in synthetic mode and accurately label the configured data mode. Never connect to real hospital systems without an explicitly approved scope change.
- Transfer/procurement approvals remain simulated operator actions, not verified identity authorisations. Mutations only operate when `APP_MODE=demo`.

## Engineering rules
- Python/FastAPI owns all authoritative stock, forecast, expiry, FEFO, redistribution, procurement and simulation calculations.
- React displays typed API data; do not hardcode operational KPIs or duplicate business rules.
- LLM may interpret intent and explain backend results. It must not calculate stock quantities, execute SQL, or create/approve/dispatch transactions.
- Exclude expired, recalled, quarantined and damaged batches from usable/transferable stock.
- Keep the frontend free of runtime code generation (`eval`, `new Function`): the production CSP
  omits `'unsafe-eval'` (D-077). Read client addresses only through `app/api/client_identity.py`.
- Preserve donor protected stock, reservations, inbound status and transport/shelf-life constraints.
- Scenario runs use isolated snapshots and must not mutate the live demo ledger.
- No feature is complete without relevant tests and exact command results.

## Execution
- Work sequentially by default. Audit existing implementation and contracts before changing code or documentation.
- Do not delegate or create parallel work sessions unless the user explicitly authorizes it and separate work can be safely isolated.
- Keep shared schemas, migrations, API contracts, root manifests and integration changes under one owner.
- Never push, deploy, or apply a migration without explicit user authorization.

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
- E2E (from `frontend/`): `npm run build`, then `npm run preview` (serves the build with the enforced
  `vercel.json` CSP) and `npm run test:e2e` against a disposable `_test` database only.
- Submission/size: `bash scripts/verify_submission.sh`; before final submission also `git ls-remote --heads origin`, `git count-objects -vH`.

## Completion standard
A task is complete only when acceptance criteria are met, relevant tests actually ran, the final diff was reviewed, docs were updated if needed, and the report lists exact files and command results. Never claim unrun checks passed. Frozen rule docs: `docs/DOMAIN_RULES.md`, `docs/API_CONTRACT.md`; changes need a `docs/DECISIONS.md` entry.
