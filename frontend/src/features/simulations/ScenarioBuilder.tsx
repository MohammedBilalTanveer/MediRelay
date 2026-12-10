import { FlaskConical, Plus } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router';

import { ActionError } from '../../components/common/ConfirmDialog';
import { Card, fieldClass } from '../../components/common/DataTable';
import { useRunSimulation } from '../../lib/api/simulations';
import { useDemoActions } from '../../lib/workflow';
import { EventEditor } from './EventEditor';
import {
  checkScenario,
  HORIZON_MAX,
  HORIZON_MIN,
  MAX_EVENTS,
  NAME_MAX,
  newDraft,
  type EventDraft,
} from './events';

const labelClass = 'flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium';

function FieldError({ message }: { message: string }) {
  return (
    <span role="alert" className="text-xs font-medium text-critical-ink">
      {message}
    </span>
  );
}

function ScenarioFields({
  name,
  horizon,
  nameError,
  horizonError,
  onName,
  onHorizon,
}: {
  name: string;
  horizon: string;
  nameError: string | null;
  horizonError: string | null;
  onName: (value: string) => void;
  onHorizon: (value: string) => void;
}) {
  return (
    <div className="grid gap-3 sm:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
      <label className={labelClass}>
        Scenario name
        <input
          value={name}
          onChange={(e) => onName(e.target.value)}
          maxLength={NAME_MAX}
          placeholder="e.g. Diarrhoea outbreak + DH02 route closure"
          aria-invalid={nameError ? true : undefined}
          className={fieldClass}
        />
        {nameError ? <FieldError message={nameError} /> : null}
      </label>
      <label className={labelClass}>
        Horizon (days)
        <input
          type="number"
          inputMode="numeric"
          min={HORIZON_MIN}
          max={HORIZON_MAX}
          value={horizon}
          onChange={(e) => onHorizon(e.target.value)}
          aria-invalid={horizonError ? true : undefined}
          className={fieldClass}
        />
        {horizonError ? (
          <FieldError message={horizonError} />
        ) : (
          <span className="text-xs font-normal text-ink-muted">
            {HORIZON_MIN} to {HORIZON_MAX}; default 30
          </span>
        )}
      </label>
    </div>
  );
}

function ScenarioActions({
  canAdd,
  onAdd,
  onReset,
  running,
  demoEnabled,
  demoReason,
}: {
  canAdd: boolean;
  onAdd: () => void;
  onReset: () => void;
  running: boolean;
  demoEnabled: boolean;
  demoReason: string | null;
}) {
  const secondary =
    'rounded-md border border-line bg-surface text-sm font-medium hover:bg-surface-muted disabled:cursor-not-allowed disabled:opacity-50';
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <button
        type="button"
        onClick={onAdd}
        disabled={!canAdd}
        title={canAdd ? undefined : `At most ${MAX_EVENTS} events`}
        className={`inline-flex items-center gap-1.5 px-3 py-1.5 ${secondary}`}
      >
        <Plus aria-hidden="true" className="size-4" />
        Add event
      </button>
      <div className="flex flex-wrap items-center gap-3">
        {demoReason ? <span className="text-sm text-ink-muted">{demoReason}</span> : null}
        <button
          type="button"
          onClick={onReset}
          disabled={running}
          className={`px-3 py-2 ${secondary}`}
        >
          Reset scenario
        </button>
        <button
          type="submit"
          disabled={!demoEnabled || running}
          className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-sidebar-active disabled:cursor-not-allowed disabled:opacity-50"
        >
          {running ? 'Running simulation…' : 'Run simulation'}
        </button>
      </div>
    </div>
  );
}

/** Builds and runs a 1–5 event scenario; errors show only after the first submit attempt. */
export function ScenarioBuilder() {
  const navigate = useNavigate();
  const demo = useDemoActions();
  const run = useRunSimulation();
  const [name, setName] = useState('');
  const [horizon, setHorizon] = useState('30');
  const [drafts, setDrafts] = useState<EventDraft[]>(() => [newDraft(1)]);
  const [nextKey, setNextKey] = useState(2);
  const [submitted, setSubmitted] = useState(false);
  const check = checkScenario(name, horizon, drafts);

  const update = (key: number, changes: Partial<EventDraft>) =>
    setDrafts((list) => list.map((d) => (d.key === key ? { ...d, ...changes } : d)));
  const remove = (key: number) => setDrafts((list) => list.filter((d) => d.key !== key));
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
    if (!check.valid || !demo.enabled) return;
    run.mutate(
      { name: check.name, horizon_days: check.horizonDays, events: check.events },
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
        <ScenarioFields
          name={name}
          horizon={horizon}
          nameError={submitted ? check.nameError : null}
          horizonError={submitted ? check.horizonError : null}
          onName={setName}
          onHorizon={setHorizon}
        />

        <div className="space-y-3">
          {drafts.map((draft, index) => (
            <EventEditor
              key={draft.key}
              index={index}
              draft={draft}
              error={check.results[index]?.error ?? null}
              showError={submitted}
              onChange={(changes) => update(draft.key, changes)}
              onRemove={drafts.length > 1 ? () => remove(draft.key) : null}
            />
          ))}
        </div>

        <ScenarioActions
          canAdd={drafts.length < MAX_EVENTS}
          onAdd={addEvent}
          onReset={resetScenario}
          running={run.isPending}
          demoEnabled={demo.enabled}
          demoReason={demo.reason}
        />
        {submitted && !check.valid ? (
          <p role="alert" className="text-sm font-medium text-critical-ink">
            Fix the highlighted fields before running the simulation.
          </p>
        ) : null}
        <ActionError error={run.error} />
      </form>
    </Card>
  );
}
