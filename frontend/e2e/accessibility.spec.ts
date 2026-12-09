import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

/** Automated WCAG 2.2 A/AA scan of every top-level page; serious/critical findings fail. */
const ROUTES = [
  '/login',
  '/signup',
  '/account-pending-approval',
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

for (const route of ROUTES) {
  test(`axe: ${route}`, async ({ page }) => {
    await page.goto(route);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    // Let queries settle so the scan covers loaded content, not skeletons.
    await page.waitForLoadState('networkidle');
    const results = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
      .analyze();
    const blocking = results.violations
      .filter((v) => v.impact === 'serious' || v.impact === 'critical')
      .map(
        (v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s) — ${v.nodes[0]?.target.join(' ')}`,
      );
    expect(blocking, blocking.join('\n')).toEqual([]);
  });
}
