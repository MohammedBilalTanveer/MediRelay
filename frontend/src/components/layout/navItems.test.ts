import { describe, expect, it } from 'vitest';

import { visibleNavigation } from './navItems';

function paths(permissions: string[]) {
  return visibleNavigation(permissions).linkable.map((item) => item.to);
}

describe('visibleNavigation', () => {
  it('shows nothing permission-gated to an account without permissions', () => {
    const navigation = visibleNavigation([]);
    expect(navigation.groups).toEqual([]);
    expect(navigation.showUtility).toBe(false);
    expect(navigation.linkable).toEqual([]);
  });

  it('shows only the routes an account may open and drops empty groups', () => {
    const visible = paths(['user.read']);
    expect(visible).toEqual(['/users']);
    expect(visibleNavigation(['user.read']).groups).toHaveLength(1);
  });

  it('includes the System Status utility link with network read access', () => {
    const navigation = visibleNavigation(['dashboard.read_network']);
    expect(navigation.showUtility).toBe(true);
    expect(navigation.linkable.at(-1)?.to).toBe('/system');
    expect(paths(['dashboard.read_network'])).toEqual(
      expect.arrayContaining(['/overview', '/digital-twin', '/copilot', '/equity']),
    );
    expect(paths(['dashboard.read_network'])).not.toContain('/users');
  });
});
