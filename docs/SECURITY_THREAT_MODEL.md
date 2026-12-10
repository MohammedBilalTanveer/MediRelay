# Security threat model

**Status:** Implementation-oriented baseline; not a certification or deployment approval.
**Decision basis:** D-068 and D-070; hardening in D-075 to D-078 (2026-12-10). The synthetic and live data modes share the authentication
boundary; synthetic mode contains only fictional operational records.

## Protected assets

- Operational inventory, forecasts, facilities, workflow proposals and audit history.
- Account identities, password hashes, role assignments, facility/organization scope and session
  records.
- Integrity of simulated demo actions and isolated scenario snapshots.
- Server-side configuration, database credentials and optional AI-provider credentials.

## Trust boundaries

- The browser is an untrusted client. Route guards and hidden navigation improve UX but cannot
  authorize an API request.
- FastAPI and its configured database are the authorization boundary. Operational API requests
  require an active opaque session, current account status, required permission and assigned scope.
- Health and minimal metadata are public for availability checks and application bootstrap.
  Signup and login are public account-entry operations; signup creates a pending account.
- Unsafe operational requests require a session-bound CSRF token and, when supplied, a trusted
  `Origin`. The session identifier is an HttpOnly, SameSite cookie.
- Synthetic data and live data use separate configuration/database boundaries. Demo mutations
  remain disabled unless `APP_MODE=demo`; simulated approvals never prove a real identity or
  authorize a physical transaction.

## Threats and controls

| Threat | Primary controls | Residual risk |
|---|---|---|
| Anonymous access to operational records or actions | Global operational API session dependency; frontend fail-closed route gate; public endpoint allowlist | Misconfigured new routers must remain inside the protected router and receive explicit permissions |
| Stolen/forged session or use after logout | Opaque server-side session IDs, hashed at rest; HttpOnly cookie; idle/absolute expiry; revocation; account active-state check | No MFA or external identity provider; endpoint security and browser/device hygiene still matter |
| Cross-site request forgery | SameSite=Lax cookie, session-bound CSRF token compared in constant time, trusted-origin validation on unsafe requests | XSS could still act in the authenticated origin; see the XSS row |
| Script injection (XSS) in the SPA | React escaping; enforced `Content-Security-Policy` with `script-src 'self'` and no `unsafe-eval` (D-077); eval-free response validation; API responses carry `default-src 'none'` | `style-src-attr 'unsafe-inline'` remains for React style attributes; the policy is verified by Playwright against the preview build, not yet observed on the hosted Vercel deployment |
| Sensitive responses cached by a browser or proxy | `Cache-Control: no-store` on every `/api/` response (D-078), including temporary-password and session responses | None identified for the API; static assets remain cacheable by design |
| Brute-force login attempts | Normalized account key, password hashing, generic credential errors and rate limiting keyed by a proxy-aware client address (D-076) | Rate-limit state is process-local, not distributed; behind the Vercel rewrite, proxied clients share Vercel's egress address; the hosted proxy chain is unverified |
| Privilege escalation or cross-facility disclosure | Server-derived role permissions and organization/facility scope checks; one-active-role constraint; organization administrators cannot see or manage administrative-role holders (D-075); reasoned and audited admin lifecycle API; frontend permission filtering is explicitly non-authoritative | Admin account lifecycle actions remain high privilege and require trusted system-admin provisioning, strong credential handling and review |
| Unauthorized session revocation or account disclosure | Session list/revoke endpoints require an active session and restrict revocation to the owning user | Device summaries are best-effort user-agent metadata, not trusted device attestation |
| Accidental mutation of live data or confusion about simulated approvals | `APP_MODE`/`APP_DATA_MODE` combination validation; mutation demo guard; explicit synthetic/live labels; persistent synthetic badge | Operational deployment, credentials, database isolation and real-world policy require independent review |
| Unsafe first-admin setup | One-time CLI refuses an existing active system administrator, prompts for a strong password and forces password change | CLI access and host/database credentials are privileged; protect deployment shells and backups |
| Malicious or fabricated assistant output | Backend-owned calculations, read-only tool allowlist and explicit synthetic/live labeling | Language-model output may still be misleading; users must verify decisions through authorized processes |

## Public endpoints

Only `GET /health`, `GET /api/v1/meta`, `POST /api/v1/auth/signup` and
`POST /api/v1/auth/login` are intentionally unauthenticated. Signup stays pending and login
creates a server-side session only for an active account. Every other authentication endpoint and
operational API is protected.

## Known limitations and verification

- No email verification, MFA, SSO or self-service password recovery. Administrator-issued
  temporary passwords must be delivered out of band and changed at next sign-in.
- Signup remains pending until an authorized administrator approves and assigns access; the
  protected Admin Users UI/API exposes account lifecycle and membership management.
- Authentication does not certify the application for clinical use or validate any real shipment,
  purchase or approval.
- Automated unit/integration/browser checks are evidence for their covered paths only. Production
  deployment, database isolation, manual security review and assistive-technology review require
  separate verification.

The authoritative endpoint details are in [API_CONTRACT.md](./API_CONTRACT.md); policy history is
in [DECISIONS.md](./DECISIONS.md).
