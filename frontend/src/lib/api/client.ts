import type { ErrorResponse } from '../../types/api';
import { clearSession, getAccessToken } from '../auth/session';

/** A failed API call, normalised to the contract error shape (API_CONTRACT §1.1). */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export interface ApiRequestOptions extends Omit<RequestInit, 'body'> {
  /** Non-2xx statuses whose body is a valid typed response (e.g. 503 from /health). */
  acceptStatuses?: readonly number[];
  json?: unknown;
  /** Skip the bearer token and 401 session handling (login). */
  anonymous?: boolean;
}

function isErrorResponse(body: unknown): body is ErrorResponse {
  if (typeof body !== 'object' || body === null || !('error' in body)) return false;
  const error = (body as { error: unknown }).error;
  return (
    typeof error === 'object' &&
    error !== null &&
    typeof (error as { code?: unknown }).code === 'string' &&
    typeof (error as { message?: unknown }).message === 'string'
  );
}

async function readJson(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return null;
  }
}

/**
 * Same-origin JSON request (Vite proxies /api and /health in development).
 * Never invents data: any failure becomes an ApiError for the UI's error state.
 */
export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const { acceptStatuses = [], json, headers, anonymous = false, ...init } = options;
  const requestHeaders = new Headers(headers);
  requestHeaders.set('Accept', 'application/json');
  if (json !== undefined) requestHeaders.set('Content-Type', 'application/json');
  const token = anonymous ? null : getAccessToken();
  if (token) requestHeaders.set('Authorization', `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      headers: requestHeaders,
      body: json === undefined ? undefined : JSON.stringify(json),
    });
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', 'Unable to reach the MediRelay API.');
  }

  const body = await readJson(response);
  if (response.ok || acceptStatuses.includes(response.status)) {
    if (body === null) {
      throw new ApiError(
        response.status,
        'INVALID_RESPONSE',
        'The API returned an empty response.',
      );
    }
    return body as T;
  }
  // An authenticated call rejected as 401 means the session is no longer valid.
  if (response.status === 401 && token) clearSession();
  if (isErrorResponse(body)) {
    throw new ApiError(response.status, body.error.code, body.error.message, body.error.details);
  }
  throw new ApiError(
    response.status,
    'HTTP_ERROR',
    `Request failed with status ${response.status}.`,
  );
}
