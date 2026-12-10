# MediRelay Sentinel — Assumptions and Limitations

## Data boundaries
- **All data is synthetic.** Facilities, the "Northvale", "Southmoor" and "Tidewater" regions, coordinates, routes, distances, suppliers, batches, consumption and users are fictional. No patient data, no real hospital, no real supplier.
- Medicine names are generic essential-medicine presentations used only as catalogue labels. The system gives **no clinical, dosage or substitution advice** and never treats different presentations as interchangeable.
- Synthetic coordinates are labelled simulated; the Digital Twin is a schematic network, not a geographic map.

## Modelling assumptions
- Demand forecast is a transparent flat baseline (weighted 30/7-day observed means). No seasonality, trend or outbreak modelling. The Forecast Accuracy page compares this policy-default weighting with 30-day-only and 7-day-only baselines using rolling-origin backtests on synthetic history; this does not train a model or calibrate weights against external clinical evidence.
- Missing consumption days are excluded, not treated as zero; imputed days are excluded by default.
- Supplier shipments in this dataset carry no batch/expiry details; inbound with unknown expiry is assumed to outlast the projection horizon and is consumed after known-expiry stock. It is never transfer-eligible.
- Transport times are synthetic route attributes in whole days plus a 1-day handling policy. No real routing, traffic or vehicle capacity.
- A procurement order is assumed to be placed on the business date; arrival = business date + lead time. Unknown lead time → no arrival date is shown.
- No cost, price or budget data exists, so no strategy is ranked on cost.
- Seeded inventory ledger: each batch starts with an `opening_balance` movement dated D−30 (current on-hand plus later dispatches); daily consumption is recorded in `consumption_records` but not posted as per-batch ledger movements (D-038).
- Protected (reserve) stock = demand over replenishment lead time + safety buffer. A central store with near-zero issue history therefore protects little stock; this is by design and visible in the evidence.

## Product limitations
- Prototype decision support only — not an EMR, clinical decision system, ERP or live dispatch system. Dispatch, receipt and ordering are **simulated** state changes.
- **Authentication and approvals (D-070):** every operational route and API requires an active
  server-side session and backend authorization in both synthetic and live data modes. Signup
  remains pending until administrator approval. Health, minimal metadata, signup and login are
  public. Transfer/procurement approvals remain simulated operator actions labelled
  `Demo Operator — simulated`; they are not verified identity authorisations. Mutations operate
  only in `APP_MODE=demo`. Authentication does not establish regulatory compliance or production
  readiness.
- **Identity limitations:** administrators can review pending signups and manage account roles,
  status and facility memberships through the protected Admin Users interface/API. Initial
  administrator access is provisioned through the bootstrap CLI and requires a forced password
  change. There is no MFA/SSO, email verification or self-service password recovery; administrator
  password resets return a one-time temporary password for out-of-band delivery.
- **Rate limiting:** public API write/compute POSTs share an in-process per-client limit of 20
  requests per 300 seconds; the limit resets on restart and is not shared across instances. The
  client is the TCP peer, or the address appended by `TRUSTED_PROXY_HOPS` trusted proxies (D-076).
  On the hosted Render deployment requests that come through the Vercel rewrite are keyed by
  Vercel's egress address, so those browsers share one budget; this hosted chain has not been
  verified from the development environment.
- **Administrator scope:** organization administrators manage operational accounts in their
  organization only; accounts holding `system_admin` or `organization_admin` are managed by system
  administrators (D-075).
- **Browser security policy:** the Content-Security-Policy in `frontend/vercel.json` is enforced
  (D-077). It was verified with Playwright against `vite preview` serving the same headers, not by
  observing the hosted Vercel deployment.
- No claim of healthcare regulatory compliance, WCAG certification or production readiness.
- No forecast accuracy figure is claimed unless produced by the P1 backtesting module, and then only for the synthetic dataset.
- The AI Copilot (M10) is optional; when no provider key is configured the deterministic fallback is used and labelled.
