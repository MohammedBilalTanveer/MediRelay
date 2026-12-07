import { expect, type APIRequestContext, type Page } from '@playwright/test';

/** Restores the seeded synthetic demo ledger (the flow below mutates it). */
export async function resetDemo(request: APIRequestContext): Promise<void> {
  const response = await request.post('/api/v1/demo/reset', {
    data: { confirm: 'RESET_DEMO_DATA' },
  });
  expect(response.ok(), `demo reset failed with HTTP ${response.status()}`).toBe(true);
}

/** Confirms the open ConfirmDialog with its primary button. */
export async function confirmDialog(page: Page, confirmLabel: string | RegExp): Promise<void> {
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await dialog.getByRole('button', { name: confirmLabel }).click();
  await expect(dialog).toBeHidden();
}
