/// <reference types="node" />
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { describe, expect, it } from 'vitest';

import { CONTRACT_ENUMS } from './api';

// Vitest runs with the frontend/ folder as cwd; jsdom gives import.meta.url a non-file scheme.
const domainRules = readFileSync(resolve(process.cwd(), '../docs/DOMAIN_RULES.md'), 'utf-8');

function documentedEnums(): Map<string, string[]> {
  const section = domainRules.split('## 1. Canonical enums')[1]?.split('## 2.')[0] ?? '';
  const result = new Map<string, string[]>();
  for (const line of section.split('\n')) {
    const match = /^\|\s*`([a-z_]+)`\s*\|(.+)\|\s*$/.exec(line);
    if (match?.[1] && match[2]) {
      result.set(
        match[1],
        [...match[2].matchAll(/`([^`]+)`/g)].map((m) => m[1] ?? ''),
      );
    }
  }
  return result;
}

describe('frontend enum mirror (contract-drift guard)', () => {
  const documented = documentedEnums();

  it('covers every enum in DOMAIN_RULES.md §1', () => {
    expect([...documented.keys()].sort()).toEqual(Object.keys(CONTRACT_ENUMS).sort());
  });

  it.each([...documented.entries()])('%s values match the domain rules', (name, values) => {
    expect([...(CONTRACT_ENUMS[name] ?? [])].sort()).toEqual([...values].sort());
  });
});
