import responseContract from '../../generated/response-contract.json';
import { type JsonSchema, type SchemaIssue, validateSchema } from './json-schema';

/**
 * Validates API responses against `generated/response-contract.json`: the OpenAPI response
 * schemas without descriptive keywords, exported by `backend/scripts/export_openapi.py` (D-081).
 * `client.ts` loads this module on demand, so the contract stays out of the startup bundle.
 */

type HttpMethod = 'get' | 'post' | 'put' | 'patch' | 'delete';

interface ResponseContract {
  /** path template → method → HTTP status (or `default`) → JSON response schema */
  paths: Record<string, Partial<Record<HttpMethod, Record<string, unknown>>>>;
  schemas: Record<string, unknown>;
}

export type ResponseValidation =
  { valid: true } | { valid: false; reason: string; issues: SchemaIssue[] };

const CONTRACT: ResponseContract = responseContract;

/** Templates split once, so each request only compares path segments. */
const TEMPLATES = Object.entries(CONTRACT.paths).map(([template, operations]) => ({
  parts: template.split('/'),
  operations,
}));

function httpMethod(value: string): HttpMethod | undefined {
  const normalized = value.toLowerCase();
  switch (normalized) {
    case 'get':
    case 'post':
    case 'put':
    case 'patch':
    case 'delete':
      return normalized;
    default:
      return undefined;
  }
}

function matchesPath(templateParts: string[], pathParts: string[]): boolean {
  return (
    templateParts.length === pathParts.length &&
    templateParts.every(
      (part, index) => (part.startsWith('{') && part.endsWith('}')) || part === pathParts[index],
    )
  );
}

function findResponses(path: string, method: HttpMethod): Record<string, unknown> | undefined {
  const pathParts = new URL(path, 'http://medirelay.local').pathname.split('/');
  for (const { parts, operations } of TEMPLATES) {
    if (!matchesPath(parts, pathParts)) continue;
    const responses = operations[method];
    if (responses) return responses;
  }
  return undefined;
}

export function validateApiResponse(
  path: string,
  method: string,
  status: number,
  body: unknown,
): ResponseValidation {
  const normalizedMethod = httpMethod(method);
  const responses = normalizedMethod ? findResponses(path, normalizedMethod) : undefined;
  if (!responses) {
    return { valid: false, reason: 'No matching API operation was found.', issues: [] };
  }

  const schema = responses[String(status)] ?? responses.default;
  if (schema === undefined) {
    return {
      valid: false,
      reason: `No JSON response schema is documented for HTTP ${status}.`,
      issues: [],
    };
  }

  const issues = validateSchema(schema as JsonSchema, body, CONTRACT.schemas);
  if (issues.length === 0) return { valid: true };

  return {
    valid: false,
    reason: 'The response did not match the documented API schema.',
    issues,
  };
}
