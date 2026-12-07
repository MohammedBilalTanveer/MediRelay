# MediRelay Sentinel — Claude Model & Usage Playbook (7 December 2026)

This file explains how to allocate Claude models and usage for the MediRelay Sentinel build. Account model availability and plan quotas can change. The `/model` and `/usage` commands in the installed Claude Code session are the source of truth for the user's account.

## 1. Recommended model setup

**Start with Sonnet 5.5 as the main model** if it appears in `/model`. If the exact version is absent, choose the newest Sonnet available.

| Model | Recommended role | Effort guidance |
|---|---|---|
| Sonnet 5.5 | Main lead, backend/frontend implementation, normal debugging and testing | Medium normally; High for business logic, migrations, security and integration |
| Opus 5.5 | Targeted review/escalation for hard algorithm, transaction, security or concurrency issue | High; reserve Max/XHigh for a truly difficult one-off review |
| Haiku 5.5 | Mechanical tasks: file inventory, doc formatting, link checks and simple extraction | Low/Medium |
| Fable 5.2 or other premium model | Not needed for this hackathon prototype | Avoid routine use; only consider if an evaluation proves the current models insufficient |

Do not use Opus as the continuously running main model. The existing detailed implementation plan already captures the architecture; the remaining work should be driven by frozen contracts and tests.

## 2. Why Sonnet-first is the right trade-off

Anthropic's current Claude Code guidance says Sonnet is suitable for the large majority of coding work and is fast/cost-efficient; Opus is intended for harder architecture/refactor/debugging tasks and uses meaningfully more quota; Haiku is suitable for quick lookups and simple tasks. Parallel subagents also consume usage because each makes its own requests. This is why the recommended setup is Sonnet lead + one Sonnet worker by default.

This is not a guarantee that Sonnet never makes mistakes. Prevent errors with:
- a frozen domain/API contract;
- narrow task scope and exact file ownership;
- tests defined before implementation;
- actual command output;
- one correction attempt with failure evidence;
- targeted Opus escalation if the defect remains high risk.

## 3. Current published API pricing reference

Anthropic's public pricing pages checked on 7 December 2026 list these base API prices:

| Model | Input / million tokens | Output / million tokens |
|---|---:|---:|
| Sonnet 5.5 | $2 | $10 |
| Opus 5.5 | $4 | $20 |
| Haiku 5.5 | From $0.10 | From $0.50 |

Haiku's lowest rates depend on prompt-size tier; caching, long-context tiers, provider routing and other features may affect billing. Verify the current pricing page before API use.

**Important distinction:** These are API token prices. They do not directly translate to Claude Pro/Max/Team subscription quota. For subscription usage, use `/usage`. For API-key spend, use `/cost` if available in the current Claude Code version.

Official links:
- https://claude.com/pricing
- https://platform.claude.com/docs/en/models/overview
- https://support.claude.com/en/articles/14552983-models-usage-and-limits-in-claude-code

## 4. Model selection by task

| Task | Model | Reason |
|---|---|---|
| Repository audit | Sonnet | Needs file inspection and bounded reporting |
| Create missing project docs/contracts | Sonnet | Specification already defines requirements |
| Database model/migration implementation | Sonnet High | Test migration and consistency |
| Forecast/FEFO/redistribution/procurement | Sonnet High | Exact deterministic tests protect correctness |
| Transfer approval and concurrency | Sonnet High, Opus if unresolved | High data-integrity risk; escalate only with failure evidence |
| React dashboard and UI | Sonnet Medium | Structured component implementation |
| Three.js view | Sonnet Medium | Isolated UI module with frozen DTO |
| AI tool integration | Sonnet High | Strictly typed backend tool allowlist |
| Repetitive documentation edits | Haiku or Sonnet Low | Mechanical work only |
| Independent code review | Sonnet read-only reviewer | Fresh eyes without unnecessary premium model |
| Critical security/concurrency audit | Opus once, targeted files | Reserve for unresolved high-risk areas |

## 5. Effort-level policy

