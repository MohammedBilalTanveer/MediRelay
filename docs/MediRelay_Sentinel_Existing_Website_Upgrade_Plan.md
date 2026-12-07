# MediRelay Sentinel — Existing Website Upgrade & UI/UX Improvement Plan

**Document type:** Implementation and upgrade specification  
**Project:** MediRelay Sentinel  
**Environment:** Existing React + TypeScript + Vite frontend and FastAPI backend  
**AI coding environment:** GitHub Copilot Free in VS Code  
**Execution mode:** Incremental upgrade with two parallel local Copilot sessions where available  
**Application mode:** No-login synthetic-data demo  
**Repository restrictions:** Public GitHub repository, one remote branch (`main`), total repository size below 10 MB, maximum two submission attempts  
**Status:** Canonical upgrade plan for the already-running website

---

## 0. Purpose and authority

This document describes how to **improve the existing MediRelay Sentinel website without rebuilding it or breaking functionality that already works**.

The user has already implemented and run a substantial prototype. The supplied screenshots show working-looking routes and content for:

- Overview (`/overview`)
- Facilities (`/facilities`)
- Procurement (`/procurement`)
- Demand anomalies (`/anomalies`)
- Forecast accuracy (`/forecasts/accuracy`)
- System status (`/system`)
- Activity & Audit (`/activity`)
- Existing Digital Twin, Inventory, Stockout Forecasts, Expiry, Redistribution and Approvals navigation items

The screenshots prove that these pages render at the time captured. They do **not** prove that every control, API integration, calculation or action works correctly. Verify the existing behaviour before modifying it.

### Non-negotiable instruction

**UPGRADE THE EXISTING APPLICATION. DO NOT RESTART, RE-SCAFFOLD, REPLACE, OR REWRITE THE PROJECT.**

Preserve:

- Existing frontend and backend structure.
- Existing API endpoints and response formats unless a specific, evidenced defect requires a change.
- Existing database schema and synthetic dataset unless changes are necessary and approved.
- Existing forecasting, expiry/FEFO, anomaly, forecast-accuracy, redistribution, procurement, approval, audit and system-status functionality.
- Existing routes and deep links. Navigation labels and grouping may change, but route compatibility must be maintained.
- Existing working charts, details, calculations, reset-demo functionality and interactions.

The work is primarily a **UI/UX, layout, responsiveness, information architecture and integration-quality upgrade**. Backend changes are allowed only when the audit confirms that a required display or interaction cannot be supported correctly by existing APIs.

Do not make visual changes by hardcoding metrics, replacing live data with mock arrays, or removing existing controls.

---

# 1. Current visual baseline and issues observed in the supplied screenshots

Use the supplied screenshots as the before-state reference. Do not assume defects that are not visible, but investigate the following confirmed visual issues.

## 1.1 Application shell and sidebar

Observed:

- The current sidebar uses a deep navy/blue treatment that is a reasonable foundation.
- Navigation items are displayed as one long, flat list.
- There is a separate scrollbar inside the sidebar, and it looks like a default browser scrollbar.
- The main application also has its own vertical scrolling, making the combined scrolling experience visually untidy.
- The active state exists but could be more refined and consistent.

Required improvement:

- Keep the deep navy identity, refined around `#172B3A`.
- Group navigation into the exact information architecture in Section 4.
- Improve group headings, active state, spacing, icon consistency, counts and collapsed behaviour.
- Use a narrow, styled scrollbar for independently scrollable areas.
- Keep the sidebar layout stable while the main page scrolls.
- Do not hide scrollbars when users need them.

## 1.2 Procurement horizontal overflow — high-priority defect

Observed in the Procurement screenshots:

- A browser/page-level horizontal scrollbar appears at the bottom.
- Some columns are clipped at the left/right edges.
- The page content exceeds the available viewport width.
- The action buttons wrap their labels across multiple lines, making the rows too tall.
- Several table values wrap into narrow columns, reducing scanability.
- In one screenshot, content near the page heading is partially clipped because the content is wider than the available area.

This is not acceptable as a final layout.

Required improvement:

- Find the actual DOM element causing overflow before changing CSS.
- Fix the layout at the source: grid/flex children, table sizing, fixed widths, padding, min-width and overflow behaviour.
- The **document itself must not scroll horizontally** at supported desktop/tablet/mobile widths.
- If an exceptional wide table still needs horizontal scrolling, the scrollbar must be confined to that table container, never to the entire browser page.
- Keep the primary Procurement columns visible at normal desktop widths.
- Use compact, side-by-side row actions: `Breakdown` and `Create proposal`.
- Avoid narrow, vertically stacked action labels.
- Use ellipsis with an accessible full-value tooltip only for genuinely long optional values; important medicine and facility names must remain readable.
- At narrower widths, convert rows to a responsive card layout or intentionally hide lower-priority columns behind row details rather than forcing the whole page wider.

**Do not apply `overflow-x: hidden` to `body` as a superficial fix.** That can conceal clipped content and make controls inaccessible. Fix the element whose width is wrong.

## 1.3 Overview dashboard

Observed:

- The Overview already contains KPI cards, a stockout risk distribution chart, an expiry-risk chart/list, critical items, facility health and upcoming expiry information.
- The general neutral background and restrained blue/green/red status colours are usable foundations.
- The supplied screenshots do not show the requested global filter row at the top of the Overview.
- The requested pending-approval summary and consumption trend need a deliberate side-by-side composition.
- Some tables are taller than desirable and have nested scrolling.

Required improvement:

- Preserve existing metrics/charts and their correct data sources.
- Recompose the page according to Section 6.
- Add global Overview filters and apply them consistently to all Overview widgets.
- Add a short description under every widget title.
- Give table widgets a consistent fixed/max height with internal scrolling and sticky headers.
- Preserve the existing Critical Items widget.

## 1.4 Other tables and scroll areas

Observed:

- Facilities, Anomalies and Forecast Accuracy already use tables and filters.
- The tables contain useful domain information, but row height and text wrapping can be improved.
- The table area itself may scroll vertically, while the page also scrolls.

Required improvement:

- Establish one reusable table pattern.
- Keep page-level vertical scrolling natural.
- Use internal vertical scrolling only for dashboard widgets explicitly designed to have a fixed height.
- For full-page data tables, prefer normal page scrolling with a sticky header; do not force every full-page table into a tiny scroll box.
- Avoid nested horizontal and vertical scrollbars unless genuinely necessary.

---

# 2. Product and experience goals

The application remains a regional healthcare medicine supply intelligence platform for a Regional Healthcare Supply Coordinator / Pharmacy Coordinator.

The interface must make it easy to answer:

1. Which medicine/facility combinations are at risk?
2. How much usable inventory remains?
3. How reliable is the forecast and what assumptions were used?
4. Which batches are at risk of expiry?
5. Which facilities could safely supply the shortage facility?
6. Why are alternative donors rejected?
7. What quantity can be transferred without violating donor reserves?
8. Should the network redistribute, procure, or do both?
9. What happens if demand, supplier availability, facilities or routes change?
10. What actions were simulated and what changed afterward?

The experience should feel like a **professional healthcare operations console**, not a generic white SaaS admin template and not a colourful consumer application.

## 2.1 No-login rule remains unchanged

- The app opens directly at `/overview` (or `/` redirects to `/overview`).
- No login, registration, password, JWT, RBAC, user management or protected routes.
- Use synthetic data only.
- Approval/dispatch/receipt/order actions must be explicitly described as simulated demo operations.
- Do not represent the no-login prototype as production-ready hospital software.

## 2.2 Upgrade, don't remove

If a current page already contains Forecast Accuracy, Demand Anomalies, Resource Equity, System Status, Approval details or other useful functionality, retain it and place it under the appropriate navigation group. Do not remove a page merely because it was absent from the user's first navigation list.

---

# 3. Global visual design system

## 3.1 Design direction: Clinical Operations Console

Use a refined cool-grey workspace and deep blue/navy navigation, supported by restrained clinical blue and teal. The visual language should be calm, precise, professional and easy to scan.

Suggested starting tokens:

| Token | Value | Use |
|---|---|---|
| `--app-bg` | `#EEF2F4` | Main workspace background |
| `--surface` | `#F8FAFB` | Main panels and widget surfaces |
| `--surface-raised` | `#FFFFFF` | Drawers, popovers and focused surfaces |
| `--sidebar-bg` | `#172B3A` | Main sidebar |
| `--sidebar-hover` | `#223E50` | Sidebar hover |
| `--sidebar-active` | `#294B60` | Active item |
| `--sidebar-heading` | `#9EB2BE` | Group headings |
| `--primary` | `#397B96` | Main actions, links and chart highlight |
| `--primary-hover` | `#2F6B84` | Primary hover |
| `--teal` | `#548C88` | Secondary information/healthy status |
| `--text-primary` | `#202F3A` | Main text |
| `--text-secondary` | `#687984` | Descriptions and secondary text |
| `--border` | `#D8E0E5` | Dividers and panel borders |
| `--critical` | `#B95757` | Critical status |
| `--warning` | `#B9823D` | Warning status |
| `--success` | `#54816B` | Healthy/success status |
| `--info` | `#4D829D` | Informational status |
| `--muted` | `#E8EDF0` | Neutral label backgrounds |

