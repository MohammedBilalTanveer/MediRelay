# MediRelay Sentinel — API Contract (FROZEN v1.3, authenticated data modes, 2026-12-09)

**Status:** Frozen. Changes need a `docs/DECISIONS.md` entry approved by the lead.
**Source of truth in code:** Pydantic schemas in `backend/app/schemas/` (lead-owned), mirrored in `frontend/src/types/api.ts` (lead-owned). Formulas and enums: `docs/DOMAIN_RULES.md`.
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

### 3.1 Health and metadata `[M1]`

`GET /health` → 200 `{ status: "ok", database: "ok" }` | 503 `{ status: "degraded", database: "unavailable" }`

`GET /api/v1/meta` (public)
```ts
{ app_name: "MediRelay Sentinel"; version: string; demo_mode: boolean;
  app_data_mode: "synthetic" | "live"; app_mode: "demo" | "live" | "readonly";
  demo_actions_enabled: boolean; business_date: ISODate;
  business_date_fixed: boolean /* D-027: true when APP_BUSINESS_DATE pins the clock */;
  ai_provider_status: "available" | "not_configured";
  supported_scenario_types: ScenarioEventType[]; algorithm_versions: Record<string, string>;
  data_notice: string /* "All facilities, medicines and records are synthetic." */ }
```

### 3.2 Authentication and accounts `[D-068, D-070]`

These endpoints are mounted under `/api/v1/auth`. Signup is available without a session; all
account/session endpoints except signup and login require an active session. Login sets the opaque
server-side session cookie and returns the same user/permission envelope as `/me`.

| Method and path | Request / response | Access |
|---|---|---|
| `POST /auth/signup` | `{ display_name, email, password, password_confirmation }` → 202 `{ status: "request_received" }` | Public; response does not disclose whether the email already exists |
| `POST /auth/login` | `{ email, password }` → `AuthMeResponse`; sets HttpOnly session cookie | Public; throttled |
| `GET /auth/me` | `AuthMeResponse` | Active session |
| `GET /auth/csrf` | `{ csrf_token }` | Active session |
| `POST /auth/logout` | `X-CSRF-Token` → `{ ok: true }` | Active session + CSRF |
| `POST /auth/change-password` | `{ current_password, new_password }` → `{ ok: true }` | Active session + CSRF |
| `GET /auth/sessions` | `{ items: AuthSessionOut[] }` | Active session; marks the current session |
| `DELETE /auth/sessions/{session_id}` | `X-CSRF-Token` → `{ ok: true }` | Own session + CSRF |

`AuthSessionOut` includes `is_current` so the account page can distinguish the browser session
without exposing cookie/session secrets. `SignupRequest` requires a password of at least 15 characters. Login failures return 401
`INVALID_CREDENTIALS`; excessive attempts return 429 `RATE_LIMITED`. Signup, login and password
validation errors use the standard error envelope. Session cookies are HttpOnly, SameSite=Lax,
and Secure in production. CSRF tokens are sent in the `X-CSRF-Token` header for protected
state-changing account requests.

```ts
type AuthUser = {
  id: UUID; email: string; display_name: string; status: string;
  must_change_password: boolean; organization_ids: UUID[]; facility_ids: UUID[];
  roles: string[]; permissions: string[];
};
type AuthMeResponse = { user: AuthUser; csrf_token: string };
```

### 3.2a Administrator account lifecycle `[D-071]`

All routes below require an authenticated session and CSRF validation for unsafe methods. The
router additionally requires `user.read` for the group; each operation has the narrower permission
shown. System administrators can manage all accounts. Organization administrators can manage only
accounts already in their organization scope; pending unassigned signup requests are visible only
to system administrators. Organization administrators also cannot see or manage accounts that hold
an administrative role (`system_admin` or `organization_admin`); those targets return 404 as if out
of scope `[D-075]`.

