import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

import { resolveIncomplete } from './contrast';
import { TOP_LEVEL_ROUTES } from './routes';

/**
 * Automated WCAG 2.2 A/AA scan of every top-level page. Any violation fails, whatever its impact.
 * Checks axe cannot decide (`incomplete`) must be resolved too: undecided colour contrast caused
 * by scroll clipping, short text or chart graphics is measured directly (see `contrast.ts`) and
 * must meet the WCAG ratio; anything else undecided fails and has to be fixed in the markup.
 */
const totals = new Map<string, { violations: number; nodes: number }>();
const incomplete = new Map<string, Set<string>>();
const measuredTotals = { nodes: 0, minRatio: Number.POSITIVE_INFINITY };
let environmentReported = false;

test.afterAll(() => {
  process.stdout.write(
    `axe totals by impact: ${JSON.stringify(Object.fromEntries(totals.entries()))}\n`,
  );
  const review = [...incomplete.entries()].map(
    ([id, routes]) => `${id}: ${[...routes].join(', ')}`,
  );
  process.stdout.write(`axe incomplete: ${review.length > 0 ? review.join('; ') : 'none'}\n`);
  process.stdout.write(
    `incomplete contrast measured: ${measuredTotals.nodes} node(s), lowest ratio ${measuredTotals.nodes > 0 ? measuredTotals.minRatio : 'n/a'}\n`,
  );
});

for (const route of TOP_LEVEL_ROUTES) {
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
    for (const item of results.incomplete) {
      incomplete.set(item.id, (incomplete.get(item.id) ?? new Set<string>()).add(route));
    }
    const blocking = results.violations.map(
      (v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s) — ${v.nodes[0]?.target.join(' ')}`,
    );
    expect(blocking, blocking.join('\n')).toEqual([]);

    const { measured, unresolved } = await resolveIncomplete(page, results.incomplete);
    measuredTotals.nodes += measured.length;
    for (const m of measured) measuredTotals.minRatio = Math.min(measuredTotals.minRatio, m.ratio);
    expect(unresolved, unresolved.join('\n')).toEqual([]);
    const low = measured
      .filter((m) => m.ratio < m.required)
      .map((m) => `${m.target}: ${m.ratio}:1 (needs ${m.required}:1, ${m.reason})`);
    expect(low, low.join('\n')).toEqual([]);
  });
}
