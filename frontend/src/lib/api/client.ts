import type { ErrorResponse } from '../../types/api';
import type * as ResponseValidator from './response-validation';

let csrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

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
}

function isErrorResponse(body: unknown): body is ErrorResponse {
  if (!isRecord(body)) return false;
  const error = body.error;
  if (!isRecord(error)) return false;
  return (
    typeof error.code === 'string' && typeof error.message === 'string' && isRecord(error.details)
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

const SAFE_METHODS = new Set(['GET', 'HEAD']);
/** Auth endpoints answer 401 for bad credentials; that is not an expired session. */
const CREDENTIAL_PATHS = new Set(['/api/v1/auth/login', '/api/v1/auth/signup']);

function buildHeaders(method: string, hasJson: boolean, headers: HeadersInit | undefined): Headers {
  const result = new Headers(headers);
  result.set('Accept', 'application/json');
  if (hasJson) result.set('Content-Type', 'application/json');
  if (!SAFE_METHODS.has(method) && csrfToken) result.set('X-CSRF-Token', csrfToken);
  return result;
}

let validatorModule: Promise<typeof ResponseValidator> | undefined;

/**
 * The response contract is loaded on first use, not in the startup bundle (D-081). A failed
 * download is forgotten so that the next request retries it.
 */
function loadValidator(): Promise<typeof ResponseValidator> {
  validatorModule ??= import('./response-validation').catch((error: unknown) => {
    validatorModule = undefined;
    throw error;
  });
  return validatorModule;
}

/** A successful body must be present and match the documented OpenAPI response. */
async function checkedSuccessBody<T>(
  path: string,
  method: string,
  status: number,
  body: unknown,
): Promise<T> {
  if (body === null) {
    throw new ApiError(status, 'INVALID_RESPONSE', 'The API returned an empty response.');
  }
  let validator: typeof ResponseValidator;
  try {
    validator = await loadValidator();
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', 'Unable to load the API response contract.');
  }
  const validation = validator.validateApiResponse(path, method, status, body);
  if (!validation.valid) {
    throw new ApiError(
      status,
      'INVALID_RESPONSE',
      'The API response did not match its documented contract.',
      { reason: validation.reason, issues: validation.issues },
    );
  }
  return body as T;
}

function failure(status: number, body: unknown): ApiError {
  if (isErrorResponse(body)) {
    return new ApiError(status, body.error.code, body.error.message, body.error.details);
  }
  return new ApiError(status, 'HTTP_ERROR', `Request failed with status ${status}.`);
}

/**
 * Same-origin JSON request (Vite proxies /api and /health in development).
 * Never invents data: any failure becomes an ApiError for the UI's error state.
 */
export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  const { acceptStatuses = [], json, headers, ...init } = options;
  const method = init.method ?? 'GET';
  // Start fetching the contract alongside the request; errors surface when it is awaited.
  loadValidator().catch(() => undefined);

  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      headers: buildHeaders(method, json !== undefined, headers),
      body: json === undefined ? undefined : JSON.stringify(json),
      credentials: 'include',
    });
  } catch {
    throw new ApiError(0, 'NETWORK_ERROR', 'Unable to reach the MediRelay API.');
  }

  const body = await readJson(response);
  if (response.status === 401 && !CREDENTIAL_PATHS.has(path)) {
    window.dispatchEvent(new Event('medirelay:unauthorized'));
  }
  if (response.ok || acceptStatuses.includes(response.status)) {
    return checkedSuccessBody<T>(path, method, response.status, body);
  }
  throw failure(response.status, body);
}