| Method and path | Request / response | Required permission |
|---|---|---|
| `GET /admin/users?status=&page=&page_size=` | `Page<AdminUserOut>`; status is `pending_approval`, `active`, `suspended`, `deactivated`, or omitted | `user.read` |
| `GET /admin/users/access-options` | `{ role_codes, organizations, facilities }` | `user.read` |
| `GET /admin/users/{user_id}` | `AdminUserOut` | `user.read` |
| `POST /admin/users/{user_id}/activate` | `AdminRoleAssignment` → `AdminUserOut` | `user.approve` |
| `POST /admin/users/{user_id}/reject` | `{ reason }` → `AdminUserOut` | `user.approve` |
| `PUT /admin/users/{user_id}/role` | `AdminRoleAssignment` → `AdminUserOut` | `user.role.assign` |
| `POST /admin/users/{user_id}/role/revoke` | `{ reason }` → `AdminUserOut` | `user.role.assign` |
| `POST /admin/users/{user_id}/suspend` | `{ reason }` → `AdminUserOut` | `user.suspend` |
| `POST /admin/users/{user_id}/deactivate` | `{ reason }` → `AdminUserOut` | `user.deactivate` |
| `POST /admin/users/{user_id}/password-reset` | `{ reason }` → `{ temporary_password, must_change_password: true }` | `user.password.reset` |
| `POST /admin/users/{user_id}/memberships` | `{ facility_id, reason }` → `AdminUserOut` | `user.membership.assign` |
| `DELETE /admin/users/{user_id}/memberships/{facility_id}` | `{ reason }` → `AdminUserOut` | `user.membership.assign` |

`AdminRoleAssignment` is `{ role_code, organization_id, facility_id, facility_ids, reason }`.
Only `system_admin` may assign `system_admin`; organization administrators may grant only the
allowlisted operational roles within their organization. Role changes and revocations end the
user's sessions. Revoking a role also revokes active facility memberships, but leaves the account
status active and removes its operational access until an administrator assigns a role again.
Rejecting a pending signup sets status to `deactivated`. Administrators cannot modify their own
role/status or reset their own password; the last active system administrator cannot be disabled.
Every lifecycle action requires a 3–500 character reason and is audited. Password reset is
administrator-assisted: the temporary password is returned once and must be delivered out of
band; it is never included in an audit record.

```ts
type AdminUserOut = {
  id: UUID; email: string; display_name: string;
  status: "pending_approval" | "active" | "suspended" | "deactivated";
  must_change_password: boolean; last_login_at: ISODateTime | null; created_at: ISODateTime;
  role_code: string | null; role_organization_id: UUID | null; role_facility_id: UUID | null;
  organization_ids: UUID[]; facility_ids: UUID[];
};
```

### 3.3 Dashboard `[M3 counts, M4/M5 risk fields]`

`GET /api/v1/dashboard/summary?facility_id=&region=`
```ts
{ meta: AnalyticsMeta;
  kpis: { facilities_monitored: number; medicines_tracked: number; stockout_risk_counts: RiskCounts;
          expiry_at_risk_batches: number; pending_transfer_approvals: number;
          pending_procurement_approvals: number; pending_approvals: number;
          transfers_in_transit: number };
  critical_items: StockoutRiskRow[];      // top 10 by S6 order
  facility_health: { facility: FacilityRef; risk_counts: RiskCounts }[];
  upcoming_expiry: ExpiryRiskRow[];       // top 10 by residual risk
  recent_activity: AuditLogEntry[] }      // 5 newest
```
No unit totals across medicines (C8).

**D-058 additive (upgrade U2):** optional `window_days` query param (`7 | 30 | 90`, default `30`;
anything else → 422) and four extra `kpis` fields. Existing fields are unchanged.
**D-063 additive:** `pending_approvals` is the backend-calculated sum of pending transfer and
procurement proposals in the requested scope. The individual counts remain available for detail;
the frontend does not calculate the combined operational KPI.
```ts
kpis: { /* …existing… */
  window_days: number;                       // echo of the applied window
  approved_transfers_in_window: number;      // transfers touching the scope (donor or recipient)
                                             // with status approved|dispatched|received and
                                             // reviewed_at date >= as_of - (window_days - 1)
                                             // (no upper bound: demo actions happen after the
                                             // fixed business date)
  demand_anomalies_in_window: number;        // anomaly rows (default detector settings) in scope
                                             // with date in [as_of - (window_days - 1), as_of]
                                             // (the default detector looks back 30 days, so
                                             // window_days=90 counts at most the last 30 days)
  procurement_actions: number }              // current recommendations in scope with
                                             // recommendation_status = order_recommended
```

