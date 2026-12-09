# MediRelay Sentinel — Master Production Readiness, Security, Quality & Release Implementation Plan

> **Archived plan:** This plan's original no-login baseline and proposed authentication
> implementation sequence are historical. The auth and both-data-mode access policy is implemented
> and recorded in `docs/DECISIONS.md` D-070; current requirements are in
> `docs/IMPLEMENTATION_PLAN.md`, `docs/API_CONTRACT.md`, `docs/DOMAIN_RULES.md` and
> `docs/SECURITY_THREAT_MODEL.md`. Retain this document as the original audit/design record, not as
> the current implementation checklist.
> The verification context recorded here on 2026-12-09 (`main` at `f7d584d`) is historical and is
> not the current repository state. Current provenance is in `docs/PROJECT_STATE.md` (source
> commit `e816709`, CI run `48408059147`).

> **Document type:** Repository-specific implementation blueprint for Claude Code  
> **Repository:** `MohammedBilalTanveer/MediRelay`  
> **Baseline reviewed:** `main` at `326d24cb27bd92b981e202b1430c409f90b45875` (`326d24c`), 9 December 2026; verify the live branch again before implementation.  
> **Target:** Add identity, authentication, authorization and production data boundaries without regressing the existing inventory, forecasting, FEFO, redistribution, procurement, simulation, audit, testing or accessibility work.  
> **Execution rule:** Audit first, preserve existing behavior, implement in controlled phases, and run the relevant tests after every phase. Code quality, correctness, accessibility, security and regression prevention are release gates—not optional cleanup. Do not claim a check passed unless it was actually executed.

---

## 1. Executive summary and objective

> **Authentication scope decision (user-confirmed):** Keep authentication basic and self-hosted. Signup uses display name, email/login identifier, password and password confirmation; login uses email and password. **No email verification, mobile verification, SMS/email OTP, AWS SES/SNS, paid messaging provider, third-party identity provider, automated email password reset or mandatory MFA** is required. Email is an identifier only and must not be represented as verified. New accounts should be pending administrator approval by default so signup cannot grant operational permissions. Password recovery is administrator-assisted and audited; authenticated users can change their own password.


MediRelay Sentinel currently operates as a synthetic-data demonstration platform. The requested direction is to make it production-minded by adding real user identity and sign-in/sign-up, role-based access control, facility-level permissions, authenticated transfer/procurement workflows, stronger auditability, and a strict separation between synthetic demo data and real operational data.

This is **not** a request to add a decorative login page. Authentication and authorization must be enforced by the FastAPI backend for every protected API operation. The frontend should reflect the user's access, but it must never be the authority that grants access.

The implementation must achieve all of the following:

1. Keep synthetic demo data available only in a clearly isolated demo/test environment for hackathon evaluation and repeatable tests.
2. Ensure a real production deployment never starts by loading synthetic facilities, medicines, stock, consumption, forecasts, transfer history or procurement records.
3. Implement basic sign-up, sign-in, sign-out, password change, administrator-assisted account recovery, session management and account status handling. Do not require email/mobile verification or paid messaging infrastructure.
4. Implement server-enforced RBAC with organization/facility scope checks and least privilege.
5. Ensure only authorised personnel can create, review, approve, reject, dispatch or receive transfer/procurement workflows.
6. Enforce separation of duties: the person who creates a proposal cannot approve their own proposal.
7. Revalidate stock, expiry, reservation, donor protection, recipient capacity, route and cold-chain constraints immediately before approval/dispatch.
8. Preserve the current deterministic backend calculation engine. AI may explain or retrieve information, but it must not become the authority for quantities or transactions.
9. Maintain high code quality, predictable tests, accessible forms/workflows, efficient database access and reliable deployment behavior.
10. Produce verifiable evidence for the hackathon's code quality, security, efficiency, testing, accessibility and problem-statement-alignment criteria.

**Important:** No implementation document can guarantee a hackathon score or prove that a system is production-safe by itself. The score depends on the actual code, test execution, deployment, demo evidence and evaluator rubric. This plan defines a defensible engineering target and the evidence required to support it.

---

## 2. Verified repository baseline and conflicts to resolve

The plan was prepared against the public repository's `main` branch and the following files/configuration. Re-check the branch head and working tree before implementation because the repository may change after this review.

### 2.1 Existing architecture to preserve

| Area | Current repository structure / technology | Implementation implication |
|---|---|---|
| Backend | FastAPI, Python 3.12, SQLAlchemy, PostgreSQL 17, Alembic | Extend existing API, ORM and migration patterns; do not introduce a second backend. |
| Backend organization | `backend/app/api/v1`, `core`, `models`, `repositories`, `schemas`, `services`, `algorithms`, `seed` | Add cohesive auth/identity modules consistent with this layering. |
| Frontend | React, TypeScript, Vite, React Router, TanStack Query | Add an auth feature and protected application shell without duplicating backend rules. |
| Backend quality | pytest, Ruff, Ruff format, Mypy | Add security and workflow tests to existing test layers. |
| Frontend quality | Vitest, ESLint, Prettier, TypeScript build/typecheck | Test auth state, form behavior and guarded routes with existing tooling. |
| Browser testing | Playwright, axe accessibility checks, responsive layout checks | Extend the current E2E and accessibility suites; do not replace them. |
| Deployment | Frontend on Vercel; FastAPI/PostgreSQL on Render | Keep browser API calls same-origin through the existing Vercel `/api` proxy where possible; verify cookie forwarding. |

### 2.2 Historical no-login baseline (superseded by D-070)

At the time this original plan was drafted, the following files and implementation described a
no-login demo. These statements are historical and are not the current project policy:

- `CLAUDE.md` states that there is no login, signup, logout, password reset, users/roles table, JWT, RBAC, protected route or bearer-token interceptor.
- `docs/IMPLEMENTATION_PLAN.md` §0 says the app opens directly to Overview and has no accounts or authentication UI.
- `docs/API_CONTRACT.md` identifies itself as a no-login contract and says `/api/v1/auth/*` does not exist.
- `docs/ARCHITECTURE.md` describes the demo boundary as unauthenticated, with static actor labels.
- `backend/app/core/config.py` currently accepts `APP_MODE` values `demo` and `readonly` only.
- `backend/app/core/demo.py` defines `require_demo_actions`; it permits state-changing demo endpoints only in `APP_MODE=demo`.
- Transfer/procurement models currently carry static labels such as `reviewed_by_label`; these are not verified user identities.

The decision log records an earlier authentication direction (D-012) and a later reversal (D-044). D-044 superseded the former authentication work and documents the removal migration `0003_remove_auth`.

**Required consequence:** Do not edit or delete historical Alembic migrations to pretend authentication was never removed. Add a new forward migration after the current Alembic head to restore the required identity/session tables and identity foreign keys. Add a new decision entry explaining why D-044 is superseded for the new production-capable scope.

### 2.3 Existing demo deployment is a critical migration concern

The current `.env.example` uses `APP_MODE=demo`. The current `render.yaml` sets `APP_ENV=production`, `APP_MODE=demo`, and starts the service with:

```bash
python -m scripts.seed_demo_data --if-empty --allow-production
```

The seed CLI allows production seeding only when the explicit `--allow-production` argument is supplied and `APP_MODE=demo`. This currently supports a hosted synthetic demo, but it is not the correct configuration for a real production system.

**Do not simply remove the seed from every environment and break the judge/demo deployment. Do not keep this seed command in the real production deployment either.** Create separate, clearly named demo and live-production deployment profiles with separate databases and secrets. A hosted demo is still a demo even if its hosting runtime is configured as `APP_ENV=production`.

### 2.4 Existing quality evidence and code to preserve

The repository already contains:

- Alembic migrations and PostgreSQL-backed integration tests.
- Append-only audit-log protections at the database layer.
- Explicit constraints around stock quantities, reservations and transfer workflow data.
- Deterministic seed construction and validation.
- Existing request-size/security-header middleware and public write/compute rate limiting.
- A typed API contract and frontend API response validation.
- Vitest, Playwright and axe checks.
- Documented performance baselines and a submission verification script.

Do not replace working implementations or remove tests to make a new feature easier. Add tests around the new boundaries and update the relevant contracts.

---

## 3. Non-negotiable product and security decisions

These decisions should be agreed and recorded in `docs/DECISIONS.md` before implementation.

1. **Backend is the security authority.** Route guards, data scoping, workflow permissions and validation run on the server. Hiding a button is not authorization.
2. **No user may choose their own role.** Signup payloads must not accept an active role, permission list, organization ID or arbitrary facility scope.
3. **Use least privilege and deny by default.** If a role, scope or permission is missing or ambiguous, deny the request.
4. **Synthetic data and real operational data never share a database.** Demo and production must use separate database instances/credentials, not merely a frontend badge or an environment flag.
5. **No automatic demo seeding in live production.** A live deployment must not call the seed loader at startup, on restart or via a public endpoint.
6. **No static actor labels for live actions.** Real actions must reference the authenticated user identity. Historical synthetic records may retain their existing seed/system provenance.
7. **No self-approval.** A proposal creator cannot approve or reject that same proposal. Admin status alone must not silently bypass this control.
8. **Approval is not dispatch.** Approval creates an authorised workflow state; dispatch/receipt must be separate explicit, permission-checked actions.
9. **Every consequential mutation is transactional and auditable.** Validate, lock, update, write ledger movement, write audit event and commit as one transaction where applicable.
10. **AI is not an authority for stock or transactions.** The LLM cannot execute SQL, determine authoritative quantities, bypass policy, create/approve/dispatch transfers or modify inventory.
11. **A demo role switcher is not real authorization.** Use separate demo accounts for separate roles. Never provide a frontend toggle that changes a user's role claim.
12. **No patient-level data is required for the inventory-intelligence scope.** Keep patient identifiers and clinical records out of this product unless a separate approved requirement, privacy analysis and security design explicitly add them.

---

## 4. Separate runtime environment, application mode and data mode

The current configuration uses `APP_ENV` and `APP_MODE`. Extend the configuration deliberately rather than conflating hosting runtime with the kind of data being served.

### 4.1 Required configuration model

Use three independent concepts:

- `APP_ENV`: runtime environment, e.g. `development`, `test`, `production`.
- `APP_DATA_MODE`: data provenance, e.g. `synthetic` or `live`.
- `APP_MODE`: allowed workflow behavior, e.g. `demo`, `live` or `readonly`.

The exact names can be adjusted to match existing naming conventions, but the semantics must remain explicit and validated at startup.

### 4.2 Allowed deployment matrix

| Deployment | `APP_ENV` | `APP_DATA_MODE` | `APP_MODE` | Seed allowed? | Auth required? | Mutation behavior |
|---|---|---|---|---|---|---|
| Local development | `development` | `synthetic` | `demo` | Yes, local DB only | Can use dev demo users; do not bypass backend permissions in tests | Simulated actions only |
| Automated test | `test` | `synthetic` | test-controlled | Test fixtures only | Yes for auth tests; explicit test identities | Isolated test DB only |
| Hackathon/evaluator demo | `production` runtime | `synthetic` | `demo` | Yes, explicit demo deploy only | Yes, use role-specific demo accounts or approved evaluator flow | Simulated and visibly labelled |
| Real production | `production` | `live` | `live` | **Never** | **Yes** | Real workflow actions only after authorization and server revalidation |
| Live maintenance/read-only | `production` | `live` | `readonly` | **Never** | **Yes** | No business mutations |

Startup validation must reject unsafe combinations. Examples:

- Reject `APP_DATA_MODE=live` with `APP_MODE=demo`.
- Reject `APP_DATA_MODE=synthetic` with `APP_MODE=live`.
- Reject any seed command when `APP_DATA_MODE=live`.
- Reject a production live database URL that points to the demo database or has an unmistakable demo/test database name.
- Reject a live production startup if auth/session secrets, database TLS requirements, required cookie settings or other production-critical settings are missing.
- Do not use a default secret or default administrator password.

`APP_MODE=readonly` must not mean “no authentication”. It only disables write operations. Read access to live inventory still requires an authenticated and authorized user.

### 4.3 Demo data policy

Synthetic data remains useful for judging, development and repeatable regression tests. Keep it, but isolate it:

- Use a separate demo Render service/database from real production.
- Use synthetic facilities, synthetic medicines, synthetic batches, synthetic demand histories and synthetic transfers only.
- Persist a visible label: **DEMO MODE · SYNTHETIC DATA · SIMULATED WORKFLOWS**.
- Keep demo-only reset/seed actions unavailable from the public internet, or protect them with a demo-admin permission and an additional environment guard.
- Remove any `--allow-production` escape hatch from the live-production deployment. Prefer separate commands/configurations such as `seed_demo_data` that fail closed unless `APP_DATA_MODE=synthetic` and `APP_MODE=demo`.
- Never let a demo seed overwrite a database that contains live operational records.
- Never copy the demo database to production as a starting dataset.
- Demo role accounts must have synthetic data only and must never authenticate against the live production service.
- Demo passwords, if provisioned for evaluators, must be set as deployment secrets or generated during an explicit demo bootstrap. Never commit real credentials or use a universal default password.

### 4.4 Live production data policy

A real production deployment must start with an empty, migrated database or a controlled import of authorized operational data. It must not fabricate values to fill dashboard cards.

When data is missing:

- Render honest empty states such as “No inventory data has been imported for this facility”.
- Show missing-data/quality warnings where analytics cannot be computed.
- Do not turn null into zero unless the business contract explicitly means zero.
- Do not generate fake stock counts, expiry counts, stockout projections or supplier records.
- Preserve source timestamp, source system/reference, import batch ID and validation status for imported data.

Create a controlled onboarding/import workflow for the initial operational records:

1. Create/verify organization and facilities.
2. Load the medicine catalogue from an approved source.
3. Import batches with medicine, batch number, quantity, unit, expiry, storage status and source reference.
4. Import consumption history with source and effective date.
5. Import reservations, inbound shipments, suppliers and transport routes where available.
6. Run validation and reconciliation reports before publishing the imported dataset.
7. Require authorized confirmation for initial go-live.
8. Record import actor, timestamp, source, file checksum, row counts, rejected rows and reconciliation outcome.

Do not invent a real integration with a hospital ERP/pharmacy system. If no integration exists, document the import as a controlled file/manual onboarding process.

### 4.5 Configuration contract and startup validation

Update `backend/app/core/config.py` using typed settings and validators. Keep secrets server-side and document only placeholder values in `.env.example`. Suggested configuration contract:

