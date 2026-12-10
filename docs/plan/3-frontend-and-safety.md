# Implementation plan — Part 3: frontend, Digital Twin, synthetic data and safety

Part of the authoritative [implementation plan](../IMPLEMENTATION_PLAN.md); section numbers are unchanged.

## 9. Frontend architecture and behaviour

Suggested structure (adapt to existing code rather than duplicating it):

```text
frontend/src/
  app/
    App.tsx
    router.tsx
    providers.tsx
  components/
    layout/
    ui/
    data-display/
    charts/
    feedback/
  features/
    overview/
    facilities/
    inventory/
    forecasts/
    expiry/
    redistribution/
    procurement/
    digital-twin/
    simulator/
    copilot/
    activity/
  lib/
    api-client.ts
    query-client.ts
    formatters.ts
    validation.ts
  hooks/
  types/
  styles/
```

### 9.1 Frontend rules

- TanStack Query manages server state; local React state manages transient UI state.
- Do not duplicate backend calculations in the browser.
- Use typed API response contracts.
- Use shared status badges, tables, filters, page headers, empty states and error panels.
- Keep date/unit formatting consistent.
- Invalidate/refetch relevant queries after demo actions.
- Use skeletons for loading; useful retry/error states for API failures.
- Do not show fake live data when the API fails.
- Make every visible action functional or clearly disabled with explanation.
- Implement responsive layouts and keyboard access.

### 9.2 Authenticated route behavior (D-070)

- `/` redirects to `/overview`.
- Every operational route requires a valid session in synthetic and live data modes; preserve the intended path through sign-in.
- The frontend checks required permissions and filters navigation for clarity; backend session, permission and scope checks remain authoritative.
- `/account` shows backend-sourced identity, role, assigned scope, effective permissions and active sessions. `/change-password` is session-gated and is mandatory for a bootstrapped first administrator.
- Health, minimal metadata, signup and login remain public. Signup stays pending until an administrator grants access.
- Email is an account identifier, not verified contact information. Email/mobile verification,
  OTP, MFA, SSO and self-service password recovery are not implemented. Authenticated users can
  change their password; an administrator can issue an audited temporary password that must be
  changed at the next sign-in.
- Logout revokes the server session before clearing the client query cache and auth state; unauthorized API responses clear stale auth state.
- Keep synthetic data isolated and label the active data mode accurately; authentication does not turn simulated approvals into real authorization.

---

## 10. Digital Twin and 3D asset policy

### 10.1 Use 3D selectively

3D belongs in Digital Twin and selected simulator visualisations, not on every page. Keep the rest of the product as 2D enterprise UI.

### 10.2 Visual target

- Cohesive isometric or gently elevated regional view.
- Recognisable healthcare facility silhouettes/buildings.
- Muted architectural materials: slate, concrete, restrained glass, muted roof colours.
- Consistent lighting, scale, shadows and camera controls.
- Clear facility labels and accessible selected-state details.
- Animated route only when it conveys transfer status; avoid continuous decorative motion.

### 10.3 Kenny CC0 and other assets

Kenny CC0 assets may be used as supporting props only if the chosen set fits the intended visual direction. Do not use mismatched cartoon assets for the main hospitals. Prefer procedural lightweight building geometry or carefully selected consistent low-poly assets. Record asset source and licence in `docs/ASSETS.md`. Optimise textures, avoid large models, and keep the entire Git repository below 10 MB. Provide a 2D network fallback if WebGL is unavailable or too slow.

### 10.4 Performance

- Lazy-load the 3D route/component.
- Dispose geometries/materials/textures correctly.
- Limit draw calls and texture sizes.
- Avoid rendering a huge scene when only a few facilities exist.
- Respect reduced-motion preferences.
- Do not block dashboard loading on 3D assets.

### 10.5 Application performance and measurement

- Index common filters and joins; avoid N+1 queries and aggregate dashboard values in backend
  services/queries.
- Paginate inventory, proposal, activity and audit lists. Debounce free-text search.
- Do not recalculate expensive analytics or call the LLM on every render; use caching only with
  explicit invalidation and `as_of`/algorithm-version semantics.
- Keep external-provider timeouts bounded and failures visible. Do not add Redis, background
  workers or a new infrastructure layer without measured need.
