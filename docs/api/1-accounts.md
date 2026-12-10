# API contract §3 — health, metadata, authentication and administrator accounts

Part of the frozen [API contract](../API_CONTRACT.md); conventions (§1) and the authorization boundary (§2) apply to every endpoint. Section numbers are unchanged.

## 3.1 Health and metadata `[M1]`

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

## 3.2 Authentication and accounts `[D-068, D-070]`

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

## 3.2a Administrator account lifecycle `[D-071]`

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
