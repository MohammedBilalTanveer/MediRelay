# Accessibility audit — authenticated application work

## Scope and provenance

- **Executed:** 2026-12-09
- **Source context:** `main` at `f7d584d` with uncommitted changes
- **Routes scanned:** `/login` and `/signup` only
- **Automated tool:** axe-core 4.14.1, WCAG 2.0 A/AA, WCAG 2.1 A/AA, WCAG 2.2 A/AA tags
- **Browser:** Code Chromium 1.149.0; user agent reports Chrome 150.0.7871.250 on Windows NT 10.0
- **Viewports:** 390×844, 768×1024, 1280×960

The public auth screens rendered in the Vite development server. The API was not running; requests
through the frontend API proxy returned HTTP 502. No authenticated session was available, so this
audit does not cover the account page, protected operational pages, or end-to-end authentication.

## Automated findings

Each route was scanned at all three viewports (six scans total). No axe violations were reported.

| Impact | Violations | Affected nodes |
|---|---:|---:|
| Critical | 0 | 0 |
| Serious | 0 | 0 |
| Moderate | 0 | 0 |
| Minor | 0 | 0 |

`color-contrast` was reported as **incomplete**, not passed or failed, for both routes at 768×1024
and 1280×960. No incomplete item was reported at 390×844. Automated contrast analysis therefore
does not establish that all text and controls meet contrast requirements; manual contrast review
remains outstanding.

The document width did not exceed the viewport width at any tested size. At 390×844 the measured
document widths were 390 px for login and 380 px for signup; at 768×1024 they were 758 px for both;
at 1280×960 they were 1280 px for both. The smaller document width than viewport at 768 px is not
horizontal overflow.

## Manual and unverified checks

- No screen reader was used during this audit.
- A complete keyboard-only interaction review was not performed.
- Manual color-contrast verification remains outstanding because axe marked the check incomplete.
- The supplied brief reports that its author previously performed manual keyboard, screen-reader
  and contrast checks, but this audit has no raw results or environment details to independently
  verify those reports.
- Full Playwright accessibility and responsive suites were not run. They require a running API,
  isolated `_test` database, and active administrator credentials in `E2E_ADMIN_EMAIL` and
  `E2E_ADMIN_PASSWORD`.

These results apply only to the two public authentication pages and the specified local browser
environment. They are not a WCAG conformance claim or certification.
