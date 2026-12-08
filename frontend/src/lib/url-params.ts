function parseSafeInteger(value: string | null): number | null {
  if (value === null) return null;
  const normalized = value.trim();
  if (!/^-?\d+$/.test(normalized)) return null;
  const parsed = Number(normalized);
  return Number.isSafeInteger(parsed) ? parsed : null;
}

export function parseOptionalEnumParam<const T extends readonly string[]>(
  value: string | null,
  allowed: T,
): T[number] | '' {
  if (value === null) return '';
  return allowed.find((candidate) => candidate === value) ?? '';
}

export function parseEnumParam<const T extends readonly string[]>(
  value: string | null,
  allowed: T,
  fallback: T[number],
): T[number] {
  return parseOptionalEnumParam(value, allowed) || fallback;
}

export function parseBoundedIntegerParam(
  value: string | null,
  min: number,
  max: number,
  fallback: number,
): number {
  const parsed = parseSafeInteger(value);
  return parsed !== null && parsed >= min && parsed <= max ? parsed : fallback;
}

export function parseOptionalBoundedIntegerParam(
  value: string | null,
  min: number,
  max: number,
): number | '' {
  const parsed = parseSafeInteger(value);
  return parsed !== null && parsed >= min && parsed <= max ? parsed : '';
}

export function parseOptionalIntegerParam<const T extends number>(
  value: string | null,
  allowed: readonly T[],
): T | '' {
  const parsed = parseSafeInteger(value);
  return parsed === null ? '' : (allowed.find((candidate) => candidate === parsed) ?? '');
}
