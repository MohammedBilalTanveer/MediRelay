import { FlaskConical, Plus } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router';

import { Callout } from '../../components/common/Callout';
import { ActionError } from '../../components/common/ConfirmDialog';
import {
  Card,
  DataTable,
  fieldClass,
  linkClass,
  tdClass,
  thClass,
} from '../../components/common/DataTable';
import { PageHeader } from '../../components/common/PageHeader';
import { Pagination } from '../../components/common/Pagination';
import { EmptyState, QueryContent, UpdatingIndicator } from '../../components/common/QueryState';
import { StatusBadge } from '../../components/common/StatusBadge';
import { useRunSimulation, useSimulations } from '../../lib/api/simulations';
import { formatDate } from '../../lib/format';
import { parseBoundedIntegerParam } from '../../lib/url-params';
import { useUpdateParams } from '../../lib/useUpdateParams';
import { formatDateTime, useDemoActions } from '../../lib/workflow';
import { SIMULATION_LABEL, type CreatedSource } from '../../types/api';
import { EventEditor } from './EventEditor';
import { EVENT_LABEL, MAX_EVENTS, newDraft, toScenarioEvent, type EventDraft } from './events';

const NAME_MIN = 3;
const NAME_MAX = 120;

const SOURCE_LABEL: Record<CreatedSource, string> = {
  demo_ui: 'Demo UI',
  assistant_read_only: 'Assistant',
  seed: 'Seed',
};

function ScenarioBuilder() {
  const navigate = useNavigate();
  const demo = useDemoActions();
  const run = useRunSimulation();
  const [name, setName] = useState('');
  const [horizon, setHorizon] = useState('30');
  const [drafts, setDrafts] = useState<EventDraft[]>(() => [newDraft(1)]);
  const [nextKey, setNextKey] = useState(2);
  const [submitted, setSubmitted] = useState(false);

  const trimmed = name.trim();
  const nameError =
    trimmed.length < NAME_MIN || trimmed.length > NAME_MAX
      ? `Name must be ${NAME_MIN}–${NAME_MAX} characters.`
      : null;
  const horizonValue = /^\d+$/.test(horizon) ? Number(horizon) : NaN;
  const horizonError =
    Number.isInteger(horizonValue) && horizonValue >= 7 && horizonValue <= 90
      ? null
      : 'Horizon must be 7–90 days.';
  const results = drafts.map(toScenarioEvent);
  const events = results.flatMap((r) => (r.event ? [r.event] : []));
  const valid = !nameError && !horizonError && events.length === drafts.length;

  const update = (key: number, changes: Partial<EventDraft>) =>
    setDrafts((list) => list.map((d) => (d.key === key ? { ...d, ...changes } : d)));
  const resetScenario = () => {
    setName('');
    setHorizon('30');
    setDrafts([newDraft(nextKey)]);
    setNextKey((k) => k + 1);
    setSubmitted(false);
    run.reset();
  };
  const addEvent = () => {
    setDrafts((list) => [...list, newDraft(nextKey)]);
    setNextKey((k) => k + 1);
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setSubmitted(true);
    if (!valid || !demo.enabled) return;
    run.mutate(
      { name: trimmed, horizon_days: horizonValue, events },
      { onSuccess: (created) => navigate(`/simulations/${created.id}`) },
    );
  };

  return (
    <Card label="New scenario">
      <form onSubmit={submit} noValidate className="space-y-4 p-4" aria-label="New scenario">
        <div className="flex flex-wrap items-center gap-2">
          <FlaskConical aria-hidden="true" className="size-5 text-primary-ink" />
          <h2 className="text-base font-semibold">Build a scenario</h2>
          <span className="text-sm text-ink-muted">
            1–{MAX_EVENTS} events, evaluated together on an isolated snapshot.
          </span>
        </div>
        <div className="grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Scenario name
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={NAME_MAX}
              placeholder="e.g. Diarrhoea outbreak + DH02 route closure"
              aria-invalid={submitted && nameError ? true : undefined}
              className={fieldClass}
            />
            {submitted && nameError ? (
              <span role="alert" className="text-xs font-medium text-critical-ink">
                {nameError}
              </span>
            ) : null}
          </label>
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Horizon (days)
            <input
              type="number"
              inputMode="numeric"
              min={7}
              max={90}
              value={horizon}
              onChange={(e) => setHorizon(e.target.value)}
              aria-invalid={submitted && horizonError ? true : undefined}
              className={fieldClass}
            />
            {submitted && horizonError ? (
              <span role="alert" className="text-xs font-medium text-critical-ink">
                {horizonError}
              </span>
            ) : (
              <span className="text-xs font-normal text-ink-muted">7 to 90; default 30</span>
            )}
          </label>
        </div>

        <div className="space-y-3">
          {drafts.map((draft, index) => (
            <EventEditor
              key={draft.key}
              index={index}
              draft={draft}
              error={results[index]?.error ?? null}
              showError={submitted}
              onChange={(changes) => update(draft.key, changes)}
              onRemove={
                drafts.length > 1
                  ? () => setDrafts((list) => list.filter((d) => d.key !== draft.key))
                  : null
              }
            />
          ))}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={addEvent}
            disabled={drafts.length >= MAX_EVENTS}
            title={drafts.length >= MAX_EVENTS ? `At most ${MAX_EVENTS} events` : undefined}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-3 py-1.5 text-sm font-medium hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Plus aria-hidden="true" className="size-4" />
            Add event
          </button>
          <div className="flex flex-wrap items-center gap-3">
            {demo.reason ? <span className="text-sm text-ink-muted">{demo.reason}</span> : null}
            <button
              type="button"
              onClick={resetScenario}
              disabled={run.isPending}
              className="rounded-md border border-line bg-surface px-3 py-2 text-sm font-medium hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50"
            >
              Reset scenario
            </button>
            <button
              type="submit"
              disabled={!demo.enabled || run.isPending}
              className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-sidebar-active disabled:cursor-not-allowed disabled:opacity-50"
            >
              {run.isPending ? 'Running simulation…' : 'Run simulation'}
            </button>
          </div>
        </div>
        {submitted && !valid ? (
          <p role="alert" className="text-sm font-medium text-critical-ink">
            Fix the highlighted fields before running the simulation.
          </p>
        ) : null}
        <ActionError error={run.error} />
      </form>
    </Card>
  );
}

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
