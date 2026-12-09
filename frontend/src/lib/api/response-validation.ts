import openApiDocument from '../../generated/openapi.json';
import { type JsonSchema, type SchemaIssue, validateSchema } from './json-schema';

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

type ContractIssue = SchemaIssue;

export type ResponseValidation =
  { valid: true } | { valid: false; reason: string; issues: ContractIssue[] };

const API_SPEC: OpenApiDocument = openApiDocument;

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

function findOperation(path: string, method: HttpMethod): ApiOperation | undefined {
  const pathname = new URL(path, 'http://medirelay.local').pathname;

  for (const [template, pathItem] of Object.entries(API_SPEC.paths)) {
    if (!matchesPath(template, pathname)) continue;
    const operation = pathItem[method];
    if (operation) return operation;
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

  const operation = findOperation(path, normalizedMethod);
  if (!operation)
    return { valid: false, reason: 'No matching API operation was found.', issues: [] };

  const response = operation.responses?.[String(status)] ?? operation.responses?.default;
  const schema = response?.content?.['application/json']?.schema;
  if (schema === undefined) {
    return {
      valid: false,
      reason: `No JSON response schema is documented for HTTP ${status}.`,
      issues: [],
    };
  }

  const issues = validateSchema(schema as JsonSchema, body, API_SPEC.components.schemas);
  if (issues.length === 0) return { valid: true };

  return {
    valid: false,
    reason: 'The response did not match the documented API schema.',
    issues,
  };
}
