import AxeBuilder from '@axe-core/playwright';
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

import { resolveIncomplete } from './contrast';

/**
 * WCAG 2.2 A/AA scans of what the top-level scan cannot reach: detail pages (found through the
 * API, so they always exist in the seeded data) and open overlays. Also checks keyboard
 * behaviour that axe does not: the skip link and focus handling of the batch drawer.
 */
const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22a', 'wcag22aa'];

async function expectNoViolations(page: Page, include?: string): Promise<void> {
  let builder = new AxeBuilder({ page }).withTags(WCAG_TAGS);
  if (include) builder = builder.include(include);
  const results = await builder.analyze();
  const blocking = results.violations.map(
    (v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s) — ${v.nodes[0]?.target.join(' ')}`,
  );
  expect(blocking, blocking.join('\n')).toEqual([]);
  // Undecided checks must be resolved as well (see contrast.ts).
  const { measured, unresolved } = await resolveIncomplete(page, results.incomplete);
  expect(unresolved, unresolved.join('\n')).toEqual([]);
  const low = measured
    .filter((m) => m.ratio < m.required)
    .map((m) => `${m.target}: ${m.ratio}:1 (needs ${m.required}:1, ${m.reason})`);
  expect(low, low.join('\n')).toEqual([]);
}

async function firstItem<T>(request: APIRequestContext, path: string): Promise<T | undefined> {
  const response = await request.get(path);
  expect(response.ok(), `${path} returned HTTP ${response.status()}`).toBe(true);
  const body = (await response.json()) as { items: T[] };
  return body.items[0];
}

interface Identified {
  id: string;
}
interface StockoutRow {
  facility: Identified;
  medicine: Identified;
}

async function detailRoutes(request: APIRequestContext): Promise<string[]> {
  const routes: string[] = [];
  const facility = await firstItem<Identified>(request, '/api/v1/facilities?page_size=1');
  if (facility) routes.push(`/facilities/${facility.id}`);
  const batch = await firstItem<Identified>(request, '/api/v1/inventory?page_size=1');
  if (batch) {
    routes.push(`/inventory/batches/${batch.id}`, `/redistribution/batch/${batch.id}`);
  }
  const pair = await firstItem<StockoutRow>(request, '/api/v1/forecasts/stockout?page_size=1');
  if (pair) routes.push(`/forecasts/${pair.facility.id}/${pair.medicine.id}`);
  const transfer = await firstItem<Identified>(request, '/api/v1/transfers?page_size=1');
  if (transfer) routes.push(`/transfers/${transfer.id}`);
  const proposal = await firstItem<Identified>(
    request,
    '/api/v1/procurement/proposals?page_size=1',
  );
  if (proposal) routes.push(`/procurement/proposals/${proposal.id}`);
  return routes;
}

async function openPage(page: Page, route: string): Promise<void> {
  await page.goto(route);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await page.waitForLoadState('networkidle');
}

test('detail pages have no WCAG A/AA violations', async ({ page }) => {
  const routes = await detailRoutes(page.request);
  // The seeded synthetic network always has facilities, batches and forecast pairs.
  expect(routes.length).toBeGreaterThanOrEqual(4);
  for (const route of routes) {
    await test.step(route, async () => {
      await openPage(page, route);
      await expectNoViolations(page);
    });
  }
});

test('the batch drawer is accessible, traps focus and returns it on Escape', async ({ page }) => {
  await openPage(page, '/inventory');
  const trigger = page.getByRole('button', { name: /^Details for batch/ }).first();
  await trigger.click();
  const drawer = page.getByRole('dialog');
  await expect(drawer).toBeVisible();
  await expect(drawer.getByRole('link', { name: 'Open full batch page' })).toBeVisible();
  await expectNoViolations(page);

  for (let i = 0; i < 12; i += 1) {
    await page.keyboard.press('Tab');
    const inside = await drawer.evaluate((node) => node.contains(document.activeElement));
    expect(inside, `focus left the drawer after ${i + 1} Tab presses`).toBe(true);
  }

  await page.keyboard.press('Escape');
  await expect(drawer).toBeHidden();
  await expect(trigger).toBeFocused();
});

test('a confirmation dialog is accessible and Escape cancels it', async ({ page }) => {
  const transfer = await firstItem<Identified>(
    page.request,
    '/api/v1/transfers?status=proposed&page_size=1',
  );
  test.skip(!transfer, 'No proposed transfer in the seeded data to open a decision dialog for.');
  await openPage(page, `/transfers/${transfer?.id}`);
  const reject = page.getByRole('button', { name: 'Reject (simulated)', exact: true });
  await reject.click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await expectNoViolations(page);
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(reject).toBeFocused();
});

test('"Skip to content" moves keyboard focus to the main region', async ({ page }) => {
  await openPage(page, '/overview');
  await page.keyboard.press('Tab');
  const skip = page.getByRole('link', { name: 'Skip to content' });
  await expect(skip).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.locator('main#main')).toBeFocused();
});