| Setting | Purpose | Required behavior |
|---|---|---|
| `APP_ENV` | Runtime environment | `development`, `test` or `production`; no ambiguous fallback in deployed services. |
| `APP_DATA_MODE` | Data provenance | `synthetic` or `live`; required in deployed environments. |
| `APP_MODE` | Workflow behavior | `demo`, `live` or `readonly`; invalid combinations fail startup. |
| `DEMO_SEED_ON_START` | Explicit demo bootstrap | Defaults to `false`; may be enabled only for the separate synthetic demo service/database. |
| `DEMO_RESET_ENABLED` | Demo reset control | Defaults to `false`; never enabled in live mode. |
| `DATABASE_URL` | Runtime database connection | Separate demo/live credentials; fail startup if the configured mode and database target conflict. |
| `CORS_ORIGINS` | Browser origin allowlist | Exact origin list; no wildcard when credentials are enabled. |
| `CSRF_TRUSTED_ORIGINS` | CSRF/Origin allowlist | Exact frontend origins; do not infer trust from arbitrary request headers. |
| `SESSION_COOKIE_NAME` | Browser session cookie | Production uses a host-only secure cookie name such as `__Host-medirelay_session`. |
| `SESSION_IDLE_TIMEOUT_MINUTES` | Idle expiry | Bounded positive value; initial target can be 30 minutes, subject to review. |
| `SESSION_ABSOLUTE_TIMEOUT_HOURS` | Absolute expiry | Bounded positive value; initial target can be 8 hours, subject to review. |
| Email/SMS provider settings | Not required | This milestone has no email/SMS verification, OTP or automated reset delivery. |
| `AUTH_RATE_LIMIT_BACKEND` | Shared login/signup/password-change throttling | Use a shared store for multi-instance production; do not rely on per-process memory. |
| `REDIS_URL` (only if Redis is selected) | Shared rate-limit/session support | Secret deployment setting; add only if the selected architecture requires Redis. |
| `LLM_API_KEY` | Optional AI provider | Server-side only; the application must continue safely without it. |
| `BOOTSTRAP_ADMIN_EMAIL` | One-time first-admin bootstrap | Use only in a controlled one-time bootstrap process; never create an admin from normal app startup. |

Do not expose secrets through Vite `VITE_*` variables. Do not dump the settings object into logs. For production, validate at startup that cookie security, origin allowlists, database mode, trusted proxy configuration and seed restrictions are coherent.

### 4.6 Reverse-proxy and client-IP trust

The current deployment starts Uvicorn with proxy-header support and uses Vercel/Render in front of the API. Authentication throttling, audit metadata and secure URL generation depend on trustworthy proxy information.

- Configure trusted proxy addresses/hosts explicitly where the hosting platform allows it. Do not blindly trust arbitrary `X-Forwarded-For`, `X-Forwarded-Proto` or `Host` values from the public internet.
- Use the hosting provider's documented client-IP header only after confirming which proxy adds and sanitizes it. Ignore user-supplied forwarding headers from untrusted sources.
- Add allowed-host validation for the actual application/API hostnames.
- Test rate limits through the real Vercel → Render path, not only directly against localhost.
- Do not bind session security or authorization to IP address alone; IP addresses can change and can be shared.

---

## 5. Threat model and assets to protect

Create `docs/SECURITY_THREAT_MODEL.md` or add an equivalent section to the security plan. Review it whenever routes, roles, data sources or integrations change.

### 5.1 Assets

- User credentials, password hashes and session identifiers.
- User identity, organization membership, role and facility scope.
- Facility inventory, medicine batches, expiry dates, reservations and stock movements.
- Consumption history, stockout forecasts and procurement recommendations.
- Transfer/procurement proposals, approval decisions and dispatch/receipt events.
- Audit logs, security events, import records and configuration.
- AI-provider keys and other deployment secrets.
- Synthetic datasets and live operational datasets, which must remain separate.

### 5.2 Threat actors and likely failure modes

- Unauthenticated internet user attempting to access inventory or mutate proposals.
- Authenticated user attempting to access another facility's records (BOLA/IDOR).
- User modifying role/facility IDs in the browser or request body to gain privileges.
- Proposal creator attempting to approve their own transfer.
- Compromised account attempting bulk exports or destructive changes.
- Brute-force credential stuffing, account enumeration, administrator-assisted recovery abuse or session theft.
- Concurrent approvals causing duplicate reservations or overselling.
- Malicious or malformed imports creating invalid stock balances.
- Prompt injection or manipulated context attempting to make the AI disclose data or issue an operational action.
- Deployment misconfiguration that loads synthetic seed data into a live database.
- Dependency, secret, CI/CD or repository compromise.

### 5.3 Security properties

For every endpoint, explicitly determine:

- Is authentication required?
- What permission is required?
- Which organization/facility scope applies?
- Is the operation read-only or a business mutation?
- Does the operation require recent password reauthentication?
- Does it create a durable audit event?
- Does it require idempotency or concurrency control?
- What happens if the DB, audit subsystem or rate limiter is unavailable?

---

## 6. Authentication and account lifecycle

### 6.1 Sign-up and onboarding — no email/mobile verification

**Signup request contract:** display name, email address, password and password confirmation. Password confirmation is validated server-side for equality, is never persisted, never logged and is never included in any response. The public signup schema must reject role, permission, organization, facility, account-status and administrator flags as trusted inputs.

Keep account creation deliberately simple. The application must not depend on AWS SES, AWS SNS, SMS gateways, paid OTP services, email delivery providers or third-party identity services. An email address is used as the account's login identifier; the application does not claim that the user owns or has verified that mailbox. Do not display a “verified email” badge or treat the address as a verified identity.

Recommended onboarding model:

- Provide a signup page/API accepting display name, email address, password and password confirmation. Validate confirmation on the backend and discard it after comparison; phone number is not required.
- Normalize the email consistently and enforce a database uniqueness constraint.
- Do not send verification links, OTPs or signup emails. Do not create verification-token tables or email-delivery jobs.
- For a controlled healthcare-network workflow, new self-registered accounts should enter `pending_approval` with no operational permissions until an authorized administrator assigns an organization/facility scope and role. This approval is an in-app admin action, not an email confirmation.
- If the hackathon demo needs immediate access, a deployment-controlled configuration may allow new accounts to receive a narrowly scoped `viewer` role, but never an administrator, approver or inventory-mutating role. Keep this option disabled in live production by default and document the risk.
- Do not accept `role`, `permissions`, `is_admin`, `organization_id` or arbitrary `facility_ids` as trusted fields from the public signup request.
- Do not allow a user to promote themselves by changing frontend state, URL parameters, local storage, session data or request JSON.
- Avoid account enumeration in login and recovery responses.

Suggested lifecycle:

```text
SIGNUP_REQUESTED
       |
       v
PENDING_APPROVAL  (no operational permissions)
       |
       v
ACTIVE  <---->  SUSPENDED
       |
       v
DEACTIVATED
```

Do not create an active administrator from public signup. Bootstrap the first administrator with a one-time CLI or deployment-console operation that:

- Runs only when no active administrator exists.
- Requires a deployment secret or one-time invitation.
- Forces a password setup/rotation on first use.
- Writes an audit event.
- Cannot run on every application startup.

### 6.2 Sign-in

Implement `POST /api/v1/auth/login` with:

- Normalized email lookup.
- Argon2id password verification.
- A generic failure message for invalid email/password/account state.
- Rate limiting by a combination of normalized account identifier and client IP.
- A dummy password-hash verification path for unknown emails to reduce timing-based enumeration.
- Security event logging that never logs the password or raw session token.
- Session rotation after successful authentication.
- A generic failure for suspended, pending-approval or deactivated accounts that does not disclose unnecessary account details.

Do not silently create accounts during login. Do not accept role or facility scope from the login body.

### 6.3 Password storage and password policy

- Use **Argon2id** via a maintained, pinned library. Do not use SHA-256, MD5 or a fast general-purpose hash for password storage.
- Generate a unique salt per password through the password-hashing library.
- Use a memory/time configuration calibrated on the deployment hardware and documented in the security configuration. Recalibrate after infrastructure changes.
- Support long passphrases and password managers. Do not truncate passwords.
- Set a reasonable minimum length. For password-only authentication, target at least 15 characters; allow long passwords (at least 64 characters, with a documented higher maximum if the chosen library/API supports it).
- Block known-compromised/common passwords where feasible.
- Avoid arbitrary forced periodic password changes. Require resets after suspected compromise, administrator action or recovery events.
- Never email a user's password. Never return password hashes in API responses.
- Do not log passwords, temporary recovery credentials, session IDs or secrets.

Follow NIST SP 800-63B-4 and OWASP Password Storage guidance as current reference material; do not blindly copy an outdated password policy.

### 6.4 Session architecture — do not revive the old sessionStorage JWT pattern

The old D-012 decision described a JWT kept in memory plus `sessionStorage`; that approach was later removed by D-044. Do not reintroduce it as the default browser design.

Preferred architecture for the current Vercel proxy setup:

- Use an opaque, cryptographically random server-side session identifier.
- Generate at least 256 bits of randomness using a cryptographically secure generator.
- Store only a keyed/hash-derived representation of the session identifier in PostgreSQL; never store the raw session cookie value.
- Set a host-only cookie, preferably with a `__Host-` prefix, `Secure`, `HttpOnly`, `Path=/`, and `SameSite=Lax` or `Strict` based on verified login/navigation behavior. Do not set a broad `Domain` attribute.
- Use HTTPS for the entire authenticated session, not only the login request.
- Rotate the session identifier after login, privilege change, password change/recovery and other trust-boundary changes.
- Support server-side revocation on logout, password change/recovery, user suspension and administrator revocation.
- Keep idle and absolute expiry policies configurable and test them. A reasonable initial policy to evaluate is 30 minutes idle and 8 hours absolute, with stricter settings for privileged accounts; confirm operational fit before release.
- Do not put session IDs, access tokens or refresh tokens in `localStorage` or `sessionStorage`.
- Return `Cache-Control: no-store` for authentication/session responses and sensitive personalized API responses.

If the team decides to use JWTs for a future service-to-service boundary, define a separate threat model and token profile (issuer, audience, expiry, key rotation, algorithm allowlist, revocation behavior). Do not use a browser-stored long-lived bearer token merely to simplify the frontend.

### 6.5 CSRF protection

Cookie-based sessions require explicit CSRF controls for state-changing operations.

Implement defense in depth:

- Use a synchronizer CSRF token bound to the authenticated session, or a well-reviewed double-submit design.
- Return the CSRF token through an authenticated endpoint and keep it in frontend memory; send it in a custom header such as `X-CSRF-Token` for non-safe methods.
- Verify `Origin` (and, where appropriate, `Referer`) against an explicit allowlist for state-changing browser requests.
- Use `SameSite=Lax` or `Strict` on the session cookie; do not treat SameSite alone as the only defense.
- Never perform state changes through `GET` requests.
- Test cross-origin form submissions, fetch requests, missing/invalid tokens and origin mismatch.

### 6.6 Password change and account recovery — no email/SMS dependency

Do not implement forgot-password email, email reset links, SMS reset, OTP delivery or any flow that pretends a message was sent. Without a verified out-of-band channel, an automated self-service reset cannot safely prove that the requester owns the account.

Implement these supported flows instead:

- **Authenticated password change:** require the current password, validate the new password, update the Argon2id hash, record `password_changed_at`, revoke all other sessions and rotate the current session.
- **Administrator-assisted recovery:** an authorized administrator may issue a one-time temporary password or force a password-reset-on-next-login state after verifying the person through an organization-approved offline process. The temporary secret must be generated securely, displayed only once to the administrator, never logged, and must be changed at next login. Record who initiated and completed the recovery.
- **Bootstrap recovery:** provide a documented, audited CLI/deployment-console procedure for recovering the first administrator if all administrators are locked out. It must require deployment access and must not be exposed as a public API.
- **Rate-limit** login and password-change attempts and monitor repeated failures.
- **Do not** let an administrator view or retrieve an existing password. Passwords are never reversible.

A future email/SMS recovery integration can be added only if a verified delivery channel is deliberately funded and configured. It is not part of this scope.

### 6.7 Multi-factor authentication — excluded from this milestone

Do not implement email OTP, SMS OTP, authenticator-app OTP, recovery codes or mandatory MFA in this milestone. Keep the identity/session design modular enough that MFA could be added later, but do not add unused MFA tables, UI or provider dependencies now.

This is a deliberate cost/scope trade-off, not equivalent to strong MFA security. Compensating controls are strong password hashing, login rate limits, secure server-side sessions, administrator approval of privileges, least privilege, maker-checker workflow rules, session revocation, audit logging and restricted deployment access. Document that password-only authentication is a limitation before any real healthcare deployment.

### 6.8 Account and session management

Because email/mobile ownership is not verified, do not use the email address as proof of identity for recovery, approval or legal attribution. The system must clearly document that account identity is based on administrator-approved onboarding and password possession. Password-only authentication is not sufficient evidence for a real clinical/regulated production deployment without a separate security review.


Provide:

- Current profile endpoint.
- Change password flow requiring the current password or recent reauthentication.
- List active sessions/devices where practical.
- Revoke one session and revoke all sessions.
- Admin suspend/deactivate/reactivate operations with audit logging.
- Invalidate sessions when role/facility assignment changes.
- Do not reveal sensitive session metadata to other users.

---

## 7. Role-based access control and facility scope

### 7.1 Authorization model

Use RBAC for broad capabilities and attribute-based checks for organization/facility/resource scope. A role alone is not enough to authorize a transfer.

Every protected service operation should evaluate:

```text
Authenticated user
    AND active account
    AND required permission
    AND organization membership
    AND facility/resource scope
    AND workflow-state rule
    AND separation-of-duties rule
    AND any required recent password reauthentication rule
```

Centralize this policy. Do not scatter role-name string comparisons throughout route handlers.

### 7.2 Required initial roles

Use these user-facing role names and stable internal identifiers unless the Phase 0 audit proves an existing permission model can safely represent the same responsibilities. Do not retain two competing role taxonomies. Roles are permission bundles; organization/facility/resource scope is evaluated separately. A user may hold more than one assignment only when explicitly granted and audited.

