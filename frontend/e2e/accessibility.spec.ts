import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

/** Automated WCAG 2.2 A/AA scan of every top-level page; serious/critical findings fail. */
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

const totals = new Map<string, { violations: number; nodes: number }>();
let environmentReported = false;

test.afterAll(() => {
  process.stdout.write(
    `axe totals by impact: ${JSON.stringify(Object.fromEntries(totals.entries()))}\n`,
  );
});

for (const route of ROUTES) {
  test(`axe: ${route}`, async ({ page, browser }) => {
    await page.goto(route);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
    // Let queries settle so the scan covers loaded content, not skeletons.
    await page.waitForLoadState('networkidle');
    const results = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22a', 'wcag22aa'])
      .analyze();
    if (!environmentReported) {
      const userAgent = await page.evaluate(() => navigator.userAgent);
      process.stdout.write(
        `axe environment: ${process.platform}/${process.arch}; ${browser.browserType().name()} ${browser.version()}; ${userAgent}\n`,
      );
      environmentReported = true;
    }
    for (const impact of ['critical', 'serious', 'moderate', 'minor']) {
      const violations = results.violations.filter((violation) => violation.impact === impact);
      const current = totals.get(impact) ?? { violations: 0, nodes: 0 };
      totals.set(impact, {
        violations: current.violations + violations.length,
        nodes:
          current.nodes + violations.reduce((sum, violation) => sum + violation.nodes.length, 0),
      });
    }
    const blocking = results.violations
      .filter((v) => v.impact === 'serious' || v.impact === 'critical')
      .map(
        (v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s) — ${v.nodes[0]?.target.join(' ')}`,
      );
    expect(blocking, blocking.join('\n')).toEqual([]);
  });
}
