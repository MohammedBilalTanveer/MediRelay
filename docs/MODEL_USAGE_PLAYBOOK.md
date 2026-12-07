# MediRelay Sentinel — Model, Effort, Severity and Usage Playbook v4

**As of:** 7 December 2026  
**Purpose:** Finish the project faster with bounded parallel sessions while protecting limited Claude usage.  
**Main rule:** Sonnet-first; Opus is a targeted specialist, not a permanent main session.

## 1. Current model recommendation

Use the newest Sonnet available in the user's `/model` picker (Sonnet 5.5 if listed) as the main model and implementation worker model. Anthropic's official current model overview lists Sonnet 5.5, Opus 5.5, Haiku 5.5 and Fable 5.2. Account availability can differ; `/model` wins over this document.

| Model | Use | Effort |
|---|---|---|
| Sonnet 5.5 / newest Sonnet | Main lead, backend and frontend implementation, most debugging, tests, integration | Medium for ordinary work; High for business logic, schema, transactions and gates |
| Opus 5.5 | One targeted review of unresolved high-risk logic/security/concurrency issue | High; only exact files and failure evidence |
| Haiku 5.5 | Mechanical docs, file inventories, formatting/link checks, brief extraction | Low/Medium |
| Fable 5.2 | Not required for this hackathon build | Avoid routine use due higher cost |

## 2. Recommended parallel allocation

### Speed-balanced mode — use this first

Three sessions total:
1. **Lead — Sonnet 5.5 High:** repository and contract owner, auth removal, demo boundary, shared files, integration and release gates.
2. **Worker A — Sonnet 5.5 High:** backend forecasting/expiry review now; later redistribution/procurement and simulation engines.
3. **Worker B — Sonnet 5.5 Medium:** frontend no-login cleanup and professional UI now; later feature pages and Digital Twin/Crisis Lab presentation.

This short burst reduces elapsed time because backend and frontend work are independent after the lead freezes contracts. It may consume more total quota than one session. Measure it rather than assuming it is cheaper.

### When to reduce parallelism

- If `/usage` drops sharply after a burst, run lead + one worker.
- If tasks touch shared schemas, migrations, app bootstrap, package manifests or the same UI shell, sequence them.
- If there is no stable API contract, do not start frontend integration workers yet.
- Never keep a worker active while waiting for unrelated work.

### Do not do

- Do not run multiple Opus workers.
- Do not launch 4+ sessions continuously.
- Do not ask two workers to edit the same file.
- Do not ask an agent to scan the entire repository unless it owns the audit.
- Do not assume parallel execution reduces total quota.

## 3. Model assignment by task

| Task | Model | Effort | Defect severity if wrong |
|---|---|---|---|
| Current repo audit | Sonnet lead | Medium | S0 if branch/secrets/auth boundary broken |
| Remove login/auth/RBAC | Sonnet lead | High | S0 |
| WA-1 forecasting review | Sonnet Worker A | High | S1 |
| WA-2 expiry/FEFO review | Sonnet Worker A | High | S1 |
| Database/migration/inventory ledger | Sonnet lead | High | S0/S1 |
| Read API and DTO integration | Sonnet lead | High | S1 |
| Redistribution/procurement | Sonnet Worker A | High | S0/S1 |
| Reservation/concurrency | Sonnet lead + Worker A | High; Opus only if unresolved | S0 |
| Professional UI and page components | Sonnet Worker B | Medium | S2 |
| 3D Digital Twin presentation | Sonnet Worker B/C | Medium | S2 |
| Scenario simulation isolation | Sonnet Worker A | High | S0 |
| AI tool allowlist/fallback | Sonnet lead | High | S0/S1 |
| Docs formatting and link scan | Haiku | Low | S3 |
| Independent quality review | fresh Sonnet | Medium/High | Report S0–S3 evidence |
| Focused unresolved S0/S1 review | Opus 5.5 | High | S0/S1 |

## 4. Severity labels (not the same as product priority)