| User-facing role | Suggested internal key | Typical scope | Responsibilities | Restrictions / safeguards |
|---|---|---|---|---|
| System Administrator | `system_admin` | Platform-wide | Platform configuration, initial administrator bootstrap, platform-level user and organization administration | Must not bypass maker-checker or approve own operational proposals; privileged actions require strong audit records and, where configured, recent reauthentication. |
| Organization Administrator | `organization_admin` | One assigned organization | Manage users, facility memberships, role assignments and organization settings inside that organization | Cannot assign platform-wide privileges, access another organization, or approve own proposal. |
| Facility Manager | `facility_manager` | Explicitly assigned facility/facilities | Manage permitted local operations, review exceptions, coordinate authorized facility workflows | Cannot access unassigned facilities or change organization/platform policy. |
| Inventory Officer | `inventory_officer` | Explicitly assigned facility/facilities | Read inventory, create permitted stock adjustments, update batch status under policy | Cannot approve transfer/procurement proposals by default, alter another facility, or erase ledger history. |
| Procurement Officer | `procurement_officer` | Explicitly assigned facility/organization scope | Read recommendations, create and manage procurement proposals within scope | Cannot approve own proposal; supplier ordering/receipt requires distinct permissions and workflow state. |
| Approver | `approver` | Explicit donor/recipient/facility/organization scope | Review, approve or reject eligible transfer/procurement proposals when the corresponding permission is granted | Must be independent of the creator; cannot act outside scope; approval does not grant dispatch/receipt permissions. |
| Viewer | `viewer` | Explicitly assigned read scope | Read explicitly permitted operational information | No business mutations, proposal approval, user administration or export unless a separately reviewed permission is granted. |

The `approver` role may be granted `transfer.proposal.approve` and/or `procurement.proposal.approve` independently. Do not automatically grant both if the organisation's separation-of-duties policy requires distinct approvers. A role name never substitutes for a scope check.

If the current database requires role aliases for compatibility, map them in one migration/policy layer and document the mapping. Do not scatter legacy role-name checks through routes and components.

### 7.3 Permission names

Define stable permission identifiers such as:

- `dashboard.read_network`
- `facility.read`, `facility.manage`
- `inventory.read`, `inventory.adjust`, `inventory.batch_status.update`
- `forecast.read`, `expiry.read`
- `redistribution.recommend`
- `transfer.proposal.create`, `transfer.proposal.read`
- `transfer.proposal.approve`, `transfer.proposal.reject`, `transfer.proposal.cancel`
- `transfer.dispatch`, `transfer.receive`
- `procurement.recommendation.read`, `procurement.proposal.create`, `procurement.proposal.approve`, `procurement.order`, `procurement.receive`
- `simulation.run`, `simulation.read`
- `audit.read`
- `user.invite`, `user.read`, `user.suspend`, `user.role.assign`
- `data.import`, `data.export`

Keep permission definitions centralized in one policy module and test the matrix. Do not let the frontend define what a permission means.

### 7.4 Scope and object-level authorization

- Assign each user to an organization and one or more facilities through explicit membership records.
- A facility-scoped inventory officer must not access another facility by changing a UUID in the URL or query string.
- A transfer approver must be in scope for the relevant donor/recipient/network policy. Being in scope for one facility must not silently grant access to every facility.
- Filter database queries by authorization scope before returning data. Do not fetch all records and filter only in React.
- For resources the user is not permitted to discover, consider returning a consistent `404` rather than disclosing their existence through different error messages. Document the contract.
- Enforce organization/tenant isolation if more than one independent hospital network/customer can use the same deployment. In a single-network hackathon instance, still enforce facility scope and record the single-tenant assumption explicitly.
- Add tests for direct-object-reference attacks on every list, detail and mutation endpoint.

### 7.5 No role-switching shortcut

Do not implement a production role-switcher that allows a user to select `admin`, `approver` or another role from the UI.

For a demo, create separate synthetic accounts with different permissions. The user must sign out and sign in as the appropriate demo identity. If an explicit demo-only impersonation feature is ever implemented, it must be impossible in live production, require a privileged demo operator, display a persistent banner, have a reason, be time-limited and be fully audited. Separate accounts are safer and simpler for this scope.

---

## 8. Transfer and procurement authorization workflow

This section is central to the challenge statement: “The platform recommends a possible redistribution, checks stock constraints and generates a transfer proposal for authorised personnel.” The implementation must demonstrate the complete control path, not merely show an Approve button.

### 8.1 Recommendation versus proposal versus execution

Keep these concepts distinct:

1. **Recommendation:** deterministic backend output suggesting candidate donor/recipient pairs and transfer quantities. It is advisory and does not reserve stock.
2. **Proposal:** a persisted request created by an authenticated, authorized user. It captures the evidence and policy version used at creation.
3. **Review/approval:** an authorized, independent reviewer decides after current stock constraints are revalidated.
4. **Dispatch:** a separate authorized event that records actual dispatch/stock movement according to the platform's operational scope.
5. **Receipt:** a separate authorized event from the recipient that confirms receipt and reconciles quantities.

A proposed transfer must never be described as physically transferred merely because an algorithm recommended it or a reviewer clicked Approve.

### 8.2 Create proposal

When creating a transfer proposal, the server must:

- Authenticate the creator.
- Require `transfer.proposal.create` and relevant facility/network scope.
- Validate donor and recipient are distinct and active.
- Recalculate the recommendation from authoritative current data; do not trust frontend-calculated quantities.
- Apply existing domain rules: eligible/unexpired stock, recalled/quarantined/damaged exclusions, reservations, protected stock, donor safety, recipient need, expiry absorption, route availability, transit days, cold-chain and receiving buffer rules.
- Store algorithm version, policy version, evaluated-at timestamp, relevant source/version references and a concise decision summary.
- Store the authenticated creator ID, not a caller-supplied label.
- Use a transaction and database constraints for invariants.
- Do not change on-hand quantities or claim stock was reserved unless the domain workflow explicitly performs a reservation.

### 8.3 Review and approve

On approval, the server must:

1. Authenticate the reviewer and require the specific approval permission.
2. Verify the reviewer is active and authorized for the proposal's donor/recipient scope.
3. Enforce creator != reviewer (maker-checker separation).
4. Enforce any required recent password reauthentication for high-impact operations.
5. Load the proposal and relevant batches/routes/reservations in one database transaction.
6. Use PostgreSQL row locking (`SELECT ... FOR UPDATE`) or an equivalent concurrency-safe strategy for the records that can be oversubscribed.
7. Recalculate all critical quantities and constraints from current data. Do not trust the values saved when the proposal was first drafted.
8. Compare the current state to the saved proposal evidence/version. If material stock/expiry/route changes invalidate it, return a conflict such as `409 PROPOSAL_STALE` and require regeneration or explicit re-review.
9. Verify that the proposal is in a state from which approval is allowed.
10. Apply reservation/approval updates atomically, write a before/after audit event with the authenticated reviewer ID, then commit.
11. Return the new state only after a successful commit.

Never rely on a frontend disabled button to prevent self-approval or duplicate approval.

### 8.4 Dispatch and receipt

- Approval must not automatically mark the transfer dispatched.
- `transfer.dispatch` and `transfer.receive` must be distinct permissions and separate API actions.
- Revalidate reservation and batch status before dispatch.
- Record dispatch time, actor, batch quantities, route/transport metadata and inventory movement ledger rows.
- On receipt, validate received quantities against dispatched quantities and record discrepancies; do not silently force the expected quantity.
- Ensure partial receipt, cancellation, route failure and damaged-in-transit paths have defined state transitions.
- Keep simulated dispatch/receipt clearly labelled in demo mode. Live mode must not claim a carrier integration unless one is actually implemented.

### 8.5 Procurement workflow

Apply the same principles to procurement:

- Recommendations are advisory and calculated by backend rules.
- A procurement proposal records its creator, supplier assumptions, pack/MOQ/lead-time evidence and algorithm/policy version.
- Creating and approving are separate permissions.
- A proposal creator cannot approve their own order where maker-checker policy applies.
- Before order placement, revalidate current stock, inbound supply, supplier status, lead time and requested quantity.
- Distinguish simulated order/receipt from a real supplier integration.
- Record the actual supplier acknowledgement/reference only when it exists.

### 8.6 Idempotency and concurrency

For high-impact POST actions (approve, dispatch, receive, order, import):

- Support an idempotency key or an equivalent unique operation ID.
- Enforce uniqueness in the database, not only in application memory.
- Return the existing result for a safe replay of the same operation.
- Reject replays with conflicting payloads.
- Use transaction-level locks/constraints for stock and reservation invariants.
- Add integration tests with simultaneous requests; SQLite-only tests are insufficient for PostgreSQL row-lock behavior.

---

## 9. Database model and migration requirements

Create a new forward Alembic migration after the existing migration head. Do not rewrite the existing migration history or delete the `0003_remove_auth` migration.

### 9.1 Suggested identity tables

Use the existing naming/ORM conventions. Suggested logical entities:

- `users`: UUID, normalized email, display name, password hash, status, password changed timestamp, created/updated timestamps.
- `organizations`: only if the product supports multiple independent customer networks in the same deployment; otherwise document the single-organization assumption and leave a safe migration path.
- `user_facility_memberships`: user, organization, facility, membership status and timestamps.
- `roles` / `permissions` / `role_permissions`: normalized tables if administrators need configurable roles; for a small fixed set, a well-typed server-side enum plus a membership/assignment table may be simpler. Do not duplicate role definitions in multiple places.
- `user_role_assignments`: user, role, scope type, scope ID, assigned by, assigned at, revoked at.
- `sessions`: user ID, hashed session ID, created/last-seen/idle-expiry/absolute-expiry, revoked timestamp, user-agent summary and coarse IP metadata only if justified.
- No email-verification, SMS-OTP, email-OTP or password-reset-token tables are required.
- If invitation-based onboarding is used, an invitation may be created and accepted by an administrator-controlled/manual process; do not require an email-delivered token.
- Do not add MFA tables in this milestone. Keep the schema extensible without creating unused security features.

### 9.2 Existing model changes

Add authenticated identity references to consequential records:

- `transfer_proposals.created_by_user_id`
- `transfer_proposals.reviewed_by_user_id`
- `procurement_proposals.created_by_user_id`
- `procurement_proposals.reviewed_by_user_id`
- `audit_logs.actor_user_id`
- Inventory movement actor user reference where appropriate.

Use nullable user references for old synthetic/historical records that were created before identity existed. Do not fabricate a person for historical records. For new live operational records, enforce a non-null authenticated actor at the service/API layer and, where feasible, through schema constraints that distinguish legacy/system records from live-user records.

Keep fields like `created_source` for provenance (e.g. `seed`, `system`, `user`) but do not use them as a substitute for a user identity. Rename or deprecate static `reviewed_by_label` only through an intentional API/data migration; preserve historical labels as historical provenance if needed.

### 9.3 Database constraints and indexes

Add appropriate constraints/indexes:

- Unique normalized email (case-insensitive canonicalization policy documented).
- Unique active membership/role assignment combinations.
- Unique hashed token/session IDs.
- Index sessions by user ID and expiry/revocation state.
- Index session identifiers and expiry.
- Foreign keys with deliberate `ON DELETE` policy; prefer deactivation/soft deletion for users referenced by audit records.
- Check constraints for valid user status, expiry > created time and token-use consistency.
- Unique idempotency key per user/operation scope.
- Preserve existing transfer/procurement/inventory constraints and append-only audit trigger.

### 9.4 Database privileges

- Runtime application DB user must not be a PostgreSQL superuser or database owner.
- Use a separate migration credential for schema changes.
- Grant runtime permissions only to required schemas/tables/sequences/functions.
- Restrict direct write access to audit records and ledger tables as far as the deployment model allows.
- Keep production DB network access private/restricted where supported.
- Require TLS for remote database connections where the managed provider supports it.
- Use automated backups and periodically test restoration.

### 9.5 Migration and rollback safety

- Write migration tests against PostgreSQL 17.
- Back up live data before applying identity/schema migrations.
- Prefer additive changes first, then backfill, then enforce constraints.
- Ensure deployments tolerate the intended migration/startup order.
- Do not use `create_all()` as a replacement for Alembic in production.
- Document forward-fix/rollback behavior. A rollback must not silently drop identity/audit data.

---

## 10. Backend API and service-layer changes

### 10.1 Authentication endpoints

Define a versioned contract before implementation. Suggested endpoints:

| Method | Endpoint | Purpose | Important controls |
|---|---|---|---|
| `POST` | `/api/v1/auth/signup` | Create account in pending-approval state (or narrowly scoped viewer mode if explicitly enabled) | Input validation, rate limit, no client-selected role/scope, no verification email |
| `POST` | `/api/v1/auth/login` | Authenticate and create session | Argon2id, rate limit, generic errors, session rotation, secure cookie |
| `POST` | `/api/v1/auth/logout` | Revoke current session | CSRF, idempotent behavior, clear cookie |
| `GET` | `/api/v1/auth/me` | Return current user, account state, scopes and effective permissions | No secrets; no role assignment inputs |
| `GET` | `/api/v1/auth/csrf` | Return session-bound CSRF token | Session-bound; no cache |
| `POST` | `/api/v1/auth/change-password` | Change password while signed in | Verify current password, Argon2id, revoke other sessions, audit |
| `GET` | `/api/v1/auth/sessions` | List current user's sessions | User may only see own sessions |
| `DELETE` | `/api/v1/auth/sessions/{id}` | Revoke one own session | Ownership check, CSRF |
| `POST` | `/api/v1/admin/invitations` | Invite a user | User-management permission, scope checks, audit |
| `GET/PATCH` | `/api/v1/admin/users` | Administer user state/assignments | Explicit admin permission, no self-escalation |

Use a Pydantic request/response schema for each endpoint. Do not return ORM objects directly. Never return password hashes, raw tokens, session identifiers, secret configuration or internal exception messages.

### 10.2 Authorization dependencies

Implement reusable dependencies/services such as:

- `get_current_user`
- `require_authenticated_user`
- `require_active_user`
- `require_permission(permission_name)`
- `require_facility_scope(facility_id)`
- `require_organization_scope(organization_id)`
- `require_recent_authentication`

The route should declare its permission clearly, but the service layer must still enforce domain rules and relevant object ownership. Avoid passing a role string from the frontend into the service as proof of permission.

### 10.3 Apply auth to all existing endpoints

Audit the entire `backend/app/api/v1/` tree, not just transfers. Build an endpoint inventory and classify every route:

- Public system/health endpoint: only minimal operational health information; no detailed environment/secrets.
- Authenticated read endpoint: dashboard, facilities, medicine, inventory, forecasts, expiry, anomalies, network, transfers, procurement, simulations, assistant, audit.
- Authenticated mutation endpoint: inventory changes, batch status, transfer creation/review/cancel/dispatch/receive, procurement workflow, scenario runs, data import/export, user management.
- Demo-only endpoint: seed reset or other synthetic-data controls, unavailable in live mode.

No route should accidentally remain public because it was added before authentication existed. Protect nested routes, download/export routes and any alternate query/filter path too.

### 10.4 Consistent API errors

Use stable machine-readable error codes, for example:

