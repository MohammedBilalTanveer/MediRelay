import { describe, expect, it } from 'vitest';

import { batchUsability } from '../features/inventory/expiry';
import { decisionBody } from './transitions';

describe('decisionBody', () => {
  it('sends an approval comment only when one was written', () => {
    expect(decisionBody('approve', 'Looks right')).toEqual({ comment: 'Looks right' });
    expect(decisionBody('approve', '')).toEqual({});
    expect(decisionBody('approve', undefined)).toEqual({});
  });

  it('sends the reason for rejection and cancellation', () => {
    expect(decisionBody('reject', 'Wrong donor')).toEqual({ reason: 'Wrong donor' });
    expect(decisionBody('cancel', 'No longer needed')).toEqual({ reason: 'No longer needed' });
  });

  it('sends an empty body for simulated movements', () => {
    expect(decisionBody('dispatch-simulated', 'ignored')).toEqual({});
    expect(decisionBody('order-simulated', 'ignored')).toEqual({});
  });
});

describe('batchUsability', () => {
  it('reports expiry before any other exclusion', () => {
    expect(batchUsability({ is_expired: true, is_usable: false })).toEqual({
      label: 'Expired',
      tone: 'critical',
    });
    expect(batchUsability({ is_expired: false, is_usable: true })).toEqual({
      label: 'Usable',
      tone: 'success',
    });
    expect(batchUsability({ is_expired: false, is_usable: false })).toEqual({
      label: 'Not usable',
      tone: 'warning',
    });
  });
});