- **S0 Blocker:** data integrity failure, donor reserve breach, scenario mutates live stock, login/auth reintroduced, secret exposed, prohibited GitHub branch pushed, repo above 10 MB. Stop merge/release.
- **S1 Critical:** incorrect forecast/FEFO/procurement output, invalid state transition, bad API contract, core workflow failure. Fix before milestone acceptance.
- **S2 Major:** feature incomplete, significant UX issue, missing critical test, accessibility blocker. Fix before feature complete.
- **S3 Minor:** copy, spacing, non-blocking polish. Fix after P0/P1.

Product priorities remain P0 mandatory, P1 differentiator, P2 stretch. Model effort remains Low/Medium/High. These labels should never be substituted for one another.

## 5. Effort guidance

- Low: file inventory, formatting, links, small docs cleanup.
- Medium: UI pages, read APIs, normal CRUD, routine bug fixes and integration with stable contracts.
- High: inventory algorithms, FEFO, procurement, schema/migrations, transaction and concurrency logic, simulation immutability, no-login demo boundaries, AI tool safety and release integration.
- XHigh/Max: avoid. One targeted use only if a critical issue remains unresolved after High and there is a concrete failing test or security finding.

## 6. Escalation policy

1. Give Sonnet a bounded task, exact paths, relevant spec sections and acceptance tests.
2. Run tests and inspect exact failure evidence.
3. Give one precise Sonnet correction with the failure output and required invariant.
4. If still failing, determine whether the problem is an unclear spec, incorrect test, missing dependency or hard reasoning issue.
5. Only if it remains a real S0/S1 reasoning/security/concurrency defect, ask Opus to review the exact files and evidence. Ask for diagnosis and smallest fix, not a wholesale rewrite.
6. Apply the fix in the lead session and add regression coverage.

## 7. Usage and billing

`/usage` is the relevant inspection command for Claude subscription/seat limits. `/cost` is useful for API-token billing when supported. API token prices are not the same as subscription quota consumption. Do not promise an exact ratio of credits per model or convert token prices into subscription usage.

Anthropic's official model overview lists base API rates (check again before spend):

| Model | Input / MTok | Output / MTok |
|---|---:|---:|
| Sonnet 5.5 | $2 | $10 |
| Opus 5.5 | $4 | $20 |
| Haiku 5.5 | From $0.10 | From $0.50 |

The base API token rate makes Opus about twice Sonnet for input and output tokens at these listed rates, but subscription quota is separately metered. Caching, prompt length tiers and provider charges can change API spend.

## 8. Context and prompt discipline

- Keep root `CLAUDE.md` concise and stable.
- Put detailed requirements in the implementation plan and domain/API contract docs.
- Workers read only relevant sections and assigned source paths.
- Do not paste the full plan into every worker prompt.
- Use `/clear` for a new unrelated task after saving handoff notes.
- Use `/compact` only to continue the same task with a concise summary of contracts, files, tests and next action.
- Check `/usage` before and after every parallel burst.
- Stop idle workers immediately after they return evidence.
- Maintain `docs/USAGE_LOG.md` with model, effort, sessions, work items and usage before/after.

## 9. Current recommended first sprint

Start one three-session burst:

- Lead Sonnet High: audit repository, remove backend auth/RBAC and define demo guard.
- Worker A Sonnet High: review WA-1 forecast and WA-2 expiry/FEFO; minimal fixes + tests only.
- Worker B Sonnet Medium: remove frontend login and make direct-to-Overview professional healthcare UI.

Integrate Worker A and Worker B separately; run all relevant tests on `main`. If the three-session burst uses too much remaining quota, revert to lead + one worker for later milestones.

## 10. Official references

- Models and current pricing: https://platform.claude.com/docs/en/models/overview
- Claude Code parallel sessions/worktrees: https://support.claude.com/en/articles/14554000-claude-code-power-user-tips
- Model usage and limits in Claude Code: https://support.claude.com/en/articles/14552983-models-usage-and-limits-in-claude-code
