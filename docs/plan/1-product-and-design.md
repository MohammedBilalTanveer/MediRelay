# Implementation plan — Part 1: purpose, repository approach, workflow and visual design

Part of the authoritative [implementation plan](../IMPLEMENTATION_PLAN.md); section numbers are unchanged.

## 0. Purpose and non-negotiable decisions

MediRelay Sentinel is an AI-assisted healthcare medicine supply intelligence platform. It connects synthetic inventory and consumption records across healthcare facilities to predict shortages, identify expiry exposure, find safe redistribution opportunities, recommend procurement, compare strategies and simulate supply-chain disruptions.

The application must demonstrate working decision logic, not merely display attractive dashboards or chatbot-generated claims.

### 0.1 Product decisions

1. **Authenticated operational access.** Synthetic and live data modes require an approved account, server-side session, role/permission checks and facility scope for operational pages/APIs. Health, minimal metadata, signup and login remain public. Signup requests approval; it does not grant access. See D-070 and `docs/API_CONTRACT.md`.
2. **Synthetic demo by default.** Do not use real patient data, real hospital credentials or sensitive operational data in the public demo. Keep live-data configuration and its database isolated from synthetic demo data.
3. **Simulated approvals only.** Proposal review, approval and rejection are demo operations. Label them clearly as simulated. Never claim a physical transfer, purchase or hospital authorisation occurred.
4. **Python is the source of truth for calculations.** The LLM may interpret user questions and explain verified results. It must not independently invent quantities, stock availability, transfer feasibility or procurement requirements.
5. **Backend-driven interface.** All KPI values, charts, tables and recommendations must come from backend APIs or explicitly labelled synthetic/demo data. No disconnected hardcoded dashboard metrics.
6. **Professional healthcare operations UI.** The design should be restrained, information-dense, readable, responsive and consistent. Avoid generic white SaaS templates, excessive gradients, neon colours, toy-like illustrations and decorative-only interactions.
7. **Selective 3D.** 3D is for the Healthcare Network Digital Twin and selected Crisis Simulator views. Operational tables, forms, charts and approvals remain 2D.
8. **Execution mode follows the user's instruction.** Keep one active owner per file and integrate changes sequentially; do not delegate when the task requires a single-session workflow.
9. **Preserve existing work.** Existing scaffold, M1 foundation, WA-1 forecasting, M2 schema/seed, WA-2 expiry work and M3 pages must be audited before any rewrite.
10. **Do not claim completion without evidence.** Every milestone has acceptance criteria and tests.

### 0.2 Explicit non-goals

Do not build a patient-facing medicine marketplace, diagnosis or treatment system, electronic medical record, real procurement gateway, real shipment booking system, real-time hospital integration, external identity provider/SSO, MFA, automated password reset or autonomous medicine transfer execution. These are outside the current scope.

### 0.3 Priority definitions

- **P0 — Mandatory:** safety, data integrity, core supply-chain workflow, and release-critical behavior.
- **P1 — Core differentiators:** forecasting, expiry, redistribution, procurement, scenario isolation,
  explainability, accessibility, and CI coverage required for a credible submission.
- **P2 — Stretch/quality improvements:** enhancements pursued after P0/P1 behavior is correct and verified.

Do not trade correctness, synthetic-data safety, accessibility, or verification quality for additional
features. A test being present is not evidence that the requirement passed.

---

## 1. Current repository state and recovery-first approach

The following work has been reported as started or completed. Treat this as an audit checklist, not as proof that the implementation is correct.

| Reported work | Required action |
|---|---|
| Project scaffold (M0) | Inspect and preserve valid setup |
| Frontend/backend foundation (M1) | Run and verify both applications |
| WA-1 forecasting engine | Audit algorithms, edge cases and tests; preserve good code |
| M2 schema, seed and analytics inputs | Verify relationships, constraints and deterministic seed output |
| M3 authenticated operational boundary and read APIs | Verify authenticated synthetic and live operational access; preserve public health/metadata and valid read APIs |
| WA-2 expiry engine | Audit FEFO logic, expiry calculations and tests |
| M3 frontend shell and pages | Verify `/` redirects to `/overview`, then login gates operational pages in both modes; verify account controls and current page quality |
| Gates, docs and local M3 commit | Inspect actual Git status/history and update documentation |

### 1.1 First actions

Before source edits:

