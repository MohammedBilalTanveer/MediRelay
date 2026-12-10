import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { asFacilitySummary, asMedicine, jsonResponse } from '../../test/render';
import type { TransferStatus } from '../../types/api';
import { RedistributionPage } from '../redistribution/RedistributionPage';
import {
  CANDIDATE,
  MEDICINE,
  META_ANALYTICS,
  RECIPIENT,
  facility,
  meta,
  postCalls,
  renderRoutes,
  stubFetch,
  transfer,
  transferRoute,
} from '../../test/fixtures/workflow';

afterEach(() => vi.unstubAllGlobals());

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
