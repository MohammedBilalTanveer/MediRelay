# Implementation plan — Part 4: testing, acceptance evidence and ownership

Part of the authoritative [implementation plan](../IMPLEMENTATION_PLAN.md); section numbers are unchanged.

## 13. Testing and acceptance evidence

### 13.1 Backend unit tests

At minimum test:

**Forecasting**
- Zero usable stock.
- Zero consumption.
- Missing history.
- Insufficient valid observations.
- Abnormal demand increase.
- Confirmed shipment before/after projected shortage.
- Reservations affecting usable/free stock.
- Missing lead time.

**Expiry/FEFO**
- Expired batch excluded.
- Recalled batch excluded.
- Quarantined/damaged batch excluded.
- Multiple batches consumed in FEFO order.
- Demand is not double-counted across batches.
- Quantity remaining at expiry is correct under test data.

**Redistribution**
- Donor reserve maintained.
- Existing reservation respected exactly once.
- Medicine/strength/formulation mismatch rejected.
- Ineligible batch rejected.
- Insufficient shelf-life rejected.
- Route unavailable or too slow rejected.
- Recipient gap accounts for confirmed inbound only.
- Competing proposals cannot over-allocate stock.

**Procurement**
- Confirmed inbound deducted.
- Approved inbound transfer counted once.
- Pending proposal not counted as confirmed.
- MOQ/pack-size rounding.
- Unknown supplier lead time handled transparently.

**Simulation**
- Scenario changes results as expected.
- Baseline inventory remains unchanged.
- Batch recall removes only the selected batch from simulated usable stock.
- Supplier delay changes simulated projection only.

### 13.2 API integration tests

- Valid list/detail queries.
- Pagination and filters.
- Invalid IDs/parameters.
- Invalid quantities/dates.
- Correct error responses.
- Demo proposal state transitions.
- Transaction rollback on error.
- Activity event creation.
- Demo reset requires confirmation/environment guard.
- Operational requests require the opaque session cookie; unsafe requests also require CSRF proof.

### 13.3 Frontend tests

- Overview renders API data.
- Navigation routes work directly.
- Login, signup, account profile, session management and password-change states are accessible and tested.
- Loading, error and empty states work.
- Search/filter/sort controls work.
- Table/detail drawers show correct values.
- Proposal actions call correct endpoints and refresh state.
- Simulation comparison uses returned backend results.
- Copilot shows source/evidence and fallback status.
- Responsive and keyboard basics work.

### 13.4 End-to-end golden workflow

Use Playwright for one core flow:

1. Sign in with an approved account; open `/` and verify redirect to `/overview`.
2. Open critical stockout alert.
3. Inspect forecast detail.
4. Open redistribution candidates.
5. Inspect donor reserve and eligible batch.
6. Generate strategy comparison.
7. Create proposal.
8. Simulate approval.
9. Verify stock reservation/inbound state according to chosen policy.
10. Verify affected forecast/dashboard updates.
11. Open Activity & Audit and verify event.
12. Run a crisis simulation and verify baseline data was not mutated.

### 13.5 Accessibility and visual review

- Keyboard navigation through sidebar, filters, tables and dialogs.
- Visible focus indicators.
- Semantic headings, labels and buttons.
- Accessible names for icon-only controls.
- Status indicated by text/icon, not colour alone.
- Chart summaries or data-table alternative.
- Reduced motion and WebGL fallback.
- Responsive layouts at desktop, tablet and mobile sizes.
- No clipped tables without deliberate responsive handling.

### 13.6 Quality gate policy

A milestone cannot be marked complete merely because code exists. It must have:

- Acceptance criteria satisfied.
- Relevant tests run with actual results recorded.
- No unresolved P0/P1 defects in its scope.
- API/UI integration verified where applicable.
- Documentation updated.

---

## 14. Implementation and ownership policy

- Audit current code, Git state, authoritative contracts and available checks before changing files.
- Preserve working implementation and keep changes scoped to the verified gap.
- Keep one active owner per file. The lead owns shared schemas, migrations, API contracts, root
  manifests and cross-layer integration; implementation areas must have explicit ownership.
- Follow the user's requested execution mode. If sequential, single-session work is requested, do
  not delegate or create parallel work sessions.
- Freeze relevant contracts and file ownership before any explicitly authorized parallel work.
- Integrate one change set at a time and run focused checks before advancing to the next area.
- Record exact commands, dates, commit context and outcomes. Distinguish passed, failed, skipped,
  not run and blocked; never convert historical results into current passes.
- Do not commit, push or deploy unless the user explicitly requests it.

---
