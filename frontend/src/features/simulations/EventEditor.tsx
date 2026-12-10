import { useQuery } from '@tanstack/react-query';
import { Trash2 } from 'lucide-react';
import { cloneElement, useId, useMemo, type ReactElement } from 'react';

import { fieldClass } from '../../components/common/DataTable';
import { analyticsKeys, fetchStockoutDetail } from '../../lib/api/analytics';
import {
  fetchBatches,
  inventoryKeys,
  useFacilities,
  useMedicines,
  type InventoryListParams,
} from '../../lib/api/inventory';
import { formatDate, formatQuantity } from '../../lib/format';
import { SCENARIO_EVENT_TYPES, type ScenarioEventType } from '../../types/api';
import { useNetworkOverview } from '../digital-twin/api';
import { EVENT_HINT, EVENT_LABEL, type EventDraft } from './events';
import { medicineLabel } from '../../components/common/labels';

const OPEN_SHIPMENT = new Set(['planned', 'confirmed', 'delayed']);

interface Props {
  index: number;
  draft: EventDraft;
  error: string | null;
  showError: boolean;
  onChange: (changes: Partial<EventDraft>) => void;
  onRemove: (() => void) | null;
}

/**
 * Labelled control with an optional hint. The hint is the control's description, not part of its
 * name, so a screen reader announces "Batch, combo box" and then the (changing) hint.
 */
function Field({
  label,
  children,
  hint,
}: {
  label: string;
  children: ReactElement<{ 'aria-describedby'?: string }>;
  hint?: string;
}) {
  const hintId = useId();
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label className="flex min-w-0 flex-col gap-1 text-sm font-medium">
        {label}
        {hint ? cloneElement(children, { 'aria-describedby': hintId }) : children}
      </label>
      {hint ? (
        <span id={hintId} className="text-xs text-ink-muted">
          {hint}
        </span>
      ) : null}
    </div>
  );
}

function FacilitySelect({
  value,
  onChange,
  activeOnly = false,
}: {
  value: string;
  onChange: (id: string) => void;
  activeOnly?: boolean;
}) {
  const facilities = useFacilities({ page_size: 100 });
  return (
    <Field label="Facility">
      <select value={value} onChange={(e) => onChange(e.target.value)} className={fieldClass}>
        <option value="">Choose a facility…</option>
        {facilities.data?.items.map((f) => (
          <option key={f.id} value={f.id} disabled={activeOnly && f.status !== 'active'}>
            {f.name} ({f.code}){f.status !== 'active' ? ' — not active' : ''}
          </option>
        ))}
      </select>
    </Field>
  );
}

