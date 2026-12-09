import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { describe, expect, it } from 'vitest';

interface VercelConfig {
  headers: { source: string; headers: { key: string; value: string }[] }[];
}

const config = JSON.parse(readFileSync(resolve('vercel.json'), 'utf8')) as VercelConfig;
const headers = new Map(
  config.headers
    .find((rule) => rule.source === '/(.*)')
    ?.headers.map(({ key, value }) => [key.toLowerCase(), value]) ?? [],
);

function directives(policy: string): Map<string, string[]> {
  return new Map(
    policy
      .split(';')
      .map((part) => part.trim().split(/\s+/))
      .filter((tokens) => tokens[0])
      .map(([name, ...values]) => [name as string, values]),
  );
}

describe('production security headers (vercel.json, D-077)', () => {
  it('enforces the Content-Security-Policy instead of only reporting it', () => {
    expect(headers.has('content-security-policy')).toBe(true);
    expect(headers.has('content-security-policy-report-only')).toBe(false);
  });

  it('allows no inline or evaluated script and no framing', () => {
    const policy = directives(headers.get('content-security-policy') ?? '');
    expect(policy.get('default-src')).toEqual(["'self'"]);
    expect(policy.get('script-src')).toEqual(["'self'"]);
    expect(policy.get('object-src')).toEqual(["'none'"]);
    expect(policy.get('base-uri')).toEqual(["'self'"]);
    expect(policy.get('frame-ancestors')).toEqual(["'none'"]);
    expect(policy.get('connect-src')).toEqual(["'self'"]);
    for (const values of policy.values()) {
      expect(values).not.toContain("'unsafe-eval'");
      expect(values).not.toContain("'wasm-unsafe-eval'");
    }
    expect(policy.get('style-src')).not.toContain("'unsafe-inline'");
  });

  it('keeps the baseline hardening headers', () => {
    expect(headers.get('x-content-type-options')).toBe('nosniff');
    expect(headers.get('x-frame-options')).toBe('DENY');
    expect(headers.get('referrer-policy')).toBe('no-referrer');
    expect(headers.get('strict-transport-security')).toMatch(/^max-age=\d{7,}/);
  });

  it('ships no runtime schema compiler that would need unsafe-eval', () => {
    const manifest = JSON.parse(readFileSync(resolve('package.json'), 'utf8')) as {
      dependencies: Record<string, string>;
    };
    expect(Object.keys(manifest.dependencies)).not.toContain('ajv');
  });
});
