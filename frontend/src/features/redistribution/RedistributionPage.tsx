import { useSearchParams } from 'react-router';

import { Card, fieldClass } from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, QueryContent } from '../../components/common/QueryState';
import { medicineLabel } from '../../components/common/labels';
import { useRedistributionOptions } from '../../lib/api/decisions';
import { useFacilities, useMedicines } from '../../lib/api/inventory';
import { parseOptionalBoundedIntegerParam } from '../../lib/url-params';
import { CriticalShortcuts } from './CriticalShortcuts';
import { RedistributionResult } from './RedistributionResult';

export function RedistributionPage() {
  const [params, setParams] = useSearchParams();
  const facilityId = params.get('facility_id') ?? '';
  const medicineId = params.get('medicine_id') ?? '';
  const horizon = parseOptionalBoundedIntegerParam(params.get('horizon_days'), 7, 90);

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next, { replace: true });
  }

  const facilities = useFacilities({ page_size: 100 });
  const medicines = useMedicines({ page_size: 100 });
  const query = useRedistributionOptions({
    recipient_facility_id: facilityId,
    medicine_id: medicineId,
    horizon_days: horizon,
  });

  const pickShortage = (facility: string, medicine: string) =>
    update({ facility_id: facility, medicine_id: medicine });

  return (
    <div>
      <PageHeader
        title="Redistribution"
        description="Match facilities with shortages to eligible donor batches while protecting donor reserves. Donors are shown in the order ranked by the API."
      />
      <Card label="Redistribution">
        <form
          role="search"
          aria-label="Choose recipient"
          onSubmit={(event) => event.preventDefault()}
          className="flex flex-wrap items-end gap-3 border-b border-line bg-surface-subtle p-4"
        >
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Recipient facility
            <select
              value={facilityId}
              onChange={(event) => update({ facility_id: event.target.value })}
              className={fieldClass}
            >
              <option value="">Select a facility</option>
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
              onChange={(event) => update({ medicine_id: event.target.value })}
              className={fieldClass}
            >
              <option value="">Select a medicine</option>
              {medicines.data?.items.map((m) => (
                <option key={m.id} value={m.id}>
                  {medicineLabel(m)}
                </option>
              ))}
            </select>
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Horizon (days)
            <input
              type="number"
              min={7}
              max={180}
              value={horizon}
              placeholder="30"
              onChange={(event) => update({ horizon_days: event.target.value })}
              className={`${fieldClass} w-24`}
            />
          </label>
        </form>
        {facilityId && medicineId ? (
          <QueryContent
            query={query}
            loadingLabel="Loading redistribution options…"
            loadingVariant="panel"
            insetError
          >
            {(data) => (
              <RedistributionResult
                data={data}
                facilityId={facilityId}
                medicineId={medicineId}
                horizon={horizon}
              />
            )}
          </QueryContent>
        ) : (
          <>
            <EmptyState
              title="No recipient selected."
              hint="Choose a recipient facility and a medicine, or pick a critical shortage below."
            />
            <CriticalShortcuts onPick={pickShortage} />
          </>
        )}
      </Card>
    </div>
  );
}
