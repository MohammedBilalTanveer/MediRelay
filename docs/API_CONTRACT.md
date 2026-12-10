# MediRelay Sentinel — API Contract (FROZEN v1.3, authenticated data modes, 2026-12-09)

**Status:** Frozen. Changes need a `docs/DECISIONS.md` entry approved by the lead.
**Source of truth in code:** Pydantic schemas in `backend/app/schemas/` (lead-owned), mirrored in `frontend/src/types/api/` (lead-owned). Formulas and enums: `docs/DOMAIN_RULES.md`.
**Milestone tags:** `[M3]` etc. = milestone that implements the endpoint. `[P1]` = differentiator. An endpoint that is not implemented yet is **not mounted** (404) — never a placeholder success.

---

## 1. Conventions

- Base path `/api/v1` (except `GET /health`). JSON only. Max request body 1 MB (413 `PAYLOAD_TOO_LARGE`).
- IDs: opaque UUID strings. Dates `YYYY-MM-DD`; timestamps ISO 8601 UTC (`...Z`).
- **Data-mode access (D-044, D-068, D-070):** both synthetic and live operational APIs require an active server-side session and backend authorization. Health, minimal metadata, signup and login are public. Signup creates a pending account; it does not grant access. Demo actions still require `APP_MODE=demo` and use simulated attribution. One active role assignment is allowed per account; explicit facility memberships provide additional facility scope (D-071).
- Quantities: integers in the medicine's `base_unit`. Rates: numbers rounded to 2 dp.
- Never returned: password hashes, secrets, stack traces, raw SQL.

### 1.1 Error shape

```ts
type ErrorResponse = { error: { code: ErrorCode; message: string; details: Record<string, unknown> } };
```

| HTTP | `code` | When |
|---|---|---|
| 401 | `AUTHENTICATION_REQUIRED` / `INVALID_CREDENTIALS` | Missing/expired session for an operational API or invalid login |
| 403 | `DEMO_ACTIONS_DISABLED` | A state-changing demo action while `APP_MODE` is not `demo` |
| 403 | `PERMISSION_DENIED` / `FACILITY_SCOPE_VIOLATION` / `ORGANIZATION_SCOPE_VIOLATION` / `CSRF_VALIDATION_FAILED` | Permission/scope denial or invalid CSRF token/origin |
| 404 | `NOT_FOUND` | Absent record. |
| 409 | `INVALID_STATE_TRANSITION` / `REVALIDATION_FAILED` / `CONCURRENT_MODIFICATION` / `BATCH_IDENTITY_CONFLICT` | State machine / concurrency / revalidation |
| 413 | `PAYLOAD_TOO_LARGE` | Body > 1 MB |
| 422 | `VALIDATION_ERROR` / `PROPOSAL_VALIDATION_FAILED` | Invalid request data / business validation at creation |
| 429 | `RATE_LIMITED` | Login, public API state-changing/compute-heavy POST budget or assistant-specific limit; public API budget is 20 requests per 300 seconds and includes `Retry-After` |
| 500 | `INTERNAL_ERROR` | Unexpected; generic message only |

`REVALIDATION_FAILED` and `PROPOSAL_VALIDATION_FAILED` put `{"reason_codes": [...], "failed_checks": [{"check": str, "reason_code": str, "detail": str}]}` in `details`.

### 1.2 Pagination and sorting

Query `page` (≥1, default 1), `page_size` (1–100, default 25). Response:

```ts
type Page<T> = { items: T[]; total: number; page: number; page_size: number };
type AnalyticsPage<T> = Page<T> & { meta: AnalyticsMeta };
```

### 1.3 Shared types

```ts
type UUID = string; type ISODate = string; type ISODateTime = string;
type Warning = { code: string; message: string };
type AnalyticsMeta = {
  as_of: ISODate; algorithm_version: string;
  policy: Record<string, number | string | boolean>;
  assumptions: string[]; limitations: string[]; warnings: Warning[]; reason_codes: string[];
};
type FacilityRef = { id: UUID; code: string; name: string; facility_type: FacilityType; status: FacilityStatus };
type MedicineRef = { id: UUID; code: string; name: string; strength: string; dosage_form: string;
                     route: string; base_unit: string; storage_requirement: StorageRequirement };
type ActorLabel = string;  // simulated label or server-derived authenticated display name
type RiskCounts = { critical: number; high: number; medium: number; low: number; unknown: number };
```

