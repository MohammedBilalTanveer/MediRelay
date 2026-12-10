import { afterEach, describe, expect, it, vi } from 'vitest';

import { jsonResponse } from '../../test/render';

afterEach(() => {
  vi.doUnmock('./response-validation');
  vi.resetModules();
});

describe('apiRequest response-contract loading', () => {
  it('reports a failed contract download and retries it on the next request', async () => {
    let failDownload = true;
    vi.doMock('./response-validation', async (importOriginal) => {
      if (failDownload) throw new Error('chunk failed to load');
      return importOriginal();
    });
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockImplementation(() => Promise.resolve(jsonResponse({ status: 'ok', database: 'ok' }))),
    );
    const { apiRequest } = await import('./client');

    await expect(apiRequest('/health')).rejects.toMatchObject({
      status: 0,
      code: 'NETWORK_ERROR',
      message: 'Unable to load the API response contract.',
    });

    failDownload = false;
    await expect(apiRequest('/health')).resolves.toEqual({ status: 'ok', database: 'ok' });
  });
});
