# Accessibility audit — authenticated application

## Latest local run (2026-12-10, quality-hardening at `86933cf`)

Same runner and stack as below. **66 tests passed** in 8.2 minutes. The axe `incomplete` items listed below are now resolved (D-086). The real contrast problems behind them were fixed: brand text on the navy sign-in panel (2.2–2.8:1), chart legend text in series colours (4.45:1) and the 3D view hint over a dark scene (4.1:1). Symbol glyphs that axe cannot measure became SVG shapes and icons, which also cleared `label-content-name-mismatch` on `/digital-twin`. A nested `main` landmark and a prohibited `aria-label` were removed. Everything axe still cannot decide is measured against its real backdrop by `e2e/contrast.ts`, and both accessibility specs fail on any unresolved item or any ratio below 4.5:1 (3:1 for large text). This run measured **526 nodes, lowest 5.17:1, 0 unresolved, 0 violations**. Colours planted below the threshold were caught on `/forecasts`, `/equity` and `/forecasts/accuracy`. Two accessible names that ran their screen-reader suffix into the visible text ("…batch?Batch LOT-777") were also fixed (D-087).

## Earlier local run (2026-12-10, quality-hardening at `43ad7eb`, repeated at `2cf8d0c`)

- **Runner/browser:** Windows 11 x64; installed Microsoft Edge (headless); Playwright 1.65.2;
  axe-core 4.14.1.
- **Stack:** API on `127.0.0.1:8001` against a freshly recreated, disposable `medirelay_e2e_test`
  database (synthetic seed, temporary creator/reviewer identities); production build served by
  `vite preview` on port 5174 with the `vercel.json` headers (enforced CSP).
- **Result:** all **66 tests** passed in 10.3 minutes: the 62 earlier tests plus
  `accessibility-states.spec.ts` (D-082). After the D-083 refactor the same 66 passed again at
  `2cf8d0c` (8.4 minutes, fresh database), with the same `incomplete` items.

What the new spec covers that the top-level scan did not:

| Check | Scope |
|---|---|
| axe WCAG 2.2 A/AA, any impact fails | Facility, batch, recipient-option, forecast, transfer and proposal detail pages; the open batch drawer; an open decision dialog |
| Keyboard | "Skip to content" moves focus to `main`; Tab stays inside the drawer; Escape closes it and returns focus to its trigger; Escape cancels the decision dialog and returns focus |

Its first run failed on two **serious** violations that had never been scanned before, both fixed:

| Violation | Where | Fix |
|---|---|---|
| `color-contrast` | Risk/status badges on the grey canvas (for example the forecast detail header): success, critical and info text fell to 4.15–4.28:1 | Badge tints are mixed with the surface colour (opaque), so contrast is the same on any background |
| `scrollable-region-focusable` | Batch drawer body | The scroll region is focusable and labelled by the drawer title |

Design tokens are now checked directly by `src/styles/contrast.test.ts` (44 checks). It found and
fixed three more gaps: form-control borders were 1.52:1 (now at least 3:1, WCAG 1.4.11),
`secondary-ink` was 4.49:1 on the canvas, and three links used `text-primary` (4.09:1 on the canvas).
Other fixes in the same pass: `main` takes focus from the skip link; Crisis Lab field hints are
descriptions rather than part of each control's name; 2D map nodes start their accessible name with
their visible code and health (WCAG 2.5.3). D-083 moved the last two faint form-control boundaries
(confirmation dialog fields, Admin Users status filter) to the same `control-border` token.

axe still reports `color-contrast` as **incomplete** on 22 top-level routes and
`label-content-name-mismatch` on `/digital-twin`. Incomplete means axe could not decide (for
example text over layered backgrounds), not a failure. The colours involved are covered by the token
test above; a person should still review rendered pages, and the remaining Digital Twin item.

## Earlier local run (2026-12-10, quality-hardening at `1d4b372`)

- **Code:** branch `quality-hardening` at commit `1d4b372` (enforced CSP, eval-free validation and
  the stricter axe gate). The later admin-page split (`cceeb0e`) and AppShell refactor (`588e963`)
  were covered by unit tests only; the browser suite was not repeated after them.