### 3.3a Consumption trend `[D-058, upgrade U2]`

`GET /api/v1/consumption/trend?medicine_id=&facility_id=&region=&window_days=`
`medicine_id` is required (one medicine only, so quantities are never summed across medicines, C8).
`window_days` ∈ `7 | 30 | 90` (default `30`, else 422). Unknown medicine/facility → 404.
The window ends on the last day the forecast uses as history (the day before the business date)
and covers `window_days` consecutive days; every day appears once, oldest first.
```ts
{ meta: AnalyticsMeta;
  medicine: MedicineRef;
  unit: string;                       // medicine.base_unit
  window_days: number;
  start_date: ISODate; end_date: ISODate;
  facilities_in_scope: number;        // active + inactive facilities matching facility_id/region
  points: { date: ISODate;
            quantity: number | null;  // sum of reported quantities for that day; null when no
                                      // facility in scope reported (missing ≠ zero)
            facilities_reported: number;   // records with data_status <> 'missing'
            facilities_missing: number }[]; // in-scope facilities with no row or 'missing'
  total_reported_quantity: number;
  average_daily_quantity: number | null } // mean over days with quantity !== null, 2 dp
```

### 3.4 Facilities `[M3]`

`GET /api/v1/facilities?search=&facility_type=&status=&region=&page=&page_size=` → `Page<FacilitySummary>`
```ts
type FacilitySummary = FacilityRef & { region: string; priority_tier: number; has_cold_chain_storage: boolean;
  latitude: number; longitude: number; location_is_synthetic: true; risk_counts: RiskCounts | null };
```
`GET /api/v1/facilities/{facility_id}` → `FacilitySummary & { open_transfers_in: number; open_transfers_out: number; batch_count: number }`

`GET /api/v1/facilities/{facility_id}/inventory-summary` →
```ts
{ meta: AnalyticsMeta; facility: FacilityRef; items: {
    medicine: MedicineRef; on_hand_total: number; usable_quantity: number; reserved_quantity: number;
    usable_available_quantity: number; blocked_quantity: number; expired_quantity: number;
    batch_count: number; nearest_expiry: ISODate | null;
    days_of_cover: number | null; risk_level: StockoutRiskLevel }[] }
```

### 3.5 Medicines `[M3]`

`GET /api/v1/medicines?search=&is_active=&storage_requirement=&page=&page_size=` → `Page<Medicine>`
```ts
type Medicine = MedicineRef & { active_ingredient: string; units_per_pack: number | null; is_active: boolean };
```
`GET /api/v1/medicines/{medicine_id}` → `Medicine`

### 3.6 Inventory `[M3]`

`GET /api/v1/inventory?facility_id=&medicine_id=&status=&expiring_within_days=&search=&sort=&page=&page_size=`
`sort ∈ expires_on | -expires_on | batch_number | on_hand_quantity | -on_hand_quantity` (default `expires_on`). `search` matches batch number, medicine name/code, facility name/code.
→ `Page<BatchRow>`
```ts
type BatchRow = { id: UUID; facility: FacilityRef; medicine: MedicineRef; batch_number: string;
  manufactured_on: ISODate | null; expires_on: ISODate; days_to_expiry: number;
  on_hand_quantity: number; reserved_quantity: number; available_quantity: number;
  status: BatchStatus; is_usable: boolean; is_expired: boolean;
  storage_condition_status: string | null; source_reference: string | null /* D-040 */ };
```
`GET /api/v1/inventory/batches/{batch_id}` → `BatchRow & { fefo_position: number | null; reservations: Reservation[]; movements: Movement[] /* newest 50 */ }`
`fefo_position` is the 1-based position among currently usable batches for the same facility and
medicine, ordered by expiry then batch ID; `null` means the batch is not in the usable FEFO sequence.
```ts
type Reservation = { id: UUID; transfer_proposal_id: UUID; proposal_code: string; quantity: number;
                     status: ReservationStatus; created_at: ISODateTime; released_at: ISODateTime | null };
type Movement = { id: UUID; movement_type: MovementType; quantity_delta: number; reference_type: string | null;
                  reference_id: UUID | null; business_date: ISODate; created_at: ISODateTime; actor_label: ActorLabel | null };
```
`POST /api/v1/inventory/batches/{batch_id}/status` `[M5]` body `{ status: BatchStatus; reason: string /*3–500*/ }` → `BatchRow`. Audit `BATCH_STATUS_CHANGED`.

