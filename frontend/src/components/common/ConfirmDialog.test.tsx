import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { ApiError } from '../../lib/api/client';
import { ActionError } from './ConfirmDialog';

describe('ActionError', () => {
  it('renders valid failed checks and ignores malformed entries', () => {
    const error = new ApiError(409, 'CONFLICT', 'The action was rejected.', {
      failed_checks: [
        { check: 'Donor stock', reason_code: 'DONOR_PROTECTED_STOCK_BREACH', detail: 'Too low.' },
        null,
        42,
        {},
        { reason_code: 'MISSING_CHECK', detail: 'No check name.' },
        { check: 'Demand', reason_code: 'INVALID_DEMAND', detail: 4 },
        { check: 'Route', detail: 'No reason code.' },
        { check: 'Route', reason_code: 3, detail: 'Invalid reason code.' },
      ],
    });

    render(<ActionError error={error} />);

    expect(screen.getByText('The action was rejected.')).toBeInTheDocument();
    expect(screen.getByText('Donor stock: Too low.')).toBeInTheDocument();
    expect(screen.queryByText(/undefined|No check name|Invalid reason code/)).toBeNull();
  });
});
