import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { asFacilitySummary, asMedicine, jsonResponse } from '../../test/render';
import type { BatchRow, FacilityRef, MedicineRef } from '../../types/api';
import { EventEditor } from './EventEditor';
import { newDraft, type EventDraft } from './events';

afterEach(() => vi.unstubAllGlobals());

const OPEN: FacilityRef = {
  id: 'f-open',
  code: 'NV-RH01',
  name: 'Northvale Regional Hospital',
  facility_type: 'regional_hospital',
  status: 'active',
};
const CLOSED: FacilityRef = {
  id: 'f-closed',
  code: 'NV-PC02',
  name: 'Northvale Clinic',
  facility_type: 'primary_clinic',
  status: 'temporarily_closed',
};
const ORS: MedicineRef = {
  id: 'm-ors',
  code: 'ORS',
  name: 'Oral rehydration salts',
  strength: '20.5 g',
  dosage_form: 'sachet',
  route: 'oral',
  base_unit: 'sachet',
  storage_requirement: 'room_temperature',
};
const batch = (id: string, status: BatchRow['status']): BatchRow => ({
  id,
  facility: OPEN,
  medicine: ORS,
  batch_number: `LOT-${id}`,
  manufactured_on: '2026-01-01',
  expires_on: '2027-01-15',
  days_to_expiry: 39,
  on_hand_quantity: 500,
  reserved_quantity: 0,
  available_quantity: 500,
  status,
  is_usable: status === 'available',
  is_expired: false,
  storage_condition_status: null,
  source_reference: null,
});
const META = {
  as_of: '2026-12-07',
  algorithm_version: 'forecast-baseline-1.0.0',
  policy: {},
  assumptions: [],
  limitations: [],
  warnings: [],
  reason_codes: [],
};
const zero = { critical: 0, high: 0, medium: 0, low: 0, unknown: 0 };
const node = (facility: FacilityRef) => ({
  facility,
  layout: { x: 0.5, y: 0.5 },
  latitude: 0.4,
  longitude: 3.3,
  has_cold_chain_storage: false,
  risk_counts: zero,
  expiry_at_risk_batches: 0,
  surplus_medicine_count: 0,
});
const route = (id: string, from: string, to: string, status: 'available' | 'unavailable') => ({
  route_id: id,
  from_facility_id: from,
  to_facility_id: to,
  transit_days: 2,
  distance_km: 40,
  cold_chain_capable: false,
  status,
  is_synthetic: true,
});

function stubApi({ failStockout = false } = {}) {
  const page = <T,>(items: T[]) => ({ items, total: items.length, page: 1, page_size: 100 });
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/api/v1/facilities')) {
        return Promise.resolve(jsonResponse(page([OPEN, CLOSED].map(asFacilitySummary))));
      }
      if (url.startsWith('/api/v1/medicines')) {
        return Promise.resolve(jsonResponse(page([asMedicine(ORS)])));
      }
      if (url.startsWith('/api/v1/inventory?')) {
        return Promise.resolve(
          jsonResponse({
            ...page([batch('a', 'available'), batch('r', 'recalled')]),
            page_size: 50,
          }),
        );
      }
      if (url.startsWith('/api/v1/network/overview')) {
        return Promise.resolve(
          jsonResponse({
            meta: META,
            coordinate_system: 'schematic_normalised',
            location_is_synthetic: true,
            nodes: [node(OPEN), node(CLOSED)],
            edges: [
              route('r-ok', OPEN.id, CLOSED.id, 'available'),
              route('r-down', CLOSED.id, OPEN.id, 'unavailable'),
            ],
            transfers: [],
          }),
        );
      }
      if (url.startsWith('/api/v1/analytics/stockout') && failStockout) {
        return Promise.resolve(
          jsonResponse({ error: { code: 'INTERNAL', message: 'Down', details: {} } }, 500),
        );
      }
      return Promise.resolve(
        jsonResponse({ error: { code: 'NOT_FOUND', message: 'Not found', details: {} } }, 404),
      );
    }),
  );
}

