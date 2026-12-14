import { useEffect, useState, useCallback } from 'react';
import {
  ready as sdkReady,
  getInitData,
  getInitDataUnsafe,
  getUser,
  getPlatform,
  getSystemColorScheme,
  setHeaderColor,
  setBackgroundColor,
  isInMax,
  type MaxColorScheme,
  type MaxPlatform,
  type SdkState,
  type MaxInitDataUnsafe,
  type MaxUser,
} from '@/shared/sdk';
import { api } from '@/shared/api';
import type { ValidateResponse } from '@/shared/api';
import { isDemoMode } from '@/shared/sdk/demo';

export interface UseMaxAppResult {
  /** Техническое состояние приложения (loading/ready/unavailable/error). */
  state: SdkState;
  /** Готова ли сессия: SDK готов И initData прошёл проверку на сервере (внутри MAX). */
  ready: boolean;
  /** Работаем ли внутри MAX webview. */
  isInMax: boolean;
  /** Причина отказа/ошибки (для отображения). */
  error?: string;
  /** initDataUnsafe (безопасно ТОЛЬКО для отображения). */
  initDataUnsafe?: MaxInitDataUnsafe;
  /** Пользователь из initDataUnsafe. */
  user?: MaxUser;
  /** Платформа: ios / android / web / unknown. */
  platform: MaxPlatform;
  /** Текущая тема. Принудительно или системная. */
  colorScheme: MaxColorScheme;
  /** Сменить тему. */
  toggleColorScheme: () => void;
  /** Запросить повторную инициализацию/проверку. */
  reload: () => void;
}

const STORAGE_THEME_KEY = 'max:theme';

function readStoredTheme(): MaxColorScheme | null {
  try {
    const v = localStorage.getItem(STORAGE_THEME_KEY);
    return v === 'dark' || v === 'light' ? v : null;
  } catch {
    return null;
  }
}

/**
 * Главный хук приложения: инициализирует SDK, собирает состояние,
 * делает первичную валидацию initData на backend.
 *
 * Каждый вызов — "отдельное приложение". Храните результат в контексте,
 * если нужно шарить между экранами.
 */
export function useMaxApp(): UseMaxAppResult {
  const [state, setState] = useState<SdkState>({ status: 'loading' });
  const [validate, setValidate] = useState<ValidateResponse | null>(null);
  const [error, setError] = useState<string | undefined>();
  const [reloadKey, setReloadKey] = useState(0);
  const [manualScheme, setManualScheme] = useState<MaxColorScheme | null>(readStoredTheme);

  const colorScheme: MaxColorScheme = manualScheme ?? getSystemColorScheme();

  useEffect(() => {
    document.documentElement.dataset.theme = colorScheme;
    // Подсказка мобильному браузеру о панели
    const meta = document.querySelector('meta[name="theme-color"]');
    meta?.setAttribute(
      'content',
      colorScheme === 'dark' ? '#10141c' : '#f5f6f8',
    );
  }, [colorScheme]);

  const toggleColorScheme = useCallback(() => {
    setManualScheme((prev) => {
      const next: MaxColorScheme = (prev ?? getSystemColorScheme()) === 'dark' ? 'light' : 'dark';
      try {
        localStorage.setItem(STORAGE_THEME_KEY, next);
      } catch {
        /* ignore */
      }
      return next;
    });
  }, []);

  const runInit = useCallback(async () => {
    setError(undefined);
    setValidate(null);
    setState({ status: 'loading' });

    const inMax = isInMax();
    let sdkState: SdkState;

    try {
      sdkState = await sdkReady();
    } catch {
      sdkState = { status: 'error', reason: 'Не удалось инициализировать приложение в MAX.' };
    }

    if (sdkState.status === 'ready') {
      // Настройка окна
      setHeaderColor(colorScheme === 'dark' ? '#10141c' : '#f5f6f8');
      setBackgroundColor(colorScheme === 'dark' ? '#10141c' : '#f5f6f8');
    }

    setState(sdkState);

    // Демо-режим (только разработка): не ходим на сервер валидации,
    // помечаем сессию готовой условно.
    if (isDemoMode()) {
      setValidate({
        ok: true,
        user: getUser(),
        start_param: 'demo',
      });
      setState({ status: 'ready' });
      return;
    }

    // После готовности SDK — валидация initData на сервере (только внутри MAX)
    if (sdkState.status === 'ready') {
      const initData = getInitData();
      if (!initData) {
        setState({ status: 'error', reason: 'Не получен initData. Запустите бот в МАКС.' });
        return;
      }

      try {
        const res = await api.validate.validate(initData);
        if (!res.ok) {
          setState({ status: 'error', reason: res.message ?? 'Доступ не подтверждён сервером.' });
          return;
        }
        setValidate(res);
        setState({ status: 'ready' });
      } catch (err) {
        // Сетевой сбой: остаёмся в "unavailable" внутри MAX — не хардкодим правду
        const msg =
          err instanceof Error && err.message ? err.message : 'Не удалось проверить доступ.';
        setError(msg);
        setState({ status: 'ready' }); // интерфейс показываем, но с пометкой об ошибке сети
      }
    } else if (sdkState.status === 'unavailable') {
      if (inMax) {
        setState({ status: 'error', reason: 'App WebView недоступен.' });
      } else {
        // Режим отладки в браузере — сообщение "вне MAX"
        setState({ status: 'unavailable' });
      }
    }
  }, [colorScheme]);

  useEffect(() => {
    void runInit();
    // reloadKey для принудительного перезапуска
  }, [runInit, reloadKey]);

  const reload = useCallback(() => setReloadKey((k) => k + 1), []);

  const initDataUnsafe = getInitDataUnsafe();
  const user = getUser();
  const platform = getPlatform();

  const isInsideMax = isInMax();
  const ready =
    state.status === 'ready' && isInsideMax && validate != null && validate.ok && !error;

  return {
    state,
    ready,
    isInMax: isInsideMax,
    error,
    initDataUnsafe,
    user,
    platform,
    colorScheme,
    toggleColorScheme,
    reload,
  };
}

export type { ValidateResponse };
export type { MaxColorScheme, MaxPlatform };