function MedicineSelect({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const medicines = useMedicines({ page_size: 100 });
  return (
    <Field label="Medicine">
      <select value={value} onChange={(e) => onChange(e.target.value)} className={fieldClass}>
        <option value="">Choose a medicine…</option>
        {medicines.data?.items.map((m) => (
          <option key={m.id} value={m.id}>
            {medicineLabel(m)}
          </option>
        ))}
      </select>
    </Field>
  );
}

function ShipmentSelect({ draft, onChange }: Pick<Props, 'draft' | 'onChange'>) {
  const ready = Boolean(draft.facility_id && draft.medicine_id);
  const detail = useQuery({
    queryKey: analyticsKeys.stockoutDetail(draft.facility_id, draft.medicine_id, ''),
    queryFn: () => fetchStockoutDetail(draft.facility_id, draft.medicine_id),
    enabled: ready,
  });
  const shipments = (ready ? (detail.data?.inbound ?? []) : []).filter(
    (item) => item.source_type === 'supplier_shipment' && OPEN_SHIPMENT.has(item.status),
  );
  let hint: string | undefined;
  if (!ready) hint = 'Choose the receiving facility and medicine first.';
  else if (detail.isPending) hint = 'Loading open shipments…';
  else if (detail.isError) hint = 'Open shipments could not be loaded.';
  else if (shipments.length === 0)
    hint = 'No open supplier shipment for this facility and medicine.';
  return (
    <Field label="Open supplier shipment" hint={hint}>
      <select
        value={draft.shipment_id}
        onChange={(e) => onChange({ shipment_id: e.target.value })}
        disabled={shipments.length === 0}
        className={fieldClass}
      >
        <option value="">Choose a shipment…</option>
        {shipments.map((s) => (
          <option key={s.source_id} value={s.source_id}>
            {s.reference_code} · {formatQuantity(s.quantity)} units · due{' '}
            {formatDate(s.expected_arrival_date)} · {s.status}
          </option>
        ))}
      </select>
    </Field>
  );
}

function BatchSelect({ draft, onChange }: Pick<Props, 'draft' | 'onChange'>) {
  const ready = Boolean(draft.facility_id && draft.medicine_id);
  const params: InventoryListParams = {
    facility_id: draft.facility_id,
    medicine_id: draft.medicine_id,
    sort: 'expires_on',
    page_size: 50,
  };
  const batches = useQuery({
    queryKey: inventoryKeys.batches(params),
    queryFn: () => fetchBatches(params),
    enabled: ready,
  });
  const items = ready ? (batches.data?.items ?? []).filter((b) => b.status !== 'recalled') : [];
  let hint: string | undefined;
  if (!ready) hint = 'Choose the facility and medicine first.';
  else if (batches.isPending) hint = 'Loading batches…';
  else if (batches.isError) hint = 'Batches could not be loaded.';
  else if (items.length === 0) hint = 'No batch that can be recalled here.';
  return (
    <Field label="Batch" hint={hint}>
      <select
        value={draft.batch_id}
        onChange={(e) => onChange({ batch_id: e.target.value })}
        disabled={items.length === 0}
        className={fieldClass}
      >
        <option value="">Choose a batch…</option>
        {items.map((b) => (
          <option key={b.id} value={b.id}>
            {b.batch_number} · {formatQuantity(b.on_hand_quantity)} on hand · expires{' '}
            {formatDate(b.expires_on)} · {b.status}
          </option>
        ))}
      </select>
    </Field>
  );
}

function RouteSelect({ draft, onChange }: Pick<Props, 'draft' | 'onChange'>) {
  const network = useNetworkOverview();
  const options = useMemo(() => {
    const data = network.data;
    if (!data) return [];
    const code = new Map(data.nodes.map((n) => [n.facility.id, n.facility.code]));
    return data.edges
      .map((e) => ({
        id: e.route_id,
        label: `${code.get(e.from_facility_id) ?? '?'} → ${code.get(e.to_facility_id) ?? '?'} · ${e.transit_days} d transit${e.status === 'unavailable' ? ' · already unavailable' : ''}`,
        unavailable: e.status === 'unavailable',
      }))
      .sort((a, b) => a.label.localeCompare(b.label));
  }, [network.data]);
  return (
    <Field
      label="Route (from → to)"
      hint={network.isError ? 'Routes could not be loaded.' : undefined}
    >
      <select
        value={draft.route_id}
        onChange={(e) => onChange({ route_id: e.target.value })}
        className={fieldClass}
      >
        <option value="">Choose a route…</option>
        {options.map((o) => (
          <option key={o.id} value={o.id} disabled={o.unavailable}>
            {o.label}
          </option>
        ))}
      </select>
    </Field>
  );
}

/** The inputs one event type needs; facility and medicine changes clear dependent picks. */
function EventFields({ draft, onChange }: Pick<Props, 'draft' | 'onChange'>) {
  const pairFields = (
    <>
      <FacilitySelect
        value={draft.facility_id}
        onChange={(id) => onChange({ facility_id: id, shipment_id: '', batch_id: '' })}
      />
      <MedicineSelect
        value={draft.medicine_id}
        onChange={(id) => onChange({ medicine_id: id, shipment_id: '', batch_id: '' })}
      />
    </>
  );

  return (
    <>
      {draft.type === 'demand_surge' ? (
        <>
          {pairFields}
          <Field label="Demand multiplier (×)" hint="1.1 to 5.0">
            <input
              type="number"
              inputMode="decimal"
              min={1.1}
              max={5}
              step={0.1}
              value={draft.multiplier}
              onChange={(e) => onChange({ multiplier: e.target.value })}
              className={fieldClass}
            />
          </Field>
        </>
      ) : null}
      {draft.type === 'supplier_delay' ? (
        <>
          {pairFields}
          <ShipmentSelect draft={draft} onChange={onChange} />
          <Field label="Delay (days)" hint="1 to 90">
            <input
              type="number"
              inputMode="numeric"
              min={1}
              max={90}
              step={1}
              value={draft.delay_days}
              onChange={(e) => onChange({ delay_days: e.target.value })}
              className={fieldClass}
            />
          </Field>
        </>
      ) : null}
      {draft.type === 'facility_outage' ? (
        <FacilitySelect
          value={draft.facility_id}
          activeOnly
          onChange={(id) => onChange({ facility_id: id })}
        />
      ) : null}
      {draft.type === 'batch_recall' ? (
        <>
          {pairFields}
          <BatchSelect draft={draft} onChange={onChange} />
        </>
      ) : null}
      {draft.type === 'route_disruption' ? (
        <>
          <RouteSelect draft={draft} onChange={onChange} />
          <Field label="Disruption">
            <select
              value={draft.route_mode}
              onChange={(e) => onChange({ route_mode: e.target.value as EventDraft['route_mode'] })}
              className={fieldClass}
            >
              <option value="unavailable">Route unavailable</option>
              <option value="delay">Extra transit time</option>
            </select>
          </Field>
          {draft.route_mode === 'delay' ? (
            <Field label="Extra transit (days)" hint="1 to 30">
              <input
                type="number"
                inputMode="numeric"
                min={1}
                max={30}
                step={1}
                value={draft.extra_days}
                onChange={(e) => onChange({ extra_days: e.target.value })}
                className={fieldClass}
              />
            </Field>
          ) : null}
        </>
      ) : null}
    </>
  );
}

/** One scenario event: type selector plus the fields that type needs, with API-driven pickers. */
export function EventEditor({ index, draft, error, showError, onChange, onRemove }: Props) {
  const errorId = useId();
  const setType = (type: ScenarioEventType) =>
    onChange({ type, shipment_id: '', batch_id: '', route_id: '' });

  return (
    <fieldset
      className="rounded-[var(--radius-card)] border border-line bg-surface-raised p-4"
      aria-describedby={showError && error ? errorId : undefined}
    >
      <legend className="px-1 text-sm font-semibold">
        Event {index + 1}: {EVENT_LABEL[draft.type]}
      </legend>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <Field label="Event type">
          <select
            value={draft.type}
            onChange={(e) => setType(e.target.value as ScenarioEventType)}
            className={fieldClass}
          >
            {SCENARIO_EVENT_TYPES.map((t) => (
              <option key={t} value={t}>
                {EVENT_LABEL[t]}
              </option>
            ))}
          </select>
        </Field>
        {onRemove ? (
          <button
            type="button"
            onClick={onRemove}
            aria-label={`Remove event ${index + 1}`}
            className="inline-flex items-center gap-1.5 rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm hover:bg-surface-muted"
          >
            <Trash2 aria-hidden="true" className="size-4" />
            Remove
          </button>
        ) : null}
      </div>
      <p className="mt-2 text-xs text-ink-muted">{EVENT_HINT[draft.type]}</p>

      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <EventFields draft={draft} onChange={onChange} />
      </div>
      {showError && error ? (
        <p id={errorId} role="alert" className="mt-3 text-sm font-medium text-critical-ink">
          {error}
        </p>
      ) : null}
    </fieldset>
  );
}