### 3.7 Forecasts `[M4]`

`GET /api/v1/forecasts/stockout?facility_id=&medicine_id=&risk_level=&data_quality_status=&horizon_days=30&page=&page_size=` → `AnalyticsPage<StockoutRiskRow>` (S6 order; risk and data-quality filters are applied before pagination)
```ts
type StockoutRiskRow = { facility: FacilityRef; medicine: MedicineRef; usable_available_quantity: number;
  adjusted_adc: number | null; days_of_cover: number | null; projected_stockout_date: ISODate | null;
  days_until_stockout: number | null; lead_time_days: number | null; lead_time_known: boolean;
  risk_level: StockoutRiskLevel; data_quality_status: DataQualityStatus; reason_codes: string[] };
```
`GET /api/v1/forecasts/stockout/{facility_id}/{medicine_id}?horizon_days=30` →
```ts
{ meta: AnalyticsMeta; facility: FacilityRef; medicine: MedicineRef;
  quantities: { on_hand_total; usable_quantity; reserved_quantity; usable_available_quantity;
                blocked_quantity; expired_quantity };                      // all numbers
  demand: { adc_7: number | null; adc_30: number | null; adc_90: number | null;
            observed_days_7: number; observed_days_30: number; observed_days_90: number;
            imputed_days_30: number; missing_days_30: number; completeness_30: number;
            adjusted_adc: number | null; method: "weighted_30_7" | "adc_30_only" | "adc_7_only" | "undefined";
            weights: { adc_30: number; adc_7: number } };
  history: { date: ISODate; quantity: number | null; data_status: ConsumptionDataStatus }[];   // 90 days
  projection: ProjectionDay[];
  inbound: InboundEvent[];
  days_of_cover: number | null; projected_stockout_date: ISODate | null; days_until_stockout: number | null;
  reorder_point: number | null; lead_time_days: number | null; lead_time_known: boolean;
  safety_buffer_days: number; horizon_days: number; effective_horizon_days: number;
  risk_level: StockoutRiskLevel; data_quality_status: DataQualityStatus; explanation: string }
type ProjectionDay = { date: ISODate; opening_available: number; arrivals: number; expired: number;
                       consumed: number; unmet: number; closing_available: number };   // 2 dp
type InboundEvent = { source_type: "supplier_shipment" | "transfer"; source_id: UUID; reference_code: string;
  quantity: number; expected_arrival_date: ISODate; status: string;
  classification: "confirmed" | "conditional" | "proposed" | "overdue"; counted: boolean };
```

### 3.8 Expiry `[M5]`

`GET /api/v1/expiry/risks?facility_id=&medicine_id=&window_days=90&risk_level=&assessment_status=&data_quality_status=&page=&page_size=` → `AnalyticsPage<ExpiryRiskRow>`
```ts
type ExpiryRiskRow = { batch_id: UUID; batch_number: string; facility: FacilityRef; medicine: MedicineRef;
  expires_on: ISODate; days_to_expiry: number; on_hand_quantity: number; reserved_quantity: number;
  available_quantity: number; adjusted_adc: number | null;
  projected_consumed_before_expiry: number | null; projected_residual_at_expiry: number | null;
  assessment_status: ExpiryAssessmentStatus; risk_level: ExpiryRiskLevel | null;
  recommended_action: ExpiryRecommendedAction;  // E7 (D-087)
  data_quality_status: DataQualityStatus; reason_codes: string[] };
```

### 3.9 Anomalies `[P1, M6+]`

