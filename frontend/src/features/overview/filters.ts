import type {
  ConsumptionTrend,
  RiskCounts,
  StockoutRiskLevel,
  StockoutRiskRow,
  TrendWindowDays,
} from '../../types/api';
import { STOCKOUT_RISK_LEVELS, TREND_WINDOWS } from '../../types/api';
import { parseOptionalIntegerParam } from '../../lib/url-params';

export const DEFAULT_WINDOW: TrendWindowDays = 30;

/** Overview filter state as stored in the URL (`region`, `facility_id`, `trend_medicine_id`, `window_days`). */
export interface OverviewFilterState {
  region: string;
  facilityId: string;
  trendMedicineId: string;
  windowDays: TrendWindowDays;
}

export function parseFilters(params: URLSearchParams): OverviewFilterState {
  const windowDays =
    parseOptionalIntegerParam(params.get('window_days'), TREND_WINDOWS) || DEFAULT_WINDOW;
  return {
    region: params.get('region') ?? '',
    facilityId: params.get('facility_id') ?? '',
    trendMedicineId: params.get('trend_medicine_id') ?? '',
    windowDays,
  };
}

/** Applies changes to a copy of the params; empty values (and the default window) are removed. */
export function applyFilterChanges(
  params: URLSearchParams,
  changes: Partial<Record<'region' | 'facility_id' | 'trend_medicine_id' | 'window_days', string>>,
): URLSearchParams {
  const next = new URLSearchParams(params);
  for (const [key, value] of Object.entries(changes)) {
    if (value && !(key === 'window_days' && value === String(DEFAULT_WINDOW))) next.set(key, value);
    else next.delete(key);
  }
  return next;
}

function withQuery(path: string, query: Record<string, string>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) if (value) search.set(key, value);
  const text = search.toString();
  return text ? `${path}?${text}` : path;
}

/**
 * KPI link targets. Only parameters the target page really reads are carried: Forecasts and
 * Expiry have no facility/region filter; Transfers, Anomalies and Procurement read `facility_id`.
 */
export const kpiLinks = {
  critical: () => '/forecasts?risk_level=critical',
  high: () => '/forecasts?risk_level=high',
  expiry: () => '/expiry',
  pending: (f: OverviewFilterState) =>
    withQuery('/transfers', { status: 'proposed', facility_id: f.facilityId }),
  approved: (f: OverviewFilterState) => withQuery('/transfers', { facility_id: f.facilityId }),
  inTransit: (f: OverviewFilterState) =>
    withQuery('/transfers', { status: 'dispatched_simulated', facility_id: f.facilityId }),
  anomalies: (f: OverviewFilterState) => withQuery('/anomalies', { facility_id: f.facilityId }),
  procurement: (f: OverviewFilterState) =>
    withQuery('/procurement', {
      recommendation_status: 'order_recommended',
      facility_id: f.facilityId,
    }),
};

/** Worst level that has at least one pair; null when nothing is assessed. */
export function overallStatus(counts: RiskCounts): StockoutRiskLevel | null {
  return STOCKOUT_RISK_LEVELS.find((level) => counts[level] > 0) ?? null;
}

function formatDays(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1);
}

/** Unknown cover is never rendered as 0 days. */
export function daysCoverText(row: StockoutRiskRow): string {
  if (row.days_of_cover === null) {
    return row.data_quality_status === 'insufficient' ? 'Insufficient data' : 'Unknown';
  }
  return `${formatDays(row.days_of_cover)} days`;
}

export interface TrendCoverage {
  daysWithMissing: number;
  daysWithoutData: number;
  totalDays: number;
  maxMissing: number;
}

/** Reporting coverage derived from the API points (no estimation). */
export function trendCoverage(trend: ConsumptionTrend): TrendCoverage {
  return {
    daysWithMissing: trend.points.filter((p) => p.facilities_missing > 0).length,
    daysWithoutData: trend.points.filter((p) => p.quantity === null).length,
    totalDays: trend.points.length,
    maxMissing: trend.points.reduce((max, p) => Math.max(max, p.facilities_missing), 0),
  };
}

/** A facility outside the selected region is not a valid scope, so it is dropped. */
export function scopeFilters(
  parsed: OverviewFilterState,
  facilities: readonly { id: string; region: string }[],
): OverviewFilterState {
  const valid =
    parsed.facilityId === '' ||
    facilities.length === 0 ||
    facilities.some(
      (f) => f.id === parsed.facilityId && (parsed.region === '' || f.region === parsed.region),
    );
  return valid ? parsed : { ...parsed, facilityId: '' };
}

/**
 * Trend is per medicine (never "All"): the explicit choice, else the top critical item's medicine,
 * else the first medicine. Empty until the summary has loaded.
 */
export function trendMedicineId(
  filters: OverviewFilterState,
  summary: { critical_items: readonly { medicine: { id: string } }[] } | undefined,
  medicines: readonly { id: string }[],
): string {
  if (filters.trendMedicineId) return filters.trendMedicineId;
  if (!summary) return '';
  return summary.critical_items[0]?.medicine.id ?? medicines[0]?.id ?? '';
}

/** One-line description of the current scope, e.g. for screen readers and the filter bar. */
export function scopeSummary(
  filters: OverviewFilterState,
  facilityName: string | undefined,
  asOf: string | undefined,
): string {
  const asOfText = asOf ? ` · as of ${asOf}` : '';
  return `Showing ${filters.region || 'all regions'} · ${facilityName ?? 'all facilities'} · last ${filters.windowDays} days${asOfText}`;
}
