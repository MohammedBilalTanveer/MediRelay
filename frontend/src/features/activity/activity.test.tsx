import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ResetDemoControl } from '../../components/layout/ResetDemoControl';
import { allowedBatchStatuses } from '../../lib/workflow';
import { jsonResponse } from '../../test/render';
import { ActivityPage } from './ActivityPage';
import { meta, postCalls, renderRoutes, stubFetch } from '../../test/fixtures/workflow';

afterEach(() => vi.unstubAllGlobals());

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
