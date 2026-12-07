import { describe, expect, it, vi } from 'vitest';

import { jsonResponse } from '../../test/render';
import { ApiError, apiRequest } from './client';

describe('apiRequest', () => {
  it('returns the parsed body on success and sends JSON headers', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ value: 42 }));
    vi.stubGlobal('fetch', fetchMock);

    await expect(apiRequest<{ value: number }>('/api/v1/x', { json: { a: 1 } })).resolves.toEqual({
      value: 42,
    });
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    const headers = init.headers as Headers;
    expect(headers.get('Content-Type')).toBe('application/json');
    expect(init.body).toBe('{"a":1}');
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
