import { Link } from 'react-router';

import { Callout } from '../../components/common/Callout';
import { Card, DataTable, linkClass, tdClass, thClass } from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useSimulations } from '../../lib/api/simulations';
import { formatDate } from '../../lib/format';
import { parseBoundedIntegerParam } from '../../lib/url-params';
import { useUpdateParams } from '../../lib/useUpdateParams';
import { formatDateTime } from '../../lib/workflow';
import { SIMULATION_LABEL, type CreatedSource } from '../../types/api';
import { EVENT_LABEL } from './events';
import { ScenarioBuilder } from './ScenarioBuilder';

const SOURCE_LABEL: Record<CreatedSource, string> = {
  demo_ui: 'Demo UI',
  assistant_read_only: 'Assistant',
  seed: 'Seed',
};

function ScenarioHistory() {
  const [params, updateParams] = useUpdateParams();
  const page = parseBoundedIntegerParam(params.get('page'), 1, Number.MAX_SAFE_INTEGER, 1);
  const query = useSimulations(page);

  return (
    <Card label="Scenario history">
      <div className="flex items-center justify-between gap-2 border-b border-line px-4 py-3">
        <h2 className="text-base font-semibold">Scenario history</h2>
        <UpdatingIndicator active={query.isFetching && !query.isPending} />
      </div>
      <QueryContent
        query={query}
        loadingLabel="Loading scenario history…"
        loadingVariant="table"
        isEmpty={(data) => data.items.length === 0}
        empty={
          <EmptyState
            title="No scenarios yet"
            hint="Build a scenario to compare it with the live baseline."
          />
        }
      >
        {(data) => (
          <>
            <DataTable caption="Scenario runs, newest first">
              <thead>
                <tr>
                  <th scope="col" className={thClass}>
                    Scenario
                  </th>
                  <th scope="col" className={thClass}>
                    Events
                  </th>
                  <th scope="col" className={thClass}>
                    As of
                  </th>
                  <th scope="col" className={thClass}>
                    Run at
                  </th>
                  <th scope="col" className={thClass}>
                    Source
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((row) => (
                  <tr key={row.id}>
                    <td className={tdClass}>
                      <Link to={`/simulations/${row.id}`} className={linkClass}>
                        {row.name}
                      </Link>
                    </td>
                    <td className={tdClass}>
                      <ul className="flex flex-wrap gap-1">
                        {row.event_types.map((type, i) => (
                          <li key={`${type}-${i}`}>
                            <StatusBadge tone="neutral" label={EVENT_LABEL[type]} />
                          </li>
                        ))}
                      </ul>
                    </td>
                    <td className={`${tdClass} tabular`}>{formatDate(row.as_of)}</td>
                    <td className={`${tdClass} tabular`}>{formatDateTime(row.created_at)}</td>
                    <td className={tdClass}>{SOURCE_LABEL[row.created_source]}</td>
                  </tr>
                ))}
              </tbody>
            </DataTable>
            <Pagination
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              onPageChange={(next) => updateParams({ page: String(next) })}
            />
          </>
        )}
      </QueryContent>
    </Card>
  );
}

export function CrisisLabPage() {
  return (
    <div className="space-y-4">
      <PageHeader
        title="Crisis Simulation Lab"
        description="Test how supply disruptions affect medicine availability and compare response strategies."
      />
      <Callout tone="warning" title={SIMULATION_LABEL}>
        Scenarios run on an isolated snapshot of the synthetic network. They never change live
        stock, transfers or procurement. Any follow-up proposal is revalidated against live data.
      </Callout>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-4 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] xl:items-start">
        <ScenarioBuilder />
        <ScenarioHistory />
      </div>
    </div>
  );
}
