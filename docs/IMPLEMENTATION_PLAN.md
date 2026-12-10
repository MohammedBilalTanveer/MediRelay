# MediRelay Sentinel — Consolidated Authoritative Implementation Plan

The single authoritative plan. Follow it together with `docs/DOMAIN_RULES.md`,
`docs/API_CONTRACT.md` and `docs/DECISIONS.md`; those win where they are more specific.

## Current status

Verified results, with dates and commit context, live in `docs/PROJECT_STATE.md` and
`docs/TEST_MATRIX.md` and are not repeated here. Decisions D-001 to D-088 are in
`docs/DECISIONS.md`. The latest pushed commit with a hosted CI result is `a3c3e9f`
([run 48530791374](https://github.com/MohammedBilalTanveer/MediRelay/actions/runs/48530791374),
2026-12-10, every applicable job passed).

## Specification

This specification combines the v4 product/domain requirements with the final submission-upgrade
scope. It is active guidance, not a separate historical plan. The execution record is
`docs/PROJECT_STATE.md`; the frozen domain/API contracts and decision log govern details where
they are more specific.

- **Document status:** Canonical implementation specification
- **Product type:** Synthetic-data operations demo with authenticated access in both configured data modes (D-068, D-070)
- **Frontend:** React + TypeScript + Vite
- **Backend:** Python + FastAPI
- **Database:** PostgreSQL
- **Primary execution approach:** Audit first, preserve working code, and execute sequentially unless the user explicitly authorizes otherwise
- **Repository constraint:** Public GitHub repository, one remote branch (`main`), total repository size below 10 MB

> **Authority rule:** This is the single implementation plan. `DOMAIN_RULES.md`, `API_CONTRACT.md`
> and `DECISIONS.md` remain authoritative for their specific contracts and decisions. Preserve
> verified repository work; this plan does not authorise a blind restart.

No-login statements retained from the historical v4/M3 plan describe the earlier D-044 policy and
are superseded by D-070 for current execution. Operational pages and APIs require active sessions
and backend authorization in both data modes; the public health/metadata and account-entry routes
are listed in `docs/API_CONTRACT.md`.

The specification is split into five files; section numbers (§0–§20) are unchanged, so references
such as "plan §15" still apply.

| Sections | File | Topics |
|---|---|---|
| §0–§3 | [1-product-and-design.md](plan/1-product-and-design.md) | Purpose and non-negotiable decisions; Current repository state and recovery-first approach; Product persona and end-to-end workflow; Visual design specification |
| §4–§8 | [2-engineering.md](plan/2-engineering.md) | Technology stack and dependency policy; Backend architecture and suggested structure; Database model and domain definitions; Core algorithms and correctness rules; API contract |
| §9–§12 | [3-frontend-and-safety.md](plan/3-frontend-and-safety.md) | Frontend architecture and behaviour; Digital Twin and 3D asset policy; Deterministic synthetic data and demo scenarios; Security, safety and responsible prototype behaviour |
| §13–§14 | [4-testing.md](plan/4-testing.md) | Testing and acceptance evidence; Implementation and ownership policy |
| §15–§20 | [5-delivery.md](plan/5-delivery.md) | Milestone roadmap and detailed gates; GitHub and repository-size constraints; Required documentation; Final submission and demo definition; Working cadence and communication; Definition of done |
