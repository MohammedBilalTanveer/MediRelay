import { describe, expect, it } from 'vitest';

import openApiDocument from '../../generated/openapi.json';
import {
  type JsonSchema,
  SUPPORTED_KEYWORDS,
  unsupportedKeywords,
  validateSchema,
} from './json-schema';

const definitions = {
  Item: {
    type: 'object',
    properties: {
      id: { type: 'string', minLength: 2, maxLength: 4 },
      quantity: { type: 'integer', minimum: 0, maximum: 10 },
      status: { enum: ['open', 'closed'] },
    },
    required: ['id', 'quantity'],
    additionalProperties: false,
  },
  Event: {
    oneOf: [
      {
        type: 'object',
        properties: { type: { const: 'a' } },
        required: ['type'],
      },
      {
        type: 'object',
        properties: { type: { const: 'b' } },
        required: ['type'],
      },
    ],
    discriminator: { propertyName: 'type' },
  },
};

function check(schema: JsonSchema, value: unknown) {
  return validateSchema(schema, value, definitions);
}

describe('validateSchema', () => {
  it('accepts a value that matches a referenced object schema', () => {
    expect(check({ $ref: '#/components/schemas/Item' }, { id: 'ab', quantity: 3 })).toEqual([]);
  });

  it('reports missing, extra and mistyped properties with JSON pointer paths', () => {
    const issues = check(
      { $ref: '#/components/schemas/Item' },
      { quantity: 2.5, extra: true, status: 'pending' },
    );
    expect(issues).toEqual(
      expect.arrayContaining([
        { path: '/', keyword: 'required', message: "must have required property 'id'" },
        { path: '/quantity', keyword: 'type', message: 'must be integer' },
        {
          path: '/extra',
          keyword: 'additionalProperties',
          message: 'must NOT have additional properties',
        },
        { path: '/status', keyword: 'enum', message: 'must be equal to one of the allowed values' },
      ]),
    );
  });

  it('applies numeric, length and item-count bounds', () => {
    expect(check({ type: 'integer', minimum: 0 }, -1)[0]?.keyword).toBe('minimum');
    expect(check({ type: 'integer', maximum: 3 }, 4)[0]?.keyword).toBe('maximum');
    expect(check({ type: 'string', minLength: 2 }, 'a')[0]?.keyword).toBe('minLength');
    expect(check({ type: 'string', maxLength: 2 }, 'abc')[0]?.keyword).toBe('maxLength');
    // Length counts code points, as JSON Schema requires, not UTF-16 units.
    expect(check({ type: 'string', maxLength: 1 }, '\u{1F489}')).toEqual([]);
    expect(check({ type: 'array', minItems: 1 }, [])[0]?.keyword).toBe('minItems');
    expect(check({ type: 'array', maxItems: 1 }, [1, 2])[0]?.keyword).toBe('maxItems');
  });

  it('validates array items and nullable unions', () => {
    const schema: JsonSchema = {
      type: 'array',
      items: { anyOf: [{ type: 'number' }, { type: 'null' }] },
    };
    expect(check(schema, [1, null, 2.5])).toEqual([]);
    expect(check(schema, [1, 'two'])).toEqual([
      { path: '/1', keyword: 'anyOf', message: 'must match a schema in anyOf' },
    ]);
  });

  it('requires exactly one oneOf branch and treats discriminator as an annotation', () => {
    expect(check({ $ref: '#/components/schemas/Event' }, { type: 'a' })).toEqual([]);
    expect(check({ $ref: '#/components/schemas/Event' }, { type: 'c' })[0]?.keyword).toBe('oneOf');
    expect(check({ oneOf: [{ type: 'number' }, { type: 'integer' }] }, 2)[0]?.keyword).toBe(
      'oneOf',
    );
  });

  it('validates schema-valued additionalProperties, const, pattern and allOf', () => {
    expect(check({ type: 'object', additionalProperties: { type: 'integer' } }, { a: 1 })).toEqual(
      [],
    );
    expect(
      check({ type: 'object', additionalProperties: { type: 'integer' } }, { a: 'x' })[0]?.path,
    ).toBe('/a');
    expect(check({ const: 'fixed' }, 'other')[0]?.keyword).toBe('const');
    expect(check({ type: 'string', pattern: '^(a|b)$' }, 'c')[0]?.keyword).toBe('pattern');
    expect(check({ allOf: [{ type: 'number' }, { minimum: 5 }] }, 3)[0]?.keyword).toBe('minimum');
  });

  it('distinguishes JSON types exactly', () => {
    expect(check({ type: 'object' }, [])[0]?.keyword).toBe('type');
    expect(check({ type: 'object' }, null)[0]?.keyword).toBe('type');
    expect(check({ type: 'array' }, {})[0]?.keyword).toBe('type');
    expect(check({ type: 'number' }, '1')[0]?.keyword).toBe('type');
    expect(check({ type: ['string', 'null'] }, null)).toEqual([]);
    expect(check({ type: 'boolean' }, 0)[0]?.keyword).toBe('type');
  });

  it('ignores annotations but fails closed on unsupported keywords and bad references', () => {
    expect(
      check({ type: 'string', title: 'T', description: 'D', format: 'uuid', default: 'x' }, 'v'),
    ).toEqual([]);
    expect(check({ type: 'number', exclusiveMinimum: 0 }, 1)).toEqual([
      {
        path: '/',
        keyword: 'exclusiveMinimum',
        message: 'unsupported schema keyword "exclusiveMinimum"',
      },
    ]);
    expect(check({ $ref: '#/components/schemas/Missing' }, 1)[0]?.keyword).toBe('$ref');
    expect(check(false, 1)[0]?.keyword).toBe('false schema');
  });

  it('never compiles code, so it works under a CSP without unsafe-eval', () => {
    const originalFunction = globalThis.Function;
    const trap = new Proxy(originalFunction, {
      construct() {
        throw new Error('Function constructor used');
      },
      apply() {
        throw new Error('Function constructor used');
      },
    });
    globalThis.Function = trap;
    try {
      expect(check({ $ref: '#/components/schemas/Item' }, { id: 'ab', quantity: 1 })).toEqual([]);
    } finally {
      globalThis.Function = originalFunction;
    }
  });
});

describe('OpenAPI contract coverage', () => {
  it('uses only keywords the validator supports in every schema', () => {
    const spec = openApiDocument as unknown as {
      paths: Record<string, Record<string, unknown>>;
      components: { schemas: Record<string, unknown> };
    };
    const found = new Set<string>();
    for (const schema of Object.values(spec.components.schemas)) {
      unsupportedKeywords(schema).forEach((keyword) => found.add(keyword));
    }
    for (const pathItem of Object.values(spec.paths)) {
      for (const operation of Object.values(pathItem)) {
        const responses = (operation as { responses?: Record<string, unknown> }).responses ?? {};
        for (const response of Object.values(responses)) {
          const content = (response as { content?: Record<string, { schema?: unknown }> }).content;
          unsupportedKeywords(content?.['application/json']?.schema).forEach((keyword) =>
            found.add(keyword),
          );
        }
      }
    }
    expect([...found]).toEqual([]);
    expect(SUPPORTED_KEYWORDS.has('$ref')).toBe(true);
  });
});
