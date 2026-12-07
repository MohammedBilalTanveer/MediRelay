import { expect, test, type Locator } from '@playwright/test';

import { confirmDialog, resetDemo } from './helpers';

/**
 * Golden flow on the seeded synthetic data (business date fixed for the demo):
 * Overview → stockout forecast → redistribution donor → transfer proposal →
 * approve → dispatch → receive (all simulated) → audit trail, then a Crisis Lab run
 * and a Copilot question. The demo ledger is reset before and after.
 */
const RECIPIENT = 'Riverside Community Health Centre';
const MEDICINE = /Amoxicillin 500 mg/;

async function selectByText(select: Locator, text: string | RegExp): Promise<void> {
  const value = await select.locator('option', { hasText: text }).first().getAttribute('value');
  expect(value, `no option matching ${String(text)}`).toBeTruthy();
  await select.selectOption(value ?? '');
}

test.describe.configure({ mode: 'serial' });

test.beforeAll(async ({ request }) => resetDemo(request));
test.afterAll(async ({ request }) => resetDemo(request));

test('forecast to received transfer, recorded in the audit trail', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveURL(/\/overview$/);
  await expect(page.getByRole('heading', { level: 1, name: /overview/i })).toBeVisible();
  await expect(page.getByText('DEMO MODE · SYNTHETIC DATA')).toBeVisible();

  // Stockout forecast for the recipient.
  await page.goto('/forecasts');
  await page
    .getByRole('link', { name: new RegExp(`View details for ${RECIPIENT}, Amoxicillin 500 mg`) })
    .click();
  await expect(page).toHaveURL(/\/forecasts\/[^/]+\/[^/]+$/);
  await expect(page.getByText(MEDICINE).first()).toBeVisible();

  // Redistribution options computed by the API; propose from the first feasible donor.
  await page.getByRole('link', { name: 'Find redistribution options' }).click();
  await expect(page).toHaveURL(/\/redistribution\?/);
  const donors = page.getByRole('region', { name: 'Donor candidates' });
  await donors.getByRole('button', { name: 'Create transfer proposal' }).first().click();
  await confirmDialog(page, 'Create proposal (simulated)');

  // Transfer workflow (simulated operator actions; the API revalidates each step).
  await expect(page).toHaveURL(/\/transfers\/[^/]+$/);
  const title = page.getByRole('heading', { level: 1 });
  await expect(title).toHaveText(/^Transfer /);
  const proposalCode = ((await title.textContent()) ?? '').replace(/^Transfer /, '').trim();
  expect(proposalCode).not.toBe('');

  for (const action of ['Approve (simulated)', 'Dispatch (simulated)', 'Receive (simulated)']) {
    await page.getByRole('button', { name: action }).click();
    await confirmDialog(page, action);
  }
  await expect(page.getByText(/No further actions: this transfer is received/i)).toBeVisible();

  // Audit trail lists every step of the workflow.
  await page.goto('/activity?entity_type=transfer_proposal');
  await expect(page.getByRole('heading', { level: 1, name: 'Audit Trail' })).toBeVisible();
  for (const action of [
    'TRANSFER_PROPOSED',
    'TRANSFER_APPROVED',
    'TRANSFER_DISPATCHED_SIMULATED',
    'TRANSFER_RECEIVED_SIMULATED',
  ]) {
    await expect(page.getByRole('cell', { name: action, exact: true }).first()).toBeVisible();
  }
});

test('Crisis Lab runs a demand-surge scenario on an isolated snapshot', async ({ page }) => {
  await page.goto('/simulations');
  await expect(
    page.getByRole('heading', { level: 1, name: 'Crisis Simulation Lab' }),
  ).toBeVisible();
  const form = page.getByRole('form', { name: 'New scenario' });
  await form.getByLabel('Scenario name').fill('E2E demand surge');
  await selectByText(form.getByRole('combobox', { name: /^Facility/ }), RECIPIENT);
  await selectByText(form.getByRole('combobox', { name: /^Medicine/ }), MEDICINE);
  await form.getByRole('button', { name: 'Run simulation' }).click();

  await expect(page).toHaveURL(/\/simulations\/[^/]+$/, { timeout: 60_000 });
  await expect(page.getByRole('heading', { level: 1, name: 'E2E demand surge' })).toBeVisible();
});

test('Copilot answers from backend tool data', async ({ page }) => {
  test.setTimeout(120_000);
  await page.goto('/copilot');
  await page.getByLabel('Ask the Copilot').fill('Which facilities are at critical stockout risk?');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(
    page.getByText(/Rule-based answer · no AI model used|AI answer · backend tool data/).first(),
  ).toBeVisible({ timeout: 90_000 });
});