- `AUTHENTICATION_REQUIRED`
- `INVALID_CREDENTIALS`
- `ACCOUNT_PENDING`
- `ACCOUNT_SUSPENDED`
- `ACCOUNT_DEACTIVATED`
- `SESSION_EXPIRED`
- `CSRF_VALIDATION_FAILED`
- `RATE_LIMITED`
- `PERMISSION_DENIED`
- `FACILITY_SCOPE_VIOLATION`
- `ORGANIZATION_SCOPE_VIOLATION`
- `PROPOSAL_STALE`
- `INVALID_WORKFLOW_STATE`
- `IDEMPOTENCY_CONFLICT`

Do not return stack traces, SQL errors, database URLs, internal paths or token-validation details to the browser. Keep detailed diagnostics in sanitized server logs.


### 10.5 Code quality and architecture preservation

The new security layer must fit the repository's existing modular-monolith architecture. Do not create a second backend, duplicate domain rules or combine API handlers, database access, policy decisions and business orchestration in one module. Preserve the dependency direction:

```text
FastAPI routes / dependencies
          ↓
Application services / use cases
          ↓
Repositories + domain algorithms
          ↓
SQLAlchemy models / PostgreSQL
```

Required engineering rules:

- Keep domain algorithms deterministic and independent of FastAPI request objects, browser state, LLM output and HTTP concerns.
- Keep database queries in repositories or clearly owned service query functions; do not add ad-hoc ORM queries to React or algorithm modules.
- Keep permission evaluation centralized, explicit and testable. Do not implement slightly different authorization rules in each route.
- Keep workflow transaction boundaries visible. A service that performs an approval, dispatch, receipt or order must own or explicitly receive the transaction/session boundary and must make audit writes part of the same atomic operation where required.
- Use typed schemas at API boundaries and typed domain objects internally. Avoid `Any`, untyped dictionaries, broad `cast`, ignored type errors, `# noqa`, `type: ignore` and `as unknown as` in new code unless the reason is documented, narrowly scoped and independently tested.
- Do not catch broad exceptions and return success-shaped defaults. Preserve stable API errors and structured logs without exposing secrets.
- Avoid circular imports, hidden global mutable state, service-to-service import cycles and duplicated enum/permission definitions.
- Avoid one-file-per-function over-fragmentation. Extract modules only where there is a stable, cohesive responsibility and a clear dependency boundary.
- Use dependency injection for clocks, database sessions and external providers where tests need determinism. Do not create a global singleton that hides database or authorization context.
- Keep public service/API interfaces stable where possible. If an interface changes, update all callers, API/OpenAPI contracts, tests and documentation in the same change.
- Add docstrings for non-obvious security/domain invariants, not for self-evident lines. Prefer descriptive names and small functions with clear inputs/outputs.

#### Existing high-responsibility modules requiring a fresh review

The latest repository review observed the following modules as large or responsibility-dense. The line counts are a point-in-time signal, not a mandate or quality metric; remeasure them at Phase 0 and inspect call graphs before deciding how to refactor.

| Module | Approximate observed lines | Responsibility boundaries to inspect |
|---|---:|---|
| `backend/app/seed/builder.py` | 648 | Reference rows, pair selection, lead-time/batch construction, consumption generation, transfer/history construction and final seed-plan orchestration. |
| `backend/app/algorithms/redistribution.py` | 643 | Recipient analysis, eligible-batch allocation, donor-safety projection, candidate evaluation, ranking and recipient search. Preserve shared domain invariants and the already-extracted `redistribution_types.py`. |
| `backend/app/algorithms/scenario.py` | 562 | Event validation, snapshot reference validation, event application, canonical serialization/hash generation, scenario evaluation and action recommendation. |
| `backend/app/services/procurement_workflow.py` | 525 | Proposal creation, state transitions, simulated ordering, receiving, presentation mapping and query/read functions. Preserve transaction boundaries and workflow invariants. |
| `backend/app/services/simulations.py` | 470 | Snapshot loading, input conversion, computation/persistence, run listing/detail, comparison mapping and proposal creation. |

Potential decomposition (subject to Phase 0 findings):

- Seed builder: keep a small coordinator/facade and extract reference data, pair/stock generation, consumption/history and row serialization into cohesive modules that share an explicit typed build context. Preserve deterministic UUIDs, seeded random iteration order and exact row counts.
- Redistribution: separate internal candidate analysis, allocation/donor safety and result ranking only where the boundaries remain pure and independently testable. Do not duplicate the FEFO projection engine or scatter rule ordering.
- Scenario: separate event types/validation, snapshot transformation, canonical serialization and evaluation/recommendation. Keep canonical ordering and hashes byte-for-byte compatible unless an intentional versioned contract change is approved.
- Procurement workflow: separate proposal creation, transition commands, order/receipt operations and read/presentation mapping. Keep locking, transaction ownership, audit writes and state machine checks together with the operation they protect.
- Simulations: separate snapshot repository/loading, engine adapter, persistence/run lifecycle and comparison/presentation mapping. Keep the domain algorithm free of ORM/session dependencies.

The implementation plan must record actual new module names and the dependency graph before extraction. Retain compatibility facades for public imports if that reduces migration risk. Do not split a module solely to meet an arbitrary line count.

#### Frontend modularity and type safety

Review responsibility-heavy pages and components, including (at the reviewed baseline) procurement, Copilot, redistribution, scenario detail, inventory and Digital Twin pages. Extract stable UI components, query hooks, formatting/presentation helpers and state orchestration where this improves comprehension and testability. Keep feature ownership clear.

- API client and generated OpenAPI contract remain the source for network response validation; update the snapshot and frontend type contract tests whenever the backend API changes.
- Do not cast parsed URL parameters directly to enums/numbers; use shared parsers with bounds that match the API.
- Avoid duplicated page-level fetching and duplicated query-key definitions. Use existing TanStack Query conventions.
- Keep auth/session state out of `localStorage` and `sessionStorage`; do not persist user-specific query data across account changes.
- Keep expensive 3D code lazy-loaded and provide accessible non-3D alternatives for key data.
- Avoid giant render functions, deeply nested conditionals and components that combine route parsing, API access, validation, domain decisions and presentation.

#### No quality regression rule

The code-quality baseline is the actual Phase 0 branch/worktree state, not an old assessment. Existing Ruff, Mypy, TypeScript, ESLint, Prettier, tests, OpenAPI freshness, Playwright, axe and benchmark evidence must be captured before edits. After each phase, the same checks must pass or any pre-existing failure must be clearly separated with evidence. The implementation must not make quality worse by weakening checks, loosening types, deleting tests, masking errors, increasing timeouts without diagnosis or removing accessibility assertions.

---

## 11. Frontend authentication and protected application flow

### 11.1 Routes

Add feature-based routes consistent with the current `frontend/src/features/` structure. Suggested auth routes:

- `/login`
- `/signup`
- `/account-pending-approval`
- `/change-password`
- `/unauthorized`

For live/production mode:

- Unauthenticated `/` or `/overview` redirects to `/login`.
- Authenticated users enter the existing application shell and can only view pages permitted by the server-provided effective permissions.
- A `401` from the API clears in-memory auth state and redirects to sign-in.
- A `403` shows an accessible permission-denied state; it must not create a redirect loop.
- Expired sessions are handled consistently, with a clear sign-in-again message.

For demo mode, keep the existing overview experience only if it is still useful to evaluators, but require demo account sign-in if the same app is meant to demonstrate the new authorization requirement. Do not make demo mode a bypass that exposes any live data.

### 11.2 Frontend auth state

- Use a central auth provider/store backed by the `/auth/me` response.
- Keep session identifiers and CSRF secrets out of local/session storage.
- Use the browser's HttpOnly cookie automatically; frontend JavaScript must not read it.
- Use TanStack Query for the current-user query and invalidate it after login/logout/role change.
- Do not cache sensitive API data across logout or account switch.
- Clear user-scoped queries on logout and when the authenticated identity changes.
- Never treat route guards or client-side permission checks as the security boundary.

### 11.3 Login/signup UI behavior

- Use semantic labels and correct input types (`email`, `password`).
- Add `autocomplete` attributes such as `username`, `current-password` and `new-password`.
- Show password visibility control with accessible name and state.
- Display field-level validation and a linked error summary when appropriate.
- Keep error messages useful without confirming whether an email is registered.
- Disable duplicate form submissions while a request is in flight.
- Preserve typed email after a failed login; never preserve or log the password.
- Support password managers and paste.
- Use a clear loading, success, error and expired-link state.
- Do not rely on color alone for validation or role/status indicators.

### 11.4 API client and cookies

The existing frontend uses a Vercel `/api` proxy to the Render API. Prefer keeping browser requests same-origin through this proxy. Verify that:

- `Set-Cookie` and `Cookie` headers are forwarded correctly.
- The cookie is set for the Vercel app host as a host-only cookie and does not specify an invalid Render domain.
- CSRF headers are forwarded.
- The proxy does not cache authenticated API responses.
- Vercel rewrites do not expose the backend origin or secret variables to the browser unnecessarily.
- Development Vite proxy behavior matches the authentication flow closely enough to test it.

If cross-origin requests are unavoidable, configure exact CORS origins and `allow_credentials` intentionally. Never combine credentials with wildcard CORS. Verify preflight behavior and cookie settings in an actual deployed browser.

---

## 12. Data protection, validation and application security

### 12.1 Input validation

- Validate every request with strict Pydantic schemas and explicit bounds.
- Reject unknown fields where safe and appropriate; do not silently accept privilege-like properties.
- Normalize email addresses consistently.
- Validate UUIDs, pagination bounds, sort keys, dates, IDs and status transitions.
- Use allowlists for sort/filter fields; never interpolate untrusted SQL identifiers.
- Use SQLAlchemy parameterized expressions; no string-built SQL for user-controlled values.
- Escape/encode user-controlled display text to prevent XSS.
- Validate uploaded CSV files by size, type, encoding, columns, row count, cell length and business rules.
- Reject malformed, duplicate, negative or inconsistent inventory quantities before import.

### 12.2 Secrets management

- Store secrets in Render/Vercel environment settings or an appropriate secret manager, not in Git.
- Keep `.env` ignored and `.env.example` limited to placeholders.
- Rotate any credential that may have been committed or exposed; deleting it from the latest commit is not sufficient if it exists in history.
- Keep the LLM API key server-side only.
- Separate demo and production credentials, database URLs, session settings and no email-provider dependency.
- Use different credentials for migration and runtime database users.
- Never log environment dumps or complete settings objects.
- Add/retain secret scanning in CI and run a dedicated repository/history scan before release.

### 12.3 HTTP security headers and transport

The current middleware sets `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy`. Review and add, where compatible with the frontend and deployment:

- `Strict-Transport-Security` on HTTPS production responses (only after confirming HTTPS for the entire host/subdomain policy).
- A Content Security Policy suitable for Vite/React and the actual required scripts/assets; start with report-only if necessary, then enforce after fixing violations.
- `Permissions-Policy` with unnecessary browser capabilities disabled.
- `Cache-Control: no-store` for login, session, user, audit and sensitive operational API responses.
- `X-Content-Type-Options: nosniff`.
- Frame protection through CSP `frame-ancestors 'none'` or the existing `X-Frame-Options: DENY` as appropriate.
- A restrictive `Referrer-Policy`.

Do not copy a generic CSP that breaks the application's charting, map, 3D or API assets. Test the actual production build and browser console.

Also validate reverse-proxy behavior: trust forwarding headers only from the configured Vercel/Render proxy path, validate allowed hosts, and verify that the application does not accept attacker-supplied client-IP/protocol headers. This matters for rate limiting, secure cookies, redirect generation and request audit metadata.

### 12.4 Database and query security

- Keep SQL parameterized through SQLAlchemy.
- Scope every query by organization/facility authorization before returning rows.
- Avoid N+1 queries; use joined/select-in loading or bulk queries consistent with existing architecture.
- Keep database credentials least-privileged.
- Use explicit transaction boundaries for workflow operations.
- Preserve current PostgreSQL-specific constraints and row-lock integration tests.
- Do not expose database errors to clients.

### 12.5 Sensitive information and privacy

- Do not place passwords, temporary recovery credentials, session IDs, API keys or secrets in logs.
- Do not add patient names, patient IDs, prescriptions or patient-level clinical records to synthetic seed data.
- Minimize stored personal information to what is necessary for account management and auditability.
- Define retention/deletion rules for inactive users, sessions, administrator recovery records and audit history.
- Keep audit history sufficient for accountability; deactivation is usually safer than deleting a user referenced by operational audit events.
- Determine the actual deployment jurisdiction and applicable privacy/data-protection obligations before handling real hospital data. Do not claim HIPAA, Australian Privacy Act, GDPR or any other compliance without a scope-specific legal/technical assessment.

---

## 13. Audit logging and monitoring

The existing database protects audit rows from ordinary UPDATE/DELETE operations. Extend the audit model to capture authenticated actors and security events. A database trigger is useful defense-in-depth, but it does not make logs immutable against a database owner/superuser; do not overstate that guarantee.

### 13.1 Events to audit

At minimum:

- Signup request, administrator approval/rejection, account suspension/reactivation.
- Login success/failure, logout, password change, administrator-assisted recovery and account suspension/reactivation.
- Session created/revoked/expired, account suspended/reactivated.
- Role/facility/organization assignment changes.
- Permission-denied attempts for sensitive resources, with careful volume controls.
- Inventory adjustment, batch recall/quarantine/status change, import/export.
- Transfer proposal create, approve, reject, cancel, dispatch and receive.
- Procurement proposal create, approve/reject, order and receipt.
- Scenario runs and demo reset/seed events.
- Administrative and configuration changes that affect security or workflow policy.

### 13.2 Audit event shape

Use structured records with:

- Event ID and UTC timestamp.
- Authenticated actor user ID (nullable for system/seed events only), actor type and role/scope snapshot where appropriate.
- Action name.
- Entity type and ID.
- Organization/facility scope.
- Correlation/request ID.
- Outcome (success/denied/failure) and stable reason code.
- Minimal before/after fields needed for traceability.
- Source/provenance such as `user`, `system`, `seed` or `import`.

Do not store passwords, raw tokens, session cookies, API keys or unnecessary PII in audit JSON. Sanitize free text to prevent log injection.

### 13.3 Logging/monitoring operations

- Emit structured application logs with levels and request correlation IDs.
- Alert on abnormal login failures, permission denials, repeated login failures and password-change/recovery abuse, mass exports, repeated stale-proposal attempts and unusual administrative changes.
- Avoid alert policies that can be abused to lock out another user.
- Monitor database availability, migration failures, background-job failures, API error rate and latency.
- Ensure health endpoints expose no secrets or internal topology.
- Define incident response steps: revoke sessions, suspend account, rotate credentials, preserve logs, assess scope, restore from backup and notify stakeholders as legally/contractually required.
- Test log storage failure and avoid allowing audit/logging failures to cause silent loss of important transaction history.

---

## 14. AI Copilot and automation boundaries

