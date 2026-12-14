/**
 * Общие типы API.
 */
import type { AxiosInstance } from 'axios';

export interface ApiError {
  status: number;
  message: string;
  code?: string;
}

export interface ApiClientOptions {
  /** Базовый URL backend (например https://api.example.ru/api). */
  baseUrl: string;
  /** Таймаут запроса, мс. */
  timeout?: number;
  /**
   * Возвращает initData (строка с подписью) для авторизации запросов.
   * Если функция не передана, заголовок X-Init-Data не добавляется.
   */
  getInitData?: () => string | undefined;
  /** Дополнительная предобработка каждого запроса (напр., кастомные заголовки). */
  onRequest?: (config: Parameters<AxiosInstance['request']>[0], instance: AxiosInstance) => void;
  /** Вызывается при любой ошибке. */
  onError?: (error: unknown) => void;
  /** Вызывается только при 401. */
  onUnauthorized?: (error: unknown) => void;
}

/** Ответ эндпоинта валидации initData. */
export interface ValidateResponse {
  ok: boolean;
  user?: {
    id: number;
    username?: string;
    first_name?: string;
  };
  auth_date?: number;
  /** Название источника, из которого бот открыт (start_param). */
  start_param?: string;
  message?: string;
}