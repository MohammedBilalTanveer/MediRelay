# Accessibility audit — authenticated application work

## Scope and provenance

- **Initial auth-page spot-check:** 2026-12-09, `main` at `f7d584d`; `/login` and `/signup` at
  390×844, 768×1024 and 1280×960.
- **Full follow-up:** 2026-12-10, base `df87e15` plus uncommitted changes; all 37 Playwright tests
  passed, including authenticated axe scans and responsive checks.
- **Automated tool:** axe-core 4.14.1 with WCAG 2.0 A/AA, WCAG 2.1 A/AA and WCAG 2.2 A/AA tags.
- **Full-run browser:** Playwright 1.65.2 with cached Chromium 159.0.8154.6 on Windows. Microsoft
  Edge was not installed locally, so a temporary Chromium config was used and removed afterward;
  the repository's Edge-based Playwright config remains unchanged.
- **Full-run routes:** 22 pages for axe scans; 29 top-level and representative detail routes for
  layout checks at 1920×1080, 1600×900, 1366×768, 1024×768, 768×1024 and 390×844.
- **Environment:** fresh disposable synthetic `_test` database, local API and Vite. The database
  container was removed after testing; no application or production database was touched.

The initial spot-check ran Vite without the API, so protected routes were not available then.
The later full run used a temporary authenticated creator/reviewer setup and covered the account
page and protected operational routes.

## Automated findings

The final Playwright axe run recorded no violations on any of its 22 routes.

| Impact | Violations | Affected nodes |
|---|---:|---:|
| Critical | 0 | 0 |
| Serious | 0 | 0 |
| Moderate | 0 | 0 |
| Minor | 0 | 0 |

The six responsive checks passed for all 29 routes at each tested viewport. The earlier auth-only
spot-check had reported `color-contrast` as **incomplete** at 768×1024 and 1280×960. The full test
logs violation totals but do not report axe's `incomplete` items, so zero violations alone do not
establish that every contrast case was automatically evaluated. An account-page eyebrow contrast
finding from the first full run was corrected; the final run reported zero violations.

## Manual and unverified checks

- The user reports completing manual keyboard, screen-reader and contrast reviews. Those results
  are user-reported and were not independently reproduced here; no raw results or environment
  details were provided.
- Playwright includes keyboard interaction and responsive checks, but these do not substitute for
  a manual screen-reader review.
- The user also reports completing production verification. It was not independently performed
  during this task; no production system was accessed.

These results describe the specified automated tests and user-reported manual checks. They are not
a WCAG conformance claim or certification.