- **Runner/browser:** Windows 11 x64; installed Microsoft Edge 158.0.4370.61 (headless); Playwright
  1.65.2; axe-core 4.14.1.
- **Stack:** API on `127.0.0.1:8001` against a disposable `medirelay_e2e_test` database (synthetic
  seed, temporary creator/reviewer identities); frontend production build served by `vite preview`
  on port 5174 with the `vercel.json` headers, so the enforced Content-Security-Policy was active.
- **Result:** all **62 tests** passed in 8.1 minutes: 23 axe route scans (now including `/users`),
  23 CSP route checks plus the header check, auth, golden-flow and six-viewport layout specs.

The axe gate now fails on a violation of **any** impact (previously only serious/critical):

| Impact | Violations | Affected nodes |
|---|---:|---:|
| Critical | 0 | 0 |
| Serious | 0 | 0 |
| Moderate | 0 | 0 |
| Minor | 0 | 0 |

The spec now prints axe `incomplete` results for manual review. This run reported
`color-contrast` as incomplete on 22 routes (all except `/users`) and `label-content-name-mismatch`
on `/digital-twin`. Incomplete means axe could not decide automatically (for example text over
gradients or overlapping elements); those cases need manual contrast review and are not counted as
passes.

## Latest hosted CI evidence

- **Hosted CI:** [run 48408059147](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48408059147),
  commit [`e816709`](https://github.com/MohammedBilalTanveer/MediRelay/commit/e8167098819e47eb0c7236beffabb2cdeffb07d2),
  push event on 2026-12-09 UTC.
- **Runner/browser:** GitHub Actions Linux; Microsoft Edge 158.0.4370.61 (Chromium-based).
- **Tools:** Playwright 1.65.2 and axe-core 4.14.1 from the frontend lockfile.
- **Automated scope:** 22 authenticated/public routes scanned using WCAG 2.0 A/AA, WCAG 2.1 A/AA
  and WCAG 2.2 A/AA tags. Responsive layout checked for 29 top-level/representative detail routes
  at 1920×1080, 1600×900, 1366×768, 1024×768, 768×1024 and 390×844.
- **Environment:** CI used a disposable PostgreSQL database, synthetic seed and temporary test
  creator/reviewer identities. This run did not access a hosted application database.

The Playwright job passed all **37 tests** in 7.1 minutes. Axe reported zero violations (that
run's gate failed only on serious/critical findings):

| Impact | Violations | Affected nodes |
|---|---:|---:|
| Critical | 0 | 0 |
| Serious | 0 | 0 |
| Moderate | 0 | 0 |
| Minor | 0 | 0 |

Responsive checks passed for all 29 routes at each of the six tested viewports. The test output
reports violations by impact but does not report axe `incomplete` items; zero violations therefore
does not prove every contrast case was automatically evaluated.

## Manual and unverified checks

- The project owner reports that manual keyboard, screen-reader and contrast reviews are complete.
  These are owner-reported and were not independently reproduced for this audit.
- The project owner also reports that the live hosted smoke test is complete. It is separate from
  CI; the exact route-by-route checklist was not retained, and this audit did not repeat it.
- Automated scans do not replace manual assistive-technology testing. These results are not a WCAG
  conformance claim or certification.

## Historical full local run (2026-12-10; pre-125caa0)

Before commit `125caa0`, a local run against `df87e15` plus uncommitted changes passed all 37
Playwright tests in 7.4 minutes. It scanned 22 routes with axe and checked 29 routes at six
viewports. The run used Playwright 1.65.2 with cached Chromium 159.0.8154.6 on Windows, a
disposable synthetic `_test` database on localhost port 5434, and temporary creator/reviewer
identities. It is historical local evidence; the current hosted run above is the latest
authoritative CI result.

## Historical local spot-check

On 2026-12-09, an auth-only local scan of `/login` and `/signup` at 390×844, 768×1024 and 1280×960
reported zero violations and no horizontal overflow. Axe marked `color-contrast` **incomplete** for
both pages at the two larger viewports. That scan predates the full hosted CI run and covered no
authenticated operational pages.