`GET /api/v1/anomalies?facility_id=&medicine_id=&page=&page_size=` (DOMAIN_RULES §20) → `AnalyticsPage<{ facility; medicine; date: ISODate; observed_quantity: number; baseline_median: number; mad: number; robust_z: number; deviation_abs: number; deviation_pct: number | null; window_days: number; projected_stockout_date: ISODate | null; projected_stockout_date_without_anomalies: ISODate | null; reason_codes: string[] }>`

### 3.9a Forecast backtest `[P1, D-052]`

`GET /api/v1/forecasts/backtest?facility_id=&medicine_id=&page=&page_size=` (DOMAIN_RULES §21) →
```ts
{ meta: AnalyticsMeta; origins: ISODate[]; horizon_days: 7; excluded_pairs: number;
  methods: { method: "weighted_30_7" | "adc_30_only" | "adc_7_only"; mae: number | null; wape: number | null; evaluated_points: number }[];
  pairs: { facility: FacilityRef; medicine: MedicineRef; mae: number; wape: number | null; evaluated_points: number }[];  // weighted_30_7, WAPE desc (nulls last)
  total: number; page: number; page_size: number }
```

### 3.9b Resource equity `[P1, D-052]`

`GET /api/v1/network/equity?lookback_days=30` (DOMAIN_RULES §22) →
```ts
{ meta: AnalyticsMeta; lookback_days: number;
  facilities: { facility: FacilityRef; region: string; priority_tier: number; critical_pairs: number; high_pairs: number;
                share_of_network_critical_high_pct: number; transfers_received: number; transfers_sent: number;
                inbound_pending: number; underserved: boolean; reason_codes: string[] }[] }  // facility code order
```

### 3.10 Redistribution `[M6]`

`GET /api/v1/redistribution/options?recipient_facility_id=&medicine_id=&horizon_days=30` →
```ts
{ meta: AnalyticsMeta;
  recipient: { facility: FacilityRef; medicine: MedicineRef; usable_available_quantity: number;
               adjusted_adc: number | null; projected_stockout_date: ISODate | null;
               recipient_gap: number; horizon_days: number };
  candidates: DonorCandidate[] }      // R7 order
type DonorCandidate = { donor: FacilityRef; status: "feasible" | "rejected"; is_preventive: boolean;
  transfer_quantity: number; route_id: UUID | null; estimated_transport_days: number | null;
  estimated_arrival_date: ISODate | null;
  batches: { batch_id: UUID; batch_number: string; expires_on: ISODate; available_quantity: number;
             absorbable_units: number; quantity: number }[];
  donor_usable_available_before: number; donor_protected_quantity: number | null; donor_surplus: number;
  donor_usable_available_after: number; units_rescued_from_expiry: number;
  reason_codes: string[]; warnings: Warning[] };
```
`GET /api/v1/redistribution/recipient-options?batch_id=&horizon_days=30` (R8) →
`{ meta; batch: BatchRow; candidates: { recipient: FacilityRef; status: CandidateStatus; is_preventive: boolean; transfer_quantity: number; estimated_arrival_date: ISODate | null; absorbable_units: number; recipient_gap: number; reason_codes: string[] }[] }`

`POST /api/v1/redistribution/optimise` `[P1 baseline, M6]` body `{ recipient_facility_id: UUID; medicine_id: UUID; horizon_days?: number }` →
```ts
{ meta: AnalyticsMeta; recipient: /* as in options */;
  plans: { code: StrategyCode; label: string; feasible: boolean;
           transfers: { donor: FacilityRef; quantity: number; estimated_arrival_date: ISODate;
                        batches: { batch_id: UUID; batch_number: string; quantity: number }[] }[];
           total_transfer_units: number; donors_used: number; latest_arrival_date: ISODate | null;
           procurement: { raw_quantity: number; suggested_quantity: number; supplier: { id; code; name } | null;
                          estimated_arrival_date: ISODate | null } | null;
           projected_unmet_units_after: number; expiry_units_rescued: number; is_preventive: boolean;
           reason_codes: string[] }[];
  recommended_plan_code: StrategyCode | null;   // null only when no plan is feasible (D-053)
  solver: { type: "deterministic_baseline"; status: "completed" } }
```

### 3.11 Transfers `[M7]` (`GET` list/detail from M6 for proposals)

