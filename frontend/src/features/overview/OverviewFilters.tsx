import type { ReactNode } from 'react';

import { fieldClass } from '../../components/common/DataTable';
import type { FacilitySummary, Medicine, TrendWindowDays } from '../../types/api';
import { TREND_WINDOWS } from '../../types/api';
import { medicineLabel } from '../../components/common/labels';
import type { OverviewFilterState } from './filters';

export interface FilterChanges {
  region?: string;
  facility_id?: string;
  trend_medicine_id?: string;
  window_days?: string;
}

function Field({ label, id, children }: { label: string; id: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-[0.8125rem] font-medium text-ink-muted">
        {label}
      </label>
      {children}
    </div>
  );
}

export function OverviewFilters({
  filters,
  effectiveMedicineId,
  facilities,
  medicines,
  onChange,
  onReset,
  summary,
}: {
  filters: OverviewFilterState;
  effectiveMedicineId: string;
  facilities: FacilitySummary[];
  medicines: Medicine[];
  onChange: (changes: FilterChanges) => void;
  onReset: () => void;
  summary: string;
}) {
  const regions = [...new Set(facilities.map((f) => f.region))].sort();
  const facilityOptions = filters.region
    ? facilities.filter((f) => f.region === filters.region)
    : facilities;
  const selectClass = `${fieldClass} w-full min-w-0`;
  const windowValue: TrendWindowDays = filters.windowDays;
  return (
    <section aria-label="Overview filters" className="mb-5 space-y-2">
      <form
        onSubmit={(event) => event.preventDefault()}
        className="grid grid-cols-1 items-end gap-x-4 gap-y-3 rounded-[var(--radius-card)] border border-line bg-surface-subtle px-4 py-3.5 min-[480px]:grid-cols-2 lg:grid-cols-[repeat(4,minmax(0,1fr))_auto]"
      >
        <Field label="Region" id="ov-region">
          <select
            id="ov-region"
            className={selectClass}
            value={filters.region}
            onChange={(e) => onChange({ region: e.target.value, facility_id: '' })}
          >
            <option value="">All regions</option>
            {regions.map((region) => (
              <option key={region} value={region}>
                {region}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Facility" id="ov-facility">
          <select
            id="ov-facility"
            className={selectClass}
            value={filters.facilityId}
            onChange={(e) => onChange({ facility_id: e.target.value })}
          >
            <option value="">All facilities</option>
            {facilityOptions.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Trend medicine" id="ov-medicine">
          <select
            id="ov-medicine"
            className={selectClass}
            value={effectiveMedicineId}
            onChange={(e) => onChange({ trend_medicine_id: e.target.value })}
          >
            {effectiveMedicineId === '' ? <option value="">Loading…</option> : null}
            {medicines.map((m) => (
              <option key={m.id} value={m.id}>
                {medicineLabel(m)}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Time period" id="ov-window">
          <select
            id="ov-window"
            className={selectClass}
            value={windowValue}
            onChange={(e) => onChange({ window_days: e.target.value })}
          >
            {TREND_WINDOWS.map((w) => (
              <option key={w} value={w}>
                {w} days
              </option>
            ))}
          </select>
        </Field>
        <button
          type="button"
          onClick={onReset}
          className="rounded-md border border-line-strong bg-white px-3 py-1.5 text-sm font-medium text-ink shadow-[inset_0_1px_1px_rgb(23_43_58/0.04)] hover:bg-surface-muted"
        >
          Reset filters
        </button>
      </form>
      <p className="text-xs text-ink-muted" data-testid="scope-summary">
        {summary}
      </p>
    </section>
  );
}
