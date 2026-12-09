/// <reference lib="dom" />
import { expect, test, type APIRequestContext } from '@playwright/test';

/**
 * Upgrade plan §1.2 / U11 regression gate: the document never scrolls horizontally at the
 * six supported viewports, on every top-level page and a representative detail page of each
 * kind. Wide tables may scroll only inside their own bounded container.
 */
const VIEWPORTS = [
  { width: 1920, height: 1080 },
  { width: 1600, height: 900 },
  { width: 1366, height: 768 },
  { width: 1024, height: 768 },
  { width: 768, height: 1024 },
  { width: 390, height: 844 },
];

const ROUTES = [
  '/login',
  '/signup',
  '/account-pending-approval',
  '/account',
  '/change-password',
  '/overview',
  '/digital-twin',
  '/facilities',
  '/inventory',
  '/forecasts',
  '/forecasts/accuracy',
  '/anomalies',
  '/equity',
  '/expiry',
  '/redistribution',
  '/procurement',
  '/procurement/proposals',
  '/simulations',
  '/copilot',
  '/transfers',
  '/activity',
  '/system',
];

async function firstItem<T>(request: APIRequestContext, path: string): Promise<T> {
  const response = await request.get(`/api/v1${path}`);
  expect(response.ok(), `GET ${path} → HTTP ${response.status()}`).toBe(true);
  const body = (await response.json()) as { items: T[] };
  expect(body.items.length, `${path} returned no rows`).toBeGreaterThan(0);
  return body.items[0];
}

async function detailRoutes(request: APIRequestContext): Promise<string[]> {
  const facility = await firstItem<{ id: string }>(request, '/facilities?limit=1');
  const batch = await firstItem<{ batch_id: string }>(request, '/inventory?limit=1');
  const transfer = await firstItem<{ id: string }>(request, '/transfers?limit=1');
  const risk = await firstItem<{ facility: { id: string }; medicine: { id: string } }>(
    request,
    '/forecasts/stockout?limit=1',
  );
  const pair = `facility_id=${risk.facility.id}&medicine_id=${risk.medicine.id}`;
  return [
    `/facilities/${facility.id}`,
    `/inventory/batches/${batch.batch_id}`,
    `/redistribution/batch/${batch.batch_id}`,
    `/transfers/${transfer.id}`,
    `/forecasts/${risk.facility.id}/${risk.medicine.id}`,
    `/redistribution?${pair}`,
    `/procurement?${pair}`,
  ];
}

for (const viewport of VIEWPORTS) {
  test(`no page-level horizontal overflow at ${viewport.width}×${viewport.height}`, async ({
    page,
    request,
  }) => {
    test.setTimeout(240_000);
    await page.setViewportSize(viewport);
    const routes = [...ROUTES, ...(await detailRoutes(request))];
    const failures: string[] = [];
    for (const route of routes) {
      await page.goto(route);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      await page.waitForLoadState('networkidle');
      const overflow = await page.evaluate(() => {
        const root = document.documentElement;
        const excess = root.scrollWidth - root.clientWidth;
        if (excess <= 0) return null;
        const culprits = [...document.querySelectorAll('body *')]
          .filter((el) => el.getBoundingClientRect().right > root.clientWidth + 1)
          .slice(-3)
          .map((el) => `${el.tagName.toLowerCase()}.${String(el.className).slice(0, 60)}`);
        return `${excess}px (${culprits.join(' | ')})`;
      });
      if (overflow) failures.push(`${route}: ${overflow}`);
    }
    expect(failures, failures.join('\n')).toEqual([]);
  });
}
