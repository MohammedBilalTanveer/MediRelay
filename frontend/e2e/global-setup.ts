import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';

import { request, type FullConfig } from '@playwright/test';

export default async function globalSetup(config: FullConfig): Promise<void> {
  const email = process.env.E2E_ADMIN_EMAIL;
  const password = process.env.E2E_ADMIN_PASSWORD;
  if (!email || !password) {
    throw new Error(
      'Set E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD to an active system-admin account.',
    );
  }

  const baseURL = process.env.E2E_BASE_URL ?? config.projects[0]?.use.baseURL;
  if (typeof baseURL !== 'string') throw new Error('Playwright baseURL is not configured.');

  const context = await request.newContext({ baseURL });
  try {
    const response = await context.post('/api/v1/auth/login', {
      data: { email, password },
    });
    if (!response.ok()) {
      throw new Error(`E2E account sign-in failed with HTTP ${response.status()}.`);
    }

    const storageStatePath = resolve('.auth/e2e-user.json');
    await mkdir(resolve('.auth'), { recursive: true });
    await context.storageState({ path: storageStatePath });
  } finally {
    await context.dispose();
  }
}
