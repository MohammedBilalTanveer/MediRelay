import type { CurrentUser, LoginRequest, LoginResponse } from '../../types/api';
import { apiRequest } from './client';

export function login(body: LoginRequest): Promise<LoginResponse> {
  return apiRequest<LoginResponse>('/api/v1/auth/login', {
    method: 'POST',
    json: body,
    anonymous: true,
  });
}

export function fetchCurrentUser(): Promise<CurrentUser> {
  return apiRequest<CurrentUser>('/api/v1/auth/me');
}
