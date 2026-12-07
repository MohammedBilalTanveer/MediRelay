/** Display formatting only — never business calculations (CLAUDE.md non-negotiables). */

const dateFormatter = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
});

const timeFormatter = new Intl.DateTimeFormat('en-GB', {
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
});

const integerFormatter = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 0 });

/** Formats an ISO date (`YYYY-MM-DD`) without timezone drift, e.g. "7 Dec 2026". */
export function formatDate(isoDate: string): string {
  const [year, month, day] = isoDate.split('-').map(Number);
  if (!year || !month || !day) return isoDate;
  return dateFormatter.format(new Date(Date.UTC(year, month - 1, day)));
}

export function formatTime(epochMs: number): string {
  return timeFormatter.format(new Date(epochMs));
}

export function formatQuantity(value: number): string {
  return integerFormatter.format(value);
}
