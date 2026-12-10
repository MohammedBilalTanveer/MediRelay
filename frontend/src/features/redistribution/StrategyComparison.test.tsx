import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '../../test/render';
import type {
  StrategyComparison as StrategyComparisonResponse,
  StrategyPlan,
} from '../../types/api';
import { StrategyComparison } from './StrategyComparison';
import { FACILITY, FACILITY_2, MEDICINE, META, stubApi } from '../../test/fixtures/insights';

afterEach(() => vi.unstubAllGlobals());

const plan = (over: Partial<StrategyPlan>): StrategyPlan => ({
  code: 'A_SINGLE_DONOR',
  label: 'Single best donor',
  feasible: true,
  transfers: [
    {
      donor: FACILITY_2,
      quantity: 100,
      estimated_arrival_date: '2026-12-09',
      batches: [{ batch_id: 'b1', batch_number: 'LOT-1', quantity: 100 }],
    },
  ],
  total_transfer_units: 100,
  donors_used: 1,
  latest_arrival_date: '2026-12-09',
  procurement: null,
  projected_unmet_units_after: 0,
  expiry_units_rescued: 0,
  is_preventive: true,
  reason_codes: [],
  ...over,
});

function comparison(
  plans: StrategyPlan[],
  recommended: StrategyComparisonResponse['recommended_plan_code'],
): StrategyComparisonResponse {
  return {
    meta: META,
    recipient: {
      facility: FACILITY,
      medicine: MEDICINE,
      usable_available_quantity: 10,
      adjusted_adc: 5,
      projected_stockout_date: '2026-12-10',
      recipient_gap: 100,
      horizon_days: 30,
    },
    plans,
    recommended_plan_code: recommended,
    solver: { type: 'deterministic_baseline', status: 'completed' },
  };
}

const PLANS: StrategyPlan[] = [
  plan({}),
  plan({ code: 'B_MULTI_DONOR', label: 'Multiple donors', donors_used: 2 }),
  plan({
    code: 'C_TRANSFER_PLUS_PROCUREMENT',
    label: 'Transfer plus order',
    procurement: {
      raw_quantity: 40,
      suggested_quantity: 50,
      supplier: { id: 's1', code: 'SUP', name: 'Acme Supply' },
      estimated_arrival_date: '2026-12-20',
    },
    projected_unmet_units_after: 7,
  }),
  plan({
    code: 'D_PROCUREMENT_ONLY',
    label: 'Procurement only',
    feasible: false,
    transfers: [],
    total_transfer_units: 0,
    donors_used: 0,
    latest_arrival_date: null,
    is_preventive: false,
    reason_codes: ['LEAD_TIME_UNKNOWN'],
  }),
];

function renderComparison() {
  renderWithProviders(
    <StrategyComparison recipientFacilityId="f1" medicineId="m1" horizonDays={45} unit="capsule" />,
    '/redistribution',
  );
}

describe('StrategyComparison', () => {
  it('posts the selection and highlights only the recommended plan', async () => {
    const user = userEvent.setup();
    const mock = stubApi({ '/api/v1/redistribution/optimise': comparison(PLANS, 'B_MULTI_DONOR') });
    renderComparison();
    await user.click(screen.getByRole('button', { name: 'Compare strategies' }));
    const cards = await screen.findAllByRole('article');
    expect(cards).toHaveLength(4);
    const call = mock.mock.calls.find((c) => String(c[0]) === '/api/v1/redistribution/optimise')!;
    expect((call[1] as RequestInit).method).toBe('POST');
    expect(JSON.parse(String((call[1] as RequestInit).body))).toEqual({
      recipient_facility_id: 'f1',
      medicine_id: 'm1',
      horizon_days: 45,
    });
    const recommended = screen.getAllByText('Recommended (deterministic baseline)');
    expect(recommended).toHaveLength(1);
    expect(cards[1]).toHaveTextContent('Recommended (deterministic baseline)');
    expect(cards[0]).not.toHaveTextContent('Recommended');
    expect(screen.queryByText(/optimal\b/i)).toBe(null);
    expect(cards[2]).toHaveTextContent('Acme Supply');
    expect(cards[2]).toHaveTextContent('50 capsule');
    expect(cards[3]).toHaveTextContent('Not feasible');
    expect(cards[3]).toHaveTextContent('Supplier lead time is unknown.');
  });

  it('handles a null recommended plan', async () => {
    const user = userEvent.setup();
    stubApi({
      '/api/v1/redistribution/optimise': comparison(
        PLANS.map((p) => ({ ...p, feasible: false })),
        null,
      ),
    });
    renderComparison();
    await user.click(screen.getByRole('button', { name: 'Compare strategies' }));
    expect(await screen.findByText('No recommended plan')).toBeInTheDocument();
    expect(screen.queryByText('Recommended (deterministic baseline)')).not.toBeInTheDocument();
    expect(screen.getAllByRole('article')).toHaveLength(4);
  });
});