The AI assistant is an explanatory interface, not an inventory authority or transaction executor.

Required controls:

- The backend's deterministic algorithms remain the source of truth for stock, forecast, expiry, FEFO, redistribution and procurement calculations.
- AI tools may read only a permission-filtered subset of backend data.
- The LLM must not execute arbitrary SQL, call unrestricted network URLs, access secrets or bypass authorization.
- The LLM must not create, approve, reject, dispatch, receive, cancel or order a transaction.
- If a user asks the AI to perform a privileged action, it should explain the approved workflow and direct the user to the normal authenticated UI/API operation.
- Tool outputs must be authorized for the requesting user before being passed to the model.
- Retrieved notes, imported text and user prompts are untrusted content; defend against prompt injection and instruction override.
- Set provider timeout, request size and rate limits; handle provider outage with an honest fallback state.
- Do not send unnecessary personal data or secrets to external LLM providers.
- Preserve the existing behavior that numerical answers are checked against backend tool outputs and clearly label rule-based versus AI-generated explanations.
- Add tests proving that assistant endpoints cannot execute SQL or mutate operational records.

---

## 15. Accessibility requirements — target WCAG 2.2 AA

Treat accessibility as a release requirement, including the new authentication and approval flows.

### 15.1 Forms and authentication

- Every field has a visible programmatic label.
- Required fields and validation rules are announced to assistive technology.
- Errors are associated with inputs via `aria-describedby` and focus is moved to an error summary when appropriate.
- Password visibility controls have accessible names and state.
- CAPTCHA or anti-bot controls, if ever added, must provide an accessible alternative.
- Avoid authentication puzzles that rely exclusively on memory, transcription or cognitive tests; support password managers and paste.
- Do not make authentication depend solely on a third-party visual CAPTCHA.

### 15.2 Application and dense tables

- Full keyboard operation for navigation, dialogs, menus, filter controls, table actions and chart alternatives.
- Visible focus indicator and focus not obscured by sticky headers/dialogs.
- Correct heading hierarchy and landmarks.
- Meaningful accessible names for icon-only buttons.
- Status conveyed by text/icon as well as color.
- Adequate text and non-text contrast.
- Responsive tables with a usable narrow-screen alternative; no page-level horizontal overflow.
- Accessible table captions, row/column headers and announced sort state.
- Dialog focus trap, Escape handling, focus return and accessible title/description.
- Avoid auto-refreshing content that unexpectedly moves focus; provide a polite announcement for important updates.
- Provide non-visual alternatives or tabular summaries for charts and the Digital Twin; do not make a 3D scene the only way to understand key operational data.

### 15.2.1 Measurable interaction requirements

In addition to the requirements above, verify the actual rendered UI against WCAG 2.2 AA success criteria relevant to each workflow. At minimum:

