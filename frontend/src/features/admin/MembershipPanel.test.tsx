import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import type { AdminUser } from '../../lib/api/adminUsers';
import type { AdminFacility } from './adminAccess';
import { AuthorizedScope, MembershipPanel } from './MembershipPanel';

const FACILITIES: AdminFacility[] = [
  { id: 'f-home', organization_id: 'org-1', code: 'NV-RH01', name: 'Regional Hospital' },
  { id: 'f-extra', organization_id: 'org-1', code: 'NV-DH02', name: 'District Hospital' },
  { id: 'f-free', organization_id: 'org-1', code: 'NV-PC03', name: 'Primary Clinic' },
  { id: 'f-other', organization_id: 'org-2', code: 'SV-RH01', name: 'Other Org Hospital' },
];

const USER: AdminUser = {
  id: 'u1',
  email: 'nurse@example.com',
  display_name: 'Ward Nurse',
  status: 'active',
  must_change_password: false,
  last_login_at: null,
  created_at: '2026-12-01T09:00:00Z',
  role_code: 'facility_manager',
  role_organization_id: 'org-1',
  role_facility_id: 'f-home',
  organization_ids: ['org-1'],
  facility_ids: ['f-home', 'f-extra'],
};

function renderPanel(pending = false) {
  const onAdd = vi.fn();
  const onRemove = vi.fn();
  render(
    <MembershipPanel
      user={USER}
      facilities={FACILITIES}
      pending={pending}
      onAdd={onAdd}
      onRemove={onRemove}
    />,
  );
  return { onAdd, onRemove };
}

describe('MembershipPanel', () => {
  it('keeps the primary role facility and lets other memberships be removed', async () => {
    const { onRemove } = renderPanel();
    const home = screen.getByText('Regional Hospital').closest('li') as HTMLElement;
    expect(within(home).getByText('Primary role scope')).toBeInTheDocument();
    expect(within(home).queryByRole('button')).toBeNull();

    await userEvent.click(
      screen.getByRole('button', { name: 'Remove membership for District Hospital' }),
    );
    expect(onRemove).toHaveBeenCalledWith('f-extra');
  });

  it('offers only unassigned facilities in the same organization', async () => {
    const { onAdd } = renderPanel();
    const select = screen.getByRole('combobox', { name: 'Facility to add' });
    const options = within(select)
      .getAllByRole('option')
      .map((option) => option.textContent);
    expect(options).toEqual(['Select facility', 'Primary Clinic']);

    const add = screen.getByRole('button', { name: 'Add' });
    expect(add).toBeDisabled();
    await userEvent.selectOptions(select, 'f-free');
    await userEvent.click(add);
    expect(onAdd).toHaveBeenCalledWith('f-free');
  });

  it('disables every change while a request is pending', () => {
    renderPanel(true);
    expect(
      screen.getByRole('button', { name: 'Remove membership for District Hospital' }),
    ).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Add' })).toBeDisabled();
  });
});

describe('AuthorizedScope', () => {
  it('summarises organization and facility reach', () => {
    const { rerender } = render(<AuthorizedScope user={USER} />);
    expect(screen.getByText('org-1')).toBeInTheDocument();
    expect(screen.getByText('f-home, f-extra')).toBeInTheDocument();

    rerender(<AuthorizedScope user={{ ...USER, organization_ids: [], facility_ids: [] }} />);
    expect(screen.getByText('None')).toBeInTheDocument();
    expect(screen.getByText('All facilities in assigned organization')).toBeInTheDocument();
  });
});
