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
import { reasonText } from '../../components/common/reasonCodes';
import { useRecipientOptions } from '../../lib/api/decisions';
import { formatDate, formatQuantity } from '../../lib/format';
import { CandidateBadges } from './RedistributionPage';
import { medicineLabel } from '../../components/common/labels';

export function RecipientOptionsPage() {
  const { batchId = '' } = useParams();
  const query = useRecipientOptions({ batch_id: batchId });

  if (query.isPending) return <LoadingState label="Loading recipient options…" />;
  if (query.isError) {
    return (
      <div>
        <PageHeader title="Who can use this batch?" />
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </div>
    );
  }
  const { batch, candidates, meta } = query.data;
  const unit = batch.medicine.base_unit;

  return (
    <div className="space-y-5">
      <p className="text-sm">
        <Link to="/expiry" className={linkClass}>
          ← Expiry risk
        </Link>
      </p>
      <PageHeader
        title="Who can use this batch?"
        description={`As of ${formatDate(meta.as_of)} · algorithm ${meta.algorithm_version}`}
      />
      <Card label="Batch summary">
        <h2 className="px-4 pt-4 text-base font-semibold">Batch</h2>
        <dl className="grid grid-cols-2 gap-4 p-4 md:grid-cols-5">
          {[
            ['Batch', batch.batch_number],
            ['Medicine', `${medicineLabel(batch.medicine)}`],
            ['Held at', batch.facility.name],
            ['Expires on', `${formatDate(batch.expires_on)} (${batch.days_to_expiry} days)`],
            ['Available', `${formatQuantity(batch.available_quantity)} ${unit}`],
          ].map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
                {label}
              </dt>
              <dd className="tabular mt-0.5 text-sm">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>
      <Card label="Recipient candidates">
        <h2 className="px-4 pt-4 text-base font-semibold">Recipient candidates</h2>
        {candidates.length === 0 ? (
          <EmptyState title="No recipient candidates were returned." />
        ) : (
          <DataTable caption="Facilities that could use this batch, in API order">
            <thead>
              <tr>
                <th scope="col" className={thClass}>
                  Recipient
                </th>
                <th scope="col" className={thClass}>
                  Assessment
                </th>
                <th scope="col" className={thNumClass}>
                  Transfer quantity
                </th>
                <th scope="col" className={thClass}>
                  Estimated arrival
                </th>
                <th scope="col" className={thNumClass}>
                  Absorbable units
                </th>
                <th scope="col" className={thNumClass}>
                  Recipient gap
                </th>
                <th scope="col" className={thClass}>
                  Reasons
                </th>
              </tr>
            </thead>
            <tbody>
              {candidates.map((c) => (
                <tr key={c.recipient.id}>
                  <td className={tdClass}>{c.recipient.name}</td>
                  <td className={tdClass}>
                    <CandidateBadges status={c.status} isPreventive={c.is_preventive} />
                  </td>
                  <td className={tdNumClass}>{formatQuantity(c.transfer_quantity)}</td>
                  <td className={tdClass}>
                    {c.estimated_arrival_date ? formatDate(c.estimated_arrival_date) : '—'}
                  </td>
                  <td className={tdNumClass}>{formatQuantity(c.absorbable_units)}</td>
                  <td className={tdNumClass}>{formatQuantity(c.recipient_gap)}</td>
                  <td className={tdClass}>
                    {c.reason_codes.length === 0 ? (
                      '—'
                    ) : (
                      <ul className="list-disc pl-4 text-sm">
                        {c.reason_codes.map((code) => (
                          <li key={code}>{reasonText(code)}</li>
                        ))}
                      </ul>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </Card>
    </div>
  );
}
