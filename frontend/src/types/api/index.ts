/**
 * TypeScript mirror of the backend contract (docs/API_CONTRACT.md, docs/DOMAIN_RULES.md §1).
 * Lead-owned. Enum arrays are checked against DOMAIN_RULES.md by `api.contract.test.ts`.
 * Split by contract area; import from `types/api` as before.
 */

export * from './enums';
export * from './common';
export * from './analytics';
export * from './workflow';
export * from './insights';
export * from './copilot';