`POST /api/v1/transfers` body
`{ donor_facility_id: UUID; recipient_facility_id: UUID; medicine_id: UUID; horizon_days?: number; items: { inventory_batch_id: UUID; quantity: number /*≥1*/ }[] /*1–10*/; notes?: string /*≤500*/ }`
→ 201 `TransferDetail`; 422 `PROPOSAL_VALIDATION_FAILED`.

`GET /api/v1/transfers?status=&facility_id=&medicine_id=&page=&page_size=` → `Page<TransferSummary>`
```ts
type TransferSummary = { id: UUID; proposal_code: string; donor: FacilityRef; recipient: FacilityRef;
  medicine: MedicineRef; status: TransferStatus; proposed_quantity: number;
  estimated_transport_days: number; proposed_arrival_date: ISODate; expected_arrival_date: ISODate | null;
  created_source: CreatedSource; created_at: ISODateTime; created_by_user_id: UUID | null;
  reviewed_by_label: ActorLabel | null; reviewed_by_user_id: UUID | null; reviewed_at: ISODateTime | null;
  dispatched_by_user_id: UUID | null; received_by_user_id: UUID | null };
type TransferDetail = TransferSummary & {
  items: { id: UUID; inventory_batch_id: UUID; batch_number: string; quantity: number; expiry_date_at_proposal: ISODate }[];
  decision_summary: string; evidence: DonorCandidate | SeededEvidence; algorithm_version: string; notes: string | null;
  reservations: Reservation[]; history: AuditLogEntry[];
  revalidation: { checked_at: ISODateTime; passed: boolean; reason_codes: string[] } | null };  // fresh for proposed/approved
// D-059: seeded history records (created_source = "seed") were not produced by the redistribution
// engine, so their evidence is only a labelled note, never candidate figures.
type SeededEvidence = { seeded: true; note: string };
```
`POST /api/v1/transfers/{id}/approve` `{ comment?: string }` · `/reject` `{ reason }` · `/cancel` `{ reason }` · `/dispatch-simulated` `{}` · `/receive-simulated` `{}` → `TransferDetail`. Errors per §1.1 and T1–T7.

### 3.12 Procurement `[M6 recommendations, M7 workflow]`

`GET /api/v1/procurement/recommendations?facility_id=&medicine_id=&recommendation_status=&supplier=&region=&search=&page=&page_size=` → `AnalyticsPage<ProcurementRecommendation>`
`supplier` is a case-insensitive substring match on supplier code/name; `region` is an exact,
case-insensitive facility-region match; `search` is a case-insensitive substring match across
facility, medicine, region and supplier identifiers/names. All filters combine before pagination;
totals reflect the filtered result set.
```ts
type ProcurementRecommendation = { facility: FacilityRef; medicine: MedicineRef;
  recommendation_status: ProcurementRecommendationStatus;
  lead_time_days: number | null; lead_time_known: boolean; review_period_days: number; planning_horizon_days: number;
  adjusted_adc: number | null; forecast_demand: number | null; safety_stock: number | null; target_stock: number | null;
  usable_available_quantity: number; qualifying_inbound_quantity: number; projected_expiry_loss: number | null;
  net_requirement: number | null; conditional_inbound_quantity: number; net_requirement_if_conditional_received: number | null;
  supplier: { id: UUID; code: string; name: string } | null; pack_size: number | null; minimum_order_quantity: number | null;
  suggested_order_quantity: number | null; estimated_arrival_date: ISODate | null;
  projected_stockout_date: ISODate | null; stockout_before_supplier_arrival: boolean;
  reason_codes: string[]; warnings: Warning[] };
```
`POST /api/v1/procurement/proposals` `{ facility_id; medicine_id; quantity: number /*≥1*/; supplier_id?: UUID; justification?: string }` → 201 `ProcurementProposal`
`GET /api/v1/procurement/proposals?status=&facility_id=&page=&page_size=` → `Page<ProcurementProposal>` · `GET /api/v1/procurement/proposals/{id}`
```ts
type ProcurementProposal = { id: UUID; proposal_code: string; facility: FacilityRef; medicine: MedicineRef;
  status: ProcurementStatus; requested_quantity: number; recommended_quantity: number | null;
  supplier: { id; code; name } | null; estimated_lead_time_days: number | null; reason_summary: string;
  evidence: ProcurementRecommendation; shipment_id: UUID | null;
  created_source: CreatedSource; created_at: ISODateTime; created_by_user_id: UUID | null;
  reviewed_by_label: ActorLabel | null; reviewed_by_user_id: UUID | null; reviewed_at: ISODateTime | null;
  ordered_by_user_id: UUID | null; received_by_user_id: UUID | null;
  history: AuditLogEntry[] };
```
`POST /api/v1/procurement/{proposal_id}/approve` `{ comment? }` · `/reject` `{ reason }` · `/cancel` `{ reason }` · `/order-simulated` `{}` · `/receive-simulated` `{ batch_number; expires_on; manufactured_on? }` → `ProcurementProposal`

