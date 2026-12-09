import { expect, test } from '@playwright/test';

const VIEWPORTS = [
  { width: 1920, height: 1080 },
  { width: 1366, height: 768 },
  { width: 1024, height: 768 },
  { width: 768, height: 1024 },
  { width: 390, height: 844 },
];

test('login and signup remain usable without horizontal overflow at supported viewports', async ({
  page,
}) => {
  for (const viewport of VIEWPORTS) {
    await page.setViewportSize(viewport);
    for (const [route, buttonName] of [
      ['/login', 'Sign in'],
      ['/signup', 'Request account'],
    ] as const) {
      await page.goto(route);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      await expect(page.getByRole('button', { name: buttonName })).toBeVisible();
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
      );
      expect(overflow, `${route} overflows at ${viewport.width}×${viewport.height}`).toBe(false);
    }
  }
});

test('signup submits a real account request and explains pending approval', async ({ page }) => {
  await page.goto('/signup');
  await page.getByLabel('Full name').fill('UI Test Operator');
  await page.getByLabel('Work email').fill(`auth-ui-${Date.now()}@example.org`);
  await page.getByRole('textbox', { name: 'Create password' }).fill('a sufficiently long password');
  await page
    .getByRole('textbox', { name: 'Confirm password' })
    .fill('a sufficiently long password');
  await page.getByRole('button', { name: 'Request account' }).click();

  await expect(page.getByRole('heading', { name: 'Request received' })).toBeVisible();
  const status = page.getByRole('status');
  await expect(status).toContainText(/administrator will review its access/i);
  await expect(status).toContainText(/no email or text notification has been sent/i);
  await expect(page.getByRole('link', { name: 'Return to sign in' })).toHaveAttribute(
    'href',
    '/login',
  );
});

test('login presents server errors accessibly and keeps the entered email', async ({ page }) => {
  await page.goto('/login');
  const email = `auth-invalid-${Date.now()}@example.org`;
  await page.getByLabel('Work email').fill(email);
  await page.getByRole('textbox', { name: 'Password' }).fill('not a valid account password');
  await page.getByRole('button', { name: 'Sign in' }).click();

  await expect(page.getByRole('alert')).toContainText(/incorrect|invalid/i);
  await expect(page.getByLabel('Work email')).toHaveValue(email);
});

test('password visibility toggle works by keyboard without submitting the form', async ({
  page,
}) => {
  await page.goto('/login');
  const password = page.getByRole('textbox', { name: 'Password' });
  await password.focus();
  await page.keyboard.press('Tab');
  const toggle = page.getByRole('button', { name: 'Show password' });
  await expect(toggle).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('textbox', { name: 'Password' })).toHaveAttribute('type', 'text');
  await expect(page.getByRole('button', { name: 'Hide password' })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
});
