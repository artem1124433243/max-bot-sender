import axios from 'axios';
import type { AxiosError, AxiosInstance, InternalAxiosRequestConfig } from 'axios';
import type { ApiClientOptions } from './types';
import { getStoredToken } from '@/shared/auth/session';

export type ApiErrorStatus = 'unauthorized' | 'timeout' | 'network' | 'server' | 'client' | 'unknown';

export class ApiError extends Error {
  readonly status: number;
  readonly kind: ApiErrorStatus;

  constructor(status: number, message: string, kind: ApiErrorStatus) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.kind = kind;
  }
}

function isAxiosError(error: unknown): error is AxiosError {
  return axios.isAxiosError(error);
}

function errorKind(status: number): ApiErrorStatus {
  if (status === 401) return 'unauthorized';
  if (status >= 500) return 'server';
  if (status >= 400) return 'client';
  return 'unknown';
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;

  if (isAxiosError(error)) {
    if (error.code === 'ECONNABORTED') {
      return new ApiError(0, 'Сервер не ответил вовремя', 'timeout');
    }

    if (!error.response) {
      return new ApiError(0, 'Не удалось связаться с сервером', 'network');
    }

    const { status, data } = error.response;
    const body = data as
      | { detail?: unknown; message?: unknown; error?: { message?: unknown } }
      | undefined;
    const detail =
      typeof body?.detail === 'string'
        ? body.detail
        : typeof body?.message === 'string'
          ? body.message
          : typeof body?.error?.message === 'string'
            ? body.error.message
            : `Ошибка запроса: ${status}`;

    return new ApiError(status, detail, errorKind(status));
  }

  if (error instanceof Error) {
    return new ApiError(0, error.message, 'unknown');
  }

  return new ApiError(0, 'Неизвестная ошибка запроса', 'unknown');
}

export class ApiClient {
  private readonly http: AxiosInstance;

  constructor(options: ApiClientOptions) {
    this.http = axios.create({
      baseURL: options.baseUrl,
      timeout: options.timeout ?? 15000,
    });

    this.http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
      const token = options.getToken?.() ?? getStoredToken();
      if (token) {
        config.headers.set('X-Auth-Token', token);
      }
      options.onRequest?.(config, this.http);
      return config;
    });

    this.http.interceptors.response.use(
      (response) => response,
      (error: unknown) => {
        options.onError?.(error);

        if (isAxiosError(error) && error.response?.status === 401) {
          options.onUnauthorized?.(error);
        }

        return Promise.reject(toApiError(error));
      },
    );
  }

  async get<T>(url: string, params?: Record<string, unknown>): Promise<T> {
    const response = await this.http.get<T>(url, { params });
    return response.data;
  }

  async post<T>(url: string, data?: unknown): Promise<T> {
    const response = await this.http.post<T>(url, data);
    return response.data;
  }

  async put<T>(url: string, data?: unknown): Promise<T> {
    const response = await this.http.put<T>(url, data);
    return response.data;
  }

  async delete<T>(url: string): Promise<T> {
    const response = await this.http.delete<T>(url);
    return response.data;
  }
}
