import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ResetDemoControl } from '../../components/layout/ResetDemoControl';
import { AuthContext } from '../../app/AuthContext';
import { allowedBatchStatuses } from '../../lib/workflow';
import { asFacilitySummary, asMedicine, jsonResponse } from '../../test/render';
import type {
  AnalyticsMeta,
  DonorCandidate,
  FacilityRef,
  MedicineRef,
  MetaResponse,
  TransferDetail,
  TransferStatus,
} from '../../types/api';
import { ActivityPage } from '../activity/ActivityPage';
import { RedistributionPage } from '../redistribution/RedistributionPage';
import { TransferDetailPage } from './TransferDetailPage';

afterEach(() => vi.unstubAllGlobals());

const facility = (id: string, name: string): FacilityRef => ({
  id,
  code: id.toUpperCase(),
  name,
  facility_type: 'district_hospital',
  status: 'active',
});
const DONOR = facility('d1', 'Donor One');
const RECIPIENT = facility('r1', 'Riverside Clinic');
const MEDICINE: MedicineRef = {
  id: 'm1',
  code: 'MED-1',
  name: 'Amoxicillin',
  strength: '500 mg',
  dosage_form: 'capsule',
  route: 'oral',
  base_unit: 'capsule',
  storage_requirement: 'room_temperature',
};
const META_ANALYTICS: AnalyticsMeta = {
  as_of: '2026-12-07',
  algorithm_version: 'v1',
  policy: {},
  assumptions: [],
  limitations: [],
  warnings: [],
  reason_codes: [],
};
const meta = (enabled: boolean): MetaResponse => ({
  app_name: 'MediRelay Sentinel',
  version: '1',
  demo_mode: true,
  app_mode: enabled ? 'demo' : 'readonly',
  app_data_mode: 'synthetic',
  demo_actions_enabled: enabled,
  business_date: '2026-12-07',
  business_date_fixed: true,
  ai_provider_status: 'not_configured',
  supported_scenario_types: [],
  algorithm_versions: {},
  data_notice: 'synthetic',
});

const CANDIDATE: DonorCandidate = {
  donor: DONOR,
  status: 'feasible',
  is_preventive: true,
  transfer_quantity: 120,
  route_id: 'rt1',
  estimated_transport_days: 2,
  estimated_arrival_date: '2026-12-09',
  batches: [
    {
      batch_id: 'b1',
      batch_number: 'LOT-42',
      expires_on: '2027-03-01',
      available_quantity: 200,
      absorbable_units: 150,
      quantity: 100,
    },
    {
      batch_id: 'b2',
      batch_number: 'LOT-43',
      expires_on: '2027-04-01',
      available_quantity: 50,
      absorbable_units: 50,
      quantity: 0,
    },
  ],
  donor_usable_available_before: 500,
  donor_protected_quantity: 200,
  donor_surplus: 300,
  donor_usable_available_after: 380,
  units_rescued_from_expiry: 30,
  reason_codes: [],
  warnings: [],
};

function transfer(status: TransferStatus): TransferDetail {
  return {
    id: 't1',
    proposal_code: 'TR-0001',
    donor: DONOR,
    recipient: RECIPIENT,
    medicine: MEDICINE,
    status,
    proposed_quantity: 100,
    estimated_transport_days: 2,
    proposed_arrival_date: '2026-12-09',
    expected_arrival_date: null,
    created_source: 'demo_ui',
    created_at: '2026-12-07T08:00:00Z',
    created_by_user_id: null,
    reviewed_by_label: null,
    reviewed_by_user_id: null,
    reviewed_at: null,
    dispatched_by_user_id: null,
    received_by_user_id: null,
    items: [
      {
        id: 'i1',
        inventory_batch_id: 'b1',
        batch_number: 'LOT-42',
        quantity: 100,
        expiry_date_at_proposal: '2027-03-01',
      },
    ],
    decision_summary: 'Donor has surplus.',
    evidence: CANDIDATE,
    algorithm_version: 'v1',
    notes: null,
    status_reason: null,
    reservations: [],
    history: [
      {
        id: 'a1',
        actor_type: 'demo_operator',
        actor_label: 'Demo Operator — simulated',
        actor_user_id: null,
        actor_role_code: null,
        scope_organization_ids: [],
        scope_facility_ids: [],
        action: 'TRANSFER_PROPOSED',
        entity_type: 'transfer_proposal',
        entity_id: 't1',
        before_state: null,
        after_state: { status: 'proposed' },
        reason: null,
        created_at: '2026-12-07T08:00:00Z',
      },
    ],
    revalidation: { checked_at: '2026-12-07T08:05:00Z', passed: true, reason_codes: [] },
  };
}

