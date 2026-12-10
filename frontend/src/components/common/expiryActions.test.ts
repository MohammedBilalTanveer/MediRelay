import { describe, expect, it } from 'vitest';

import { EXPIRY_RECOMMENDED_ACTIONS } from '../../types/api';
import { EXPIRY_ACTION_TEXT } from './expiryActions';

describe('EXPIRY_ACTION_TEXT', () => {
  it('names every recommended action the API can return, each differently', () => {
    expect(Object.keys(EXPIRY_ACTION_TEXT).sort()).toEqual([...EXPIRY_RECOMMENDED_ACTIONS].sort());
    const labels = Object.values(EXPIRY_ACTION_TEXT).map((text) => text.label);
    expect(new Set(labels).size).toBe(labels.length);
    for (const text of Object.values(EXPIRY_ACTION_TEXT)) {
      expect(text.label.length).toBeGreaterThan(0);
      expect(text.description.length).toBeGreaterThan(0);
    }
  });
});
