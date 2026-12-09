import { defineConfig } from '@playwright/test';

/**
 * Golden-flow, axe and CSP specs against the running stack: API on :8000 and the production build
 * served by `npm run preview` on :5173, which applies the vercel.json headers (D-077).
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