These are starting values, not a reason to replace the existing theme blindly. Keep the existing working palette if it is already close; consolidate it into tokens and refine contrast consistently.

## 3.2 Typography

- Prefer Inter or the project's existing readable sans-serif.
- Page title: clear, moderately sized; avoid oversized hero headings.
- Page subtitle: one sentence describing the page's operational purpose.
- Widget title: concise and visually distinct.
- Widget description: one short sentence directly below the title.
- Table headers: compact uppercase or sentence case, consistent throughout.
- Numeric values: use tabular numerals where possible.
- Medicine names, facilities and units must be readable and not needlessly truncated.

## 3.3 Layout and spacing

- Maintain one consistent content max-width strategy; use the full available workspace without stretching tables across impractical widths.
- Use a consistent 8px-based spacing scale.
- Use consistent panel radii (subtle, not excessively rounded).
- Keep borders subtle and shadows restrained.
- Use consistent page-header spacing and panel padding.
- Avoid a wall of KPI cards; group information by decisions and workflow.
- Keep all grid and flex children `min-width: 0` where appropriate to prevent intrinsic-width overflow.
- Main content must account for sidebar width and must never exceed the viewport.

## 3.4 Widget header standard

Every widget/dashboard section must have:

- A concise title.
- A very short purpose description below it (ideally 8–16 words).
- Optional right-aligned action such as `View all`, `Show as chart`, `Show as table` or `Open details`.

Examples:

| Widget title | Short description |
|---|---|
| Consumption Trend | Daily medicine usage across the selected network. |
| Critical Stockout Risks | Facility–medicine pairs projected to run short soon. |
| Upcoming Expiry | Batches approaching expiry with residual stock exposure. |
| Pending Approvals | Proposals awaiting simulated coordinator review. |
| Facility Stock Health | Current risk distribution across monitored facilities. |
| Recent Activity | Latest simulated decisions and inventory events. |
| Demand Anomalies | Unusual consumption changes against recent baselines. |
| Forecast Accuracy | Historical forecast error across completed prediction windows. |
| Redistribution Opportunities | Feasible donor-to-recipient supply matches. |
| Procurement Recommendations | Suggested orders after stock and inbound supply checks. |

Apply this rule to every widget, not only Overview.

---

# 4. Sidebar information architecture

Rebuild the existing flat navigation into labelled groups. Keep the existing dark blue identity and active-item behaviour, but improve spacing, readability and hierarchy.

The required groups and item order are:

## MONITOR

- Overview
- Facilities
- Inventory

## INTELLIGENCE

- Stockout Forecasts
- Forecast Accuracy
- Demand Anomalies
- Expiry Intelligence
- Resource Equity

## ACTIONS

- Redistribution
- Procurement
- Approvals

## SIMULATION

- Digital Twin
- Crisis Lab

## ASSIST

- AI Copilot

## GOVERNANCE

- Audit Trail

## SYSTEM UTILITY

- System Status — retain as a small utility item near the bottom of the sidebar, separated from the main groups.
- Collapse/expand sidebar control at the bottom.

### Navigation requirements

- Use consistent Lucide icons, one icon style and similar visual weight.
- Show a short uppercase or small muted group label.
- Keep group spacing visually consistent.
- Active item has a muted blue background, clear left indicator or similarly restrained focus treatment, and readable text.
- Hover state is subtle.
- If an item has a meaningful pending count (e.g. Approvals), show a compact count badge.
- Do not show a badge on every item.
- Collapsed sidebar shows icons with accessible tooltips and an unmistakable active state.
- On smaller viewports, use a drawer/off-canvas sidebar; do not squeeze the content area.
- Preserve existing route paths wherever possible. Build a navigation route map rather than renaming routes casually.
- Confirm direct URL navigation and browser refresh continue to work for every page.

---

# 5. Global application layout and scrolling rules

## 5.1 Shell

Use a stable application shell:

- Sidebar: fixed/sticky visual region with its own controlled vertical scroll only if needed.
- Main workspace: flexes into remaining width and has `min-width: 0`.
- Top header: optional sticky/steady header with page context, business date or refresh state, demo badge and relevant global actions.
- Demo notice: visible but unobtrusive, clearly states that the network and transactions are synthetic.
- Page body: natural vertical page scrolling.

## 5.2 Scrollbar improvement

The current browser-default scrollbars are visually distracting, especially inside the sidebar and tables. Implement a restrained scrollbar style for the sidebar, table scrollers and drawers.

Requirements:

- Thin scrollbar, approximately 6–8px on desktop.
- Transparent or app-background track.
- Muted slate thumb that is visible against the track.
- Slightly darker thumb on hover.
- Rounded thumb corners.
- Firefox `scrollbar-width: thin` and `scrollbar-color` support.
- WebKit scrollbar styling for Chrome/Edge.
- Do not hide scrollbars entirely.
- Do not make the thumb so low-contrast that users cannot discover scrolling.
- Use `overscroll-behavior: contain` on nested table/drawer scrollers so wheel/touch scrolling does not unexpectedly scroll the page behind them.
- Respect reduced-motion settings; scrollbar styling itself should not introduce animation.

Example direction (adapt to existing CSS/Tailwind setup; do not blindly paste if class structure differs):

```css
* {
  scrollbar-width: thin;
  scrollbar-color: #9AAAB4 transparent;
}

*::-webkit-scrollbar {
  width: 7px;
  height: 7px;
}

*::-webkit-scrollbar-track {
  background: transparent;
}

*::-webkit-scrollbar-thumb {
  background: #9AAAB4;
  border-radius: 999px;
  border: 1px solid transparent;
  background-clip: padding-box;
}

*::-webkit-scrollbar-thumb:hover {
  background: #718591;
  background-clip: padding-box;
}
```

Do not apply global scrollbar CSS that makes the horizontal scrollbar invisible when a table really needs it. Keep table scrollers usable and clearly contained.

## 5.3 Fixed-height widget tables

For Overview widgets and other compact dashboard panels:

- Set a consistent panel/table max height, normally around 300–360px depending on content.
- Keep the widget title/description and filter controls outside the scrolling body.
- Scroll rows internally within the panel.
- Use sticky table headers.
- Keep a small footer with result count or `View all` link.
- Do not make the entire widget header scroll out of view.
- Use an empty state when no rows match the current filters.

For full-page operational tables (Facilities, Inventory, Forecasts, Expiry, Procurement, Approvals, Audit), the page should normally scroll vertically. Use a contained horizontal table scroller only when columns cannot reasonably be collapsed or converted to cards at that breakpoint.

---

# 6. Overview dashboard — exact composition

The Overview is the regional network summary. All widgets on this page must respond to the same global filters.

## 6.1 Global Overview filter bar

Place this below the Overview page heading and above the KPI cards.

Required filters:

1. **Region** — All regions + available synthetic regions.
2. **Facility** — All facilities + facilities belonging to the selected region.
3. **Trend Medicine** — All medicines + medicine products; used by the Consumption Trend chart.
4. **Time Period** — 7 days / 30 days / 90 days (or the supported API periods).
5. Optional date range only if the backend supports arbitrary date filters reliably.

Behaviour:

- The selected Region filters all network-level Overview data.
- The selected Facility further filters all relevant widgets.
- Trend Medicine controls the consumption chart specifically; if the product owner chooses to make it global to all Overview sections, document that behaviour. Recommended default: Region and Facility are global; Trend Medicine affects the trend chart and related medicine-specific insight only.
- Time Period applies to trends and time-windowed activity/risk metrics where supported.
- Dependent Facility options update when Region changes.
- Provide a visible `Reset filters` action.
- Preserve filter state in URL search parameters so refresh/share/back navigation does not silently reset the view.
- Use the same filter state/query parameters for all relevant API requests; do not apply inconsistent client-only filtering to partial server result sets.
- Show the selected filter summary and result freshness.
- An `All` choice must be real and correctly handled.

## 6.2 KPI cards — first dashboard row

Use a responsive grid with equal visual height and consistent widths. At 1440px desktop, target 4 cards per row; at medium widths use 2; at mobile use 1 or 2 based on available space.

Required cards:

1. **Critical Pairs** — number of facility–medicine combinations at critical stockout risk.
2. **High-Risk Pairs** — number of combinations at high risk.
3. **Expiry Units at Risk** — count of units projected to remain unused before expiry; do not mix units across medicines into a misleading physical-volume total. Label as units and make the definition clear.
4. **Pending Approvals** — pending transfer + procurement proposals, with a breakdown in tooltip/subtext.
5. **Approved Transfers** — approved simulated transfers in the selected reporting window.
6. **In Transit** — simulated dispatches currently marked in transit.
7. **Demand Anomalies** — active anomaly records within the selected reporting window.
8. **Procurement Actions** — active procurement recommendations/proposals, with a clear definition.

