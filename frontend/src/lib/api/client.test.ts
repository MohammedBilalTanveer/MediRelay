import { describe, expect, it, vi } from 'vitest';

import { jsonResponse } from '../../test/render';
import type { DemoResetResponse } from '../../types/api';
import { ApiError, apiRequest } from './client';

describe('apiRequest', () => {
  it('returns a schema-valid body and sends JSON headers', async () => {
    const reset: DemoResetResponse = {
      reset_at: '2026-12-07T10:00:00Z',
      business_date: '2026-12-07',
      message: 'Synthetic demo data reset.',
    };
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(reset));
    vi.stubGlobal('fetch', fetchMock);

    await expect(
      apiRequest<DemoResetResponse>('/api/v1/demo/reset', {
        method: 'POST',
        json: { confirm: 'RESET_DEMO_DATA' },
      }),
    ).resolves.toEqual(reset);
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    const headers = init.headers as Headers;
    expect(headers.get('Content-Type')).toBe('application/json');
    expect(init.body).toBe('{"confirm":"RESET_DEMO_DATA"}');
  });

  it('maps the contract error shape to ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(
          {
            error: {
              code: 'REVALIDATION_FAILED',
              message: 'Inventory changed.',
              details: { reason_codes: ['DONOR_PROTECTED_STOCK_BREACH'] },
            },
          },
          409,
        ),
      ),
    );

    const error = await apiRequest('/api/v1/x').catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 409,
      code: 'REVALIDATION_FAILED',
      message: 'Inventory changed.',
      details: { reason_codes: ['DONOR_PROTECTED_STOCK_BREACH'] },
    });
  });

  it('uses a generic HTTP_ERROR when the body is not the contract shape', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('<html>bad gateway</html>', { status: 502 })),
    );
    await expect(apiRequest('/api/v1/x')).rejects.toMatchObject({
      status: 502,
      code: 'HTTP_ERROR',
    });
  });

  it('uses a generic HTTP_ERROR when an error envelope has malformed details', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue(
          jsonResponse({ error: { code: 'INVALID', message: 'Bad response.', details: [] } }, 409),
        ),
    );
    await expect(apiRequest('/api/v1/x')).rejects.toMatchObject({
      status: 409,
      code: 'HTTP_ERROR',
    });
  });

  it('rejects success bodies that violate the documented response schema', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ status: 'ok' })));
    await expect(apiRequest('/health')).rejects.toMatchObject({
      status: 200,
      code: 'INVALID_RESPONSE',
      details: {
        reason: 'The response did not match the documented API schema.',
      },
    });
  });

  it('rejects successful responses without a matching documented operation', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ value: 42 })));
    await expect(apiRequest('/api/v1/not-in-the-contract')).rejects.toMatchObject({
      status: 200,
      code: 'INVALID_RESPONSE',
      details: { reason: 'No matching API operation was found.' },
    });
  });

  it('reports network failures as NETWORK_ERROR', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    await expect(apiRequest('/api/v1/x')).rejects.toMatchObject({
      status: 0,
      code: 'NETWORK_ERROR',
    });
  });

  it('accepts explicitly allowed non-2xx statuses as data', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ status: 'degraded', database: 'unavailable' }, 503)),
    );
    await expect(apiRequest('/health', { acceptStatuses: [503] })).resolves.toEqual({
      status: 'degraded',
      database: 'unavailable',
    });
  });
});