type Handler = (url: string, init?: RequestInit) => Response | Promise<Response>;

function stubFetch(handlers: Record<string, Handler | unknown>) {
  const mock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    const key = Object.keys(handlers)
      .sort((a, b) => b.length - a.length)
      .find((k) => `${method} ${url}`.startsWith(k));
    if (!key) {
      return Promise.resolve(
        jsonResponse({ error: { code: 'NOT_FOUND', message: 'x', details: {} } }, 404),
      );
    }
    const h = handlers[key];
    if (typeof h === 'function') return Promise.resolve((h as Handler)(url, init));
    return Promise.resolve(jsonResponse(h));
  });
  vi.stubGlobal('fetch', mock);
  return mock;
}

function renderRoutes(routes: RouteObject[], entry: string) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 0 } },
  });
  const router = createMemoryRouter(routes, { initialEntries: [entry] });
  render(
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider
        value={{
          meta: null,
          auth: {
            user: {
              id: 'test-user',
              email: 'operator@example.org',
              display_name: 'Test Operator',
              status: 'active',
              must_change_password: false,
              organization_ids: [],
              facility_ids: [],
              roles: ['system_admin'],
              permissions: ['user.role.assign'],
            },
            csrf_token: 'csrf-token',
          },
          loading: false,
          error: null,
          refresh: async () => true,
          clear: () => undefined,
        }}
      >
        <RouterProvider router={router} />
      </AuthContext.Provider>
    </QueryClientProvider>,
  );
  return router;
}

const transferRoute: RouteObject = {
  path: '/transfers/:transferId',
  element: <TransferDetailPage />,
};

function postCalls(mock: ReturnType<typeof stubFetch>) {
  return mock.mock.calls.filter((c) => (c[1] as RequestInit | undefined)?.method === 'POST');
}

describe('create transfer proposal from a candidate', () => {
  it('posts donor, recipient, medicine, horizon and allocations with quantity > 0, then opens detail', async () => {
    const user = userEvent.setup();
    const mock = stubFetch({
      'GET /api/v1/meta': meta(true),
      'GET /api/v1/facilities': {
        items: [asFacilitySummary(RECIPIENT)],
        total: 1,
        page: 1,
        page_size: 100,
      },
      'GET /api/v1/medicines': {
        items: [asMedicine(MEDICINE)],
        total: 1,
        page: 1,
        page_size: 100,
      },
      'GET /api/v1/redistribution/options': {
        meta: META_ANALYTICS,
        recipient: {
          facility: RECIPIENT,
          medicine: MEDICINE,
          usable_available_quantity: 10,
          adjusted_adc: 5,
          projected_stockout_date: '2026-12-12',
          recipient_gap: 120,
          horizon_days: 30,
        },
        candidates: [
          CANDIDATE,
          { ...CANDIDATE, donor: facility('d9', 'Bad Donor'), status: 'rejected' },
        ],
      },
      'POST /api/v1/transfers': () => jsonResponse(transfer('proposed'), 201),
      'GET /api/v1/transfers/t1': transfer('proposed'),
    });
    renderRoutes(
      [{ path: '/redistribution', element: <RedistributionPage /> }, transferRoute],
      '/redistribution?facility_id=r1&medicine_id=m1',
    );

    const buttons = await screen.findAllByRole('button', { name: 'Create transfer proposal' });
    expect(buttons).toHaveLength(1); // feasible candidates only
    await waitFor(() => expect(buttons[0]).toBeEnabled());
    await user.click(buttons[0]!);
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByText('Simulated')).toBeInTheDocument();
    expect(
      within(dialog).getByText(/No real shipment, purchase or authorisation occurs/),
    ).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: /Create proposal/ }));

    await screen.findByRole('heading', { level: 1, name: 'Transfer TR-0001' });
    const [, init] = postCalls(mock)[0]!;
    expect(JSON.parse(String((init as RequestInit).body))).toEqual({
      donor_facility_id: 'd1',
      recipient_facility_id: 'r1',
      medicine_id: 'm1',
      horizon_days: 30,
      items: [{ inventory_batch_id: 'b1', quantity: 100 }],
    });
  });
});