Additional optional card only if supported by a meaningful API metric: feasible redistribution opportunities or facilities monitored. Avoid metric inflation and duplicated counts.

Card behaviour:

- Entire card is a keyboard-accessible link/button.
- Clicking navigates to the relevant page with appropriate filters applied.
- Use a subtle icon, clear value, label and optional delta/trend only if the API provides a defensible comparison.
- Never invent percentage changes.
- Do not use overly large cards or giant numerals.

## 6.3 Second row — Pending Approvals left, Consumption Trend right

Desktop layout: two columns, approximately 40% left and 60% right. Stack on mobile.

### Pending Approvals widget — left

Title: `Pending Approvals`  
Description: `Review transfer and procurement proposals awaiting a decision.`

Show compact summary rows or small status counts:

- Transfers proposed/pending.
- Transfers approved in the selected period.
- Transfers in transit (simulated).
- Procurement proposals pending.
- Procurement proposals approved (if supported).

Show the most recent few pending proposals with facility, medicine and urgency if space allows.

Button: `Review approvals` → navigate to the Approvals page.

Do not imply that an approval is performed by a verified user. All actions remain simulated.

### Consumption Trend widget — right

Title: `Consumption Trend`  
Description: `Track daily usage for the selected medicine across the chosen network.`

Show a readable time-series chart with:

- Daily consumption.
- Selected medicine.
- Region/facility scope.
- Period selector inherited from global filter.
- Clear units and date axis.
- Tooltip with date, quantity and medicine unit.
- Optional moving average/baseline only if available and explained.
- Loading, empty and error states.

Use Recharts if already installed. Do not introduce another charting library without a strong reason.

## 6.4 Third row — Critical Stockout Risks left, Upcoming Expiry right

Two equal-height columns on desktop; stack on narrower screens.

### Critical Stockout Risks widget — left

Title: `Critical Stockout Risks`  
Description: `Facility–medicine pairs with the shortest projected stock cover.`

Table columns:

- Facility / Medicine (compact two-line cell).
- Usable Available.
- Days Cover.
- Projected Stockout.
- Risk.
- Details/action.

Keep the current stockout risk chart if it is useful. Add a `Table / Chart` toggle or a compact chart below the table; do not remove the existing data view without replacement.

Table behaviour:

- Fixed/max-height body with internal vertical scroll.
- Sticky header.
- Sort by urgency/days cover.
- Clicking a row opens the Stockout Forecast detail or navigates with filters.
- Show units next to quantities.
- Do not show `0 days` as a substitute for missing/unavailable data; distinguish actual zero stock from unknown forecast.

### Upcoming Expiry widget — right

Title: `Upcoming Expiry`  
Description: `Batches nearing expiry with projected residual stock exposure.`

Table columns:

- Batch / Medicine.
- Facility.
- Expires.
- Residual.
- Risk.
- Details/action.

Keep the existing expiry chart if it provides useful risk distribution. Provide table/chart toggle or show a compact chart in the same widget.

Do not mix already expired batches with unexpired at-risk batches without a clear status distinction.

## 6.5 Critical Items widget

Preserve the existing Critical Items widget. Give it:

- A clear title and one-line description.
- A fixed/max-height content area.
- Internal vertical scrolling if the list exceeds the height.
- Sticky headers if it is tabular.
- Clear sorting by risk and projected stockout date.
- A `View all critical items` action.

Do not let this widget expand the page excessively or create nested horizontal overflow.

## 6.6 Fourth row — Facility Stock Health left, Recent Activity right

### Facility Stock Health — left

Title: `Facility Stock Health`  
Description: `Compare medicine risk levels across facilities in the selected network.`

Table columns:

- Facility.
- Overall status.
- Distribution (thin stacked horizontal bar showing Critical / High / Medium / Low / Unknown).
- Critical count.
- High count.
- Optional action/view details.

Bar requirements:

- Thin, legible horizontal stacked bar.
- Tooltip/legend explains each segment.
- Show counts numerically in adjacent cells.
- Do not encode every status only by colour.
- The row should remain readable at desktop and mobile widths.

### Recent Activity — right

Title: `Recent Activity`  
Description: `Latest simulated transfers, proposals, resets and inventory events.`

Show a compact list/table of recent audit events:

- Time.
- Action.
- Entity/facility/medicine.
- Demo actor/source.
- Result/status.

Button: `View audit trail`.

The activity panel should have fixed/max height and internal scrolling. The audit trail itself remains read-only.

## 6.7 Additional Overview sections

Retain useful existing components such as stockout risk distribution, expiry charts, network status and recommendations. Reposition them only when it improves the hierarchy. Do not remove Forecast Accuracy, Demand Anomalies or Resource Equity pages from the application.

---

# 7. Facilities page upgrade

Page title: `Facilities`  
Description: `Monitor healthcare facility capacity, medicine availability and stock health across the regional network.`

## 7.1 Toolbar

Keep Search and filters on the same toolbar at desktop widths:

- Search facility name/code.
- Region.
- Facility type.
- Status.
- Priority tier.
- Optional cold-chain capability.
- Reset filters.

Use responsive wrapping on smaller widths; do not overflow horizontally.

## 7.2 Main table

Columns:

1. Facility code.
2. Facility name.
3. Type.
4. Region.
5. Status.
6. Priority tier.
7. Stock Health — thin segmented horizontal bar for Critical / High / Medium / Low / Unknown, with a tooltip/legend and counts.
8. Medicines monitored.
9. Synthetic location.
10. Actions (`View details`).

Requirements:

- Search, filters, sorting and pagination must work.
- Do not show a stock-health bar without a data source or clear no-data state.
- Avoid wrapping the facility name into four or five narrow lines; allocate sufficient width.
- At tablet widths, collapse secondary columns into a row-details panel or responsive card.

## 7.3 Facility detail

Preserve the existing detail route/panel if already functional. Verify it before replacing it.

The details experience should include:

- Facility identity and synthetic location.
- Facility type, region and priority tier.
- Current inventory summary.
- Critical/high medicine risks.
- Consumption trends.
- Expiry exposure.
- Incoming/outgoing transfer activity.
- Suppliers and relevant lead-time information where available.
- Facility stock-health distribution.
- Click-through to affected medicine/forecast/batch detail.

---

# 8. Inventory page upgrade

Page title: `Medicine Inventory`  
Description: `Inspect medicine batches, available quantities, expiry dates and allocation status across facilities.`

## 8.1 Toolbar

- Search by medicine, batch or facility.
- Facility filter.
- Region filter if supported.
- Medicine/category filter.
- Batch status filter.
- Expiry window filter.
- Availability filter (free/partially reserved/unavailable).
- Reset filters.

## 8.2 Inventory table

Required columns:

- Medicine.
- Batch.
- Facility.
- Expiry.
- On Hand.
- Reserved.
- Free / Available.
- Status.
- Action (`Details`).

Optional useful fields: strength/form, storage condition, batch condition, last updated. Do not make the default table too wide; place secondary details in the drawer.

Use consistent quantity formatting and units. `Free` must mean available after the defined reservation rule; do not equate it to on-hand if there are reservations or ineligible batches.

## 8.3 Inventory detail slide-over

The user specifically wants a slide-over detail panel emerging from the **left side** of the content area.

Implement an accessible left-side drawer/slide-over:

- Opens from a row's Details action.
- Does not cause the underlying page width to grow.
- Has a backdrop and close button.
- Supports Escape to close and sensible focus handling.
- Keeps the selected batch context visible.

Show:

- Medicine identity, active ingredient, strength and formulation.
- Batch ID and batch condition.
- Facility and synthetic location.
- Expiry/manufacturing/received dates if available.
- On-hand, reserved, free/usable quantities.
- Storage/cold-chain requirement.
- Recall/quarantine/damage state.
- FEFO position.
- Relevant consumption projection.
- Recent inventory movements or events if available.
- Related stockout/expiry risks.

Do not fabricate unavailable fields. Show `Not recorded` or omit optional fields with a clear reason.

---

# 9. Stockout Forecasts page upgrade

Page title: `Stockout Forecasts`  
Description: `Identify medicine shortages early using consumption history, usable stock and replenishment lead times.`

## 9.1 Toolbar

- Search facility or medicine.
- Risk level filter.
- Region/facility filters.
- Medicine filter.
- Forecast horizon (supported values only).
- Data-quality filter.
- Reset filters.

## 9.2 Table columns

1. Facility / Medicine (facility and medicine both visible).
2. Usable Available (with unit).
3. Days Cover.
4. Projected Stockout.
5. Supplier Lead Time.
6. Data Quality.
7. Risk.
8. Reasons / explanation summary.
9. Details.

Additional information in detail view:

