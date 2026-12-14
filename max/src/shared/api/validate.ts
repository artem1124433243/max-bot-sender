/**
 * Сервис валидации initData на backend.
 *
 * initData — сырая строка с подписью (query string из длинного аргумента бота).
 * Доверять можно ТОЛЬКО ответу сервера: сервер проверяет подпись по секретному
 * токену бота. Клиент никогда не парсит и не доверяет initData сам.
 */
import { ApiClient } from '@/shared/api/client';
import type { ValidateResponse } from './types';

export function createValidateService(client: ApiClient) {
  return {
    /**
     * Отправляет initData на POST /api/validate.
     * @param initData строка initData с подписью
     * @returns подтверждённый сервером профиль пользователя
     */
    async validate(initData: string): Promise<ValidateResponse> {
      return client.post<ValidateResponse>('/auth/validate', { init_data: initData });
    },
  };
}