import { Link, useParams } from 'react-router';

import {
  Card,
  DataTable,
  linkClass,
  tdClass,
  tdNumClass,
  thClass,
  thNumClass,
} from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, ErrorState, LoadingState } from '../../components/common/QueryState';
import { labelize } from '../../components/common/labels';
import { RiskBadge } from '../../components/common/RiskBadge';
import { StatusBadge } from '../../components/common/StatusBadge';
import type { ApiError } from '../../lib/api/client';
import { useFacility, useFacilityInventorySummary } from '../../lib/api/inventory';
import { formatDate, formatQuantity } from '../../lib/format';
import type { AnalyticsMeta } from '../../types/api';

function facilityErrorMessage(error: ApiError): string | undefined {
  if (error.status === 404) return 'This facility could not be found.';
  return undefined;
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-ink-muted">{label}</dt>
      <dd className="mt-0.5 text-sm font-medium">{children}</dd>
    </div>
  );
}

function CalculationNotes({ meta }: { meta: AnalyticsMeta }) {
  return (
    <details className="border-t border-line px-4 py-3 text-sm">
      <summary className="cursor-pointer font-medium text-primary-ink">
        How this was calculated
      </summary>
      <dl className="mt-3 space-y-3">
        <div>
          <dt className="font-medium">As of</dt>
          <dd className="text-ink-muted">{formatDate(meta.as_of)}</dd>
        </div>
        <div>
          <dt className="font-medium">Algorithm version</dt>
          <dd className="text-ink-muted">{meta.algorithm_version}</dd>
        </div>
        <div>
          <dt className="font-medium">Limitations</dt>
          <dd>
            {meta.limitations.length === 0 ? (
              <span className="text-ink-muted">None reported.</span>
            ) : (
              <ul className="list-disc pl-5 text-ink-muted">
                {meta.limitations.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            )}
          </dd>
        </div>
        <div>
          <dt className="font-medium">Warnings</dt>
          <dd>
            {meta.warnings.length === 0 ? (
              <span className="text-ink-muted">None.</span>
            ) : (
              <ul className="list-disc pl-5 text-ink-muted">
                {meta.warnings.map((warning) => (
                  <li key={`${warning.code}-${warning.message}`}>
                    <span className="font-medium">{warning.code}</span>: {warning.message}
                  </li>
                ))}
              </ul>
            )}
          </dd>
        </div>
      </dl>
    </details>
  );
}

export function FacilityDetailPage() {
  const { facilityId = '' } = useParams();
  const facility = useFacility(facilityId);
  const summary = useFacilityInventorySummary(facilityId);

  if (facility.isPending) return <LoadingState label="Loading facility…" />;
  if (facility.isError) {
    return (
      <div>
        <PageHeader title="Facility" />
        <ErrorState
          error={facility.error}
          onRetry={() => void facility.refetch()}
          messageFor={facilityErrorMessage}
        />
        <p className="mt-4 text-sm">
          <Link to="/facilities" className={linkClass}>
            Back to facilities
          </Link>
        </p>
      </div>
    );
  }

  const f = facility.data;
  return (
    <div className="space-y-5">
      <p className="text-sm">
        <Link to="/facilities" className={linkClass}>
          Facilities
        </Link>
        <span aria-hidden="true" className="text-ink-muted">
          {' / '}
        </span>
        <span className="text-ink-muted">{f.code}</span>
      </p>
      <PageHeader title={f.name} description={`${f.code} · ${labelize(f.facility_type)}`} />

      <Card label="Facility facts">
        <dl className="grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 lg:grid-cols-4">
          <Fact label="Status">
            <StatusBadge
              tone={f.status === 'active' ? 'success' : 'neutral'}
              label={labelize(f.status)}
            />
          </Fact>
          <Fact label="Region">{f.region}</Fact>
          <Fact label="Priority tier">
            <span className="tabular">{f.priority_tier}</span>
          </Fact>
          <Fact label="Cold-chain storage">{f.has_cold_chain_storage ? 'Yes' : 'No'}</Fact>
          <Fact label="Open transfers in">
            <span className="tabular">{formatQuantity(f.open_transfers_in)}</span>
          </Fact>
          <Fact label="Open transfers out">
            <span className="tabular">{formatQuantity(f.open_transfers_out)}</span>
          </Fact>
          <Fact label="Batches">
            <span className="tabular">{formatQuantity(f.batch_count)}</span>
          </Fact>
          <Fact label="Location">
            <span className="tabular">
              {f.latitude}, {f.longitude}
            </span>{' '}
            <span className="text-xs font-normal text-ink-muted">(synthetic)</span>
          </Fact>
        </dl>
      </Card>

      <Card label="Inventory by medicine">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
          <h2 className="text-base font-semibold">Inventory by medicine</h2>
          <p className="text-xs text-ink-muted">
            Quantities are in each medicine&apos;s own base unit and are never added across
            medicines.
          </p>
        </div>
        {summary.isPending ? (
          <LoadingState label="Loading inventory summary…" />
        ) : summary.isError ? (
          <div className="p-4">
            <ErrorState
              error={summary.error}
              onRetry={() => void summary.refetch()}
              messageFor={facilityErrorMessage}
            />
          </div>
        ) : summary.data.items.length === 0 ? (
          <EmptyState title="No inventory is recorded for this facility." />
        ) : (
          <>
            <DataTable caption={`Inventory summary by medicine for ${summary.data.facility.name}`}>
              <thead>
                <tr>
                  <th scope="col" className={thClass}>
                    Medicine
                  </th>
                  <th scope="col" className={thNumClass}>
                    On hand
                  </th>
                  <th scope="col" className={thNumClass}>
                    Usable
                  </th>
                  <th scope="col" className={thNumClass}>
                    Reserved
                  </th>
                  <th scope="col" className={thNumClass}>
                    Usable available
                  </th>
                  <th scope="col" className={thNumClass}>
                    Blocked
                  </th>
                  <th scope="col" className={thNumClass}>
                    Expired
                  </th>
                  <th scope="col" className={thNumClass}>
                    Batches
                  </th>
                  <th scope="col" className={thClass}>
                    Nearest expiry
                  </th>
                  <th scope="col" className={thNumClass}>
                    Days of cover
                  </th>
                  <th scope="col" className={thClass}>
                    Risk level
                  </th>
                </tr>
              </thead>
              <tbody>
                {summary.data.items.map((item) => (
                  <tr key={item.medicine.id}>
                    <th scope="row" className={`${tdClass} text-left font-medium`}>
                      <Link
                        to={`/inventory?facility_id=${encodeURIComponent(f.id)}&medicine_id=${encodeURIComponent(item.medicine.id)}`}
                        className={linkClass}
                      >
                        {item.medicine.name}
                      </Link>
                      <span className="block text-xs font-normal text-ink-muted">
                        {item.medicine.strength} · {item.medicine.dosage_form} ·{' '}
                        {item.medicine.base_unit}
                      </span>
                    </th>
                    <td className={tdNumClass}>{formatQuantity(item.on_hand_total)}</td>
                    <td className={tdNumClass}>{formatQuantity(item.usable_quantity)}</td>
                    <td className={tdNumClass}>{formatQuantity(item.reserved_quantity)}</td>
                    <td className={tdNumClass}>{formatQuantity(item.usable_available_quantity)}</td>
                    <td className={tdNumClass}>{formatQuantity(item.blocked_quantity)}</td>
                    <td className={tdNumClass}>{formatQuantity(item.expired_quantity)}</td>
                    <td className={tdNumClass}>{formatQuantity(item.batch_count)}</td>
                    <td className={`${tdClass} whitespace-nowrap`}>
                      {item.nearest_expiry ? formatDate(item.nearest_expiry) : '—'}
                    </td>
                    <td className={tdNumClass}>
                      {item.days_of_cover === null ? (
                        <>
                          <span aria-hidden="true">—</span>
                          <span className="sr-only">not calculable</span>
                        </>
                      ) : (
                        item.days_of_cover
                      )}
                    </td>
                    <td className={tdClass}>
                      <RiskBadge level={item.risk_level} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
            <CalculationNotes meta={summary.data.meta} />
          </>
        )}
      </Card>
    </div>
  );
}