- Historical daily/weekly consumption.
- 7-day and 30-day rates if used.
- Forecast method and configurable weights.
- Current usable stock.
- Reserved stock.
- Confirmed inbound shipments with dates.
- Daily projected balance.
- Expected stockout date.
- Reorder point and safety-stock assumption.
- Data sufficiency and uncertainty explanation.
- Demand anomaly link if relevant.
- Available redistribution/procurement options.

Do not equate a `0` value with missing data. Show `Unknown`, `Insufficient history` or `No demand observed` distinctly.

Keep the existing Forecast Accuracy page separately; it should not be folded into or removed from Stockout Forecasts.

---

# 10. Expiry Intelligence page upgrade

Page title: `Expiry Intelligence`  
Description: `Project FEFO batch consumption and identify unexpired inventory likely to remain unused.`

## 10.1 Toolbar

- Search medicine/batch/facility.
- Expires within: 7 / 14 / 30 / 60 / 90 days (or supported periods).
- Facility filter.
- Medicine filter.
- Expiry-risk filter.
- Batch eligibility/status filter.
- Reset filters.

## 10.2 Table columns

1. Medicine / Batch.
2. Facility.
3. Expires.
4. FEFO Order.
5. Free Quantity.
6. Projected Consumed.
7. Projected Residual.
8. Risk.
9. Details/action.

Add a clear FEFO timeline/summary if useful. Distinguish:

- Already expired.
- Near expiry but expected to be consumed.
- Near expiry with projected residual.
- Not assessed due to insufficient data.
- Recalled/quarantined/damaged and therefore ineligible.

The residual must come from the chronological FEFO allocation engine, not a per-batch calculation that subtracts the same daily demand repeatedly.

The detail view should show the allocation sequence and assumptions.

---

# 11. Redistribution page upgrade

Page title: `Redistribution`  
Description: `Match facilities with shortages to eligible donor batches while protecting donor reserves.`

This page should be an operational decision workspace, not just a list of suggested transfers.

## 11.1 Recommended layout

Top summary row:

- Critical recipient needs.
- Feasible donor matches.
- Units potentially transferable (label unit context carefully; do not sum unlike medicine units into a meaningless total).
- Proposals awaiting review.

Toolbar:

- Search medicine/facility.
- Region.
- Recipient facility.
- Donor facility.
- Medicine.
- Urgency.
- Feasibility status.
- Maximum travel time / arrival window if supported.

Main content:

- Shortage recipients table/list.
- Candidate donor matches.
- Feasibility and rejection reasons.
- Strategy comparison.
- Proposal review.

## 11.2 Donor-recipient table

Suggested fields:

- Recipient facility / medicine.
- Recipient usable stock.
- Days cover / projected stockout.
- Recipient requirement.
- Donor facility.
- Donor eligible batch.
- Batch expiry.
- Donor usable stock.
- Protected stock.
- Reserved stock.
- Available-to-transfer quantity.
- Proposed transfer quantity.
- Estimated travel time / arrival.
- Feasibility status.
- Action.

## 11.3 Detail and explanation panel

For each candidate, explain:

- Why the recipient needs stock.
- Why the donor was selected.
- Donor stock before/after the proposal.
- Recipient stock before/after the proposal.
- Batch/strength/formulation match.
- Batch condition and expiry suitability.
- Travel/arrival constraint.
- Protected reserve check.
- Existing reservation check.
- Which other donors were rejected and why.

## 11.4 Strategy comparison

Display:

- Single-donor strategy.
- Multi-donor strategy.
- Redistribution plus procurement strategy.

Compare feasibility, shortage coverage, arrival timing, expiry suitability, donor reserve and procurement need. Only label a plan `Optimal` if the solver actually reports an optimal status; otherwise use `Recommended` or `Highest-ranked feasible option` with the ranking method explained.

## 11.5 Actions

- `Compare strategies`.
- `View breakdown`.
- `Create transfer proposal`.

The proposal action creates a simulated proposal only. Review and simulated approval happen in the Approvals page. Do not auto-approve.

---

# 12. Procurement page upgrade — priority overflow fix

Page title: `Procurement`  
Description: `Review medicine order requirements after considering stock, inbound supply and supplier lead times.`

## 12.1 Toolbar

Keep the filters in one responsive toolbar:

- Search facility/medicine/supplier.
- Facility filter.
- Region filter.
- Medicine filter.
- Supplier filter.
- Recommendation status.
- Arrival feasibility/risk.
- Reset filters.

At narrower widths the filters may wrap to a second row; they must not widen the page.

## 12.2 Required table fields

1. Facility / Medicine.
2. Supplier.
3. Raw Requirement.
4. Suggested Order (rounded to MOQ/pack size).
5. Lead Time.
6. Expected Arrival.
7. Stockout / Arrival Risk.
8. Breakdown action.
9. Create Proposal action.

The user explicitly requires **two actions on each row**:

- `Breakdown` — opens a compact drawer/dialog showing the arithmetic and assumptions.
- `Create proposal` — creates a simulated procurement proposal after validation/confirmation.

Keep these actions side by side at normal desktop width. Use compact buttons, not labels wrapped into three or four lines.

## 12.3 Procurement breakdown details

Show:

- Forecast demand over lead time/review period.
- Usable stock.
- Reserved/committed stock treatment.
- Confirmed inbound quantities and dates.
- Approved incoming transfer treatment.
- Pending transfer exclusion.
- Safety stock and target-stock assumptions.
- Raw net requirement.
- MOQ.
- Pack size.
- Rounding calculation.
- Suggested order quantity.
- Supplier lead time.
- Expected arrival date.
- Projected stockout date.
- Whether arrival is before or after projected stockout.

If a value is missing, state that it is unavailable. Do not invent an ETA, MOQ or pack size.

## 12.4 Exact horizontal overflow remediation

Before changing CSS, inspect the current layout in DevTools and identify the element exceeding the viewport. Record:

- `document.documentElement.clientWidth`.
- `document.documentElement.scrollWidth`.
- The main content container's `clientWidth` and `scrollWidth`.
- Table wrapper width and table intrinsic width.
- The widest child element and computed styles.

Likely causes to investigate:

- Main flex child missing `min-width: 0`.
- Grid track using an intrinsic `auto` width instead of `minmax(0, 1fr)`.
- Table with an oversized `min-width` escaping its wrapper.
- Buttons with long labels and fixed widths.
- Excessive table cell padding.
- `white-space: nowrap` on every column.
- Sidebar width not accounted for in main content calculations.
- `width: 100vw` on a child inside a layout that already excludes the sidebar.
- Fixed-position or absolute element extending beyond the viewport.
- Drawer/backdrop adding width instead of overlaying content.

Required CSS/layout principles:

- App shell main area: `min-width: 0; width: 100%; max-width: 100%;`.
- Grid: use `minmax(0, 1fr)` for flexible columns.
- Flex items: add `min-width: 0` to content children that must shrink.
- Tables must be inside a width-constrained wrapper.
- Use `table-layout: fixed` only when column widths and wrapping are deliberately configured; do not blindly force it on all tables.
- Give action columns enough width for two compact actions.
- Use responsive column visibility or card layouts at breakpoints.
- Allow a local horizontal scrollbar only inside the table container when genuinely required.
- Keep the body/document free of horizontal scrolling.

Suggested desktop column priorities:

| Column | Priority | Behaviour |
|---|---|---|
| Facility / Medicine | Essential | Flexible, readable two-line cell |
| Supplier | Essential | Moderate width, wrap to two lines |
| Raw Requirement | Essential | Right-aligned numeric |
| Suggested Order | Essential | Right-aligned numeric + pack/MOQ subtext |
| Lead Time | Essential | Compact |
| Expected Arrival | Essential | Compact date |
| Stockout/Arrival Risk | Essential | Status badge + concise text |
| Breakdown | Essential action | Compact button |
| Create Proposal | Essential action | Compact primary button |

Do not solve overflow by deleting required information. On smaller screens, use responsive row cards or a row details drawer so all fields remain reachable.

### Procurement overflow acceptance gate

At desktop viewport sizes (1366×768 and 1920×1080):

- `document.documentElement.scrollWidth <= document.documentElement.clientWidth`.
- No left or right page content is clipped.
- All primary columns and both actions are visible.
- Buttons do not wrap into multiple lines unnecessarily.

At tablet/mobile viewports, any horizontal scroll must be contained in a clearly bounded table wrapper or replaced with row cards. The browser page itself must not scroll horizontally.

---

# 13. Approvals page upgrade

Page title: `Approvals`  
Description: `Review simulated transfer and procurement proposals before updating the demo supply network.`

Use two clear tabs or segmented controls:

1. **Transfers**
2. **Procurement**

Shared filters:

- Status.
- Region.
- Facility.
- Medicine.
- Urgency.
- Proposal date.

Transfer review must show:

