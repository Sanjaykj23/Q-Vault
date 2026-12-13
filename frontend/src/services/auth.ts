import { apiClient, setCsrfToken } from './api';
import type {
  AuthTokenResponse,
  LoginActivityItem,
  SessionSummary,
  User,
} from '../types';

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  phone: string;
  password: string;
}

export const authService = {
  async register(payload: RegisterPayload): Promise<{ user: User; initial_account_id: string }> {
    const res = await apiClient.post<{ user: User; initial_account_id: string }>(
      '/auth/register',
      payload,
    );
    return res.data;
  },

  async login(payload: LoginPayload): Promise<AuthTokenResponse> {
    const res = await apiClient.post<AuthTokenResponse>('/auth/login', payload);
    if (res.data.csrf_token) {
      setCsrfToken(res.data.csrf_token);
    }
    return res.data;
  },

  async me(): Promise<User> {
    const res = await apiClient.get<User>('/auth/me');
    const data = res.data as unknown;
    if (
      !data ||
      typeof data !== 'object' ||
      !Array.isArray((data as Partial<User>).roles) ||
      typeof (data as Partial<User>).id !== 'string'
    ) {
      throw new Error('Unexpected non-JSON auth response from API.');
    }
    if (res.data.csrf_token) {
      setCsrfToken(res.data.csrf_token);
    }
    return res.data;
  },

  async logout(): Promise<void> {
    await apiClient.post('/auth/logout');
    setCsrfToken(null);
  },

  async logoutAll(): Promise<void> {
    await apiClient.post('/auth/logout-all');
    setCsrfToken(null);
  },

  async listSessions(): Promise<SessionSummary[]> {
    const res = await apiClient.get<SessionSummary[]>('/auth/sessions');
    return res.data;
  },

  async revokeSession(sessionId: string): Promise<void> {
    await apiClient.delete(`/auth/sessions/${sessionId}`);
  },

  async getLoginActivity(): Promise<LoginActivityItem[]> {
    const res = await apiClient.get<LoginActivityItem[]>('/auth/login-activity');
    return res.data;
  },

  async changePassword(current_password: string, new_password: string): Promise<void> {
    await apiClient.post('/auth/change-password', { current_password, new_password });
    setCsrfToken(null);
  },

  async updateProfile(payload: { full_name?: string; phone?: string }): Promise<User> {
    const res = await apiClient.patch<User>('/users/me', payload);
    return res.data;
  },
};
