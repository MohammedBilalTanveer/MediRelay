import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { expect, test } from '@playwright/test';

import { TOP_LEVEL_ROUTES } from './routes';

/**
 * The production Content-Security-Policy (frontend/vercel.json, D-077) is enforced by
 * `vite preview`, which serves the built bundle with the same headers. Every page must render
 * without a single policy violation, including the lazy-loaded 3D Digital Twin.
 */
interface VercelConfig {
  headers: { headers: { key: string; value: string }[] }[];
}

const vercel = JSON.parse(readFileSync(resolve('vercel.json'), 'utf8')) as VercelConfig;
const POLICY = vercel.headers
  .flatMap((rule) => rule.headers)
  .find((header) => header.key === 'Content-Security-Policy')?.value;

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    const violations: string[] = [];
    Object.defineProperty(window, '__cspViolations', { value: violations });
    document.addEventListener('securitypolicyviolation', (event) => {
      violations.push(`${event.effectiveDirective} blocked ${event.blockedURI || 'inline'}`);
    });
  });
});

test('the preview server enforces the production policy', async ({ page }) => {
  expect(POLICY, 'vercel.json must define an enforced Content-Security-Policy').toBeTruthy();
  const response = await page.goto('/login');
  expect(
    response?.headers()['content-security-policy'],
    'Run Playwright against `npm run preview`, which applies the vercel.json headers.',
  ).toBe(POLICY);
});

for (const route of TOP_LEVEL_ROUTES) {
  test(`csp: ${route}`, async ({ page }) => {
    const consoleViolations: string[] = [];
    page.on('console', (message) => {
      if (message.type() === 'error' && /Content Security Policy/i.test(message.text())) {
        consoleViolations.push(message.text());
      }
    });
    await page.goto(route);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    await page.waitForLoadState('networkidle');
    if (route === '/digital-twin') {
      const threeD = page.getByRole('button', { name: '3D twin', exact: true });
      if (await threeD.isEnabled()) {
        await threeD.click();
        await page.waitForLoadState('networkidle');
      }
    }
    const violations = await page.evaluate(
      () => (window as unknown as { __cspViolations: string[] }).__cspViolations,
    );
    expect([...violations, ...consoleViolations]).toEqual([]);
  });
}
