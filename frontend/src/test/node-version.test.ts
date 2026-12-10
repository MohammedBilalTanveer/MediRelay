import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

// One pinned Node version (frontend/.nvmrc) drives CI, local tooling and the deployment's
// `engines` range, so the installed ESLint/Vite/Vitest engine ranges are always satisfied.
const read = (path: string) => readFileSync(resolve(path), 'utf8');

describe('Node version alignment', () => {
  const pinned = read('.nvmrc').trim();
  const manifest = JSON.parse(read('package.json')) as { engines: { node: string } };
  const lock = JSON.parse(read('package-lock.json')) as {
    packages: Record<string, { engines?: { node?: string } }>;
  };

  it('pins an exact version', () => {
    expect(pinned).toMatch(/^\d+\.\d+\.\d+$/);
  });

  it('uses the pinned version as the package and lockfile engines floor', () => {
    expect(manifest.engines.node).toBe(`^${pinned}`);
    expect(lock.packages['']?.engines?.node).toBe(`^${pinned}`);
  });

  it('makes npm enforce engine ranges', () => {
    expect(read('.npmrc')).toMatch(/^engine-strict=true$/m);
  });

  it('has every CI job read the pinned version file', () => {
    const workflow = read('../.github/workflows/ci.yml');
    expect(workflow).not.toMatch(/node-version:\s/);
    const uses = workflow.match(/node-version-file: frontend\/\.nvmrc/g) ?? [];
    expect(uses.length).toBe((workflow.match(/actions\/setup-node@/g) ?? []).length);
  });
});