describe('TransferDetailPage actions', () => {
  const expected: Record<TransferStatus, string[]> = {
    draft: [],
    proposed: ['Approve (simulated)', 'Reject (simulated)', 'Cancel (simulated)'],
    approved: ['Dispatch (simulated)', 'Cancel (simulated)'],
    rejected: [],
    cancelled: [],
    dispatched_simulated: ['Receive (simulated)'],
    received_simulated: [],
  };

  for (const [status, labels] of Object.entries(expected) as [TransferStatus, string[]][]) {
    it(`shows only valid actions for ${status}`, async () => {
      stubFetch({
        'GET /api/v1/meta': meta(true),
        'GET /api/v1/transfers/t1': transfer(status),
      });
      renderRoutes([transferRoute], '/transfers/t1');
      await screen.findByRole('heading', { level: 1 });
      const actions = screen.getByRole('region', { name: 'Actions' });
      await waitFor(() => {
        const names = within(actions)
          .queryAllByRole('button')
          .map((b) => b.textContent);
        expect(names).toEqual(labels);
      });
      if (status === 'proposed') {
        expect(screen.getByText('Donor has surplus.')).toBeInTheDocument();
        expect(screen.getByText(/Demo Operator — simulated/)).toBeInTheDocument();
        expect(screen.getByText('Passed')).toBeInTheDocument();
      }
    });
  }

  it('shows the seeded-history note instead of candidate figures (D-059)', async () => {
    stubFetch({
      'GET /api/v1/meta': meta(true),
      'GET /api/v1/transfers/t1': {
        ...transfer('received_simulated'),
        created_source: 'seed',
        evidence: { seeded: true, note: 'Synthetic history record created by the demo seed.' },
      },
    });
    renderRoutes([transferRoute], '/transfers/t1');
    const evidence = await screen.findByRole('region', { name: 'Evidence' });
    expect(within(evidence).getByText('Seeded demo history record')).toBeInTheDocument();
    expect(
      within(evidence).getByText('Synthetic history record created by the demo seed.'),
    ).toBeInTheDocument();
    expect(within(evidence).queryByText('Donor surplus')).not.toBeInTheDocument();
  });

  it('disables actions with a visible reason in read-only mode', async () => {
    stubFetch({
      'GET /api/v1/meta': meta(false),
      'GET /api/v1/transfers/t1': transfer('proposed'),
    });
    renderRoutes([transferRoute], '/transfers/t1');
    const approve = await screen.findByRole('button', { name: 'Approve (simulated)' });
    await waitFor(() => expect(approve).toBeDisabled());
    expect(approve).toHaveAttribute('title', 'Demo actions are disabled (read-only mode)');
    expect(screen.getByText('Demo actions are disabled (read-only mode)')).toBeInTheDocument();
  });

  it('approve: success is shown only after the POST returns 2xx', async () => {
    const user = userEvent.setup();
    let release: (r: Response) => void = () => undefined;
    const pending = new Promise<Response>((resolve) => {
      release = resolve;
    });
    const mock = stubFetch({
      'GET /api/v1/meta': meta(true),
      'GET /api/v1/transfers/t1': transfer('proposed'),
      'POST /api/v1/transfers/t1/approve': () => pending as unknown as Response,
    });
    renderRoutes([transferRoute], '/transfers/t1');
    const approve = await screen.findByRole('button', { name: 'Approve (simulated)' });
    await waitFor(() => expect(approve).toBeEnabled());
    await user.click(approve);
    const dialog = screen.getByRole('dialog');
    await user.click(within(dialog).getByRole('button', { name: 'Approve (simulated)' }));

    await waitFor(() => expect(postCalls(mock)).toHaveLength(1));
    expect(screen.queryByText(/Transfer approved/)).not.toBeInTheDocument();

    release(jsonResponse(transfer('approved')));
    expect(await screen.findByText(/Transfer approved \(simulated\)/)).toBeInTheDocument();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('a 409 shows the error with reason codes and no success message', async () => {
    const user = userEvent.setup();
    stubFetch({
      'GET /api/v1/meta': meta(true),
      'GET /api/v1/transfers/t1': transfer('proposed'),
      'POST /api/v1/transfers/t1/approve': () =>
        jsonResponse(
          {
            error: {
              code: 'REVALIDATION_FAILED',
              message: 'Stock changed since the proposal.',
              details: { reason_codes: ['DONOR_PROTECTED_STOCK_BREACH'], failed_checks: [] },
            },
          },
          409,
        ),
    });
    renderRoutes([transferRoute], '/transfers/t1');
    const approve = await screen.findByRole('button', { name: 'Approve (simulated)' });
    await waitFor(() => expect(approve).toBeEnabled());
    await user.click(approve);
    await user.click(
      within(screen.getByRole('dialog')).getByRole('button', { name: 'Approve (simulated)' }),
    );

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Stock changed since the proposal.');
    expect(alert).toHaveTextContent('REVALIDATION_FAILED');
    expect(alert).toHaveTextContent(/protected stock/);
    expect(screen.queryByText(/Transfer approved/)).not.toBeInTheDocument();
    expect(screen.getByRole('dialog')).toBeInTheDocument();
  });

  it('reject requires a reason of at least 3 characters', async () => {
    const user = userEvent.setup();
    const mock = stubFetch({
      'GET /api/v1/meta': meta(true),
      'GET /api/v1/transfers/t1': transfer('proposed'),
      'POST /api/v1/transfers/t1/reject': () => jsonResponse(transfer('rejected')),
    });
    renderRoutes([transferRoute], '/transfers/t1');
    const reject = await screen.findByRole('button', { name: 'Reject (simulated)' });
    await waitFor(() => expect(reject).toBeEnabled());
    await user.click(reject);
    const dialog = screen.getByRole('dialog');
    const confirm = within(dialog).getByRole('button', { name: 'Reject (simulated)' });
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText('Reason'), 'no');
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText('Reason'), 'pe');
    expect(confirm).toBeEnabled();
    await user.click(confirm);
    expect(await screen.findByText(/Transfer rejected \(simulated\)/)).toBeInTheDocument();
    const [, init] = postCalls(mock)[0]!;
    expect(JSON.parse(String((init as RequestInit).body))).toEqual({ reason: 'nope' });
  });

  it('dialog: focus moves in, Escape closes and focus returns to the trigger', async () => {
    const user = userEvent.setup();
    stubFetch({
      'GET /api/v1/meta': meta(true),
      'GET /api/v1/transfers/t1': transfer('proposed'),
    });
    renderRoutes([transferRoute], '/transfers/t1');
    const reject = await screen.findByRole('button', { name: 'Reject (simulated)' });
    await waitFor(() => expect(reject).toBeEnabled());
    await user.click(reject);
    const dialog = screen.getByRole('dialog');
    expect(dialog).toHaveAttribute('aria-modal', 'true');
    expect(dialog).toHaveAccessibleName('Reject transfer proposal');
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(reject).toHaveFocus();
  });
});

