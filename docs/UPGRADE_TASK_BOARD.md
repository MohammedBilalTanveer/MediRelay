# Upgrade task board

Tracks `docs/MediRelay_Sentinel_Existing_Website_Upgrade_Plan.md`. One owner per file group; the
coordinator integrates on `main` and owns shared components, tokens, contracts and backend.

| Milestone | Scope | Owner | Status |
|---|---|---|---|
| U0 | Baseline gates, route/API map, overflow root cause (`UPGRADE_BASELINE.md`) | Coordinator | Done |
| U1 | Grouped sidebar (§4), active indicator, Approvals count badge, System Status utility item, thin scrollbars (§5.2), overflow fixes at source | Coordinator | Done |
| Shared | `WidgetPanel`/`WidgetHeader`, `StockHealthBar`, `SlideOverDrawer` (left/right), D-058 types + hooks | Coordinator | Done |
| D-058 API | `window_days` + 4 KPIs on `/dashboard/summary`; `GET /consumption/trend` | Backend worker | In progress |
| U2 | Overview global filters (URL state), KPI row, approvals + trend, stockout + expiry, critical items, stock health + activity | Worker A | In progress |
| U3–U8 | Facilities, Inventory left drawer, Forecasts, Expiry, Redistribution, Procurement columns + Breakdown/Create proposal, Approvals tabs, Audit Trail | Worker B | In progress |
| U9 | Digital Twin left panel / right map, 2D/3D toggle, selection, route highlight | Coordinator | Pending |
| U10 | Crisis Lab layout and labels, Copilot polish, System Status | Coordinator | Pending |
| U11 | Responsive/a11y/overflow regression audit at 6 viewports, docs, final gates | Coordinator | Pending |