/** Holds the draft in state, as CrisisLabPage does, and records every change. */
function Harness({
  initial,
  error = null,
  onChange,
  onRemove = null,
}: {
  initial: EventDraft;
  error?: string | null;
  onChange?: (changes: Partial<EventDraft>) => void;
  onRemove?: (() => void) | null;
}) {
  const [draft, setDraft] = useState(initial);
  return (
    <EventEditor
      index={0}
      draft={draft}
      error={error}
      showError={error !== null}
      onRemove={onRemove}
      onChange={(changes) => {
        onChange?.(changes);
        setDraft((current) => ({ ...current, ...changes }));
      }}
    />
  );
}

function renderEditor(props: Parameters<typeof Harness>[0]) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <Harness {...props} />
    </QueryClientProvider>,
  );
}

describe('EventEditor', () => {
  it('clears dependent selections when the event type changes', async () => {
    stubApi();
    const onChange = vi.fn();
    renderEditor({ initial: { ...newDraft(1), batch_id: 'b1', route_id: 'r1' }, onChange });
    await userEvent.selectOptions(
      screen.getByRole('combobox', { name: 'Event type' }),
      'facility_outage',
    );
    expect(onChange).toHaveBeenLastCalledWith({
      type: 'facility_outage',
      shipment_id: '',
      batch_id: '',
      route_id: '',
    });
    expect(screen.getByRole('group', { name: /Event 1: Facility outage/ })).toBeInTheDocument();
  });

  it('only offers active facilities for an outage', async () => {
    stubApi();
    renderEditor({ initial: newDraft(1, 'facility_outage') });
    const closed = await screen.findByRole('option', { name: /Northvale Clinic.*not active/ });
    expect(closed).toBeDisabled();
    expect(screen.getByRole('option', { name: /Northvale Regional Hospital/ })).toBeEnabled();
  });

  it('lists recallable batches only after facility and medicine are chosen', async () => {
    stubApi();
    renderEditor({ initial: newDraft(1, 'batch_recall') });
    // The hint describes the control; it is not part of its accessible name.
    expect(screen.getByRole('combobox', { name: 'Batch' })).toHaveAccessibleDescription(
      'Choose the facility and medicine first.',
    );
    expect(screen.getByRole('combobox', { name: 'Batch' })).toBeDisabled();

    await screen.findByRole('option', { name: /Northvale Regional Hospital/ });
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Facility' }), OPEN.id);
    await screen.findByRole('option', { name: /Oral rehydration salts/ });
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Medicine' }), ORS.id);

    const batchSelect = screen.getByRole('combobox', { name: 'Batch' });
    expect(await within(batchSelect).findByRole('option', { name: /LOT-a/ })).toBeInTheDocument();
    expect(within(batchSelect).queryByRole('option', { name: /LOT-r/ })).toBeNull();
    expect(batchSelect).toBeEnabled();
  });

  it('explains when open shipments cannot be loaded', async () => {
    stubApi({ failStockout: true });
    renderEditor({
      initial: { ...newDraft(1, 'supplier_delay'), facility_id: OPEN.id, medicine_id: ORS.id },
    });
    expect(await screen.findByText('Open shipments could not be loaded.')).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'Open supplier shipment' })).toBeDisabled();
    expect(screen.getByRole('spinbutton', { name: /Delay \(days\)/ })).toBeInTheDocument();
  });

  it('labels routes by facility codes and blocks already unavailable ones', async () => {
    stubApi();
    renderEditor({ initial: newDraft(1, 'route_disruption') });
    expect(
      await screen.findByRole('option', { name: 'NV-RH01 → NV-PC02 · 2 d transit' }),
    ).toBeEnabled();
    expect(
      screen.getByRole('option', { name: 'NV-PC02 → NV-RH01 · 2 d transit · already unavailable' }),
    ).toBeDisabled();
    expect(screen.queryByRole('spinbutton', { name: /Extra transit/ })).toBeNull();
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Disruption' }), 'delay');
    expect(screen.getByRole('spinbutton', { name: /Extra transit/ })).toBeInTheDocument();
  });

  it('announces a validation error and offers removal', async () => {
    stubApi();
    const onRemove = vi.fn();
    renderEditor({ initial: newDraft(1), error: 'Choose a facility and a medicine.', onRemove });
    const alert = screen.getByRole('alert');
    expect(alert).toHaveTextContent('Choose a facility and a medicine.');
    expect(screen.getByRole('group')).toHaveAttribute('aria-describedby', alert.id);
    await userEvent.click(screen.getByRole('button', { name: 'Remove event 1' }));
    expect(onRemove).toHaveBeenCalledOnce();
  });
});
