# Upgrade task board

Tracks `docs/MediRelay_Sentinel_Existing_Website_Upgrade_Plan.md`. One owner per file group; the
coordinator integrates on `main` and owns shared components, tokens, contracts and backend.

| Milestone | Scope | Owner | Status |
|---|---|---|---|
| U0 | Baseline gates, route/API map, overflow root cause (`UPGRADE_BASELINE.md`) | Coordinator | Done |
| U1 | Grouped sidebar (§4), active indicator, Approvals count badge, System Status utility item, thin scrollbars (§5.2), overflow fixes at source | Coordinator | Done |
| Shared | `WidgetPanel`/`WidgetHeader`, `StockHealthBar`, `SlideOverDrawer` (left/right), D-058 types + hooks | Coordinator | Done |
| D-058 API | `window_days` + 4 KPIs on `/dashboard/summary`; `GET /consumption/trend` | Backend worker | Done (`ce7d6a6`) |
| U2 | Overview global filters (URL state), KPI row, approvals + trend, stockout + expiry, critical items, stock health + activity | Worker A | Done (`4c2973f`, caption fix `d94550c`) |
| U3–U8 | Facilities, Inventory left drawer, Forecasts, Expiry, Redistribution, Procurement columns + Breakdown/Create proposal, Approvals tabs, Audit Trail | Worker B | Done (`b540f1c`…`4c32161`); coordinator made Procurement fit 1366 px with pinned actions (`8649084`) |
| U9 | Digital Twin left panel / right map, 2D/3D toggle, selection, route highlight | Coordinator | Done (`b5ab5a0`) |
| U10 | Crisis Lab layout and labels, Copilot polish, System Status | Coordinator | Done (`b5ab5a0`) |
| U11 | Responsive/a11y/overflow regression audit at 6 viewports, docs, final gates | Coordinator | Done — see below |

## U11 audit results (2026-12-08, on `main`)

- **Overflow:** `frontend/e2e/layout.spec.ts` loads 17 top-level pages and 7 detail/filtered pages at
  1920×1080, 1600×900, 1366×768, 1024×768, 768×1024 and 390×844 and asserts
  `scrollWidth <= clientWidth`: 6/6 passed. Fixed on the way: Crisis Lab grid track at 390 px.
- **Procurement gate (§12):** at 1366, 1600 and 1920 the table fits with no scroll and both actions
  are visible on one line; below that the table scrolls inside its own container with the Actions
  column pinned (md and up).
- **Accessibility:** axe WCAG 2.1 A/AA on all 17 pages, no serious/critical findings
  (`e2e/accessibility.spec.ts`). Fixed: label-in-name mismatches (sidebar badge, Expiry links, 3D site
  labels) and the keyboard-unreachable scrolling widget body.
- **Golden flow:** forecast → redistribution → proposal → approve/dispatch/receive → audit trail,
  Crisis Lab run and Copilot question (`e2e/golden-flow.spec.ts`), all passing.
- **Defect found by the audit:** seeded transfer detail pages crashed (evidence shape); fixed under
  D-059, plus an in-shell route error boundary so a page failure never loses navigation.
- **Performance:** route-level code splitting; the initial bundle dropped from 1,064 kB to 870 kB
  (three.js stays in the lazy Digital Twin chunk).

### Not done / known limits
- Procurement search, supplier and region filters, Forecast/Expiry category and data-quality filters:
  the API (§3.7, §3.12) has no such parameters; adding them is a contract change.
- Inventory drawer and Expiry table do not show FEFO position: the batch API does not expose it.
- Mobile Procurement uses contained horizontal table scroll rather than row cards.
