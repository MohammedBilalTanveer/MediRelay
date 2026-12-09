import { defineConfig } from '@playwright/test';

/**
 * Golden-flow E2E + axe scan against the running dev stack (API on :8000, Vite on :5173).
 * Uses the installed Microsoft Edge (channel `msedge`), so no browser download is needed.
 * The flow mutates the demo database and resets it via the demo-reset API first and last.
 */
export default defineConfig({
  testDir: './e2e',
  globalSetup: './e2e/global-setup.ts',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  reporter: [['list']],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:5173',
    storageState: '.auth/e2e-user.json',
    channel: 'msedge',
    headless: true,
    viewport: { width: 1366, height: 768 },
    trace: 'off',
    screenshot: 'only-on-failure',
  },
});
