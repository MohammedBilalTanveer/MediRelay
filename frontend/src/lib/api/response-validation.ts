import Ajv2020 from 'ajv/dist/2020.js';
import type { AnySchema, ValidateFunction } from 'ajv';

import openApiDocument from '../../generated/openapi.json';

type HttpMethod = 'get' | 'post' | 'put' | 'patch' | 'delete';

interface ApiResponse {
  content?: Record<string, { schema?: unknown }>;
}

interface ApiOperation {
  responses?: Record<string, ApiResponse>;
}

interface OpenApiDocument {
  paths: Record<string, Partial<Record<HttpMethod, ApiOperation>>>;
  components: { schemas: Record<string, unknown> };
}

interface ContractIssue {
  path: string;
  keyword: string;
  message: string;
}

export type ResponseValidation =
  { valid: true } | { valid: false; reason: string; issues: ContractIssue[] };

const API_SPEC: OpenApiDocument = openApiDocument;
const ajv = new Ajv2020({ allErrors: true, strict: false, validateFormats: false });
const validatorCache = new Map<string, ValidateFunction>();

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

function matchesPath(template: string, pathname: string): boolean {
  const templateParts = template.split('/');
  const pathParts = pathname.split('/');
  return (
    templateParts.length === pathParts.length &&
    templateParts.every(
      (part, index) => (part.startsWith('{') && part.endsWith('}')) || part === pathParts[index],
    )
  );
}

function responseValidator(
  template: string,
  method: HttpMethod,
  status: number,
  schema: unknown,
): ValidateFunction {
  const key = `${method} ${template} ${status}`;
  const cached = validatorCache.get(key);
  if (cached) return cached;

  const rootSchema = {
    $schema: 'https://json-schema.org/draft/2020-12/schema',
    components: API_SPEC.components,
    allOf: [schema],
  } as AnySchema;
  const validator = ajv.compile(rootSchema);
  validatorCache.set(key, validator);
  return validator;
}

function findOperation(path: string, method: HttpMethod): [string, ApiOperation] | undefined {
  const pathname = new URL(path, 'http://medirelay.local').pathname;

  for (const [template, pathItem] of Object.entries(API_SPEC.paths)) {
    if (!matchesPath(template, pathname)) continue;
    const operation = pathItem[method];
    if (operation) return [template, operation];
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
  if (!normalizedMethod) {
    return { valid: false, reason: 'No matching API operation was found.', issues: [] };
  }

  const matched = findOperation(path, normalizedMethod);
  if (!matched) return { valid: false, reason: 'No matching API operation was found.', issues: [] };

  const [template, operation] = matched;
  const response = operation.responses?.[String(status)] ?? operation.responses?.default;
  const schema = response?.content?.['application/json']?.schema;
  if (schema === undefined) {
    return {
      valid: false,
      reason: `No JSON response schema is documented for HTTP ${status}.`,
      issues: [],
    };
  }

  const validator = responseValidator(template, normalizedMethod, status, schema);
  if (validator(body)) return { valid: true };

  return {
    valid: false,
    reason: 'The response did not match the documented API schema.',
    issues: (validator.errors ?? []).map((error) => ({
      path: error.instancePath || '/',
      keyword: error.keyword,
      message: error.message ?? 'failed validation',
    })),
  };
}
