const TOKEN_KEY = 'pulse:token';
const CONFIRMED_KEY = 'pulse:confirmed';

export interface AuthUser {
  id: number;
  user_id: number | null;
  phone: string;
  first_name: string;
  last_name: string;
  email: string;
  username: string;
  role: 'chief_admin' | 'curator';
  has_access: boolean;
  is_admin: boolean;
  is_chief: boolean;
  token: string;
}

export interface LoginPending {
  status: 'pending';
  request_id: string;
  ip_mask: string;
  city: string;
  expires_in: number;
}

export function getStoredToken(): string | undefined {
  return localStorage.getItem(TOKEN_KEY) ?? undefined;
}

export function isConfirmed(token: string): boolean {
  return sessionStorage.getItem(CONFIRMED_KEY) === token;
}

export function confirmSession(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
  sessionStorage.setItem(CONFIRMED_KEY, token);
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(CONFIRMED_KEY);
}

export function withToken(url: string): string {
  const token = getStoredToken();
  if (!token) return url;
  const separator = url.includes('?') ? '&' : '?';
  return `${url}${separator}token=${encodeURIComponent(token)}`;
}
