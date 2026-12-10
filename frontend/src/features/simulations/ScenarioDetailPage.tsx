import { ArrowLeft } from 'lucide-react';
import { Link, useParams } from 'react-router';

import { Callout } from '../../components/common/Callout';
import { Card, linkClass } from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { QueryContent } from '../../components/common/QueryState';
import { useSimulation } from '../../lib/api/simulations';
import { Comparison } from './ScenarioComparisonView';
import { EventList, RunFacts } from './ScenarioRunSummary';

export function ScenarioDetailPage() {
  const { scenarioId = '' } = useParams();
  const run = useSimulation(scenarioId);

  return (
    <div className="space-y-4">
      <Link to="/simulations" className={`${linkClass} inline-flex items-center gap-1 text-sm`}>
        <ArrowLeft aria-hidden="true" className="size-4" />
        Crisis Lab
      </Link>
      <QueryContent query={run} loadingLabel="Loading scenario…" loadingVariant="page">
        {(scenario) => (
          <>
            <PageHeader
              title={scenario.name}
              description="Scenario compared with the live baseline."
            />
            <Callout tone="warning" title={scenario.simulation_label}>
              This is a hypothetical scenario on an isolated snapshot. Live inventory, transfers and
              procurement are unchanged.
            </Callout>
            <Card label="Scenario">
              <div className="space-y-4 p-4">
                <RunFacts run={scenario} />
                <div>
                  <h2 className="mb-2 text-sm font-semibold">Events</h2>
                  <EventList events={scenario.events} />
                </div>
              </div>
            </Card>
            <Comparison id={scenarioId} />
          </>
        )}
      </QueryContent>
    </div>
  );
}