describe('ActivityPage', () => {
  it('reflects filters in the request URL and expands before/after as a table', async () => {
    const user = userEvent.setup();
    const mock = stubFetch({
      'GET /api/v1/audit-logs': {
        items: [
          {
            id: 'a1',
            actor_type: 'demo_operator',
            actor_label: 'Demo Operator — simulated',
            actor_user_id: null,
            actor_role_code: null,
            scope_organization_ids: [],
            scope_facility_ids: [],
            action: 'TRANSFER_APPROVED',
            entity_type: 'transfer_proposal',
            entity_id: 't1',
            before_state: { status: 'proposed' },
            after_state: { status: 'approved' },
            reason: null,
            created_at: '2026-12-07T08:00:00Z',
          },
        ],
        total: 1,
        page: 1,
        page_size: 25,
      },
    });
    renderRoutes([{ path: '/activity', element: <ActivityPage /> }], '/activity');
    expect(await screen.findByText('Demo Operator — simulated')).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('Actor type'), 'system');
    await user.selectOptions(screen.getByLabelText('Action'), 'TRANSFER_APPROVED');
    await waitFor(() => {
      const urls = mock.mock.calls.map((c) => String(c[0]));
      expect(
        urls.some((u) => u.includes('actor_type=system') && u.includes('action=TRANSFER_APPROVED')),
      ).toBe(true);
    });

    await user.click(
      await screen.findByRole('button', { name: 'Show before/after for TRANSFER_APPROVED' }),
    );
    expect(screen.getByRole('table', { name: 'Before' })).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'After' })).toHaveTextContent('approved');
  });
});