- Proposal ID/status.
- Donor facility.
- Recipient facility.
- Medicine/strength/form.
- Batch and expiry.
- Proposed quantity.
- Donor stock before/after.
- Recipient requirement and projected cover after transfer.
- Travel time/ETA.
- Feasibility checks and rejected constraints.
- Recommendation explanation.
- Actions: view details, simulate approve, simulate reject.

Procurement review must show:

- Proposal ID/status.
- Facility/medicine.
- Supplier.
- Suggested quantity.
- MOQ/pack size.
- Lead time/ETA.
- Stockout timing risk.
- Calculation breakdown.
- Actions: view details, simulate approve, simulate reject.

Approval workflow rules:

- Require confirmation dialogs.
- Show clear demo/synthetic labels.
- Prevent invalid state transitions.
- Do not approve an infeasible or stale proposal without revalidation.
- Update the synthetic reservation/proposal state consistently.
- Record an activity event.
- Refresh affected Overview, Inventory, Forecast, Redistribution and Procurement data.
- No authentication or RBAC is introduced.

---

# 14. Digital Twin — 2D and 3D map experience

Page title: `Digital Twin`  
Description: `Explore facility health and simulated medicine transfer routes across the regional network.`

The user specifically requires:

- Both 2D and 3D views.
- Map on the **right side**.
- Selected hospital/facility information on the **left side**.
- Clicking a hospital/facility should select it and display its details.
- Hospitals should be spaced farther apart and not look crowded.
- Roads, kerbs, footpaths and junctions should look intentional.
- Trees should look natural and varied.
- Map/site edges should be less artificial and more natural.

## 14.1 Layout

Desktop layout:

- Left information/controls panel: approximately 320–380px, scrollable independently if required.
- Right map canvas: fills remaining width and gets the majority of the horizontal space.
- Top of map: 2D / 3D toggle, zoom/reset controls, network filters and legend.
- Bottom or overlay: route legend, selected scenario/time state and accessibility note.

On tablet/mobile:

- Map occupies primary view.
- Facility details open in a bottom sheet or side drawer.
- 2D view remains available.

## 14.2 Left selected-facility panel

Before selection, show a concise network summary and prompt to select a facility.

After selection, show:

- Facility name/code/type.
- Region and synthetic coordinates/area.
- Current status.
- Stock-health distribution.
- Critical/high-risk pairs.
- Medicine inventory summary.
- Upcoming expiry exposure.
- Incoming/outgoing transfers.
- Potential donor/recipient matches.
- Last updated/business date.
- Action to open the full Facilities detail page.

Do not put a fixed facility's details in the panel when the user has selected a different map node.

## 14.3 2D map

- Display facilities at distinct synthetic geographic positions.
- Use a restrained network map with legible roads/routes and facility nodes.
- Facility status should use a text/icon legend, not only colour.
- Clicking a facility selects it and updates the left panel.
- Clicking a proposed transfer highlights donor, recipient and route.
- Provide zoom, pan and reset.
- Show tooltips and keyboard-accessible facility selection outside the canvas.

## 14.4 3D map scene

Build a coherent, professional isometric/angled regional site rather than a collection of floating hospital models.

Required environment details:

- Separate facility plots with realistic spacing; avoid placing all hospitals close together.
- A connected road network with intentional junctions and road widths.
- Raised or visible kerbs at road edges and junction corners.
- Footpaths/sidewalks adjacent to roads, with consistent width and surface material.
- Road junction geometry that joins cleanly; avoid road intersections that look like disconnected planes.
- Pedestrian crossings/markings only where useful and visually restrained.
- Green verges/landscape strips where roads meet plots.
- Trees with varied height, canopy size, rotation and spacing; avoid identical evenly repeated trees.
- Natural site boundaries with slight curves, rounded/bevelled edges or landscaped transitions; avoid an abrupt floating rectangular slab unless the chosen map style intentionally uses a defined site boundary.
- Hospital buildings with coherent scale, window treatment, entrances, roof forms and subdued materials.
- Clinics/central stores should be visually distinguishable but use the same design language.
- Clear facility labels or hover labels.
- Ground plane, subtle terrain variation and shadows sufficient to provide depth without making the scene dark.
- A restrained colour palette matching the application, not saturated game colours.

### Asset direction

- Use procedural geometry for roads, kerbs, pavements, building masses and trees where practical.
- Kenny CC0 assets may be used as supplementary props only if they match the visual style.
- Do not use cartoon/toy-like assets as the main hospital representation.
- Verify licence/CC0 status of any external asset.
- Prefer low-poly meshes, low texture sizes and instancing for repeated trees/props.
- Avoid large GLB/GLTF files that threaten the 10 MB Git repository limit.

### 3D interactions

- Click a hospital/building to select it.
- Selection updates the left-side information panel.
- Hover highlights a building and shows a tooltip.
- Select a transfer to highlight donor, recipient and route.
- Animate a small route indicator only when motion is enabled; respect `prefers-reduced-motion`.
- Camera zoom/pan/rotate should have sensible limits.
- Reset camera button.
- Avoid excessive continuous animation.
- Keep selected facility visually obvious.

### Performance and accessibility

- Lazy-load 3D code and assets only when the Digital Twin page/3D tab is opened.
- Cap device pixel ratio (e.g. do not render unnecessarily at very high DPR).
- Use instanced meshes for repeated trees/props.
- Avoid high-poly models and expensive post-processing.
- Provide a meaningful 2D fallback if WebGL is unavailable or the user prefers reduced motion.
- Provide a keyboard-accessible facility list alongside the canvas.
- Clean up Three.js resources on unmount.

---

# 15. Crisis Lab page upgrade

Rename the user-facing navigation label to `Crisis Lab`; preserve the existing route if one exists.

Page title: `Crisis Simulation Lab`  
Description: `Test how supply disruptions affect medicine availability and compare response strategies.`

## 15.1 Layout

- Left side: scenario controls and selected variables.
- Main area: baseline versus simulated impact.
- Optional right summary: recommended response and constraint notes.

## 15.2 Scenarios

Support existing and/or implement these scenarios if not already available:

1. Demand surge for selected medicine/facility.
2. Supplier delivery delay.
3. Temporary facility closure.
4. Medicine batch recall/quarantine.
5. Transport route disruption.

Each scenario should expose only meaningful inputs. Validate ranges and explain assumptions.

## 15.3 Simulation output

Show:

- Baseline network position.
- Simulated network position.
- Facilities newly at risk.
- Facilities whose risk increased/decreased.
- Shortage exposure.
- Expiry exposure.
- Feasible donor changes.
- Procurement requirement changes.
- Recommended strategies.
- Explanation of which scenario assumptions caused the change.

The simulator must use an isolated snapshot. Running/resetting a simulation must never mutate base inventory, approved transfers or existing demo state.

Add clear controls: `Run simulation`, `Reset scenario`, `Compare results`, and `Open recommended plan`.

---

# 16. AI Copilot page upgrade

Page title: `AI Copilot`  
Description: `Ask questions about stock risks, facility availability and supply-chain recommendations.`

Improve the current Q&A chatbot without changing the core business logic.

Requirements:

- Professional conversation layout consistent with the application.
- Clear input composer and send control.
- Suggested prompts for stockout, expiry, redistribution, procurement and scenario questions.
- Conversation context for currently selected region/facility/medicine when available.
- Responses that cite the relevant facility/medicine and show supporting values returned by backend tools.
- Clear loading, error, retry and no-provider states.
- Do not expose provider API keys in the frontend.
- Do not tell users that an external generative model is active if the app is using a deterministic fallback.
- Numerical outputs must come from backend services.
- Do not let the assistant approve transfers or mutate inventory autonomously.
- Provide links from answers to the relevant forecast, inventory, expiry or proposal page.

Suggested questions:

- Which medicines have the highest stockout risk in this region?
- Why is this facility at risk?
- Which facility can safely supply this medicine?
- Why was this donor rejected?
- Which batches may expire before use?
- Can redistribution reduce the procurement requirement?
- What changes if supplier delivery is delayed by seven days?

If the existing chatbot already works, preserve it and improve UI, context, error handling and evidence display rather than replacing the integration unnecessarily.

---

# 17. Audit Trail, Forecast Accuracy, Anomalies, Resource Equity and System Status

These are existing or previously planned useful views and must be retained.

## 17.1 Audit Trail (read-only)

Page title: `Audit Trail`  
Description: `Review a read-only history of simulated proposals, approvals and network events.`

- Read-only: no editing, deletion or approval controls.
- Filters: date range, action type, entity, facility, medicine and outcome where supported.
- Table fields: timestamp, action, entity, facility/medicine, demo actor/source, reason, previous state and resulting state.
- Detail panel can show before/after snapshots.
- Use append-only event semantics in the application service where implemented.
- Clearly label actors as synthetic/demo attribution, not verified identity.

## 17.2 Forecast Accuracy

Retain the existing `/forecasts/accuracy` route and current MAE/WAPE functionality.

Improve:

