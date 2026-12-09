import type { AuthMeResponse, AuthSession } from '../../types/api';
import { apiRequest, setCsrfToken } from './client';

export interface SignupInput {
  display_name: string;
  email: string;
  password: string;
  password_confirmation: string;
}

export function signup(input: SignupInput): Promise<{ status: 'request_received' }> {
  return apiRequest('/api/v1/auth/signup', { method: 'POST', json: input });
}

export async function login(input: { email: string; password: string }): Promise<AuthMeResponse> {
  const result = await apiRequest<AuthMeResponse>('/api/v1/auth/login', {
    method: 'POST',
    json: input,
  });
  setCsrfToken(result.csrf_token);
  return result;
}

export async function logout(): Promise<void> {
  await apiRequest('/api/v1/auth/logout', { method: 'POST' });
  setCsrfToken(null);
}

export async function fetchAuthMe(): Promise<AuthMeResponse> {
  const result = await apiRequest<AuthMeResponse>('/api/v1/auth/me');
  setCsrfToken(result.csrf_token);
  return result;
}

export function fetchAuthCsrf(): Promise<{ csrf_token: string }> {
  return apiRequest('/api/v1/auth/csrf');
}

export function changePassword(input: {
  current_password: string;
  new_password: string;
}): Promise<{ ok: boolean }> {
  return apiRequest('/api/v1/auth/change-password', { method: 'POST', json: input });
}

export function fetchAuthSessions(): Promise<{ items: AuthSession[] }> {
  return apiRequest('/api/v1/auth/sessions');
}

export function revokeAuthSession(sessionId: string): Promise<{ ok: boolean }> {
  return apiRequest(`/api/v1/auth/sessions/${sessionId}`, { method: 'DELETE' });
}
