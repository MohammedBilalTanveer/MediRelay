# MediRelay Sentinel — Assumptions and Limitations

## Data boundaries
- **All data is synthetic.** Facilities, the "Northvale", "Southmoor" and "Tidewater" regions, coordinates, routes, distances, suppliers, batches, consumption and users are fictional. No patient data, no real hospital, no real supplier.
- Medicine names are generic essential-medicine presentations used only as catalogue labels. The system gives **no clinical, dosage or substitution advice** and never treats different presentations as interchangeable.
- Synthetic coordinates are labelled simulated; the Digital Twin is a schematic network, not a geographic map.

## Modelling assumptions
- Demand forecast is a transparent flat baseline (weighted 30/7-day observed means). No seasonality, trend or outbreak modelling. Weights are policy defaults pending backtesting (P1).
- Missing consumption days are excluded, not treated as zero; imputed days are excluded by default.
- Supplier shipments in this dataset carry no batch/expiry details; inbound with unknown expiry is assumed to outlast the projection horizon and is consumed after known-expiry stock. It is never transfer-eligible.
- Transport times are synthetic route attributes in whole days plus a 1-day handling policy. No real routing, traffic or vehicle capacity.
- A procurement order is assumed to be placed on the business date; arrival = business date + lead time. Unknown lead time → no arrival date is shown.
- No cost, price or budget data exists, so no strategy is ranked on cost.
- Seeded inventory ledger: each batch starts with an `opening_balance` movement dated D−30 (current on-hand plus later dispatches); daily consumption is recorded in `consumption_records` but not posted as per-batch ledger movements (D-038).
- Protected (reserve) stock = demand over replenishment lead time + safety buffer. A central store with near-zero issue history therefore protects little stock; this is by design and visible in the evidence.

## Product limitations
- Prototype decision support only — not an EMR, clinical decision system, ERP or live dispatch system. Dispatch, receipt and ordering are **simulated** state changes.
- No login (D-044): anyone who can reach the app can read the synthetic data and, in `APP_MODE=demo`, perform simulated actions. Approvals are simulated operator actions labelled `Demo Operator — simulated`, not verified identity authorisations. This is acceptable only because every record is synthetic; it is not a model for a real deployment. In-memory rate limiting resets on restart.
- No claim of healthcare regulatory compliance, WCAG certification or production readiness.
- No forecast accuracy figure is claimed unless produced by the P1 backtesting module, and then only for the synthetic dataset.
- The AI Copilot (M10) is optional; when no provider key is configured the deterministic fallback is used and labelled.