- Inspect the repository tree and important configuration files.
- Run `git status`, `git branch -a`, `git log --oneline -10` and check remotes.
- Inspect frontend and backend package/dependency files.
- Inspect database models, migrations, seed scripts and existing data.
- Inspect WA-1 and WA-2 source and tests.
- Run existing tests and record the baseline results.
- Start the frontend and backend, if possible, and record current failures.
- Capture the current routes and list pages that exist.
- Verify D-070 consistently: authenticated operational access in both data modes, while health,
  minimal metadata, signup and login remain public and simulated mutations remain demo-only.
- Identify oversized files/assets that threaten the 10 MB repository limit.

Create `docs/PROJECT_STATE.md` with:

- Verified existing functionality.
- Broken/incomplete functionality.
- Files and modules to preserve.
- Duplicate or obsolete implementations.
- Baseline test results.
- Known setup blockers.
- Recommended repairs ordered by severity.

Do not delete or rewrite existing code before this audit is complete.

---

## 2. Product persona and end-to-end workflow

### 2.1 Primary persona

**Regional Healthcare Supply Coordinator / Hospital Pharmacy Coordinator** — a person responsible for observing inventory across facilities, identifying shortage risks, understanding expiry exposure, reviewing proposed transfers and planning replenishment.

### 2.2 Main workflow

1. Sign in with an approved account and open the Overview page.
2. Identify critical stockout and expiry alerts.
3. Open a facility and inspect medicine-level stock and batch information.
4. Inspect the forecast and understand why a shortage is predicted.
5. Find candidate donor facilities for the same medicine.
6. Validate donor reserve, batch status, expiry and transport feasibility.
7. Generate and compare redistribution strategies.
8. Compare redistribution-only and redistribution-plus-procurement options.
9. Create a simulated proposal.
10. Review and simulate approval or rejection.
11. Update demo reservations/transfer state safely.
12. Recalculate relevant views and inspect the activity record.
13. Optionally introduce a disruption in the Crisis Simulator and compare the baseline with the simulated outcome.

The complete workflow must be demonstrable without a presenter explaining hidden steps.

---

## 3. Visual design specification

### 3.1 Design identity

**Clinical Operations Console** — a professional interface for regional healthcare supply operations. It should look like a credible hospital logistics/operations application, not a consumer health app and not a flashy AI landing page.

Suggested design tokens (adjust slightly only if contrast/accessibility testing requires it):

| Token | Value | Usage |
|---|---|---|
| `app-bg` | `#F1F4F6` | Cool-grey main background |
| `surface` | `#F8FAFB` | Primary panels and cards |
| `surface-raised` | `#FFFFFF` | Tables, menus and dialogs where needed |
| `sidebar` | `#172C3B` | Deep navy navigation |
| `primary` | `#397B96` | Restrained clinical blue actions |
| `secondary` | `#548C88` | Teal secondary emphasis |
| `text-primary` | `#202F3A` | Main text |
| `text-muted` | `#687984` | Supporting text |
| `border` | `#D9E1E6` | Dividers and card borders |
| `critical` | `#B95757` | Critical risks |
| `warning` | `#B9823D` | Warnings |
| `healthy` | `#54816B` | Healthy/complete status |

Use Inter or a similarly readable sans-serif. Use consistent spacing, compact but readable tables, subtle borders, restrained shadows and modest corner radii. Use colour plus text/icon labels; never communicate status by colour alone.

### 3.2 Explicitly avoid

- Entirely pure-white pages with no visual hierarchy.
- Neon blue/purple gradients and decorative gradient blobs.
- Excessive glassmorphism or blur panels.
- Oversized headings and oversized empty KPI cards.
- Random accent colours or inconsistent icon styles.
- Toy-like 3D buildings and cartoonish hospital scenes.
- Unnecessary animation or motion.
- Fake charts and invented metrics.
- Buttons that look functional but do nothing.
- Placeholder content presented as live/real data.

### 3.3 App shell

- Collapsible deep-navy left sidebar.
- Product identity: MediRelay Sentinel.
- Compact top header with current page title, network/demo indicator, optional global search, notifications/activity entry and a demo-data reset action where appropriate.
- Main content area on cool-grey background.
- Consistent page header with title, short description, filters and primary action.
- Contextual detail drawer or side panel for selected facility, medicine or proposal.
- Responsive tablet/mobile navigation.
- Account menu exposes the signed-in user's profile/access details, password change, active
  sessions and sign-out. This verifies the application's authenticated account, not a person's
  real-world identity or clinical authority.