- Short description under page title and every chart/table.
- Filter alignment with Stockout Forecasts.
- Explain MAE units and WAPE percentage.
- Show horizon, evaluation points and forecast origin/date range.
- Explain low-sample limitations.
- Avoid claiming model accuracy from a single small synthetic test window.

## 17.3 Demand Anomalies

Retain `/anomalies` or the existing route.

Improve:

- Page title and concise description.
- Filters: facility, medicine, date range and anomaly type/severity.
- Table with date, facility, medicine, observed demand, baseline, deviation, anomaly type, stockout impact and details.
- Distinguish genuine zero consumption from missing data.
- Explain why a data point was flagged.
- Do not infer an outbreak or clinical diagnosis from supply-consumption anomalies.

## 17.4 Resource Equity

Keep the existing Resource Equity page and place it under Intelligence.

Show only data-supported indicators, such as:

- Shortage exposure by facility.
- Allocation/transfer history.
- Facilities repeatedly receiving fewer feasible allocations.
- Distance/route constraints where available.
- Distribution of shortage burden.

Explain the fairness inputs and assumptions. Fairness must never override hard medicine safety, donor reserve, expiry, transport or batch constraints.

## 17.5 System Status

Retain the current `/system` route as a small utility item near the bottom of the sidebar.

Show API/database connectivity, demo business date, current data mode, optional AI provider status and application version. Do not show secrets or internal environment values.

---

# 18. Reusable UI components to implement/refine

Build or refine shared components instead of styling every page independently:

- `AppShell`
- `SidebarGroup`
- `SidebarNavItem`
- `TopBar`
- `DemoEnvironmentBanner`
- `PageHeader`
- `WidgetHeader` (title + short description + optional action)
- `GlobalFilterBar`
- `FilterSelect`
- `SearchInput`
- `MetricCard`
- `StatusBadge`
- `RiskBadge`
- `StockHealthBar`
- `DataFreshnessLabel`
- `DataQualityIndicator`
- `ScrollableTablePanel`
- `StickyTableHeader`
- `EmptyState`
- `ErrorState`
- `LoadingSkeleton`
- `Tooltip`
- `SlideOverDrawer` (supports left-side entry)
- `ConfirmationDialog`
- `ChartPanel`
- `TableChartToggle`
- `Pagination`
- `ActivityList`
- `ResponsiveTableOrCards`

Keep component APIs small, typed and consistent. Reuse the existing component library and styling system where practical; do not install another UI framework just for these components.

---

# 19. Data/API integration rules

Before adding endpoints, inspect the existing FastAPI routes and response schemas.

- Preserve existing endpoints when they already provide the needed data.
- Document current endpoint/response behaviour in `docs/API_CONTRACT.md`.
- If a missing field or filter is genuinely required, propose a minimal additive API change.
- Coordinate backend/frontend changes through the contract owner.
- Use TanStack Query (if already installed) for server state, caching and invalidation.
- Ensure Overview global filters are propagated consistently to all affected queries.
- Query keys must include filter state.
- After simulated proposal/approval/reset, invalidate and refresh the affected queries.
- Do not calculate risk or procurement values independently in React.
- Do not use hardcoded fallback data that looks like live API output.
- If fallback/sample mode is used, label it clearly.
- Use correct loading, empty, error and stale-data UI.
- Add cancellation/debouncing for search if useful.
- Avoid excessive refetching on every render.

Backend changes should be limited to actual missing filters, summary aggregations, detail responses or workflow support required by the upgraded UI.

---

# 20. Responsive layout and overflow standards

Test at minimum:

| Viewport | Expected behaviour |
|---|---|
| 1920×1080 | Full sidebar, spacious dashboard, no page horizontal overflow |
| 1600×900 | Full desktop layout |
| 1366×768 | Procurement and all tables fit or scroll only inside their local wrapper |
| 1024×768 | Collapsed/compact sidebar or reduced layout; no page overflow |
| 768×1024 | Tablet navigation and stacked widget columns |
| 390×844 | Mobile drawer navigation, stacked panels/cards and reachable table details |

Global requirements:

- No `document.body`/document horizontal scrollbar at tested sizes.
- `min-width: 0` on flexible layout children where needed.
- Grid uses `minmax(0, 1fr)` for flexible tracks.
- Avoid fixed viewport-width children inside a shell that already has a sidebar.
- Long medicine/facility text wraps intentionally without forcing columns to grow indefinitely.
- Use responsive table column priority and row details.
- Use touch-friendly controls.
- Drawers and dialogs fit the viewport and scroll internally.

---

# 21. Parallel implementation plan using GitHub Copilot Free

This is an existing application upgrade, not a clean-start scaffold. Use two parallel Copilot sessions for independent work, subject to the Free plan's current AI-credit allowance and VS Code capability. Copilot Free uses automatic model selection; do not specify Sonnet/Opus/Haiku or assume a model picker is available.

Use VS Code Copilot local Agent sessions, not paid cloud agent functionality. Check the signed-in Free account's current AI-credit usage before launching sessions.

## 21.1 Roles

**Coordinator / primary session**

Owns:

- Read-only baseline audit and source of truth documents.
- Current route map and API contracts.
- Shared design tokens/global shell contract.
- Global CSS/layout integration.
- Cross-page integration and final QA.
- Git integration and commits on `main`.

**Session A — Navigation, Overview and shared shell**

Owns (after baseline audit and contracts):

- Sidebar grouped navigation.
- Active/collapsed/mobile navigation states.
- Overview global filters.
- Overview KPI cards and composition.
- Overview Pending Approvals/Consumption Trend row.
- Overview Critical Stockout/Upcoming Expiry row.
- Overview Critical Items, Facility Stock Health and Recent Activity layout.
- Widget title/description pattern for Overview.

Do not modify backend services or shared API schemas without asking.

**Session B — Operational page layout and tables**

Owns (after baseline audit and contracts):

- Facilities page toolbar/table/detail preservation.
- Inventory table and left-side detail drawer.
- Stockout Forecast table/details.
- Expiry table/details.
- Procurement layout/overflow fix, filters, Breakdown and Create Proposal controls.
- Approvals Transfers/Procurement tabs and detail view.
- Widget descriptions and reusable table patterns inside owned page paths.

Do not modify the global AppShell/sidebar or shared global CSS without asking.

**Follow-on parallel pass (after Sessions A and B are integrated):**

- Session A can improve Digital Twin 2D/3D layout and selected facility panel.
- Session B can improve Crisis Lab, AI Copilot, Audit Trail, Forecast Accuracy, Anomalies and Resource Equity UI.
- Coordinator handles backend/API adjustments and shared tokens.

Do not keep more than two AI sessions active initially if credits are limited. Do not create duplicate work.

## 21.2 Worktree isolation

If multiple sessions edit the same repository concurrently, use separate local Git worktrees or separate isolated working directories. Each session must work only on its assigned paths. Do not run concurrent edits in the same shared files.

- Main working directory: coordinator/integration branch `main`.
- Worktree A: temporary local UI/navigation/Overview branch.
- Worktree B: temporary local operational-page branch.
- Initial audit is read-only.
- Integrate reviewed changes locally into `main`.
- Remove temporary local worktrees and branches after integration.
- Push only `main` to the public remote.

The final GitHub remote must have exactly one branch.

If worktrees or multi-session agent support are unavailable in the current VS Code/Copilot Free environment, use two separate VS Code windows with separate local worktrees. Do not claim parallel work occurred unless both sessions actually ran.

## 21.3 Shared file ownership

| File group | Owner |
|---|---|
| `docs/**`, route/API map, task board | Coordinator |
| Global design tokens and root CSS | Coordinator |
| `AppShell`, global sidebar, shared top bar | Session A |
| Overview page and Overview-specific components | Session A |
| Facilities, Inventory, Forecasts, Expiry, Redistribution, Procurement, Approvals page-specific files | Session B |
| Digital Twin components in follow-on pass | Session A |
| Crisis Lab, Copilot, Audit, Accuracy, Anomaly, Equity page-specific files in follow-on pass | Session B |
| Backend routes/services/models/migrations | Coordinator unless a separate backend task is explicitly assigned |

If a page uses shared components, workers should request a small component/API change from the owner rather than editing the same shared file.

## 21.4 Each worker task must be bounded

Every task prompt must include:

- Exact objective.
- Exact allowed paths.
- Read-only files to inspect.
- Excluded paths.
- Existing behaviour to preserve.
- Expected UI/interaction changes.
- API contract assumptions.
- Acceptance checklist.
- Exact test/build commands.
- Required final report.

Each session must report files changed, behaviour preserved, behaviour added, tests/commands actually executed, exact pass/fail output, visual issues remaining and any API/contract requests.

---

# 22. Implementation milestones for this upgrade

These are upgrade milestones, not the original clean-start M0–M12. Complete them in sequence where dependencies require, while running independent work in parallel.

## U0 — Baseline capture and no-regression audit

