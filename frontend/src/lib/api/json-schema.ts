/**
 * Eval-free JSON Schema validator for the subset of draft 2020-12 that the backend's OpenAPI
 * document uses (D-077). It interprets schemas directly instead of compiling them to code, so the
 * application can run under a Content-Security-Policy without `'unsafe-eval'`.
 *
 * Keywords outside the supported set fail validation instead of being ignored: if the backend
 * starts emitting a new keyword, the contract tests fail loudly rather than silently accepting
 * responses the validator does not understand.
 */

export type JsonSchema = boolean | { readonly [keyword: string]: unknown };

export interface SchemaIssue {
  path: string;
  keyword: string;
  message: string;
}

type SchemaObject = Readonly<Record<string, unknown>>;
type Definitions = Readonly<Record<string, unknown>>;

const REF_PREFIX = '#/components/schemas/';

/** Keywords that only describe data; they never affect validity. */
const ANNOTATION_KEYWORDS = new Set([
  'title',
  'description',
  'default',
  'format',
  'discriminator',
  'examples',
  'deprecated',
  'readOnly',
  'writeOnly',
]);

const VALIDATION_KEYWORDS = new Set([
  '$ref',
  'type',
  'enum',
  'const',
  'properties',
  'required',
  'additionalProperties',
  'items',
  'minItems',
  'maxItems',
  'minLength',
  'maxLength',
  'minimum',
  'maximum',
  'pattern',
  'anyOf',
  'oneOf',
  'allOf',
]);

export const SUPPORTED_KEYWORDS: ReadonlySet<string> = new Set([
  ...ANNOTATION_KEYWORDS,
  ...VALIDATION_KEYWORDS,
]);

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function deepEqual(left: unknown, right: unknown): boolean {
  if (left === right) return true;
  if (Array.isArray(left) && Array.isArray(right)) {
    return (
      left.length === right.length && left.every((item, index) => deepEqual(item, right[index]))
    );
  }
  if (isObject(left) && isObject(right)) {
    const leftKeys = Object.keys(left);
    return (
      leftKeys.length === Object.keys(right).length &&
      leftKeys.every((key) => Object.hasOwn(right, key) && deepEqual(left[key], right[key]))
    );
  }
  return false;
}

function matchesType(type: unknown, value: unknown): boolean {
  switch (type) {
    case 'null':
      return value === null;
    case 'boolean':
      return typeof value === 'boolean';
    case 'string':
      return typeof value === 'string';
    case 'number':
      return typeof value === 'number' && Number.isFinite(value);
    case 'integer':
      return typeof value === 'number' && Number.isInteger(value);
    case 'array':
      return Array.isArray(value);
    case 'object':
      return isObject(value);
    default:
      return false;
  }
}

function codePointLength(value: string): number {
  return Array.from(value).length;
}

function pointer(path: string, segment: string | number): string {
  const escaped = String(segment).replaceAll('~', '~0').replaceAll('/', '~1');
  return `${path}/${escaped}`;
}

const patternCache = new Map<string, RegExp>();

function regex(pattern: string): RegExp {
  let compiled = patternCache.get(pattern);
  if (!compiled) {
    compiled = new RegExp(pattern, 'u');
    patternCache.set(pattern, compiled);
  }
  return compiled;
}

class Validator {
  readonly issues: SchemaIssue[] = [];

  private readonly definitions: Definitions;

  constructor(definitions: Definitions) {
    this.definitions = definitions;
  }

  private fail(path: string, keyword: string, message: string): void {
    this.issues.push({ path: path || '/', keyword, message });
  }

  private resolve(ref: unknown): JsonSchema | undefined {
    if (typeof ref !== 'string' || !ref.startsWith(REF_PREFIX)) return undefined;
    const target = this.definitions[ref.slice(REF_PREFIX.length)];
    return typeof target === 'boolean' || isObject(target) ? target : undefined;
  }

  /** Validity of a subschema without recording its issues (used by anyOf/oneOf). */
  private passes(schema: unknown, value: unknown, path: string): boolean {
    const probe = new Validator(this.definitions);
    probe.validate(schema, value, path);
    return probe.issues.length === 0;
  }

  validate(schema: unknown, value: unknown, path: string): void {
    if (!this.applicable(schema, path)) return;
    if ('$ref' in schema) this.validateRef(schema, value, path);
    this.validateValue(schema, value, path);
    this.validateByKind(schema, value, path);
    this.validateCombinators(schema, value, path);
  }

  /**
   * Whether `schema` is an object schema to apply. `true` accepts anything; `false` and
   * non-object schemas fail. Unsupported keywords are recorded but do not stop validation.
   */
  private applicable(schema: unknown, path: string): schema is SchemaObject {
    if (schema === true) return false;
    if (schema === false) {
      this.fail(path, 'false schema', 'boolean schema is false');
      return false;
    }
    if (!isObject(schema)) {
      this.fail(path, 'schema', 'schema must be an object or boolean');
      return false;
    }
    for (const keyword of Object.keys(schema)) {
      if (!SUPPORTED_KEYWORDS.has(keyword)) {
        this.fail(path, keyword, `unsupported schema keyword "${keyword}"`);
      }
    }
    return true;
  }

  /** Keywords that apply only to one kind of value: arrays, objects, strings or numbers. */
  private validateByKind(schema: SchemaObject, value: unknown, path: string): void {
    if (Array.isArray(value)) this.validateArray(schema, value, path);
    if (isObject(value)) this.validateObject(schema, value, path);
    if (typeof value === 'string') this.validateString(schema, value, path);
    if (typeof value === 'number') this.validateNumber(schema, value, path);
  }