### 3.4 Navigation

1. Overview
2. Facilities
3. Medicine Inventory
4. Stockout Forecasts
5. Expiry Intelligence
6. Redistribution
7. Procurement
8. Digital Twin
9. Crisis Simulator
10. AI Copilot
11. Activity & Audit
12. Admin Users (visible only to users with the required administrative permission)

All pages must be reachable directly and through navigation. `/` should redirect to `/overview`.

### 3.5 Page-level requirements

#### Overview / Network Command Center

- KPI cards: facilities monitored, medicines monitored, critical stockout risks, high-risk medicines, expiry-risk batches/units, feasible redistribution opportunities, procurement recommendations, pending demo proposals.
- Network risk distribution.
- Consumption trend with time range control.
- Facility health comparison.
- Critical alert list with medicine, facility, days of cover, risk reason and action link.
- Recent activity.
- Clickable KPI cards that navigate to meaningful filtered pages.
- Values must be computed by backend queries/services.

#### Facilities

- Search, filter, sort and paginate facilities.
- Facility type, region/location, operational/demo status and summary stock health.
- Facility detail view with inventory summary, demand profile, shortage risks, expiry risks, incoming/outgoing proposals and activity.
- Facility comparison for a selected medicine.

#### Medicine Inventory

- Catalogue view and batch-level view.
- Search by medicine name/identifier; filter by facility, risk, expiry range and status.
- Display strength, formulation, unit, batch, quantity, expiry, condition and availability state.
- Distinguish on-hand, usable, reserved, protected and transferable stock.
- Do not collapse different strengths/formulations into a single interchangeable medicine.

#### Stockout Forecasts

- Risk table with medicine, facility, usable stock, days of cover, projected stockout date, supplier lead time, forecast-data quality and recommended next step.
- Detail page with historical consumption, projected daily inventory, confirmed inbound shipments and forecast explanation.
- Configurable observation windows and assumptions where useful.
- Clearly flag insufficient history and unavailable lead-time data.

#### Expiry Intelligence

- Batch expiry windows (e.g. 7/30/60 days), expiry exposure quantities and facility filters.
- FEFO projected depletion timeline.
- Batch eligibility and reasons a batch is excluded.
- Potential redistribution candidates only after demand, batch and route checks.

#### Redistribution

- Recipient shortage list.
- Candidate donor list and donor reserve calculation.
- Eligible batch selector/details.
- Transport-lane estimate and expected arrival.
- Proposed quantity and after-transfer stock position.
- Multi-strategy comparison.
- Explanation of selected and rejected donors.
- Proposal creation and simulated review/approval/rejection.

#### Procurement

- Purchase candidates, projected demand, target stock, usable stock, confirmed inbound, approved incoming transfers, net requirement, supplier lead time, MOQ and pack-size rounding.
- Explain whether redistribution could reduce procurement.
- Mark unknown supplier details as unknown rather than inventing them.

#### Digital Twin

- Interactive regional network view with facility nodes/buildings.
- Facility health indicators and selection.
- Potential/approved route highlighting.
- Right-side facility detail panel.
- Legend and accessible text/table alternative.
- Data is loaded from actual facility/network APIs.

#### Crisis Simulator

- Scenario controls and input validation.
- Baseline versus simulated results.
- Affected facilities and medicines.
- Recomputed forecasts, transfer options and procurement needs.
- Explicit banner that the scenario is hypothetical.
- Ability to reset or compare scenarios.

#### AI Copilot

- Context-aware questions using current facility/medicine/filter/scenario context.
- Suggested prompts for stockout, expiry, redistribution and procurement.
- Evidence-backed answer with values returned by backend tools.
- Show which facility/medicine and time horizon the answer covers.
- LLM unavailable state and deterministic demo fallback clearly labelled.

#### Activity & Audit

- Chronological list of proposal creation, simulated approval/rejection, scenario execution, demo-state reset and other meaningful events.
- Show the authenticated actor and scope for operator actions. Retain `Demo Operator`,
  `Seed history — simulated` and `System` only for synthetic seed/system attribution; do not
  present these labels as verified human identity or real-world approval.
- Include timestamp, entity, action, previous/new state where appropriate and reference ID.

---
