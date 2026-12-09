import { expect, test, type Locator, type Page } from '@playwright/test';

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

async function signInAsReviewer(page: Page): Promise<void> {
  const email = process.env.E2E_REVIEWER_EMAIL;
  const password = process.env.E2E_REVIEWER_PASSWORD;
  expect(email, 'E2E_REVIEWER_EMAIL must be set').toBeTruthy();
  expect(password, 'E2E_REVIEWER_PASSWORD must be set').toBeTruthy();

  const response = await page
    .context()
    .request.post(new URL('/api/v1/auth/login', page.url()).toString(), {
      data: { email, password },
    });
  expect(response.ok(), `reviewer sign-in failed with HTTP ${response.status()}`).toBe(true);
  await page.reload();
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

  await signInAsReviewer(page);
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

test('procurement recommendation follows the simulated proposal lifecycle', async ({ page }) => {
  await page.goto('/procurement?recommendation_status=order_recommended');
  await expect(page.getByRole('heading', { level: 1, name: 'Procurement' })).toBeVisible();

  const eligibleRow = page
    .getByRole('row')
    .filter({
      has: page.getByRole('button', { name: /^Create proposal for / }),
      hasNotText: 'None recommended',
    })
    .first();
  await eligibleRow.getByRole('button', { name: /^Create proposal for / }).click();
  const proposalDialog = page.getByRole('dialog');
  const quantityInput = proposalDialog.locator('input[type="number"]');
  await expect(quantityInput).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(
    proposalDialog.getByRole('button', { name: 'Create proposal (simulated)' }),
  ).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(quantityInput).toBeFocused();
  await confirmDialog(page, 'Create proposal (simulated)');
  await expect(page).toHaveURL(/\/procurement\/proposals\/[^/?]+$/);

  await signInAsReviewer(page);
  await page.getByRole('button', { name: 'Approve (simulated)' }).click();
  await confirmDialog(page, 'Approve (simulated)');
  await page.getByRole('button', { name: 'Mark ordered (simulated)' }).click();
  await confirmDialog(page, 'Mark ordered (simulated)');
  await page.getByRole('button', { name: 'Receive (simulated)' }).click();
  await page.getByLabel('Batch number').fill(`E2E-PROC-${Date.now()}`);
  await page.getByLabel('Expires on').fill('2030-12-31');
  await confirmDialog(page, 'Receive (simulated)');
  await expect(
    page.getByText('No further actions: this proposal is received simulated.'),
  ).toBeVisible();
});

test('quarantine and recall batch statuses remain simulated and one-way', async ({
  page,
  request,
}) => {
  const response = await request.get('/api/v1/inventory?status=available&page_size=100');
  expect(response.ok(), `inventory lookup failed with HTTP ${response.status()}`).toBe(true);
  const inventory = (await response.json()) as { items: { id: string }[] };
  expect(inventory.items.length).toBeGreaterThanOrEqual(2);

  await page.goto(`/inventory/batches/${encodeURIComponent(inventory.items[0]!.id)}`);
  await page.getByRole('button', { name: 'Change status (simulated)' }).click();
  const quarantineDialog = page.getByRole('dialog');
  await quarantineDialog.getByLabel('New status').selectOption('quarantined');
  await quarantineDialog.getByLabel('Reason').fill('E2E quarantine verification');
  await confirmDialog(page, 'Change status (simulated)');
  await expect(page.getByText('Batch status changed to quarantined (simulated).')).toBeVisible();

  await page.goto(`/inventory/batches/${encodeURIComponent(inventory.items[1]!.id)}`);
  await page.getByRole('button', { name: 'Change status (simulated)' }).click();
  const recallDialog = page.getByRole('dialog');
  await recallDialog.getByLabel('New status').selectOption('recalled');
  await recallDialog.getByLabel('Reason').fill('E2E recall verification');
  await confirmDialog(page, 'Change status (simulated)');
  await expect(
    page.getByText(/A recalled batch can never return to available stock/),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: 'Change status (simulated)' })).toHaveCount(0);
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
