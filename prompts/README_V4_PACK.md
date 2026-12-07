# MediRelay Sentinel — v4 Build Pack

This package is the authoritative, no-login and Sonnet-first build specification for the PromptWars × TCU healthcare supply-chain challenge.

## Files

1. `MediRelay_Sentinel_Implementation_Plan_v4_No_Login_Parallel.md` — complete product, architecture, algorithms, UI, tests, milestones and parallel plan.
2. `MediRelay_Sentinel_Master_Prompt_v4_No_Login_Parallel.md` — primary Claude Code orchestration prompt.
3. `MediRelay_Sentinel_Parallel_Session_Playbook_v4_No_Login.md` — exact worker prompts and file ownership rules.
4. `MediRelay_Sentinel_Model_and_Usage_Playbook_v4.md` — model allocation, effort, severity and usage discipline.
5. `CLAUDE_v4_No_Login_Parallel.md` — concise repository-wide instructions; copy to `CLAUDE.md` at the project root.

## Start here

1. Copy the implementation plan to `docs/IMPLEMENTATION_PLAN.md`.
2. Copy `CLAUDE_v4_No_Login_Parallel.md` to repository root as `CLAUDE.md`.
3. Copy the master and parallel prompts to a `prompts/` directory.
4. Start the primary Claude Code session using the master prompt.
5. Ask it to audit the current repository; do not ask it to scaffold again.
6. Run the first short three-session burst only after the lead confirms file ownership: lead Sonnet High, Worker A Sonnet High (WA-1/WA-2 review), Worker B Sonnet Medium (no-login frontend cleanup/UI).
7. Integrate one worker at a time and run tests on `main`.

## Important scope decisions

- No login or account functionality. Application opens directly to Overview.
- All data is synthetic and labelled as demo data.
- Simulated approvals are not identity-authorised real-world approvals.
- Sonnet is the main model; Opus is used only for targeted unresolved S0/S1 issues.
- Three parallel sessions total are recommended only for bounded independent bursts. Parallelism can reduce elapsed time but may increase total usage.
- Final public GitHub repository must contain only `main` and remain under 10 MB.