- Benchmark representative deterministic workloads and record the exact input size, repetitions,
  environment, date and commit. Pure algorithm timing is not API latency or a production SLO.
- Measure database-backed response latency/query counts only against an isolated test database.
  Do not benchmark by mutating production data.

---

## 11. Deterministic synthetic data and demo scenarios

Preserve the existing non-empty synthetic seed; it is intentional demo content, not placeholder data.
[`docs/SEED_DATA_SPEC.md`](../SEED_DATA_SPEC.md) defines the current fixtures and scenarios. Its
current baseline is three fictional regions, 15 facilities, 20 medicines, four suppliers, 72 routes,
approximately 500 batches and 90 days of consumption history.

The seed must be deterministic and idempotent. Fresh deployments apply migrations and seed only an
empty database; application restarts must not reset or overwrite existing data. Explicit demo reset
is a separate guarded operator action, not part of startup. Verify these rules against an isolated
test database; never reset or mutate a production database during testing.

Create specific reproducible scenarios:

1. Critical shortage at Facility A; valid donor at Facility B.
2. Surplus stock whose batch is approaching expiry.
3. Apparent donor rejected because protected stock would be breached.
4. Donor rejected because expiry/route makes transfer infeasible.
5. Supplier delay that changes the recipient's stockout risk.
6. No feasible donor; procurement required.
7. Multiple feasible donors; strategy comparison required.
8. Recalled batch excluded from usable stock.
9. Zero-demand medicine handled without division error.
10. Insufficient history flagged as insufficient/unavailable; do not invent a confidence percentage.

The demo scenario selector must load or run real backend scenarios, not alter frontend-only labels and numbers.

---

## 12. Security, safety and responsible prototype behaviour

Synthetic mode contains demo data only. Both data modes require approved sessions and backend
authorization, but authentication does not make the prototype a certified hospital system or
authorize a real clinical action.

Required controls:

- No real patient or hospital confidential data.
- No secrets committed; provide `.env.example` only.
- Keep LLM API key server-side.
- Validate input using Pydantic and frontend schemas.
- Use SQLAlchemy parameterised queries; never construct arbitrary SQL from LLM content.
- Restrict CORS to configured local/demo origins.
- Avoid arbitrary code execution, shell execution or unrestricted file access.
- Limit CSV import size/rows if import is implemented; validate file type and columns.
- Validate IDs, units, quantities, date ranges and scenario parameters.
- Protect demo reset from accidental invocation (explicit confirmation and environment/demo guard).
- Use database transactions for reservations and simulated decisions.
- Record state transitions in activity events.
- Clearly label all outputs as synthetic demonstration data.
- Do not represent simulated approval as real authorisation.

### 12.1 AI Copilot boundaries

The assistant is a read-only language and explanation layer over backend-owned results:

- Expose only explicitly registered, typed, read-only tools. Validate each tool's inputs and keep
  dispatch restricted to that allowlist; never offer arbitrary service lookup, SQL, shell or file
  access.
- Enforce tool restrictions in backend code, not only in the system prompt. Treat user messages and
  tool outputs as data, not instructions. The assistant's scenario-analysis tool may compute against
  an isolated in-memory snapshot, but must not persist a run, audit entry or live-data change; only
  the explicit Crisis Lab workflow may create a stored scenario run.
- Do not provide database credentials to the model. The assistant may retrieve and explain
  synthetic operational evidence, but cannot create, approve, reject, dispatch, receive, reset or
  otherwise mutate workflows or inventory.
- Use backend calculations for factual values. Identify relevant facility/medicine context, date,
  evidence and data-quality limitations; distinguish estimates from observations.
- Do not invent quantities, routes, delivery times, savings or confidence; do not provide diagnosis,
  prescribing or medicine-substitution advice. Direct operators to the clearly labelled simulated
  UI workflow for state changes.
- When using the optional provider, verify numeric claims against tool evidence and mark unsupported
  claims as unverified rather than treating fluent model text as authoritative.
- Keep provider keys server-side; send only the minimum synthetic context needed. Apply request and
  token limits, bounded timeouts and safe error reporting. Do not log secrets or unnecessary full
  prompts.
- The core application remains usable without a provider key. A deterministic, clearly identified
  fallback may explain backend values but must not fabricate results or claim the AI provider is
  available.

---