describe('ResetDemoControl', () => {
  it('requires the typed confirmation, posts it, and shows the result message', async () => {
    const user = userEvent.setup();
    const mock = stubFetch({
      'GET /api/v1/meta': meta(true),
      'POST /api/v1/demo/reset': () =>
        jsonResponse({
          reset_at: '2026-12-07T09:00:00Z',
          business_date: '2026-12-07',
          message: 'Demo data reset.',
        }),
    });
    renderRoutes([{ path: '/', element: <ResetDemoControl /> }], '/');
    const trigger = screen.getByRole('button', { name: 'Reset demo data' });
    await waitFor(() => expect(trigger).toBeEnabled());
    await user.click(trigger);
    const dialog = screen.getByRole('dialog');
    const confirm = within(dialog).getByRole('button', { name: 'Reset demo data' });
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText(/Type RESET_DEMO_DATA/), 'RESET_DEMO');
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText(/Type RESET_DEMO_DATA/), '_DATA');
    expect(confirm).toBeEnabled();
    await user.click(confirm);
    expect(await screen.findByText('Demo data reset.')).toBeInTheDocument();
    const [url, init] = postCalls(mock)[0]!;
    expect(url).toBe('/api/v1/demo/reset');
    expect(JSON.parse(String((init as RequestInit).body))).toEqual({ confirm: 'RESET_DEMO_DATA' });
  });

  it('is disabled in read-only mode', async () => {
    stubFetch({ 'GET /api/v1/meta': meta(false) });
    renderRoutes([{ path: '/', element: <ResetDemoControl /> }], '/');
    const trigger = screen.getByRole('button', { name: 'Reset demo data' });
    await waitFor(() =>
      expect(trigger).toHaveAttribute('title', 'Demo actions are disabled (read-only mode)'),
    );
    expect(trigger).toBeDisabled();
  });
});

describe('allowedBatchStatuses', () => {
  it('never offers any status for a recalled batch and excludes the current status', () => {
    expect(allowedBatchStatuses('recalled')).toEqual([]);
    expect(allowedBatchStatuses('available')).not.toContain('available');
    expect(allowedBatchStatuses('quarantined')).toContain('available');
  });
});
