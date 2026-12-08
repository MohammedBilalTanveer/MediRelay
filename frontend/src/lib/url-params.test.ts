import { describe, expect, it } from 'vitest';

import {
  parseBoundedIntegerParam,
  parseEnumParam,
  parseOptionalBoundedIntegerParam,
  parseOptionalEnumParam,
  parseOptionalIntegerParam,
} from './url-params';

const STATUSES = ['active', 'inactive'] as const;

describe('URL parameter parsers', () => {
  it.each([
    [null, ''],
    ['', ''],
    ['active', 'active'],
    ['not-a-real-status', ''],
    ['ACTIVE', ''],
  ])('parses optional enum %s as %s', (value, expected) => {
    expect(parseOptionalEnumParam(value, STATUSES)).toBe(expected);
  });

  it('uses the explicit fallback for invalid defaulted enums', () => {
    expect(parseEnumParam('stale-value', STATUSES, 'active')).toBe('active');
    expect(parseEnumParam('inactive', STATUSES, 'active')).toBe('inactive');
  });

  it.each([
    [null, 1],
    ['', 1],
    ['3', 3],
    ['0', 1],
    ['1.5', 1],
    ['1e1', 1],
    ['0x1e', 1],
    ['Infinity', 1],
    ['9007199254740992', 1],
  ])('parses bounded integer %s as %s', (value, expected) => {
    expect(parseBoundedIntegerParam(value, 1, 10, 1)).toBe(expected);
  });

  it.each([
    [null, ''],
    ['', ''],
    ['30', 30],
    ['31', ''],
    ['30.5', ''],
  ])('parses optional integer %s as %s', (value, expected) => {
    expect(parseOptionalIntegerParam(value, [7, 30, 60, 90])).toBe(expected);
  });

  it('rejects optional integers outside bounds', () => {
    expect(parseOptionalBoundedIntegerParam('10', 0, 3650)).toBe(10);
    expect(parseOptionalBoundedIntegerParam('7', 7, 90)).toBe(7);
    expect(parseOptionalBoundedIntegerParam('91', 7, 90)).toBe('');
    expect(parseOptionalBoundedIntegerParam('-1', 7, 90)).toBe('');
    expect(parseOptionalBoundedIntegerParam('7.5', 7, 90)).toBe('');
  });
});
