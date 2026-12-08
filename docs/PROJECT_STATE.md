# MediRelay Sentinel — Verified Project State

Maintained by the lead. "Verified" means the command or check below actually ran on `main`;
anything else is marked as not done. Business date for all demo data: 2026-12-07 (fixed).

_Last updated: 2026-12-08, after the visual refinement, the three-region seed (D-060) and hosting files (D-061)._

## Evidence on `main`

| Check | Command (from) | Result |
|---|---|---|
| Backend tests | `.venv/Scripts/python -m pytest -q` (`backend/`) | 493 passed (11 min 42 s; real PostgreSQL 17; 15-facility seed) |
| Backend lint / format / types | `ruff check .` · `ruff format --check .` · `mypy app` | All checks passed · 137 files formatted · no issues in 98 source files |
| Frontend types / lint / format | `npm run typecheck` · `npm run lint` · `npm run format:check` (`frontend/`) | clean |
| Frontend unit/component tests | `npx vitest run` | 18 files, 137 tests passed |
| Frontend build | `npm run build` | succeeds; initial JS 870 kB (was 1,064 kB before route splitting); three.js only in the lazy Digital Twin chunk |
| E2E + axe + layout | `npm run test:e2e` (Playwright, Microsoft Edge) | 26 passed in 12.9 min on the 15-facility seed: golden flow, Crisis Lab run, Copilot question; axe WCAG 2.1 A/AA on 17 pages (no serious/critical); no page-level horizontal overflow on 24 routes at 6 viewports |
| Repository checks | `bash scripts/verify_submission.sh` | 2.28 MB tracked (< 10 MB), no file > 500 KB, no forbidden paths, no secret patterns, local and remote heads `main` only |
| Browser checks | built-in browser against the live API | Overview filters/KPIs/trend, Procurement Breakdown drawer, Inventory left drawer, Approvals tabs, Digital Twin 3D canvas, seeded transfer detail, lazy route navigation |

## Feature status

| Area | Status | Evidence / notes |
|---|---|---|
| No-login boundary (D-044) | Verified | no auth routes; demo guard → 403 `DEMO_ACTIONS_DISABLED` in readonly mode |
| Schema, migrations, deterministic seed | Verified | seed reconciles ledger and reservations (`test_seed_scenarios.py`) |
| Stockout forecast, expiry/FEFO, dashboard (+ D-058 window KPIs, consumption trend) | Verified | unit + integration tests; Overview shows live D-058 data |
| Redistribution options, strategy comparison, procurement recommendations | Verified | engine + API tests; Procurement fits 1366 px with both actions visible |
| Transfer + procurement workflow, reservations, audit, demo reset | Verified | integration tests incl. PostgreSQL concurrency (`test_workflow_concurrency.py`); E2E golden flow |
| Anomalies, forecast backtest, resource equity | Verified | API + page tests; axe clean |
| Digital Twin (3D, lazy) + 2D fallback + accessible table | Verified | page tests incl. no-WebGL fallback; 3D canvas renders in Edge |
| Crisis Simulation Lab (isolated snapshots) | Verified | `test_api_simulations.py` fingerprints the live ledger before/after every event type; E2E scenario run |
| AI Copilot (read-only tools, rule-based fallback, honest labels) | Verified | `test_assistant.py`; E2E question answered |
| Upgrade plan U0–U11 | Done | completed 2026-12-08; the process boards were removed in the cleanup (still in git history) |
| Seeded transfer evidence (D-059) | Fixed | detail page crashed for seeded transfers; now shows the provenance note |

## Known limits (not done)
- Filters the API does not support (Procurement search/supplier/region; Forecast/Expiry category,
  data-quality) and FEFO position in the Inventory drawer need contract changes.
- E2E does not cover batch recall or ledger quantities; those are covered by integration tests.
- No separate security review was run in this phase.

## Operational notes
- Docker Desktop must be running for PostgreSQL (host port 5433).
- `npm run test:e2e` mutates and resets the demo database through the demo-reset API.
- The remote (`origin`, GitHub) has only `main`; pushing is done by the user.
