/**
 * Типы данных MAX Bridge (window.WebApp).
 */

export type MaxPlatform = 'ios' | 'android' | 'web' | 'unknown';
export type MaxColorScheme = 'light' | 'dark';

export type SdkState =
  | { status: 'loading' } // скрипт Bridge грузится или ready ещё не вызван
  | { status: 'ready' } // sdk.ready() успешно вызван
  | { status: 'unavailable' } // работа вне MAX, Bridge не найден
  | { status: 'error'; reason: string }; // фатальная ошибка инициализации

export interface MaxUser {
  id: number;
  first_name?: string;
  last_name?: string;
  username?: string;
  language_code?: string;
  is_premium?: boolean;
  photo_url?: string;
}

export interface MaxInitDataUnsafe {
  query_id?: string;
  user?: MaxUser;
  auth_date?: number;
  hash?: string;
  start_param?: string;
  chat_type?: string;
  chat_instance?: string;
  receiver?: MaxUser;
}