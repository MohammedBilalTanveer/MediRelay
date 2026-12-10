# MediRelay Sentinel — Verified Project State

This file records executed checks, not inferred capability. Every result names its date and
commit. The synthetic seed is anchored to `APP_BUSINESS_DATE` 2026-12-07.

## Latest pushed and verified state (2026-12-10)

`main` at `a3c3e9f` carries D-075 to D-087. Hosted
[CI run 48530791374](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48530791374)
(push, 2026-12-10 UTC) passed every applicable job:

| Hosted job | Result |
|---|---|
| Backend checks (OpenAPI freshness, Ruff, Mypy, tests with coverage) | Passed in 5 min 46 s |
| Frontend checks | Passed in 1 min 17 s |
| Playwright workflows and accessibility | Passed in 10 min 42 s |
| Dependency and secret scans (pip-audit, npm audit, env-file check, Gitleaks) | Passed in 42 s |
| Pull-request dependency review | Skipped: it runs only on pull requests |

Local run at `86933cf` (same source as `a3c3e9f` minus documentation; Windows 11, test database
on host port 5434):

| Check | Result |
|---|---|
| Backend `pytest --cov=app --cov-branch` | 804 passed, 0 failed, 0 skipped in 734 s; 94% branch-inclusive coverage |
| Backend Ruff (McCabe 10), Ruff format, Mypy, OpenAPI snapshot | Clean |
| Frontend `npm run test:coverage` | 325 passed in 44 files; statements 86.53%, branches 79.67%, functions 82.48%, lines 87.81% |
| Frontend ESLint (complexity 10), TypeScript, Prettier, build | Clean; `index` 431.02 kB minified |
| Playwright (fresh disposable database, production build, enforced CSP) | 66 passed in 8.2 min; axe 0 violations; 526 contrast nodes measured, lowest 5.17:1 |

What D-075 to D-087 changed: peer-administrator protection, proxy-aware client identity, `no-store`
API responses, an enforced CSP with eval-free validation, decomposed algorithms and Admin page,
property tests, a frontend coverage gate, complexity 10 on both stacks with a 400-line module cap,
Node 22.13 pinned everywhere, resolved axe `incomplete` items, and the E7 recommended expiry
action. Details and measured numbers are in `docs/DECISIONS.md`.

## File-structure split (D-088, 2026-12-10, on `cce680d`)

`types/api.ts`, the eight largest test files and the longest documents were split without behaviour
changes. Collected test names were compared before and after: identical (backend 804, frontend 325).

| Check | Result |
|---|---|
| Backend `pytest --cov=app --cov-branch` (test database on host port 5434) | 804 passed, 0 failed in 920 s; 94% coverage |
| Backend Ruff, Ruff format, Mypy (`app`, `scripts`), OpenAPI snapshot | Clean |
| Frontend `npm run test:coverage -- --maxWorkers=2` | 325 passed; statements 86.53%, branches 79.72%, functions 82.48%, lines 87.81%. An earlier attempt, run while the backend suite used the CPU, had 1 failure out of 325 that was not identified; the rerun passed in full |
| Frontend typecheck, ESLint (now including `types/api/`), Prettier, build | Clean; `index` 430.93 kB minified |
| Playwright | Not rerun: no runtime code changed (types and tests only) |

## Known limits and owner-reported checks

- The project owner reports the hosted smoke test and manual keyboard, screen-reader and contrast
  reviews complete. They were not independently repeated, and route-by-route notes were not kept.
  Automated axe and layout checks do not establish WCAG conformance.
- Not established: penetration testing, production database restart and persistence, production
  capacity, clinical validity or regulatory compliance.
- The pull-request dependency review has not run, because CI runs on pushes.
- The lazy Digital Twin `TwinScene` chunk (about 1,041 kB) is above Vite's 500 kB warning; the entry
  chunk is below it (`docs/PERFORMANCE_BASELINE.md`).
- Approvals, transfers and procurement are simulated operator actions on synthetic data. No real
  hospital system is connected.

## Operational notes

- Integration and E2E tests need an isolated test database. Docker publishes PostgreSQL on host
  port 5433 by default; never point destructive test or reset operations at a production database.
- `npm run test:e2e` changes demo state and restores it through the demo-reset API.
- Operational APIs require an active session plus permission and scope checks in both data modes;
  health, metadata, signup and login stay public.