  private validateRef(schema: SchemaObject, value: unknown, path: string): void {
    const target = this.resolve(schema.$ref);
    if (target === undefined) {
      this.fail(path, '$ref', `cannot resolve reference ${String(schema.$ref)}`);
      return;
    }
    this.validate(target, value, path);
  }

  private validateValue(schema: SchemaObject, value: unknown, path: string): void {
    if ('type' in schema) {
      const types = Array.isArray(schema.type) ? schema.type : [schema.type];
      if (!types.some((type) => matchesType(type, value))) {
        this.fail(path, 'type', `must be ${types.map(String).join(',')}`);
      }
    }
    if (Array.isArray(schema.enum) && !schema.enum.some((option) => deepEqual(option, value))) {
      this.fail(path, 'enum', 'must be equal to one of the allowed values');
    }
    if ('const' in schema && !deepEqual(schema.const, value)) {
      this.fail(path, 'const', 'must be equal to constant');
    }
  }

  private validateArray(schema: SchemaObject, value: readonly unknown[], path: string): void {
    if (typeof schema.minItems === 'number' && value.length < schema.minItems) {
      this.fail(path, 'minItems', `must NOT have fewer than ${schema.minItems} items`);
    }
    if (typeof schema.maxItems === 'number' && value.length > schema.maxItems) {
      this.fail(path, 'maxItems', `must NOT have more than ${schema.maxItems} items`);
    }
    if ('items' in schema) {
      value.forEach((item, index) => this.validate(schema.items, item, pointer(path, index)));
    }
  }

  private validateObject(
    schema: SchemaObject,
    value: Readonly<Record<string, unknown>>,
    path: string,
  ): void {
    const properties = isObject(schema.properties) ? schema.properties : {};
    if (Array.isArray(schema.required)) {
      for (const name of schema.required) {
        if (typeof name === 'string' && !Object.hasOwn(value, name)) {
          this.fail(path, 'required', `must have required property '${name}'`);
        }
      }
    }
    for (const [name, item] of Object.entries(value)) {
      const itemPath = pointer(path, name);
      if (Object.hasOwn(properties, name)) {
        this.validate(properties[name], item, itemPath);
      } else if (schema.additionalProperties === false) {
        this.fail(itemPath, 'additionalProperties', 'must NOT have additional properties');
      } else if ('additionalProperties' in schema) {
        this.validate(schema.additionalProperties, item, itemPath);
      }
    }
  }

  private validateString(schema: SchemaObject, value: string, path: string): void {
    const length =
      typeof schema.minLength === 'number' || typeof schema.maxLength === 'number'
        ? codePointLength(value)
        : 0;
    if (typeof schema.minLength === 'number' && length < schema.minLength) {
      this.fail(path, 'minLength', `must NOT have fewer than ${schema.minLength} characters`);
    }
    if (typeof schema.maxLength === 'number' && length > schema.maxLength) {
      this.fail(path, 'maxLength', `must NOT have more than ${schema.maxLength} characters`);
    }
    if (typeof schema.pattern === 'string' && !regex(schema.pattern).test(value)) {
      this.fail(path, 'pattern', `must match pattern "${schema.pattern}"`);
    }
  }

  private validateNumber(schema: SchemaObject, value: number, path: string): void {
    if (typeof schema.minimum === 'number' && value < schema.minimum) {
      this.fail(path, 'minimum', `must be >= ${schema.minimum}`);
    }
    if (typeof schema.maximum === 'number' && value > schema.maximum) {
      this.fail(path, 'maximum', `must be <= ${schema.maximum}`);
    }
  }

  private validateCombinators(schema: SchemaObject, value: unknown, path: string): void {
    if (Array.isArray(schema.allOf)) {
      for (const part of schema.allOf) this.validate(part, value, path);
    }
    if (
      Array.isArray(schema.anyOf) &&
      !schema.anyOf.some((part) => this.passes(part, value, path))
    ) {
      this.fail(path, 'anyOf', 'must match a schema in anyOf');
    }
    if (Array.isArray(schema.oneOf)) {
      const matches = schema.oneOf.filter((part) => this.passes(part, value, path)).length;
      if (matches !== 1) this.fail(path, 'oneOf', 'must match exactly one schema in oneOf');
    }
  }
}

/** Validate `value` against `schema`, resolving `#/components/schemas/*` references. */
export function validateSchema(
  schema: JsonSchema,
  value: unknown,
  definitions: Definitions,
): SchemaIssue[] {
  const validator = new Validator(definitions);
  validator.validate(schema, value, '');
  return validator.issues;
}

/** The schemas nested under one keyword's value; empty for keywords that hold no schema. */
function subschemas(keyword: string, child: unknown): unknown[] {
  if (keyword === 'properties' && isObject(child)) return Object.values(child);
  if ((keyword === 'items' || keyword === 'additionalProperties') && isObject(child)) {
    return [child];
  }
  if (['anyOf', 'oneOf', 'allOf'].includes(keyword) && Array.isArray(child)) return child;
  return [];
}

/** Every keyword used in schema positions of `schema` that this validator does not support. */
export function unsupportedKeywords(schema: unknown): string[] {
  const found = new Set<string>();
  const visit = (node: unknown): void => {
    if (!isObject(node)) return;
    for (const [keyword, child] of Object.entries(node)) {
      if (!SUPPORTED_KEYWORDS.has(keyword)) found.add(keyword);
      subschemas(keyword, child).forEach(visit);
    }
  };
  visit(schema);
  return [...found].sort();
}
