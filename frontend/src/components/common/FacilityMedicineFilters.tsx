import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { fieldClass } from './DataTable';
import { medicineLabel } from './labels';

/** Facility + medicine selects driven by the API lists (used by the analytics pages). */
export function FacilityMedicineFilters({
  facilityId,
  medicineId,
  onChange,
}: {
  facilityId: string;
  medicineId: string;
  onChange: (changes: { facility_id?: string; medicine_id?: string }) => void;
}) {
  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  return (
    <>
      <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
        Facility
        <select
          value={facilityId}
          onChange={(event) => onChange({ facility_id: event.target.value })}
          className={fieldClass}
        >
          <option value="">All facilities</option>
          {facilities.data?.items.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
        Medicine
        <select
          value={medicineId}
          onChange={(event) => onChange({ medicine_id: event.target.value })}
          className={fieldClass}
        >
          <option value="">All medicines</option>
          {medicines.data?.items.map((m) => (
            <option key={m.id} value={m.id}>
              {medicineLabel(m)}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}
