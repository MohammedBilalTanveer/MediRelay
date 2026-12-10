import { fieldClass } from '../../components/common/DataTable';
import { UpdatingIndicator } from '../../components/common/QueryState';
import { labelize, medicineLabel } from '../../components/common/labels';
import type { FacilitySummary as Facility, Medicine } from '../../types/api';
import { PROCUREMENT_RECOMMENDATION_STATUSES } from '../../types/api';
import { secondaryButton } from './procurementStyles';

export interface RecommendationFilterValues {
  facilityId: string;
  medicineId: string;
  status: string;
  supplier: string;
  region: string;
  search: string;
}

const CLEARED = {
  facility_id: '',
  medicine_id: '',
  recommendation_status: '',
  supplier: '',
  region: '',
  search: '',
};

const fieldWrap = 'flex min-w-0 flex-col gap-1 text-sm font-medium';

export function RecommendationFilters({
  values: { facilityId, medicineId, status, supplier, region, search },
  facilities,
  medicines,
  update,
  updating,
}: {
  values: RecommendationFilterValues;
  facilities: readonly Facility[];
  medicines: readonly Medicine[];
  update: (changes: Record<string, string>) => void;
  updating: boolean;
}) {
  const regions = [...new Set(facilities.map((facility) => facility.region))].sort((a, b) =>
    a.localeCompare(b),
  );
  const filtersActive = Boolean(facilityId || medicineId || status || supplier || region || search);
  return (
    <form
      role="search"
      aria-label="Filter recommendations"
      onSubmit={(event) => event.preventDefault()}
      className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] items-end gap-3 border-b border-line bg-surface-subtle p-4"
    >
      <label className={fieldWrap}>
        Facility
        <select
          value={facilityId}
          onChange={(event) => update({ facility_id: event.target.value })}
          className={fieldClass}
        >
          <option value="">All facilities</option>
          {facilities.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </select>
      </label>
      <label className={fieldWrap}>
        Medicine
        <select
          value={medicineId}
          onChange={(event) => update({ medicine_id: event.target.value })}
          className={fieldClass}
        >
          <option value="">All medicines</option>
          {medicines.map((m) => (
            <option key={m.id} value={m.id}>
              {medicineLabel(m)}
            </option>
          ))}
        </select>
      </label>
      <label className={fieldWrap}>
        Recommendation status
        <select
          value={status}
          onChange={(event) => update({ recommendation_status: event.target.value })}
          className={fieldClass}
        >
          <option value="">Any status</option>
          {PROCUREMENT_RECOMMENDATION_STATUSES.map((value) => (
            <option key={value} value={value}>
              {labelize(value)}
            </option>
          ))}
        </select>
      </label>
      <label className={fieldWrap}>
        Supplier
        <input
          type="search"
          value={supplier}
          onChange={(event) => update({ supplier: event.target.value })}
          placeholder="Name or code"
          className={fieldClass}
        />
      </label>
      <label className={fieldWrap}>
        Region
        <select
          value={region}
          onChange={(event) => update({ region: event.target.value })}
          className={fieldClass}
        >
          <option value="">All regions</option>
          {regions.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
      </label>
      <label className={fieldWrap}>
        Search recommendations
        <input
          type="search"
          value={search}
          onChange={(event) => update({ search: event.target.value })}
          placeholder="Facility, medicine or supplier"
          className={fieldClass}
        />
      </label>
      <div className="flex items-center gap-3">
        <button
          type="button"
          disabled={!filtersActive}
          onClick={() => update(CLEARED)}
          className={secondaryButton}
        >
          Reset filters
        </button>
        <UpdatingIndicator active={updating} />
      </div>
    </form>
  );
}