- Inspect the existing frontend/backend and current routes.
- Run the current application and record existing behaviour.
- Capture baseline screenshots for Overview, Facilities, Inventory, Forecasts, Expiry, Redistribution, Procurement, Approvals, Digital Twin, Crisis Lab, Copilot, Audit, Accuracy, Anomalies, Equity and System Status.
- Record API endpoints used by each page.
- Run current test/build commands.
- Identify the exact Procurement horizontal-overflow element.
- Create `docs/UPGRADE_BASELINE.md` and `docs/UPGRADE_TASK_BOARD.md`.

**Gate:** No code changes until baseline and route/API map are captured.

## U1 — Design tokens, shell and sidebar groups

- Refine `#172B3A` sidebar and palette.
- Introduce widget header/title/description pattern.
- Group navigation exactly as Section 4.
- Improve active/hover/collapsed/mobile states.
- Style sidebar and table scrollbars.
- Fix shell `min-width`/grid/flex constraints.

**Gate:** Navigation works, current routes remain accessible, no page horizontal overflow caused by shell, visual consistency established.

## U2 — Overview global filter and dashboard composition

- Add Region, Facility, Trend Medicine and supported Time Period filters.
- Synchronise URL state and query parameters.
- Recompose KPIs, approval/consumption row, critical/expiry row, Critical Items, facility health/recent activity.
- Keep existing charts and data sources.
- Add fixed-height internal-scroll widget tables with sticky headers.

**Gate:** All Overview sections respond consistently to applicable filters; cards navigate to correctly filtered pages; no hardcoded metrics; no horizontal overflow.

## U3 — Operational table pattern and Facilities

- Build/refine common table header, filters, sticky headers, status badges, loading/empty/error states and responsive column rules.
- Upgrade Facilities toolbar/table/health bar.
- Preserve/verify facility detail route or drawer.

**Gate:** Search and all filters work; detail view still works; no broken routes; responsive test passes.

## U4 — Inventory and left-side detail drawer

- Upgrade inventory table and toolbar.
- Add accessible left-side slide-over for batch detail.
- Preserve batch/FEFO/condition data.

**Gate:** Every row's detail action opens the correct batch, drawer works with keyboard/Escape and does not widen the page.

## U5 — Stockout Forecasts, Forecast Accuracy and Anomalies

- Upgrade forecast filters/table/detail explanation.
- Preserve Forecast Accuracy page and its MAE/WAPE semantics.
- Upgrade Anomalies page with explanation and filters.
- Add route links between anomaly and affected forecast.

**Gate:** Values remain backend-derived; data quality/missing data is distinct from zero; accuracy metrics have correct units and sample counts.

## U6 — Expiry Intelligence

- Upgrade filters and batch table.
- Show FEFO position, free qty, projected consumed/residual and eligibility.
- Retain existing expiry chart/timeline where useful.

**Gate:** FEFO values match backend outputs and invalid batches are clearly ineligible.

## U7 — Redistribution, Resource Equity and Procurement

- Upgrade donor-recipient matching view and strategy breakdown.
- Retain Resource Equity and explain data inputs.
- Fix Procurement horizontal overflow at its source.
- Add required procurement filters and columns.
- Add working Breakdown and Create Proposal buttons per row.

**Gate:** Procurement document has no horizontal overflow at 1366×768 or 1920×1080; table details work; proposal creation updates the correct state and related views.

## U8 — Approvals and Activity/Audit

- Add/upgrade transfer and procurement approval tabs.
- Preserve simulated workflow and confirmation.
- Improve read-only Activity/Audit filters, table and before/after details.

**Gate:** Demo proposal state transitions and activity events are correct; audit is read-only; no real authorisation claims.

## U9 — Digital Twin 2D/3D visual upgrade

- Rework layout to left information panel and right map.
- Add 2D/3D toggle.
- Improve facility spacing, roads, kerbs, footpaths, intersections, natural tree distribution, plot boundaries and building design.
- Ensure facility selection updates left panel.
- Highlight route from donor to recipient.
- Add 2D fallback and performance controls.

**Gate:** 2D and 3D show consistent facility data; click interactions work; visual review passes; reduced-motion/keyboard alternatives exist; repository asset size remains safe.

## U10 — Crisis Lab, AI Copilot and System Status

- Improve Crisis Lab controls/results/comparison layout.
- Improve Copilot Q&A experience and backend evidence display.
- Preserve System Status and provider fallback state.

**Gate:** Scenario is isolated from base data; Copilot numbers are backend-derived; fallback is clearly labelled; system-status page remains accurate.

## U11 — Final responsive, accessibility, performance and regression audit

- Run visual audit on every route.
- Fix all page-level horizontal overflow.
- Improve scrollbars consistently.
- Verify fixed-height dashboard table scrolling.
- Test all interactive controls.
- Run frontend/backend tests and golden workflows.
- Complete six-criteria evidence matrix.
- Check GitHub repository size and one remote branch.

**Gate:** No P0/P1 defect, no core workflow regression, no browser page horizontal overflow at required viewports, and all remaining P2/P3 issues documented.

---

# 23. Acceptance criteria and quality gates

## 23.1 Global UI acceptance

- Every page has a page title and concise description.
- Every widget has a title and short purpose description.
- Sidebar groups exactly match the agreed information architecture.
- Active item, hover, collapsed and mobile navigation states work.
- Typography, spacing, colour, borders, buttons and tables are consistent.
- Scrollbars are thin, visible and visually consistent.
- No main document horizontal overflow at target viewports.
- Nested table scrolling is contained and usable.
- No decorative element obscures data.
- Every button has a real action or is explicitly disabled.

## 23.2 Overview acceptance

- Region, Facility, Trend Medicine and supported time filter appear above KPIs.
- Global filter state is URL/query-aware.
- All relevant Overview widgets use consistent filter scope.
- KPI values come from APIs.
- Cards navigate to corresponding details.
- Pending Approvals is left of Consumption Trend on desktop.
- Critical Stockout Risks is beside Upcoming Expiry on desktop.
- Critical Items remains present with fixed height/internal scroll.
- Facility Stock Health is beside Recent Activity on desktop.
- All widget descriptions are present.

## 23.3 Procurement acceptance

- Facility/Medicine, Supplier, Raw Requirement, Suggested Order, Lead Time, Expected Arrival, Risk, Breakdown and Create Proposal are available.
- Filters work and are responsive.
- Breakdown displays calculation inputs and assumptions.
- Create Proposal performs a validated simulated action.
- Two row actions remain compact and accessible.
- No browser-level horizontal scrollbar at 1366×768 or 1920×1080.
- No clipped column header/content.
- At narrower widths, the table uses a contained local scroller or row details/cards.

## 23.4 Digital Twin acceptance

- 2D and 3D toggle works.
- Selected facility details appear in the left panel.
- Map occupies the right/main area.
- Hospitals are visually separated.
- Roads, junctions, kerbs, footpaths, trees and boundaries form a coherent environment.
- 3D uses restrained materials/lighting and does not look like a toy scene.
- Facility clicks and route highlighting work.
- 2D fallback is available.
- 3D is lazy-loaded and resource-cleaned on unmount.

## 23.5 Functional/regression acceptance

- Existing calculations are not changed by UI-only work.
- Existing API contracts remain compatible unless a documented change is approved.
- Filters use the correct source of truth.
- Detail panels show the selected record.
- Approvals refresh affected data.
- Simulation does not mutate base inventory.
- Audit trail remains read-only.
- Forecast accuracy and anomalies remain accessible.

---

# 24. Testing and verification plan

## 24.1 Before each milestone

- Run existing tests/build.
- Record baseline results.
- Capture relevant current page screenshot.

## 24.2 During each milestone

- Run targeted tests after each bounded change.
- Inspect changed file list and diff.
- Check TypeScript/lint/build errors.
- Confirm no unplanned API/DB changes.

## 24.3 Visual regression checklist

At each supported viewport, inspect:

- Sidebar grouping and scroll.
- Header alignment.
- Overview filter wrapping.
- KPI grid sizing.
- Overview two-column widget alignment.
- Fixed-height table scroll.
- Facilities health bar.
- Inventory left drawer.
- Forecast/Expiry table width.
- Procurement table and action buttons.
- Approvals tabs and detail drawer.
- Digital Twin left panel/right map.
- Crisis Lab controls.
- Copilot chat panel.
- Audit table.

Capture before/after screenshots. Do not mark a visual change complete based only on code review.

## 24.4 Horizontal overflow diagnostics

Add a temporary development diagnostic or Playwright assertion that checks:

```js
const hasDocumentHorizontalOverflow =
  document.documentElement.scrollWidth >
  document.documentElement.clientWidth;
```

If true, inspect the widest overflowing DOM element and report its selector, computed width and parent chain. Do not silence the test with global clipping.

A table's own scroll container may have `scrollWidth > clientWidth`; that is permitted only when the horizontal scroll is contained inside the table wrapper and the page/document has no horizontal overflow.

