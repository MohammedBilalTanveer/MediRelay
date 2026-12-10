import type { ExpiryRecommendedAction } from '../../types/api';

/**
 * Wording for the backend's E7 recommended action. The action itself is chosen by the API
 * (DOMAIN_RULES E7); this only names it. Nothing here is executed: transfers and write-offs stay
 * separate, explicit operator workflows.
 */
export const EXPIRY_ACTION_TEXT: Record<
  ExpiryRecommendedAction,
  { label: string; description: string }
> = {
  find_recipient: {
    label: 'Find a recipient',
    description: 'Projected surplus can still reach another facility before it expires.',
  },
  prepare_write_off: {
    label: 'Prepare write-off',
    description: 'Too close to expiry to transfer. Keep using it first (FEFO), then write off.',
  },
  continue_fefo_use: {
    label: 'Use in FEFO order',
    description: 'Projected to be used before it expires.',
  },
  write_off: {
    label: 'Write off',
    description: 'Expired. Remove it from usable stock.',
  },
  keep_segregated: {
    label: 'Keep segregated',
    description: 'Recalled, quarantined, damaged or blocked. Keep it out of use and transfer.',
  },
  verify_expiry_date: {
    label: 'Verify expiry date',
    description: 'No expiry date is recorded, so the risk cannot be assessed.',
  },
  review_demand_data: {
    label: 'Review demand data',
    description: 'Not enough demand history to project how much will be used.',
  },
};
