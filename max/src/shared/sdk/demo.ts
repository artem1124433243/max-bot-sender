/**
 * Эмулятор MAX Bridge для локальной разработки вне MAX.
 *
 * Используется ТОЛЬКО когда VITE_DEMO_MODE=true (режим разработки).
 * В продакшн-сборку без этого флага код не попадает (tree-shaking +
 * проверка флага на этапе выполнения).
 *
 * Подставляет window.WebApp с тестовыми данными, чтобы фронтенд можно
 * было открыть в обычном браузере и увидеть реальный интерфейс.
 */

import type { MaxInitDataUnsafe } from './types';

export function isDemoMode(): boolean {
  return import.meta.env.VITE_DEMO_MODE === 'true';
}

const DEMO_USER_ID = 100000001;

function buildDemoInitData(): string {
  const user = JSON.stringify({
    id: DEMO_USER_ID,
    first_name: 'Анна',
    last_name: 'Смирнова',
    username: 'demo_operator',
    language_code: 'ru',
  });
  const params = new URLSearchParams({
    user,
    auth_date: String(Math.floor(Date.now() / 1000)),
    start_param: 'demo',
    hash: 'demo-hash-not-for-production',
  });
  return params.toString();
}

function buildDemoInitDataUnsafe(): MaxInitDataUnsafe {
  return {
    query_id: 'demo-query-001',
    user: {
      id: DEMO_USER_ID,
      first_name: 'Анна',
      last_name: 'Смирнова',
      username: 'demo_operator',
      language_code: 'ru',
    },
    auth_date: Math.floor(Date.now() / 1000),
    hash: 'demo-hash-not-for-production',
    start_param: 'demo',
  };
}

/**
 * Устанавливает эмуляцию window.WebApp.
 * Вызывается до инициализации SDK.
 */
export function installDemoBridge(): void {
  if (typeof window === 'undefined') return;

  const demoInitData = buildDemoInitData();
  const demoUnsafe = buildDemoInitDataUnsafe();

  window.WebApp = {
    ready: () => {
      // Ничего не делает в демо-режиме
    },
    expand: () => {},
    close: () => {},
    initData: demoInitData,
    initDataUnsafe: demoUnsafe,
    colorScheme: 'light',
    platform: 'web',
    version: '7.1',
    isVersionAtLeast: () => true,
    setHeaderColor: () => {},
    setBackgroundColor: () => {},
    setBottomBarColor: () => {},
    enableClosingConfirmation: () => {},
    onEvent: () => {},
    offEvent: () => {},
    HapticFeedback: {
      impactOccurred: () => {},
      notificationOccurred: () => {},
      selectionChanged: () => {},
    },
    MainButton: {},
  };
}