### 3.13 Network / Digital Twin `[M8, P1]`

`GET /api/v1/network/overview` →
```ts
{ meta: AnalyticsMeta; coordinate_system: "schematic_normalised"; location_is_synthetic: true;
  nodes: { facility: FacilityRef; layout: { x: number; y: number } /* 0..1 */; latitude: number; longitude: number;
           has_cold_chain_storage: boolean; risk_counts: RiskCounts; expiry_at_risk_batches: number;
           surplus_medicine_count: number }[];
  edges: { route_id: UUID; from_facility_id: UUID; to_facility_id: UUID; transit_days: number;
           distance_km: number | null; cold_chain_capable: boolean; status: RouteStatus; is_synthetic: true }[];
  transfers: { transfer_id: UUID; proposal_code: string; donor_facility_id: UUID; recipient_facility_id: UUID;
               medicine: MedicineRef; status: TransferStatus; quantity: number }[] }  // proposed|approved|dispatched_simulated
```

### 3.14 Simulations `[M9, P1]`

`POST /api/v1/simulations/run` body `{ name: string /*3–120*/; horizon_days?: number; events: ScenarioEvent[] /*1–5*/ }`
```ts
type ScenarioEvent =
  | { type: "demand_surge"; facility_id: UUID; medicine_id: UUID; multiplier: number /*1.1–5.0*/ }
  | { type: "supplier_delay"; shipment_id: UUID; delay_days: number /*1–90*/ }
  | { type: "facility_outage"; facility_id: UUID }
  | { type: "batch_recall"; batch_id: UUID }
  | { type: "route_disruption"; route_id: UUID; mode: "unavailable" | "delay"; extra_days?: number /*1–30*/ };
```
→ 201 `ScenarioRun`. `GET /api/v1/simulations?page=` → `Page<ScenarioRunSummary>` · `GET /api/v1/simulations/{scenario_id}` → `ScenarioRun`
```ts
type ScenarioRunSummary = { id: UUID; name: string; as_of: ISODate; event_types: ScenarioEventType[];
                            created_source: CreatedSource; created_at: ISODateTime };
type ScenarioRun = ScenarioRunSummary & { events: ScenarioEvent[]; horizon_days: number; algorithm_version: string;
  snapshot_sha256: string; live_inventory_unchanged: true; simulation_label: "SIMULATION ONLY — live inventory unchanged" };
```
`GET /api/v1/simulations/{scenario_id}/comparison` →
```ts
{ meta: AnalyticsMeta;
  risk_counts: { baseline: RiskCounts; scenario: RiskCounts };
  per_medicine: { medicine: MedicineRef; baseline_unmet_units: number; scenario_unmet_units: number;
                  baseline_expiry_residual_units: number; scenario_expiry_residual_units: number;
                  baseline_procurement_units: number; scenario_procurement_units: number }[];
  facility_effects: { facility: FacilityRef; baseline: RiskCounts; scenario: RiskCounts }[];
  changed_pairs: { facility: FacilityRef; medicine: MedicineRef; baseline_risk: StockoutRiskLevel;
                   scenario_risk: StockoutRiskLevel; baseline_stockout_date: ISODate | null;
                   scenario_stockout_date: ISODate | null;
                   recommended_action: { type: "redistribution" | "procurement" | "none";
                                         donor: FacilityRef | null; quantity: number | null } }[] }
```
`POST /api/v1/simulations/{scenario_id}/proposals` `[P1]` `{ recipient_facility_id; medicine_id; donor_facility_id }` → 201 `TransferDetail` (T2 revalidated on live data; 422 if live data no longer supports it).

