import { describe, expect, it } from 'vitest';

import openApiDocument from '../../generated/openapi.json';
import responseContract from '../../generated/response-contract.json';
import { unsupportedKeywords } from './json-schema';
import { validateApiResponse } from './response-validation';

interface Operation {
  responses?: Record<string, { content?: Record<string, { schema?: unknown }> }>;
}

const ANNOTATIONS = new Set(['title', 'description', 'default', 'format', 'discriminator']);

/** Keywords of a schema tree, excluding the names inside `properties` maps. */
function keywords(schema: unknown, found = new Set<string>()): Set<string> {
  if (Array.isArray(schema)) schema.forEach((item) => keywords(item, found));
  else if (typeof schema === 'object' && schema !== null) {
    for (const [key, value] of Object.entries(schema)) {
      found.add(key);
      if (key === 'properties') Object.values(value as object).forEach((v) => keywords(v, found));
      else if (key !== 'enum' && key !== 'const') keywords(value, found);
    }
  }
  return found;
}

describe('response contract', () => {
  it('documents exactly the JSON responses of the full OpenAPI document', () => {
    const expected: string[] = [];
    for (const [template, item] of Object.entries(openApiDocument.paths)) {
      for (const [method, operation] of Object.entries(item as Record<string, Operation>)) {
        for (const [status, response] of Object.entries(operation.responses ?? {})) {
          if (response.content?.['application/json']?.schema !== undefined) {
            expected.push(`${method} ${template} ${status}`);
          }
        }
      }
    }
    const actual = Object.entries(responseContract.paths).flatMap(([template, methods]) =>
      Object.entries(methods).flatMap(([method, statuses]) =>
        Object.keys(statuses).map((status) => `${method} ${template} ${status}`),
      ),
    );
    expect(actual.sort()).toEqual(expected.sort());
    expect(Object.keys(responseContract.schemas).sort()).toEqual(
      Object.keys(openApiDocument.components.schemas).sort(),
    );
  });

  it('keeps every validation keyword and drops the descriptive ones', () => {
    const schemas = [
      ...Object.values(responseContract.schemas),
      ...Object.values(responseContract.paths).flatMap((methods) =>
        Object.values(methods).flatMap((statuses) => Object.values(statuses)),
      ),
    ];
    const used = new Set<string>();
    schemas.forEach((schema) => keywords(schema, used));
    expect([...used].filter((key) => ANNOTATIONS.has(key))).toEqual([]);
    expect(schemas.flatMap((schema) => unsupportedKeywords(schema))).toEqual([]);
  });
});

describe('validateApiResponse', () => {
  it('accepts a documented response and rejects one that breaks the schema', () => {
    expect(validateApiResponse('/health', 'GET', 200, { status: 'ok', database: 'ok' })).toEqual({
      valid: true,
    });
    const invalid = validateApiResponse('/health', 'GET', 503, { status: 'broken' });
    expect(invalid.valid).toBe(false);
  });

  it('matches templated paths and rejects unknown operations or statuses', () => {
    expect(validateApiResponse('/api/v1/not-a-route', 'GET', 200, {}).valid).toBe(false);
    expect(validateApiResponse('/health', 'TRACE', 200, {}).valid).toBe(false);
    expect(validateApiResponse('/health', 'GET', 418, {})).toMatchObject({
      valid: false,
      reason: 'No JSON response schema is documented for HTTP 418.',
    });
  });
});