## 24.5 Accessibility checks

- Keyboard tab through sidebar, filters, table actions and drawers.
- Escape closes drawers/dialogs.
- Focus returns to the element that opened the drawer.
- Form inputs have accessible labels.
- Status text is not colour-only.
- Charts have text/table alternatives.
- Contrast is checked.
- Reduced motion is respected.
- Run axe or equivalent automated checks on representative pages if already available or add a minimal compatible test dependency only after approval.

---

# 25. GitHub Copilot Free workflow and credit control

- Use Copilot Free's automatic model selection; do not ask for Sonnet/Opus/Haiku selection.
- Use VS Code local Copilot Agent sessions, not paid cloud agents.
- Start with two independent sessions: Session A and Session B.
- Check current AI-credit availability before launching tasks.
- Avoid repeating full-repository audits.
- Use bounded, path-specific prompts.
- Require exact command/test results.
- If the Free AI-credit allowance is exhausted, stop AI agent calls and use normal tests/manual work; do not incur paid usage.
- Do not spawn extra sessions for tiny cosmetic edits.

Official references to re-check for current plan capability:

- https://docs.github.com/en/copilot/get-started/plans
- https://docs.github.com/en/copilot/concepts/billing-and-usage/individuals/billing
- https://code.visualstudio.com/docs/agents/run/agents-window
- https://code.visualstudio.com/docs/agents/run/subagents
- https://code.visualstudio.com/docs/agents/run/agent-harnesses

---

# 26. Copy/paste worker task specifications

These are task contracts for the two Copilot sessions. The coordinator must first complete U0 and provide the route/API map. Workers must not begin by rebuilding the app.

## Session A — Sidebar, Overview and global shell

**Objective:** Improve the existing application navigation and Overview dashboard without changing backend business logic.

**Read first:**

- This upgrade plan.
- `docs/UPGRADE_BASELINE.md`.
- Existing route definitions.
- Existing Overview components and API hooks.
- Existing shared design tokens/components.

**Allowed ownership:**

- Sidebar/navigation components and navigation config.
- Overview page/components.
- Overview-specific styles/hooks.
- Do not edit root/global CSS or API contracts without coordinator approval.

**Tasks:**

1. Group sidebar items into Monitor, Intelligence, Actions, Simulation, Assist and Governance; keep System Status as a bottom utility item.
2. Preserve existing route paths and direct navigation.
3. Improve collapse/mobile/active/hover states.
4. Add Overview global filters for Region, Facility, Trend Medicine and supported Time Period.
5. Ensure applicable widgets use consistent filter state.
6. Recompose KPI row, Pending Approvals + Consumption Trend row, Critical Stockout Risks + Upcoming Expiry row, Critical Items and Facility Stock Health + Recent Activity row.
7. Add title and one-line description to each widget.
8. Add fixed-height internal-scroll table bodies and sticky headers where specified.
9. Keep existing metrics/charts and use actual APIs.
10. Add responsive behaviour.

**Exclusions:**

- No backend changes.
- No business calculation changes.
- No authentication/login.
- No global CSS changes without coordinator approval.
- No fake metric data.

**Acceptance:**

- Every sidebar route works.
- Overview filters update all applicable widgets.
- KPI cards navigate correctly.
- Widget descriptions are present.
- Layout matches Section 6.
- No document horizontal overflow at target viewports.
- Existing Overview interactions remain functional.

**Report:** Files changed, routes tested, APIs used, tests executed, actual output, visual issues remaining.

## Session B — Operational pages and Procurement overflow

**Objective:** Improve existing operational tables and page details while preserving backend calculations.

**Read first:**

- This upgrade plan.
- `docs/UPGRADE_BASELINE.md`.
- `docs/API_CONTRACT.md`.
- Existing page components and data hooks.

**Allowed ownership:**

- Facilities page-specific components/styles.
- Inventory page-specific components/styles.
- Stockout Forecasts page-specific components/styles.
- Expiry page-specific components/styles.
- Redistribution page-specific components/styles.
- Procurement page-specific components/styles.
- Approvals page-specific components/styles.
- Page-specific drawers and table helpers only when no shared-file collision occurs.

**Tasks:**

1. Upgrade Facilities search/filter/table/stock-health bar and preserve detail view.
2. Upgrade Inventory search/filter/table and implement left-side batch details drawer.
3. Upgrade Forecasts filters/table/reasons/data-quality presentation.
4. Upgrade Expiry filters/table/FEFO fields.
5. Upgrade Redistribution to show donor/recipient constraints, strategy comparison and explanation.
6. Fix Procurement horizontal overflow at its actual source.
7. Add Procurement filters and required columns.
8. Add `Breakdown` and `Create Proposal` actions side by side per row.
9. Upgrade Approvals with Transfers and Procurement tabs and detail review.
10. Ensure all page tables and filters are responsive and accessible.

**Exclusions:**

- No backend business logic changes.
- No shared API contract edits without approval.
- No sidebar/AppShell/global CSS edits.
- No login/auth.
- Do not remove current charts or useful controls without equivalent replacement.

**Acceptance:**

- Existing data values remain backend-derived.
- Detail actions open the correct selected record.
- Procurement no longer creates document-level horizontal scrolling.
- Procurement has both actions and both function.
- Page filters work.
- Current routes remain available.
- Responsive tests pass.

**Report:** Files changed, page interactions preserved/added, overflow diagnosis, exact viewport tests, exact test/build results, remaining issues.

## Follow-on Session A — Digital Twin

- Improve 2D/3D layout with left facility panel/right map.
- Add realistic spacing, roads, kerbs, footpaths, junctions, trees, landscaped edges and consistent hospital architecture.
- Make building click update facility details.
- Keep 2D fallback and reduce motion support.
- Optimise/lazy-load and check asset licence/size.

## Follow-on Session B — Crisis Lab, Copilot and governance views

- Improve Crisis Lab layout and scenario comparison.
- Improve Q&A Copilot UI and evidence-linked responses.
- Improve read-only Audit Trail, Forecast Accuracy, Anomalies and Resource Equity presentation.
- Preserve System Status.

---

# 27. Final release checklist

## Visual

- [ ] Sidebar grouped exactly as specified.
- [ ] Sidebar active/collapsed/mobile states work.
- [ ] Scrollbars are thin, consistent and visible.
- [ ] Every page has a title and short description.
- [ ] Every widget has title and short description.
- [ ] Overview composition matches the approved layout.
- [ ] Overview global filters work.
- [ ] Dashboard table widgets have fixed/max-height internal scrolling.
- [ ] Full-page tables remain readable and responsive.
- [ ] Procurement has no document-level horizontal scrollbar.
- [ ] Procurement Breakdown and Create Proposal controls work.
- [ ] Inventory left-side drawer works.
- [ ] Digital Twin 2D/3D split layout and selected facility panel work.
- [ ] 3D kerbs, footpaths, junctions, trees and building spacing look coherent.
- [ ] Crisis Lab, Copilot, Audit, Accuracy, Anomalies, Equity and System Status remain accessible.

## Functionality and regression

- [ ] No login or protected routes added.
- [ ] Existing routes and useful functionality preserved.
- [ ] API data is not replaced by hardcoded metrics.
- [ ] All buttons have meaningful actions.
- [ ] Filters use correct query state.
- [ ] Drawers/dialogs are accessible.
- [ ] Approval actions remain simulated.
- [ ] Audit Trail is read-only.
- [ ] Simulation does not mutate baseline data.
- [ ] Forecast, FEFO, redistribution and procurement calculations are unchanged unless a documented defect was fixed and tested.

## Quality and submission

- [ ] Code quality checks pass.
- [ ] Security checks pass for synthetic demo scope.
- [ ] Efficiency checks pass.
- [ ] Backend/frontend/E2E tests run and results are recorded.
- [ ] Accessibility checks run and critical issues are fixed.
- [ ] Problem-statement traceability matrix is current.
- [ ] No P0/P1 defects remain.
- [ ] Repository remains below 10 MB including Git history.
- [ ] Public remote has only `main`.
- [ ] No secrets, node_modules, virtual environments, large 3D assets or build outputs are committed.

---

# 28. Final instruction to the implementation lead

Treat this as an **incremental upgrade of the running MediRelay Sentinel website**.

The supplied screenshots are visual references for the current implementation and its observed issues. Do not recreate the screenshots pixel-for-pixel; implement the improved requirements described here while preserving useful existing behaviour.

Start with U0: inspect the current source, routes, API calls, current page behaviour and the Procurement overflow root cause. Then coordinate Session A and Session B on independent UI tasks. Keep changes small, test after each task, review the diff, integrate carefully and run regression tests.

Do not rebuild the app. Do not change backend calculations merely to make the UI look better. Do not hide overflow with global clipping. Do not replace real data with mock data. Do not claim that a visual or functional change is complete until it has been run and checked.

**Success means the existing application becomes clearer, more polished, responsive and reliable—without losing the functions that already work.**