- Normal text contrast is at least 4.5:1 and large text at least 3:1; meaningful non-text controls, focus indicators and graphical information meet the applicable 3:1 contrast requirement.
- Reflow works at a 320 CSS-pixel viewport width and at 400% browser zoom without loss of information or two-dimensional scrolling, except for content that inherently requires it and has a usable alternative.
- Keyboard focus is visible, not hidden behind sticky headers/footers or obscured by dialogs, and returns to the invoking control when a dialog closes.
- Pointer targets meet WCAG 2.2 target-size requirements (generally at least 24 by 24 CSS pixels, subject to the standard's exceptions); use larger targets where practical for high-impact actions.
- Authentication must not impose an inaccessible cognitive-function test. Support password managers, paste, autofill and keyboard-only use.
- Announce asynchronous login, save, approval, error and session-expiry status changes using appropriate live regions without moving focus unexpectedly.
- Never rely on colour alone for risk, status, validity, warning or permission state.
- Tables, charts and the Digital Twin must have meaningful headings, labels, keyboard access and an equivalent textual/tabular presentation for essential values.
- Respect reduced-motion settings; do not use flashing content or unnecessary animation.

### 15.2.2 Accessibility design-system review

Review reusable form fields, buttons, status badges, tables, confirmation dialogs, navigation and alerts so accessibility improvements are applied once and consistently. Do not add page-specific ARIA roles where native semantic HTML already provides the correct behavior. Prefer testing accessible names and keyboard interaction rather than asserting implementation-specific attributes alone.

### 15.3 Testing

- Continue axe WCAG 2.2 A/AA Playwright scans for all major routes.
- Add scans for login, signup, pending approval, password change/recovery, profile/session management, user administration and role-restricted states.
- Run keyboard-only manual review of every critical flow.
- Test with at least one screen reader/browser combination before claiming accessibility readiness.
- Document the accessibility issues found and their disposition. Automated axe passing is not equivalent to complete WCAG conformance.

---

## 16. Performance and efficiency requirements

Security must not create unnecessary repeated database or frontend work.

- Fetch the current user/permission snapshot once per application session and refresh it after login/logout/role changes; do not make duplicate `/auth/me` calls on every component render.
- Cache only non-sensitive reference data or user-scoped data with clear invalidation. Clear cached sensitive data on logout/account change.
- Add indexes for normalized email, user memberships, role assignments, session hash/expiry and audit lookup fields.
- Keep session validation to a small indexed DB lookup or a carefully designed cache with revocation semantics; do not use an unbounded in-memory session map.
- Avoid N+1 permission checks by loading required memberships/assignments efficiently within a request.
- Keep API list pagination and server-side filtering. Never download the entire inventory or transfer table to filter in React.
- Preserve the existing lazy loading of routes and 3D content.
- Debounce search/filter calls and cancel stale requests where appropriate.
- Avoid rendering a large 3D Digital Twin on the initial login/dashboard route.
- Use query plans/EXPLAIN ANALYZE for new permission joins and frequent user/session lookups.
- Measure p50/p95 latency and SQL counts before and after auth integration using the existing isolated PostgreSQL benchmark approach.
- Do not add Redis or another managed service solely for fashion. For production rate limiting across multiple API instances, however, use a shared backend (managed Redis or a carefully implemented atomic PostgreSQL limiter); do not rely on per-process in-memory counters as a distributed security control.
- Keep expensive password hashing off the event loop. Use an appropriate threadpool/async strategy and load-test login behavior.
- Set pagination, request-size and export limits.
- Do not introduce arbitrary coverage/performance thresholds unsupported by measurements. Define measurable baselines and justify targets.

---

## 17. Testing strategy and mandatory scenarios

Every security-sensitive behavior must have a test. Test the backend directly; frontend-only tests do not prove authorization.

### 17.1 Backend unit tests

Add tests for:

- Argon2id hash/verify behavior and invalid-password behavior.
- Session token generation, hashing, expiry, revocation and rotation.
- CSRF token generation/validation and origin policy.
- Permission policy matrix and deny-by-default behavior.
- Role/facility/organization scope resolution.
- Pending-approval lifecycle and administrator-assisted recovery authorization.
- Temporary-password one-time display, forced change and audit behavior.
- Idempotency key validation and conflict handling.
- Workflow state transitions and maker-checker rules.
- Environment configuration matrix and invalid startup combinations.
- Demo seed guard behavior across all `APP_ENV`, `APP_MODE` and data-mode combinations.

### 17.2 PostgreSQL integration tests

Use the existing real PostgreSQL integration-test approach. Do not rely on SQLite for concurrency/locking behavior.

Must cover:

- Signup -> pending approval -> administrator assigns a least-privilege role/scope -> login.
- Pending-approval/suspended/deactivated user cannot access protected APIs.
- Login success/failure, generic failure response and rate limiting.
- Session cookie attributes, session persistence across requests and logout revocation.
- Administrator-assisted recovery authorization, one-time temporary credential handling, forced password change and session invalidation.
- CSRF missing/invalid token and origin mismatch.
- Every protected route rejects anonymous requests.
- Every mutation rejects an authenticated user without the required permission.
- Facility A user cannot read/update Facility B records by UUID or filter manipulation.
- User cannot alter their role/organization/facility scope through signup/profile APIs.
- Role revocation takes effect without waiting for a long-lived token to expire.
- Admin actions are auditable.
- Creator cannot approve/reject own proposal.
- Unauthorized approver cannot act outside their assigned scope.
- Proposal approval revalidates stock/expiry/reservation/route/cold-chain constraints.
- Simultaneous approval attempts cannot oversubscribe stock or create duplicate reservations.
- Replayed idempotency requests do not double-apply a movement/order.
- Dispatch and receipt are separate operations and are attributed to the correct identities.
- Live mode rejects synthetic seeding/reset operations.
- Demo seeding affects only the dedicated synthetic demo DB.
- Historical seeded audit/transfer records are not falsely assigned to real users.

### 17.3 Frontend component tests

Use the current Vitest + React Testing Library + user-event stack.

Test:

- Login/signup client validation and error states.
- Pending-approval and administrator-assisted recovery states.
- Protected route redirects and permission-denied state.
- Role-specific navigation visibility.
- No permission control is assumed to be enforced merely because it is hidden.
- Logout clears user-scoped caches and visible sensitive state.
- Expired session handling.
- Accessible form labels, error associations and keyboard behavior.
- Confirmation dialogs for approval/dispatch/receipt show the right proposal details and do not double-submit.

### 17.4 Playwright E2E scenarios

Add end-to-end scenarios that run against an isolated test deployment/database:

1. Anonymous user is redirected to login on a live-mode deployment.
2. User signs up and sees a pending-approval state; no email/SMS is sent.
3. Authorized administrator approves the account and assigns the intended role/scope.
4. User signs in with the email identifier and password.
5. Facility inventory officer views only assigned facility data.
6. Facility user cannot access another facility via direct URL or crafted API request.
7. Network coordinator creates a transfer proposal.
8. Proposal creator cannot approve it.
9. Assigned transfer approver reviews and approves after server revalidation.
10. Stale or invalid proposal cannot be approved.
11. Dispatch/receipt are separate and attributed correctly.
12. Auditor can review audit events but cannot mutate records.
13. User logs out; reusing the old session is rejected.
14. Password change/recovery invalidates previous sessions.
15. Demo environment displays a persistent synthetic-data/simulated-workflow banner.
16. Live production configuration starts without seeding synthetic records.

Do not run E2E tests against an unknown database or production database. Keep the existing rule that tests use a disposable database with a clearly test-specific name.

### 17.5 Security-focused tests and tooling

- Dependency vulnerability audit for Python and npm packages.
- Secret scanning (including repository history where appropriate).
- Static analysis and linting already in place.
- API fuzz/input-boundary tests for auth and workflow endpoints.
- OWASP ZAP baseline or an equivalent controlled DAST scan against a disposable staging deployment.
- Manual checks for IDOR/BOLA, privilege escalation, CSRF, session fixation, replay, XSS and rate-limit bypass.
- Verify no sensitive data appears in browser storage, logs, telemetry, error responses or source maps.
- Verify security headers and cookie attributes in the deployed response, not merely in a unit test.

### 17.5.1 Test-first and non-regression policy

Testing is a core deliverable, not a final cleanup activity. Every new feature, security boundary, workflow transition, migration, refactor and performance optimisation must include tests in the same implementation phase. Do not defer all tests to Phase 9.

For every behavior change, require:

1. A test demonstrating the expected behavior before or alongside the implementation.
2. Positive tests for authorized/successful behavior.
3. Negative tests for missing identity, wrong permission, wrong scope, invalid state, malformed input and replay where applicable.
4. Boundary tests for limits, null/empty values, expiry dates, quantity rounding and pagination boundaries.
5. Regression tests for any bug fixed or invariant at risk.
6. Integration tests where behavior depends on FastAPI routing, SQLAlchemy, PostgreSQL constraints, transactions, cookies or middleware.
7. Frontend tests for visible state, keyboard interaction, screen-reader announcements and API error handling.

Use deterministic fixtures and a fixed clock. Tests must not depend on wall-clock dates, external LLM services, production credentials, network access or order-sensitive shared state. Ensure tests clean up sessions, temporary data and processes.

Do not weaken, delete, skip or xfail an existing test to make the new implementation pass. Do not modify a timeout to conceal a hang or race; first profile and identify the cause. Any test that must be changed because the intended contract has legitimately changed needs an explanation and replacement coverage.

Capture test counts and duration by suite at baseline and after each major phase. Where coverage tooling is configured, record line and branch coverage for touched modules. Do not invent a repository-wide percentage target before establishing the baseline; instead, require direct branch coverage of security decisions and no unexplained coverage regression in touched code. Consider mutation testing for permission, status-transition and stock-constraint logic where tooling/runtime cost is reasonable.

#### Test traceability

Maintain a requirement-to-test matrix. Each critical requirement must map to one or more concrete test names and the latest execution result. Use explicit states: `PASS`, `FAIL`, `BLOCKED`, `NOT RUN`, `NOT APPLICABLE`. A test file existing is not evidence that it passed. Record exact command, environment/database identifier (never secrets), run date, commit SHA, counts and failure output summary.

#### Failure handling

When a check fails:

- Stop and identify whether it is caused by the new change, an existing failure, environment/configuration drift or an infrastructure blocker.
- Reproduce with the narrowest deterministic command.
- Fix the underlying issue rather than muting the assertion or suppressing the error.
- Re-run the focused test and the relevant broader suite.
- Record any unresolved failure and its impact.

### 17.6 Required project quality commands

Keep the existing commands and adapt only when the repository changes its package scripts.

Backend, from `backend/`:

```bash
python -m pytest tests/unit -q
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m mypy app
```

Frontend, from `frontend/`:

```bash
npm run typecheck
npm run lint
npm run format:check
npm run test
npm run build
npm run test:e2e
```

Repository submission checks, from repository root:

```bash
bash scripts/verify_submission.sh
```

Run every command in the correct environment. If an integration database is unavailable, report the tests as blocked/skipped; do not convert a blocked check into a pass.

---

## 18. CI/CD and deployment changes

### 18.1 Keep demo and real production deployments separate

Create and maintain separate configuration paths, for example:

- `render-demo.yaml`: dedicated demo service + dedicated synthetic database + explicit demo seed operation.
- `render-production.yaml` (or a production profile in the existing blueprint): live service + live database + no demo seeding.

The exact filenames can follow project conventions. What matters is that the live production deployment cannot accidentally inherit demo seed variables or the demo database URL.

### 18.2 Live production startup

The production startup sequence should:

1. Validate required configuration and secrets.
2. Connect to the intended live database.
3. Run controlled Alembic migrations using a deployment/migration step.
4. Verify database connectivity and required schema version.
5. Create no synthetic facilities, medicines, inventory, consumption or transfer records.
6. Start FastAPI.
7. Report health without exposing sensitive details.

Do not seed during every application restart. Do not use `--allow-production` in live production. Prefer a separate deployment job for migrations rather than having every horizontally scaled worker race to migrate.

### 18.3 Demo startup

A dedicated demo deployment may load the synthetic seed dataset, but:

- Its database credentials and database instance are different from production.
- The app visibly identifies demo mode.
- All demo records are synthetic and non-sensitive.
- Demo mutations are simulated and never call real hospital/supplier systems.
- Demo reset is restricted and transactional.
- The demo service cannot access the production DB through its environment or network path.

### 18.4 Vercel and Render configuration checks

- Verify Vercel project root remains `frontend/`.
- Verify `/api` and `/health` rewrites target the intended Render API.
- Confirm session cookies survive the Vercel proxy and use the frontend host.
- Confirm API responses with user-specific data are not cached by Vercel/CDN.
- Confirm Render environment variables use separate demo and live secrets.
- Confirm PostgreSQL connections use the intended database and TLS policy.
- Confirm CORS origins are exact and never wildcard when credentials are enabled.
- Confirm logs do not print complete environment/config values.
- Confirm production `APP_MODE=live`, `APP_DATA_MODE=live`, and demo seed/reset flags are disabled.

### 18.5 Backup and recovery

- Enable managed PostgreSQL backups appropriate to the deployment risk.
- Define recovery-point and recovery-time objectives with the system owner.
- Test restore to a separate staging database.
- Verify inventory ledger/reconciliation after restore.
- Keep database credentials and backup access separate from application runtime credentials.
- Document incident response and credential rotation.

---

## 19. Documentation and repository files that must be updated

Do not only change code. The current documents conflict with the requested auth-enabled direction and must be brought into agreement.

| File/path | Required update |
|---|---|
| `CLAUDE.md` | Remove the obsolete “no login” scope; define auth/RBAC, demo/live data separation, authorization, testing and release rules. Keep its existing audit-first and no-false-test-claims standards. |
| `docs/IMPLEMENTATION_PLAN.md` | Replace the no-login scope in §0, update execution milestones and add identity, security and go-live gates. |
| `docs/API_CONTRACT.md` | Replace the no-auth contract, add auth endpoints and define auth/permission/scope rules for every existing endpoint. |
| `docs/ARCHITECTURE.md` | Document identity/session services, authorization flow, database entities, demo/live boundaries, cookie/CSRF model and deployment profiles. |
| `docs/DOMAIN_RULES.md` | Reconcile actor identity, facility scope, maker-checker requirements and transfer/procurement authorization rules. Do not casually modify existing stock/FEFO rules. |
| `docs/DECISIONS.md` | Add a new dated decision superseding D-044 for the new auth-enabled scope; document cookie/session choice, role model, signup policy, demo/live configuration and migration plan. Preserve historical decisions. |
| `docs/TEST_PLAN.md` | Add authentication, authorization, data separation, concurrency, session and security test strategy. |
| `docs/TEST_MATRIX.md` | Add a row for each new permission, auth lifecycle and workflow-security scenario with exact tests/evidence. |
| `docs/PROJECT_STATE.md` | Record implementation state and actual verification commit/date. Do not mark unrun checks as passed. |
| `docs/SEED_DATA_SPEC.md` | Mark every seed record synthetic; document demo-only accounts and ensure no seed path applies to live production. |
| `docs/ASSUMPTIONS_AND_LIMITATIONS.md` | Document remaining production limitations, data-import gaps, password-only authentication limitation and any future optional provider integrations and any unimplemented integrations. |
| `.env.example` | Add safe placeholders for auth/session/email/data-mode settings; never put working secrets or default passwords in the file. |
| `render.yaml` | Remove live-production dependency on demo seed behavior. Split demo and live profiles/configuration. |
| `README.md` | Explain demo vs live deployment, signup/administrator approval, roles, demo credentials policy, local setup, test commands and limitations. |
| `backend/alembic/versions/` | Add a new forward migration after current head; do not alter historical migrations. |
| `backend/app/core/config.py` | Validate environment/data/workflow modes and production-required secrets. |
| `backend/app/core/demo.py` | Keep demo-specific checks but ensure they cannot authorize live actions. Introduce separate live authorization path. |
| `backend/app/main.py` and middleware | Add session/CSRF/auth middleware or dependencies, production security headers and credential-aware CORS only where required. |
| `backend/app/api/v1/` | Classify and secure every endpoint, including nested detail, workflow, admin and export routes. |
| `backend/app/models/`, `schemas/`, `repositories/`, `services/` | Add identity/session models, role/scope policy, actor identity and workflow checks. |
| `backend/tests/` | Add unit and PostgreSQL integration tests for identity, role enforcement, demo/live boundaries and concurrency. |
| `frontend/src/features/` | Add auth/account-management feature and integrate protected navigation/routes. |
| `frontend/src/app/`, `lib/`, `types/` | Add current-user state, API/CSRF handling, route guards and typed auth schemas. |
| `frontend/e2e/` | Add auth, RBAC, workflow and access-denial E2E tests plus axe coverage for auth routes. |
| `.github/workflows/ci.yml` | Run added backend/frontend security tests and dependency/secret checks; use isolated test services only. |

---

## 20. Recommended implementation sequence

Execute in the order below. Do not implement every feature simultaneously. Each phase has an integration checkpoint.

### Phase 0 — Repository audit and scope freeze

- Check `git status --short`, current branch, remote head and worktrees.
- Read the current `CLAUDE.md`, implementation plan, API contract, domain rules, architecture, migrations, config, seed scripts, every API route and test suite.
- Confirm current Alembic head and exact current app behavior.
- Inventory every API endpoint and label it public/read/authenticated mutation/demo-only.
- Inventory all routes that currently depend on `DemoActions`.
- Identify every static actor label and every demo-data creation path.
- Record current baseline test results and performance measurements.
- Write the decision entries before modifying frozen contracts.

**Exit gate:** A reviewed endpoint/permission matrix, deployment/data-mode matrix, migration plan and baseline report exist. No implementation started against an assumed code layout.

### Phase 1 — Demo/live data boundary

- Introduce validated `APP_DATA_MODE` and the new `APP_MODE` semantics.
- Split demo and live deployment profiles and database credentials.
- Remove seed-on-start from live production.
- Restrict demo seeding/reset to a dedicated synthetic demo database.
- Add startup validation and tests for every mode combination.
- Add honest live empty states and verify no synthetic fallback is imported into live data paths.

**Exit gate:** A test proves live mode refuses seeding/reset, and the demo profile still loads the repeatable synthetic dataset without touching live production.

### Phase 2 — Identity schema and forward migration

- Add user, membership, role-assignment and session tables. Do not add verification/reset-token tables.
- Add actor foreign keys to workflow/audit records without falsifying legacy seed actors.
- Add unique constraints, indexes and appropriate status constraints.
- Test upgrade from the actual current migration head on PostgreSQL 17.
- Test database backup/restore plan before applying to any live database.

**Exit gate:** Migration upgrade works from the current baseline; existing inventory/seed/workflow tests still pass.

### Phase 3 — Password, session, CSRF and auth services

- Implement Argon2id utilities.
- Implement opaque server-side sessions and secure cookie creation/clearing.
- Implement CSRF token and Origin validation.
- Implement rate-limited login/logout/current-user endpoints.
- Implement pending-approval signup and administrator-assisted account recovery; no email/SMS verification or automated reset delivery.
- Implement account lifecycle and session revocation.
- Add unit and PostgreSQL integration tests before frontend integration.

**Exit gate:** Auth tests prove session creation/revocation, generic failure behavior, token one-time use, expiry, CSRF and production fail-closed settings.

### Phase 4 — Centralized authorization and facility scoping

- Implement a central permission registry/policy service.
- Implement reusable authentication/permission/scope dependencies.
- Apply them to each endpoint based on the approved matrix.
- Make list queries facility/organization scoped in SQL.
- Add tests for anonymous, wrong-role, wrong-facility and wrong-organization access.

**Exit gate:** Every endpoint is classified and tested. No route relies exclusively on frontend hiding.

### Phase 5 — Proposal maker-checker and workflow identity

- Store creator/reviewer user IDs.
- Enforce creator != reviewer.
- Enforce reviewer permission and organization/facility scope.
- Revalidate data in the approval transaction.
- Add locking/idempotency for approve/dispatch/receive/order/receipt.
- Preserve the existing FEFO and stock domain rules.
- Ensure AI endpoints remain read-only.

**Exit gate:** PostgreSQL concurrency and authorization tests pass; no unauthorized or stale proposal can be approved.

### Phase 6 — Frontend auth and account experience

- Add login/signup/pending-approval/change-password pages.
- Add auth provider/current-user query and protected routes.
- Update API client to send CSRF header and use same-origin cookies.
- Clear user-specific caches on identity change/logout.
- Update sidebar/navigation according to effective permissions.
- Add account/session management screens as appropriate.

**Exit gate:** Frontend tests and a browser login/logout flow pass; no credential is stored in Web Storage.

### Phase 7 — Audit, security headers and monitoring

- Add actor IDs and structured security audit events.
- Review audit redaction and retention.
- Add CSP/HSTS/Permissions-Policy and correct cache controls.
- Add centralized rate limiting appropriate for multiple API instances.
- Add alerts and security event dashboards/logging.

**Exit gate:** Tests verify audit completeness/redaction and actual deployed responses show required headers/cookie behavior.

### Phase 8 — Accessibility and performance regression

- Add all auth/role screens to axe coverage.
- Complete keyboard review for forms, dialogs, tables and approvals.
- Run screen-reader spot checks.
- Measure new database queries and API response sizes/latencies.
- Tune indexes/queries only when measurements support the change.
- Ensure 3D/Digital Twin remains lazy-loaded and has a 2D/data alternative.

**Exit gate:** Automated accessibility checks pass, manual issues are resolved/documented, no new page overflow, and performance results are compared to baseline.

### Phase 9 — Full regression and security validation

- Run all backend unit/integration suites.
- Run frontend typecheck/lint/format/unit/build.
- Run Playwright E2E and axe.
- Run dependency/secret scans.
- Run controlled DAST against isolated staging.
- Complete a manual IDOR/privilege-escalation/CSRF/session test checklist.
- Verify the demo seed can never access or mutate live production data.

**Exit gate:** No known critical/high security issue remains open; all failed or blocked checks are transparently recorded.

### Phase 10 — Documentation, deployment and release evidence

- Reconcile all documentation listed in §19.
- Deploy demo and live profiles separately.
- Verify live production starts without seed data.
- Verify live account signup/administrator approval, sign-in, scope enforcement and maker-checker flow.
- Verify demo account roles in the demo instance.
- Verify health checks, backup, restore and restart persistence.
- Record exact commit SHA, deployment timestamp, test commands and results.

**Exit gate:** A release report distinguishes automated checks, manual checks, unverified assumptions and known limitations.

---

## 21. Acceptance criteria — do not declare complete until all applicable items are satisfied

### 21.1 Data and deployment

- [ ] Demo and production use separate databases and credentials.
- [ ] Real production configuration uses live data mode and live workflow mode.
- [ ] Live production startup does not run the demo seed loader.
- [ ] Live production cannot call demo reset/seed endpoints.
- [ ] No fake facility, stock, consumption, transfer or procurement values appear in live mode.
- [ ] Empty or incomplete live data is represented honestly.
- [ ] Demo banner and simulated action labels remain visible in the evaluator demo.

### 21.2 Authentication

- [ ] Sign-up/invitation flow works.
- [ ] Pending-approval/suspended/deactivated users cannot access protected resources until explicitly authorized.
- [ ] Sign-in uses Argon2id verification and rate limiting.
- [ ] Session cookie is Secure, HttpOnly, SameSite and host-only in production.
- [ ] Raw session IDs/tokens are not stored in the database or browser Web Storage.
- [ ] Logout revokes the session.
- [ ] Password change requires the current password and revokes other sessions.
- [ ] Administrator-assisted recovery is audited, temporary credentials are one-time displayed and forced to change at next login.
- [ ] Session expiry/rotation/revocation are tested.
- [ ] Auth endpoints return no password hashes or secrets.

### 21.3 Authorization

- [ ] Every API endpoint has a documented access classification.
- [ ] Backend denies anonymous access to protected endpoints.
- [ ] Backend denies users without the required permission.
- [ ] Facility and organization scope are checked server-side.
- [ ] Signup/profile payloads cannot assign privileged roles or arbitrary facilities.
- [ ] Role changes revoke/invalidate stale sessions or permission caches.
- [ ] Creator cannot approve their own transfer/procurement proposal.
- [ ] Auditor is read-only.
- [ ] Admin permissions do not silently bypass maker-checker workflow rules.

### 21.4 Workflow integrity

- [ ] Server recalculates recommendation/constraints; it does not trust browser numbers.
- [ ] Approval revalidates current stock, expiry, reservations, routes and cold-chain requirements.
- [ ] Stale proposal produces a clear conflict and cannot be approved without re-evaluation.
- [ ] Approval, dispatch and receipt are separate transitions.
- [ ] Database transaction and locking prevent oversubscription/double application.
- [ ] Idempotency prevents duplicate actions.
- [ ] Every consequential action has an authenticated audit actor.
- [ ] AI cannot execute or approve transactions.

### 21.5 Quality, accessibility and performance

- [ ] Ruff, Ruff format, Mypy and backend pytest pass.
- [ ] Frontend typecheck, ESLint, Prettier, Vitest and production build pass.
- [ ] Playwright auth/workflow/accessibility/layout tests pass.
- [ ] Keyboard-only critical flows are reviewed.
- [ ] Screen-reader checks are completed and documented.
- [ ] No new serious/critical automated accessibility finding remains unexplained.
- [ ] No page-level horizontal overflow is introduced.
- [ ] No unnecessary N+1 query or full-table transfer is introduced.
- [ ] Performance is measured against the existing baseline.
- [ ] Dependency and secret scans are reviewed.
- [ ] All checks are associated with the final commit SHA and execution date.

---

## 22. Implementation guardrails for Claude Code

Use this section as the working instruction set when implementing the plan.

1. **Work sequentially.** Do not start parallel sessions or overlapping file edits. Freeze contracts first, then complete one phase at a time.
2. **Audit before editing.** Inspect current `git status`, branch, current remote head, migrations, API routes, frontend routing, tests and deployment. The branch may have changed since this document was written.
3. **Preserve existing functionality.** Do not rewrite the forecasting, FEFO, expiry, redistribution, procurement or simulation engines unless a proven bug requires it. Add tests before changing behavior.
4. **Do not blindly restore old auth code.** D-012 was superseded by D-044. Design the new session/cookie/CSRF/authz system from the current architecture and add a new migration.
5. **Never weaken tests.** Do not remove assertions, skip failing tests, lower meaningful coverage, or increase timeouts simply to make CI green. Investigate and document the cause.
6. **Do not invent results.** Report exact commands, exit codes, counts, commit SHA and environment. Mark blocked tests as blocked.
7. **Do not use a production database for testing.** Use the isolated PostgreSQL test database and disposable staging only.
8. **Do not seed production.** If environment configuration is ambiguous, fail closed and ask for an explicit deployment decision instead of guessing.
9. **Do not introduce insecure shortcuts.** No role dropdown, no hardcoded admin password, no bearer token in localStorage/sessionStorage, no wildcard credentialed CORS, no unprotected admin route, no static actor label for live operations.
10. **Keep modules cohesive.** Avoid creating giant authentication/workflow files. Use focused services, repositories, schemas and policy modules.
11. **Keep API contracts synchronized.** Update generated OpenAPI snapshots, typed frontend schemas, `API_CONTRACT.md`, tests and docs when a route or response changes.
12. **Use a migration, not a schema reset.** Do not drop current inventory, audit or workflow data to simplify the auth migration.
13. **Add tests with every feature.** Each new permission and data mode needs positive and negative tests.
14. **Review the final diff.** Check for secrets, debug routes, `print`, TODO security bypasses, stale no-login language, demo seed references and accidental production configuration drift.
15. **No deploy without authorization.** Prepare code and deployment instructions; do not alter the live production deployment/database without explicit approval.

### Suggested final Claude implementation report

At the end, report:

- Current branch and commit SHA.
- Exact files created/modified.
- Migrations added and tested.
- Auth/session model and cookie/CSRF implementation.
- Permission matrix and secured endpoint count.
- Demo/live configuration matrix and evidence that production seeding is blocked.
- Backend/frontend tests actually run and their results.
- Accessibility checks and manual review completed.
- Performance before/after measurements.
- Dependency and secret scan results.
- Remaining issues, blocked checks and production limitations.

---

## 23. How this work supports the hackathon evaluation criteria

| Evaluation area | Evidence the implementation should produce |
|---|---|
| Code quality | Cohesive modules, clear service boundaries, strict types, explicit API contracts, forward migrations, no duplicated business logic, reviewed diffs and current docs. |
| Security | Password hashing, secure sessions, CSRF, rate limits, server-side RBAC, object/facility scope, maker-checker, transaction revalidation, audit history, secrets scanning and DAST results. |
| Efficiency | Indexed lookup paths, no N+1 permission queries, bounded pagination, optimized session/current-user fetching, lazy 3D, measured API/SQL baselines. |
| Testing | Unit, PostgreSQL integration, concurrency, frontend, Playwright, accessibility, mode-boundary, security regression and deployment smoke tests. |
| Accessibility | WCAG 2.2 AA-oriented implementation, axe scans, keyboard navigation and screen-reader review. |
| Problem statement alignment | Clear recommendation → proposal → authorized review → approved → dispatch → receipt flow, with stock-constraint revalidation and audit trail. |

Do not add a login feature just for appearance. The score-relevant evidence is that an unauthorized actor is actually unable to perform or view an operation, and that the authorized workflow is demonstrated end-to-end.

---

## 24. Known limitations that must remain explicit

- Passing the repository's test suite does not constitute a penetration test or external security certification.
- Automated axe scans do not prove full WCAG conformance.
- A synthetic demo database cannot prove correctness against live hospital data quality or scale.
- A simulated transfer or purchase is not a real dispatch, supplier order or hospital authorization.
- The platform should not be described as clinically validated or production-ready for real medicine logistics until the real data integrations, operational policies, security review, recovery plan, monitoring and user acceptance are completed.
- The legal/privacy requirements depend on the actual deployment countries, organization and data handled. Obtain the appropriate review before onboarding real hospitals or personal/health data.
- A database append-only trigger protects against ordinary application updates but not against a privileged database administrator; production audit immutability needs additional controls if required by the threat model.

---

## 25. Official security and accessibility references

Use the versions current at implementation time. These are engineering references, not proof of compliance.

1. **OWASP Application Security Verification Standard (ASVS) 5.0.0** — security verification requirements for web applications and APIs: https://asvs.owasp.org/ and https://owasp.org/www-project-application-security-verification-standard/
2. **OWASP Password Storage Cheat Sheet** — password hashing and Argon2id guidance: https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
3. **OWASP Session Management Cheat Sheet** — secure session identifiers, cookie attributes, TLS and browser storage guidance: https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
4. **OWASP Authorization Cheat Sheet** — deny-by-default and authorization design: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
5. **OWASP CSRF Prevention Cheat Sheet** — CSRF tokens, SameSite and Origin checks: https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
6. **OWASP REST Security Cheat Sheet** — API authorization, HTTPS, JWT validation and error handling: https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html
7. **OWASP Logging Cheat Sheet** — safe audit/security logging and sensitive-data exclusion: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
8. **NIST SP 800-63-4 / SP 800-63B-4** — current digital identity and authenticator guidance (published July 2025): https://csrc.nist.gov/pubs/sp/800/63/4/final and https://csrc.nist.gov/pubs/sp/800/63/B/4/final
9. **W3C WCAG 2.2** — accessibility standard and success criteria: https://www.w3.org/TR/WCAG22/

---

## 26. Final release principle

MediRelay Sentinel should have two honest operating experiences:

- **Evaluator/demo experience:** realistic synthetic records, visibly marked as synthetic, role-specific demo accounts, simulated approvals/transfers and safe repeatability.
- **Live production experience:** no synthetic records, no demo reset/seed path, administrator-approved accounts (email ownership is not verified), scoped permissions, approved human workflows, real audit actors, controlled data onboarding and tested operational safeguards.

The two experiences may share the same application code, but they must not share operational databases, credentials or authorization shortcuts. The existing tested inventory intelligence must remain the product's calculation authority. The new security layer must protect that logic, not replace it.

---

## 27. Non-negotiable code quality, correctness and no-regression charter

This section is a hard constraint for every implementation phase. A feature is not acceptable if it works in the happy path but damages the existing codebase, business rules, accessibility, performance or test reliability.

### 27.1 Quality priorities

Apply these priorities in order when trade-offs arise:

1. **Data integrity and domain correctness.** Inventory quantities, reservations, FEFO, expiry, forecasting, redistribution feasibility, procurement quantities, transaction state and audit attribution must remain correct.
2. **Security and authorization.** Backend-enforced access control and safe failure take priority over convenience or a superficially smooth UI.
3. **Regression safety.** Existing supported demo workflows and existing tests must continue to work unless an intentional behavior change is approved and documented.
4. **Accessibility and usability.** New and existing affected flows must remain keyboard and assistive-technology usable.
5. **Maintainability and type safety.** Code must remain modular, comprehensible, testable and statically checked.
6. **Performance and efficiency.** Optimise measured bottlenecks without weakening validation or consistency.
7. **Visual polish.** Maintain the current design language; avoid unrelated redesigns.

A lower-priority goal must never be achieved by silently compromising a higher-priority one.

### 27.2 Explicit prohibited shortcuts

The agent must not:

- Delete, skip, weaken or rewrite existing tests simply to obtain green CI.
- Change strict type-checking settings, add blanket `ignore_errors`, disable lint rules, broadly suppress warnings or loosen TypeScript strictness to avoid fixing errors.
- Add broad `Any`, `unknown as`, `cast`, `type: ignore`, `noqa`, `eslint-disable`, `@ts-ignore` or `@ts-nocheck` as a shortcut. Any exceptional suppression must be local, justified in a comment and covered by a test.
- Replace precise quantity/date/decimal/FEFO calculations with floats, approximations or client-side calculations.
- Remove validation, authorization checks, DB constraints, locking, audit events, accessibility semantics or error handling to simplify a change.
- Catch all exceptions and return empty arrays, zero values, success-shaped data or generic defaults that conceal a failure.
- Use frontend state, hidden buttons, route guards or caller-supplied actor labels as security controls.
- Add unbounded in-memory caches, cross-request inventory caches or stale permissions without an explicit invalidation and revocation design.
- Introduce a new framework, ORM, state library, queue, cache, microservice, service provider or paid platform without an architectural justification and explicit approval where material cost/operational burden is involved.
- Perform a broad rewrite when a narrow change can satisfy the requirement.
- Claim complete production readiness, WCAG conformance, penetration-test completion or healthcare compliance based only on passing unit tests.

### 27.3 Required code review standard

Before considering a module complete, the agent must review:

- Responsibility boundaries and whether the module has one coherent reason to change.
- Function complexity and nested control flow; extract helpers when they create meaningful concepts, not just to reduce line count.
- Type annotations, nullable values, parsing, validation and error contracts.
- Dependency direction and circular import risk.
- Duplicate business rules or duplicated permission checks.
- Transaction ownership, lock ordering and commit/rollback behavior.
- Resource lifecycle: DB sessions, async tasks, file handles, Three.js objects, browser listeners and timers.
- Logging/redaction and user-visible error messages.
- Test coverage of normal, invalid, unauthorized, concurrent and boundary cases.
- Documentation and API-contract accuracy.

Do not impose an arbitrary maximum line count. Large modules should be decomposed when their responsibilities are genuinely distinct. Small modules should not be split into excessive fragments that obscure the flow.

### 27.4 Refactoring rules for high-responsibility modules

The five large backend modules listed in §10.5 require a deliberate decision in Phase 0. The expected outcome is a clear documented decision for each module: `refactor`, `retain with rationale`, or `defer with reason`. Do not simply mark them complete because the rest of the security feature has been implemented.

For every refactor:

1. Capture the current public imports, call graph, output shapes and test behavior.
2. Add characterization tests for deterministic output and critical invariants before moving code.
3. Identify stable responsibility boundaries and create a dependency diagram.
4. Extract the smallest cohesive unit first.
5. Keep the existing public import path as a compatibility facade when that limits breakage.
6. Keep types in one canonical module; do not duplicate enums or domain dataclasses.
7. Preserve ordering, rounding, sort stability, deterministic seeds, generated IDs and serialized hashes.
8. Run focused tests after each extraction, then full backend tests.
9. Inspect the diff for accidental behavior changes and unexpected dependencies.
10. Update architecture docs and tests to point at the new ownership boundaries.

For the seed builder, prove that the complete seed plan remains identical for a fixed business date, including table row counts, deterministic IDs, ordering and representative row values. For redistribution/scenario, prove candidate ordering, reason-code sets/order, quantities, snapshot hashes and warnings remain unchanged for equivalent inputs. For procurement/simulation workflow extraction, prove state transitions, audit events, transaction behavior and response schemas remain unchanged except for explicitly approved identity fields.

### 27.5 Frontend correctness and maintainability rules

- Keep API data fetching in feature hooks/query modules and use stable query keys.
- Keep permission decisions sourced from the authenticated server response; the frontend may hide unavailable actions but must still handle backend `401`, `403`, `404`, `409` and validation errors.
- Do not duplicate stock, forecast, FEFO, transfer eligibility or procurement math in the browser.
- Do not store authentication secrets or session identifiers in Web Storage.
- Clear sensitive query cache on logout, account suspension, role/scope change and identity switch.
- Keep controls semantic; do not replace buttons/links/forms with clickable generic containers.
- Ensure asynchronous states, dialogs, form errors and navigation remain accessible.
- Preserve route-level lazy loading, especially the Digital Twin/Three.js stack.
- Avoid introducing visual regressions at existing responsive breakpoints.

### 27.6 Code review and diff hygiene

At the end of each phase:

- Review all changed files, not only the files touched most recently.
- Inspect `git diff --check` and the complete diff for accidental edits.
- Search for new suppressions (`type: ignore`, `noqa`, `eslint-disable`, `@ts-ignore`), debug prints, hardcoded credentials, TODO bypasses and unsafe defaults.
- Verify no generated artifacts, local DB files, test reports containing secrets or environment files were committed accidentally.
- Verify Alembic migration order and generated OpenAPI freshness.
- Verify docs accurately describe the new implementation and do not retain stale no-login/no-auth statements.
- Confirm that no changes were made to unrelated visual/product features.

---

## 28. Testing is a first-class product requirement

The test suite is part of the deliverable and must evolve with the implementation. Treat the existing tests as a safety net and a description of current behavior, not as disposable scaffolding.

### 28.1 Test layers and what each proves

| Layer | What it proves | Required focus |
|---|---|---|
| Pure unit tests | Deterministic rules independent of infrastructure | Password policy, session hashing/expiry, policy matrix, scope checks, state transitions, FEFO and rounding invariants. |
| Service tests | Correct orchestration of repositories, algorithms and transactions | Auth lifecycle, approval service, audit transaction, proposal creation and revalidation. |
| PostgreSQL integration tests | Real database constraints, locks, transaction isolation and migrations | Concurrent transfer/procurement approvals, idempotency, uniqueness, rollback and session revocation. |
| API tests | HTTP contract, status codes, cookies, headers, dependencies and error mapping | Every protected route, 401/403/404 policy, CSRF, rate limiting, schema validation and pagination. |
| Frontend unit/component tests | User-visible state and interaction behavior | Auth form states, pending approval, role navigation, error announcements, dialogs, cache clearing. |
| Playwright E2E | Browser-level workflows across frontend/API/database | Signup, admin approval, login, scoped data, maker-checker, dispatch/receipt and logout. |
| Accessibility tests | Automated accessibility checks and keyboard behavior | axe scans, labels, landmarks, contrast, focus, dialog interaction and responsive reflow. |
| Performance tests | Measured cost and regression of common paths | SQL count, query plan, API p50/p95, scenario runtime, password-hash throughput, bundle sizes. |
| Security scans/manual tests | Known vulnerability classes and configuration issues | Dependency audit, secret scan, SAST/DAST, IDOR, CSRF, session fixation, privilege escalation. |

No one layer substitutes for another. A component test cannot prove backend RBAC; a backend unit test cannot prove browser cookie behavior; an axe scan cannot prove keyboard-only accessibility; a passing test suite cannot prove production capacity.

### 28.2 Mandatory feature implementation loop

For each feature or refactor:

1. Define acceptance behavior and threat/domain cases.
2. Add or update focused tests.
3. Implement the smallest cohesive change.
4. Run focused tests.
5. Run relevant wider suite(s).
6. Run static analysis/type checks for changed code.
7. Review API/schema/documentation changes.
8. Record the actual command, result, environment and remaining limitation.

Do not accumulate many untested phases and attempt to debug everything at the end.

### 28.3 Security test matrix requirements

Every protected resource should have representative tests for:

- Anonymous access.
- Correct role + correct scope.
- Correct role + wrong facility.
- Correct role + wrong organization.
- Wrong role + correct scope.
- Suspended/pending/deactivated user.
- Revoked session.
- Changed role/scope while session exists.
- Malformed or missing object identifier.
- Attempted mass assignment of role/organization/facility/status.
- Replay, duplicate submit and concurrent requests for mutations.

For maker-checker, test creator == approver, different approver in scope, different approver out of scope, system admin attempting self-approval, rejected proposal replay and stale proposal revalidation.

### 28.4 Workflow/domain regression matrix

Maintain regression cases for:

- Inventory on-hand, reserved, available and protected quantities.
- Batch status exclusions (recalled, quarantined, damaged, expired or otherwise ineligible).
- FEFO lot ordering, expiry cutoff, receiving buffer and dispatch transit.
- Recipient demand, stockout horizon and expiry absorption.
- Supplier activity, lead-time validity, MOQ and pack-size rounding.
- Procurement status transitions and inbound shipment reconciliation.
- Transfer approval, reservation, dispatch, partial receipt, discrepancy and cancellation behavior supported by the current domain.
- Scenario event application order, canonical snapshot serialization and hash determinism.
- Seed IDs, random sequence, generated row ordering and idempotent seed behavior.
- AI Copilot read-only tool allowlist and authorization-scoped output.

### 28.5 Coverage and regression evidence

During Phase 0, capture coverage for the current baseline if a compatible coverage tool is already configured or can be added without destabilizing the environment. Do not impose an arbitrary whole-repository percentage. New authentication, authorization and transactional decision code must have direct tests for each branch of its security decision table; use line/branch reports to identify gaps. Any coverage decrease in touched code must be explained and justified, not hidden.

Keep the existing counts in `docs/PROJECT_STATE.md` as historical provenance only; re-run tests on the actual implementation branch and record fresh counts. Never present a previous commit's 502 backend tests, 166 frontend tests or 28 Playwright tests as verification of code added later.

---

## 29. Accessibility is a release gate for every affected workflow

Accessibility must be considered during component design and implementation, not as a separate final polish task. Every new page or changed shared component must include relevant automated checks and interaction tests.

### 29.1 Required affected routes/states

At minimum, test:

- Login and signup, including invalid credentials, required fields and password mismatch.
- Pending approval, suspended account and deactivated account states.
- Password change and administrative recovery guidance.
- User administration and role/scope assignment forms.
- Unauthorized and forbidden states.
- Inventory and batch status forms.
- Transfer proposal, review, approval, rejection, dispatch and receipt dialogs.
- Procurement proposal creation and approval.
- Audit history tables and filters.
- Session-expired and CSRF failure states.
- Error, empty, loading and success states for all affected screens.

### 29.2 Definition of accessibility completion

A route is not marked accessible solely because the axe scan passes. For critical workflows, record:

- Automated axe result and axe-core version.
- Keyboard-only pass/fail for all controls and error states.
- Focus order, initial focus, focus trap and focus return for dialogs.
- Screen-reader spot-check environment (browser + screen reader) and observed issues.
- Zoom/reflow and 320 CSS-pixel narrow viewport behavior.
- Contrast check for text, controls, focus and charts.
- Any exceptions and equivalent alternatives.

Do not claim WCAG conformance unless an appropriately scoped conformance evaluation has actually been performed.

---

## 30. Migration, rollout and recovery safeguards

Authentication and data-mode changes affect every API consumer and deployment profile. Roll them out in controlled, reversible steps.

### 30.1 Expand-and-contract migration approach

- Take and verify backups before any live schema migration.
- Add new nullable actor references and identity tables in an additive migration first.
- Backfill only values that are provably known. Do not invent user identities for historical static labels or seed/system records.
- Deploy code that can read legacy records and new identity references.
- Validate data and constraints before tightening non-null requirements for live operations.
- Keep migration and application startup behavior safe when two app versions overlap during deployment.
- Do not run destructive `downgrade` operations against production without an explicitly approved data-preservation plan.
- Prefer a forward-fix migration over a rollback that deletes identity, session or audit data.

### 30.2 Deployment gates

Before a live deployment:

- Confirm the target database identity, host and credentials from the deployment console; do not infer safety only from a database name.
- Verify the live service does not possess demo database credentials and the demo service does not possess live credentials.
- Run migrations through a controlled single deployment step, not concurrently in every worker startup.
- Verify production settings fail closed when secrets/origins/cookie settings are missing.
- Verify no seed/reset command can run in live mode.
- Verify HTTPS, proxy trust, allowed hosts, cookies, CSRF and cache headers through the real deployment path.
- Test signup -> pending approval -> admin assignment -> login -> authorized read -> authorized proposal -> independent approval -> dispatch/receipt where supported.
- Confirm monitoring, backup, restore and rollback/forward-fix instructions are current.

### 30.3 Demo release gates

The demo must continue to work for hackathon evaluation:

- Synthetic demo data remains clearly identified and deterministic.
- Demo and production databases/secrets remain isolated.
- Role-specific demo accounts are provisioned through a controlled deployment/CLI method; credentials are not committed to source.
- Demonstration mutations remain simulated and clearly labelled.
- Demo reset/seed is restricted to the synthetic demo deployment and cannot resolve the live database URL.
- Existing core dashboard, forecast, expiry, redistribution, procurement, simulation, Digital Twin and Copilot experiences are regression-tested.

---

## 31. Phase completion checklist and sign-off template

A phase can be marked complete only when all applicable rows below are evidenced:

| Gate | Required evidence | Status | Evidence link/command/commit |
|---|---|---|---|
| Scope understood | Phase-specific requirements and affected files/call graph recorded | NOT RUN | |
| Domain/security design | Decisions and threat cases documented | NOT RUN | |
| Tests added/updated | Focused positive, negative and boundary tests | NOT RUN | |
| Implementation | Code implemented without unrelated rewrite | NOT RUN | |
| Focused verification | Relevant unit/service/API tests pass | NOT RUN | |
| Wider regression | Backend/frontend/integration suite as applicable | NOT RUN | |
| Static quality | Lint, format, type-check and contract checks | NOT RUN | |
| Accessibility | Automated and manual checks relevant to changed UI | NOT RUN | |
| Performance | Baseline/final metrics where the change can affect performance | NOT RUN | |
| Documentation | API, architecture, testing, deployment and state docs updated | NOT RUN | |
| Diff/security review | No secrets, bypasses, suppressions or accidental changes | NOT RUN | |

Use only `PASS`, `FAIL`, `BLOCKED`, `NOT RUN` or `NOT APPLICABLE` when filling status. Include a reason for every status other than `PASS`.

---

## 32. Master implementation prompt for Claude Code

Copy the prompt below into Claude Code after placing this complete document in the repository at `docs/PRODUCTION_SECURITY_IMPLEMENTATION_PLAN.md`.

```text
You are the Senior Full-Stack Engineer, Application Security Engineer, Backend Architect, QA Engineer, Accessibility Engineer and Release Engineer responsible for implementing MediRelay Sentinel's production-readiness upgrade.

Repository: https://github.com/MohammedBilalTanveer/MediRelay
Primary specification: docs/PRODUCTION_SECURITY_IMPLEMENTATION_PLAN.md

THIS IS AN IMPLEMENTATION TASK. Do not stop after analysis or create another plan. Inspect, implement, test, verify and document the work in the existing codebase.

NON-NEGOTIABLE ORDER:
1. Work in one sequential Claude Code session. Do not create parallel agents, worktrees or sessions.
2. Read the entire implementation plan before modifying application code.
3. Start with Phase 0. Inspect git status, branch, current main/remote commit, all relevant architecture, models, migrations, endpoints, frontend routes, tests, CI and deployment files. Establish actual test/performance/accessibility baselines.
4. Do not modify application code until the audit and design decisions are recorded.
5. Then execute the phases in order. Do not stop after a phase to ask whether to continue when the next step is clear and safe.

QUALITY AND CORRECTNESS ARE HARD RELEASE GATES:
- Never weaken, delete, skip or silence existing tests to obtain a pass.
- Never loosen Ruff, Mypy, TypeScript, ESLint or other strict checks as a shortcut.
- Never add broad Any/casts/type-ignore/noqa/eslint-disable suppressions to hide defects.
- Never remove domain validation, database constraints, locking, audit events, accessibility semantics or error handling to simplify implementation.
- Preserve existing forecasting, FEFO, expiry, inventory, redistribution, procurement, scenario, seed determinism, AI read-only boundaries and demo functionality.
- Add tests with each feature/refactor. Test positive, negative, boundary, unauthorized, wrong-scope, replay and concurrent behavior where applicable.
- PostgreSQL transactions, row locks and concurrency must be tested against the isolated PostgreSQL _test database, not inferred from SQLite.
- If semantic equivalence cannot be demonstrated for a domain refactor, stop that refactor, preserve the original code and report the blocker rather than risk data correctness.
- Keep modules cohesive and typed. Refactor large modules based on distinct responsibilities, not arbitrary line counts. Review seed/builder.py, algorithms/redistribution.py, algorithms/scenario.py, services/procurement_workflow.py and services/simulations.py, plus responsibility-heavy frontend pages, and document a refactor/retain/defer decision for each.

SECURITY REQUIREMENTS:
- Basic signup/login with display name, email, password and confirmation; validate confirmation server-side and never store it.
- Argon2id password hashing; generic login errors; rate limiting.
- No email/mobile verification, OTP, MFA, paid messaging provider, email reset links or third-party identity provider.
- New accounts are pending approval with no operational permissions. Signup cannot set role, organization, facility, status or admin flags.
- Opaque server-side sessions; store only a secure hash/keyed digest of the session ID; Secure/HttpOnly/SameSite/host-only cookies; CSRF token and Origin checks; no tokens in localStorage/sessionStorage.
- Password change requires current password. Admin-assisted recovery is audited, temporary credential shown once and forced to change. Do not expose passwords to administrators.
- Enforce backend RBAC and organization/facility/resource scope on every protected endpoint. Deny by default. Prevent horizontal/vertical escalation and maker-checker self-approval.
- Use the seven role responsibilities in the plan: System Administrator, Organization Administrator, Facility Manager, Inventory Officer, Procurement Officer, Approver and Viewer. Map to current data model deliberately; do not create duplicate role taxonomies.
- Revalidate transfer/procurement state transactionally using current DB state and PostgreSQL locks/constraints/idempotency.
- Actor IDs in live operations must be authenticated user IDs, not frontend labels.
- Preserve the AI Copilot read-only and permission-scoped.
- Separate synthetic demo and live production databases, credentials, settings and deployment profiles. Live production must never seed/reset synthetic data. Do not rewrite historical migrations; add forward-only migrations.

ACCESSIBILITY REQUIREMENTS:
- Target WCAG 2.2 AA for all new/changed routes and shared components.
- Preserve keyboard navigation, visible/unobscured focus, correct semantics, labels, error associations, announcements, contrast, responsive reflow, target sizes and reduced-motion support.
- Add axe coverage for login, signup, pending approval, account management, administration and all changed workflows.
- Perform keyboard-only and screen-reader spot checks for critical workflows. Do not claim WCAG conformance based only on axe.
- Preserve accessible alternatives for charts and the Digital Twin.

TESTING REQUIREMENTS:
- Add backend unit/service/API/PostgreSQL integration and concurrency tests.
- Add frontend Vitest/React Testing Library tests for auth state, role UI, 401/403, session expiry, cache clearing, validation, accessible dialogs and workflow controls.
- Add Playwright E2E for signup -> approval -> login -> scoped operations -> independent approval -> dispatch/receipt -> logout, plus access-denial cases.
- Run Ruff, Ruff format, Mypy, pytest, OpenAPI freshness, TypeScript typecheck, ESLint, Prettier, Vitest, production build and Playwright/axe where the environment supports them.
- Run dependency and secret scans. Perform controlled DAST/manual security tests against disposable staging only.
- Report exact commands and real outcomes. Mark unavailable checks BLOCKED; never call them passed.

EFFICIENCY REQUIREMENTS:
- Preserve the existing performance baseline and request-scoped calculation reuse.
- Avoid N+1 permission checks, unbounded caches, unnecessary duplicate /auth/me calls and full-table frontend filtering.
- Clear user-scoped cache on logout/identity/scope changes.
- Keep Digital Twin/Three.js lazy-loaded.
- Benchmark query counts, API p50/p95, transaction durations and frontend chunks before/after material changes. Do not use performance changes to weaken business constraints.

DOCUMENTATION REQUIREMENTS:
- Keep README, CLAUDE.md, IMPLEMENTATION_PLAN, API_CONTRACT, ARCHITECTURE, DOMAIN_RULES, DECISIONS, TEST_PLAN, TEST_MATRIX, PROJECT_STATE, seed spec, assumptions, .env.example and deployment profiles synchronized with actual code.
- Replace stale no-login statements only when the corresponding auth feature is actually implemented.
- Update generated OpenAPI snapshot and frontend types when contracts change.
- Record all migration names, test evidence, accessibility review, performance measurements, deployment instructions and limitations.

GIT AND DEPLOYMENT SAFETY:
- Preserve user changes. Do not reset, clean, stash, rebase or force-push.
- Do not commit, push, deploy or modify production databases without explicit authorization.
- Use only isolated disposable databases for tests and E2E.
- Never print secrets or complete environment configuration.

IMPLEMENTATION METHOD:
At the beginning of each phase, state the objective, files likely to change, dependencies and risks. Inspect code, add tests, implement the smallest cohesive change, run focused checks, run relevant wider checks, review the diff and update the plan checklist. Continue sequentially while safe and unambiguous. If a material decision is genuinely ambiguous or risks production data, stop and ask one concise question.

FINAL REPORT:
Include branch/commit SHA; migrations; authentication/session design; permission matrix and endpoint coverage; demo/live isolation evidence; workflows and maker-checker results; files/modules refactored; backend/frontend/PostgreSQL/E2E tests and exact counts; accessibility automated/manual results; performance before/after; dependency/secret/DAST results; deployment steps; and unresolved risks. Use Implemented and tested / Implemented but not fully tested / Partially implemented / Not implemented / Blocked. Do not claim full healthcare production readiness or legal compliance without the required external validation.

START NOW: Read this complete plan. Confirm it is accessible. Begin Phase 0 audit and baseline only. Do not modify application code until the audit, test baseline, permission matrix, deployment/data-mode matrix and migration strategy are written down. After Phase 0 is verified, proceed through the remaining phases in order.
```

---

## 33. Final instruction to the implementation agent

The objective is not merely to add a login page or satisfy a checklist. Build a secure, well-structured application that protects the existing medicine-supply intelligence and preserves its correctness. The security layer, modularisation, tests, accessibility work, performance improvements and deployment separation must reinforce one another.

**A feature that passes its happy-path test but weakens code quality, fails access-control edge cases, breaks keyboard access, changes stock calculations or cannot be safely deployed is not complete.** Stop, correct the issue and re-verify before moving forward.