All enums (`Role`, `FacilityType`, `BatchStatus`, `TransferStatus`, …) are exactly the values in `DOMAIN_RULES.md` §1.

---

## 2. Data-mode and authorization boundary (D-044, D-068, D-070)

- `APP_DATA_MODE=synthetic` serves only synthetic data. Every operational API requires an active session and the required permission/scope; facility selection is not an authorization boundary. Demo mutations additionally require `APP_MODE=demo`.
- `APP_DATA_MODE=live` also requires an active user session for operational APIs. The backend enforces account status, assigned roles/permissions and organization/facility scope; frontend route gating is not an authorization boundary.
- `GET /health` and `GET /api/v1/meta` are public bootstrap/health endpoints. Signup and login are public; all other authentication endpoints and all operational APIs require a valid session. `POST /auth/signup` creates a pending account and does not grant access.
- Authentication uses opaque server-side sessions in an HttpOnly cookie, CSRF protection for every unsafe operational/API request, password hashing, login throttling, idle/absolute expiry and session revocation. There is no email verification, MFA, email-delivered or self-service password-reset flow; administrators can issue a one-time temporary password through the protected control plane.
- `backend/scripts/bootstrap_admin.py` is the one-time first-administrator provisioning path for either data mode. It refuses to overwrite an existing active administrator and marks the new account as requiring a password change.
- Live-data and synthetic-demo databases/configuration must remain isolated; never seed or reset a live-data database with demo data.
- State-changing endpoints (simulated approve/reject/cancel/dispatch/receive, procurement order/receive, batch status, scenario runs, demo reset) require `APP_MODE=demo`; otherwise 403 `DEMO_ACTIONS_DISABLED`. They also require a valid session, CSRF proof, permission and scope where applicable; demo reset requires the administrative `user.role.assign` permission.
- All POST/PUT/PATCH/DELETE requests under `/api/v1` share an in-process budget of 20 requests per client IP per 300 seconds. This also covers compute-heavy POST endpoints, so switching mutation routes does not provide a separate budget. The assistant retains its own limit. These controls are per process and are not a production-grade distributed abuse barrier. The client IP is the TCP peer unless `TRUSTED_PROXY_HOPS` is set; then the entry the outermost trusted proxy appended to `X-Forwarded-For` is used, and only when the peer is a private or loopback address `[D-076]`.
- Every `/api/` response (except the development-only `/api/docs` page) carries `Cache-Control: no-store` and `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` in addition to `nosniff`, `X-Frame-Options: DENY` and `Referrer-Policy: no-referrer` `[D-078]`.
- Audit rows carry `actor_type` (`demo_operator` | `system` | `seed`) and `actor_label`; proposals carry `created_source` and `reviewed_by_label`.
- The assistant is read-only.

---

## 3. Endpoints

The endpoint sections are split by area; section numbers are unchanged.

| File | Sections |
|---|---|
| [1-accounts.md](api/1-accounts.md) | 3.1 Health and metadata; 3.2 Authentication and accounts; 3.2a Administrator account lifecycle |
| [2-analytics.md](api/2-analytics.md) | 3.3 Dashboard; 3.3a Consumption trend; 3.4 Facilities; 3.5 Medicines; 3.6 Inventory; 3.7 Forecasts; 3.8 Expiry; 3.9 Anomalies; 3.9a Forecast backtest; 3.9b Resource equity |
| [3-workflows.md](api/3-workflows.md) | 3.10 Redistribution; 3.11 Transfers; 3.12 Procurement |
| [4-network-simulation-assistant.md](api/4-network-simulation-assistant.md) | 3.13 Network / Digital Twin; 3.14 Simulations; 3.15 Assistant; 3.16 Audit; 3.17 Demo data reset |
