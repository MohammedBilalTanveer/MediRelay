import { apiRequest } from './client';

export interface AdminUser {
  id: string;
  email: string;
  display_name: string;
  status: string;
  must_change_password: boolean;
  last_login_at: string | null;
  created_at: string;
  role_code: string | null;
  role_organization_id: string | null;
  role_facility_id: string | null;
  organization_ids: string[];
  facility_ids: string[];
}

export interface AdminUserPage {
  items: AdminUser[];
  total: number;
  page: number;
  page_size: number;
}

export interface AdminAccessOptions {
  role_codes: string[];
  organizations: { id: string; code: string; name: string }[];
  facilities: { id: string; organization_id: string; code: string; name: string }[];
}

export interface AdminReason {
  reason: string;
}

export interface AdminRoleAssignment extends AdminReason {
  role_code: string;
  organization_id: string | null;
  facility_id: string | null;
  facility_ids: string[];
}

export function fetchAdminUsers(status: string, page: number): Promise<AdminUserPage> {
  const query = new URLSearchParams({ page: String(page), page_size: '50' });
  if (status !== 'all') query.set('status', status);
  return apiRequest(`/api/v1/admin/users?${query.toString()}`);
}

export function fetchAdminAccessOptions(): Promise<AdminAccessOptions> {
  return apiRequest('/api/v1/admin/users/access-options');
}

export function activateAdminUser(userId: string, body: AdminRoleAssignment): Promise<AdminUser> {
  return apiRequest(`/api/v1/admin/users/${userId}/activate`, { method: 'POST', json: body });
}

export function rejectAdminUser(userId: string, body: AdminReason): Promise<AdminUser> {
  return apiRequest(`/api/v1/admin/users/${userId}/reject`, { method: 'POST', json: body });
}

export function assignAdminUserRole(userId: string, body: AdminRoleAssignment): Promise<AdminUser> {
  return apiRequest(`/api/v1/admin/users/${userId}/role`, { method: 'PUT', json: body });
}

export function revokeAdminUserRole(userId: string, body: AdminReason): Promise<AdminUser> {
  return apiRequest(`/api/v1/admin/users/${userId}/role/revoke`, {
    method: 'POST',
    json: body,
  });
}

export function suspendAdminUser(userId: string, body: AdminReason): Promise<AdminUser> {
  return apiRequest(`/api/v1/admin/users/${userId}/suspend`, { method: 'POST', json: body });
}

export function deactivateAdminUser(userId: string, body: AdminReason): Promise<AdminUser> {
  return apiRequest(`/api/v1/admin/users/${userId}/deactivate`, { method: 'POST', json: body });
}

export function resetAdminUserPassword(
  userId: string,
  body: AdminReason,
): Promise<{ temporary_password: string; must_change_password: boolean }> {
  return apiRequest(`/api/v1/admin/users/${userId}/password-reset`, {
    method: 'POST',
    json: body,
  });
}

export function addAdminUserMembership(
  userId: string,
  body: AdminReason & { facility_id: string },
): Promise<AdminUser> {
  return apiRequest(`/api/v1/admin/users/${userId}/memberships`, { method: 'POST', json: body });
}

export function removeAdminUserMembership(
  userId: string,
  facilityId: string,
  body: AdminReason,
): Promise<AdminUser> {
  return apiRequest(`/api/v1/admin/users/${userId}/memberships/${facilityId}`, {
    method: 'DELETE',
    json: body,
  });
}
