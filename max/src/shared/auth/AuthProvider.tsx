import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { backendApi } from '@/shared/api/backend';
import { ApiError } from '@/shared/api/client';
import type { AuthUser, LoginPending } from './session';
import { clearSession, confirmSession, getStoredToken, isConfirmed } from './session';

interface PendingState extends LoginPending {
  token: string;
}

interface AuthState {
  status: 'loading' | 'anonymous' | 'pending' | 'authenticated';
  user?: AuthUser;
  pending?: PendingState;
  error?: string;
}

interface LoginResponse {
  status: 'pending' | 'confirmed';
  request_id?: string;
  ip_mask?: string;
  city?: string;
  expires_in?: number;
  user?: AuthUser;
}

interface StatusResponse {
  status: 'pending' | 'confirmed' | 'rejected';
  user?: AuthUser;
  message?: string;
}

interface AuthContextValue {
  state: AuthState;
  login: (token: string) => Promise<void>;
  logout: () => void;
  cancelPending: () => void;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Не удалось выполнить вход';
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading' });
  const pollTimer = useRef<number | null>(null);

  const stopPolling = useCallback(() => {
    if (pollTimer.current !== null) {
      window.clearTimeout(pollTimer.current);
      pollTimer.current = null;
    }
  }, []);

  const login = useCallback(async (rawToken: string) => {
    const token = rawToken.trim();
    if (!token) {
      setState({ status: 'anonymous', error: 'Введите токен' });
      return;
    }
    stopPolling();
    setState({ status: 'loading' });
    try {
      const response = await backendApi.post<LoginResponse>('/auth/login', { token });
      if (response.status === 'confirmed' && response.user) {
        confirmSession(token);
        setState({ status: 'authenticated', user: response.user });
        return;
      }
      if (response.status === 'pending' && response.request_id) {
        setState({
          status: 'pending',
          pending: {
            token,
            status: 'pending',
            request_id: response.request_id,
            ip_mask: response.ip_mask ?? '—',
            city: response.city ?? '—',
            expires_in: response.expires_in ?? 300,
          },
        });
        return;
      }
      setState({ status: 'anonymous', error: 'Сервер не подтвердил вход' });
    } catch (error) {
      setState({ status: 'anonymous', error: errorMessage(error) });
    }
  }, [stopPolling]);

  const refresh = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setState({ status: 'anonymous' });
      return;
    }
    try {
      const response = await backendApi.get<{ user: AuthUser }>('/auth/me');
      setState({ status: 'authenticated', user: response.user });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        clearSession();
        setState({ status: 'anonymous' });
        return;
      }
      setState({ status: 'anonymous', error: errorMessage(error) });
    }
  }, []);

  const logout = useCallback(() => {
    stopPolling();
    clearSession();
    setState({ status: 'anonymous' });
  }, [stopPolling]);

  const cancelPending = useCallback(() => {
    stopPolling();
    setState({ status: 'anonymous' });
  }, [stopPolling]);

  useEffect(() => {
    const url = new URL(window.location.href);
    const queryToken = url.searchParams.get('token');
    if (queryToken) {
      url.searchParams.delete('token');
      window.history.replaceState({}, '', `${url.pathname}${url.search}${url.hash}`);
      void login(queryToken);
      return;
    }
    const token = getStoredToken();
    if (!token) {
      setState({ status: 'anonymous' });
      return;
    }
    if (!isConfirmed(token)) {
      void login(token);
      return;
    }
    void refresh();
  }, [login, refresh]);

  useEffect(() => {
    if (state.status !== 'pending' || !state.pending) {
      stopPolling();
      return;
    }
    const { request_id, token } = state.pending;
    let cancelled = false;
    let attempts = 0;

    const poll = async () => {
      if (cancelled) return;
      try {
        const response = await backendApi.get<StatusResponse>('/auth/login/status', {
          request_id,
        });
        if (cancelled) return;
        if (response.status === 'confirmed' && response.user) {
          confirmSession(token);
          setState({ status: 'authenticated', user: response.user });
          return;
        }
      } catch (error) {
        if (cancelled) return;
        if (error instanceof ApiError && (error.status === 403 || error.status === 410)) {
          setState({ status: 'anonymous', error: error.message });
          return;
        }
      }
      attempts += 1;
      if (attempts >= 200) {
        setState({ status: 'anonymous', error: 'Время подтверждения истекло' });
        return;
      }
      pollTimer.current = window.setTimeout(poll, 1500);
    };

    pollTimer.current = window.setTimeout(poll, 1200);
    return () => {
      cancelled = true;
      stopPolling();
    };
  }, [state.status, state.pending, stopPolling]);

  useEffect(() => {
    const onUnauthorized = () => {
      clearSession();
      setState({ status: 'anonymous' });
    };
    window.addEventListener('pulse:unauthorized', onUnauthorized);
    return () => window.removeEventListener('pulse:unauthorized', onUnauthorized);
  }, []);

  return (
    <AuthContext.Provider value={{ state, login, logout, cancelPending, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('AuthProvider is missing');
  return value;
}