- **Low:** mechanical edits, formatting, documentation cleanup, quick file inventory.
- **Medium:** normal coding tasks with stable contracts, UI components, endpoints and routine tests.
- **High:** domain calculations, schema changes, migrations, inventory transactions, authorisation, complex integration and final targeted review.
- **XHigh/Max:** avoid by default; use only when High did not resolve a difficult critical issue and the account supports the setting.

Effort changes how much the model reasons, reads, verifies and iterates. Higher effort can increase usage. Raise effort for correctness-sensitive work, not for every task.

## 6. Parallel session budget

| Mode | Active sessions total | Use when |
|---|---:|---|
| Ultra-conservative | 1 Sonnet | Quota is nearly exhausted or tasks have shared dependencies |
| Recommended | 2: lead Sonnet + one Sonnet worker | Most of this project |
| Temporary burst | 3: lead + backend + frontend Sonnet workers | Only after contracts freeze and tasks do not overlap |
| Avoid | 4+ active sessions | High duplication/context/integration overhead |

A parallel worker is not free. It has a separate context and sends its own requests. It can reduce elapsed time, but it can increase total usage. Use `/usage` before and after a wave. If one wave consumes too much usage, stop parallelism and continue sequentially.

## 7. Session/context management

Suggested commands (check `claude --help` for version-specific behaviour):

```text
/model          # available models and current selection
/effort         # effort setting
/usage          # subscription/seat usage
/cost           # API billing session spend, where supported
/context all    # inspect loaded context
/compact        # summarise same task when continuing
/clear          # fresh context for a new task
```

Rules:
- Keep `CLAUDE.md` under about 100 lines and store details in `docs/`.
- Use path-specific docs; do not tell every worker to read the entire implementation plan.
- Start a fresh session for a new independent module after writing a short handoff.
- Compact only when continuing the same task; clearing between unrelated tasks often reduces stale context and repeated history.
- Avoid repeated full-repo scans. Use git diff, grep and exact paths.
- Ask for short task reports with exact evidence.
- Stop workers after their assigned task is complete.
- Do not leave background loops or idle agents running.

## 8. Escalation decision tree

```text
Sonnet receives a narrow task + contract + tests
                   |
                   v
          Run deterministic tests
                   |
        +----------+----------+
        |                     |
      PASS                  FAIL
        |                     |
        v                     v
  Review diff         Give one precise correction
  and integrate               |
                       Run tests again
                              |
                   +----------+----------+
                   |                     |
                 PASS                  FAIL
                   |                     |
                   v                     v
              Integrate       Capture exact failure evidence
                                       |
                                       v
                              Is it high-risk and unresolved?
                                       |
                              +--------+--------+
                              |                 |
                             NO                YES
                              |                 |
                              v                 v
                       Fix spec/task     One targeted Opus review
                       and retry later    of exact files + tests
                                                |
                                                v
                                        Sonnet applies minimal fix
                                        + regression test
                                                |
                                                v
                                         Verify on main
```

Do not escalate when the real cause is an ambiguous spec, wrong test setup, missing dependency or an incorrect assumption that should be fixed in the contract.

## 9. How to use the prompts efficiently

1. Paste the master prompt once into the lead session.
2. Store the full implementation plan in `docs/IMPLEMENTATION_PLAN.md`; do not paste the full document in every task.
3. The lead creates a short task ticket with exact files and relevant sections.
4. Start one worker with the matching prompt from `PARALLEL_SESSION_PLAYBOOK.md`.
5. Worker returns evidence and local commit hash; no push.
6. Lead integrates and reruns tests.
7. Use Opus only if an unresolved high-risk issue remains or a final targeted review is justified.

## 10. Usage checkpoint log template

Add a small entry to `docs/USAGE_LOG.md` after each meaningful parallel wave:

```text
Date/time:
Model(s) used:
Effort:
Active sessions:
Task IDs:
Usage before (/usage or /cost):
Usage after:
Files integrated:
Tests run:
Was parallelism worth it? yes/no and why:
Next action:
```

No need to record every message. The purpose is to learn which model/session pattern is efficient for this project.