### 3.15 Assistant `[M10]`

`GET /api/v1/assistant/status` → `{ provider_status: "available" | "not_configured" | "error"; suggested_prompts: string[] }`
`POST /api/v1/assistant/chat` body `{ message: string /*1–1000*/; context?: { facility_id?: UUID; medicine_id?: UUID } }` →
```ts
{ mode: "llm" | "fallback"; provider_status: "available" | "not_configured" | "error";
  answer: string; intent: string | null;
  tool_calls: { tool: AssistantTool; input: Record<string, unknown>; output_summary: string }[];
  evidence: { label: string; value: string | number | null; entity_type: string; entity_id: UUID | null; as_of: ISODate }[];
  links: { label: string; path: string }[]; suggested_prompts: string[]; warnings: Warning[] }
type AssistantTool = "get_network_summary" | "get_stockout_risks" | "get_facility_inventory" | "get_expiry_risks"
  | "find_redistribution_options" | "compare_supply_strategies" | "get_procurement_plan"
  | "run_scenario_simulation" | "explain_recommendation";
```
No tool approves, rejects, dispatches, receives, cancels or writes inventory. 429 `RATE_LIMITED` (20 requests / 5 min / client IP).

### 3.16 Audit `[M7]`

`GET /api/v1/audit-logs?entity_type=&entity_id=&action=&actor_type=&from=&to=&page=&page_size=` → `Page<AuditLogEntry>` (newest first)
```ts
type AuditLogEntry = { id: UUID; actor_type: ActorType; actor_label: ActorLabel;
  actor_user_id: UUID | null; actor_role_code: string | null;
  scope_organization_ids: UUID[]; scope_facility_ids: UUID[];
  action: string; entity_type: string; entity_id: UUID | null;
  before_state: Record<string, unknown> | null; after_state: Record<string, unknown> | null;
  reason: string | null; created_at: ISODateTime };
```
Audit actions include `USER_ACTIVATED`, `USER_SIGNUP_REJECTED`, `USER_ROLE_CHANGED`, `USER_ROLE_REVOKED`, `USER_SUSPENDED`, `USER_DEACTIVATED`, `USER_PASSWORD_RESET`, `USER_FACILITY_MEMBERSHIP_ADDED` and `USER_FACILITY_MEMBERSHIP_REMOVED`, as well as `TRANSFER_PROPOSED`, `TRANSFER_APPROVED`, `TRANSFER_REJECTED`, `TRANSFER_CANCELLED`, `TRANSFER_DISPATCHED_SIMULATED`, `TRANSFER_RECEIVED_SIMULATED`, `RESERVATION_CREATED`, `RESERVATION_RELEASED`, `RESERVATION_CONSUMED`, `PROCUREMENT_PROPOSED`, `PROCUREMENT_APPROVED`, `PROCUREMENT_REJECTED`, `PROCUREMENT_CANCELLED`, `PROCUREMENT_ORDERED_SIMULATED`, `PROCUREMENT_RECEIVED_SIMULATED`, `BATCH_STATUS_CHANGED`, `SCENARIO_RUN_CREATED`, `DEMO_DATA_SEEDED` and `DEMO_DATA_RESET`. No write/delete endpoints exist.

### 3.17 Demo data reset `[M7]` (D-049)

`POST /api/v1/demo/reset` body `{ confirm: "RESET_DEMO_DATA" }` → `{ reset_at: ISODateTime; business_date: ISODate; message: string }`.
Requires `APP_MODE=demo` (403 `DEMO_ACTIONS_DISABLED` otherwise) and `APP_ENV != production`; any other `confirm` value → 422 `VALIDATION_ERROR`. Deletes all demo rows and re-runs the deterministic seed for the configured business date in one transaction, then writes `DEMO_DATA_RESET` (actor_type `system`). Scenario runs are removed with the rest of the demo data.
