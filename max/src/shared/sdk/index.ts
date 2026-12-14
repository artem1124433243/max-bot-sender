/**
 * Основной модуль обёртки над MAX Bridge (window.WebApp).
 *
 * Загружает max-web-app.js (если задан VITE_MAX_WEBAPP_JS), предоставляет
 * методы ready() / getInitData() / getInitDataUnsafe() и детектит работу
 * внутри MAX webview.
 *
 * Важно: initData (строка с подписью) предназначен ТОЛЬКО для пересылки
 * на backend для проверки. На клиенте показывать можно только initDataUnsafe,
 * и никогда не принимать по нему решений о доступе.
 */

import { loadBridgeScript } from './bridge';
import { isDemoMode } from './demo';
import type {
  MaxColorScheme,
  MaxInitDataUnsafe,
  MaxPlatform,
  MaxUser,
  SdkState,
} from './types';

export type {
  MaxColorScheme,
  MaxInitDataUnsafe,
  MaxPlatform,
  MaxUser,
  SdkState,
};

interface MaxTopLevelWebApp {
  initData?: string;
  initDataUnsafe?: MaxInitDataUnsafe;
  colorScheme?: 'light' | 'dark';
  platform?: string;
  ready: () => void;
}

function getBridge(): MaxTopLevelWebApp | null {
  const wa = window.WebApp as MaxTopLevelWebApp | undefined;
  return wa && typeof wa.ready === 'function' ? wa : null;
}

let readyPromise: Promise<void> | null = null;
let readyCalled = false;

/**
 * Экранирует пробелы в строках (как в JS значениях launch параметров).
 * Без этого щит initData не соберётся корректно на сервере.
 */
function escapeBoundary(s: string): string {
  return s
    .replaceAll('+', '%2B')
    .replaceAll('&', '%26')
    .replaceAll('=', '%3D');
}

function isInitDataValid(raw: string): boolean {
  return raw.trim().length > 0;
}

/**
 * Определяет, запущено ли приложение внутри MAX webview.
 */
export function isInMax(): boolean {
  if (typeof window === 'undefined') return false;
  const wa = window.WebApp;
  return !!(wa && typeof wa.ready === 'function');
}

/**
 * Сбрасывает внутреннее состояние (полезно для тестов).
 */
export function resetSdk(): void {
  readyPromise = null;
  readyCalled = false;
}

/**
 * Загружает скрипт MAX Bridge один раз и вызывает sdk.ready().
 * Возвращает Promise, который резолвится, когда приложение готово,
 * или реджектится/помечает состояние как unavailable, если Bridge недоступен.
 */
export async function ready(): Promise<SdkState> {
  if (readyCalled) {
    return currentState();
  }

  if (!readyPromise) {
    readyPromise = (async () => {
      const scriptUrl = import.meta.env.VITE_MAX_WEBAPP_JS?.trim();
      if (scriptUrl && !isDemoMode()) {
        await Promise.race([
          loadBridgeScript(scriptUrl),
          new Promise<void>((_, reject) =>
            setTimeout(() => reject(new Error('MAX Bridge script load timeout (8s)')), 8000),
          ),
        ]);
      }

      const bridge = getBridge();
      if (!bridge) {
        // Без Bridge — вне MAX (режим отладки в обычном браузере).
        return;
      }

      bridge.ready();
      readyCalled = true;
    })();
  }

  await readyPromise.catch(() => {
    /* ошибка загрузки скрипта обрабатывается в currentState() */
  });
  return currentState();
}

/**
 * Текущее обученное состояние SDK.
 */
export function currentState(): SdkState {
  const bridge = getBridge();
  if (!bridge) {
    return { status: 'unavailable' };
  }
  if (!readyCalled) {
    return { status: 'loading' };
  }
  return { status: 'ready' };
}

/**
 * Возвращает initData (сырая строка с подписью) или undefined.
 * Использовать только для отправки на backend. Не доверять при отображении.
 */
export function getInitData(): string | undefined {
  const raw = getBridge()?.initData;
  if (raw == null || raw.trim() === '') return undefined;
  const trimmed = raw.trim();
  return isInitDataValid(trimmed) ? trimmed : undefined;
}

/**
 * Возвращает безопасные для отображения данные initDataUnsafe.
 * Никогда не используйте эти данные для принятия решений о доступе —
 * доверять можно только initData, проверенному на backend.
 */
export function getInitDataUnsafe(): MaxInitDataUnsafe | undefined {
  return getBridge()?.initDataUnsafe;
}

/**
 * Текущий пользователь (из initDataUnsafe), либо undefined.
 */
export function getUser(): MaxUser | undefined {
  return getInitDataUnsafe()?.user;
}

/**
 * Платформа запуска: ios / android / web / unknown.
 * Нормализует строку из Bridge.
 */
export function getPlatform(): MaxPlatform {
  const p = getBridge()?.platform?.toLowerCase() ?? '';
  if (p.includes('ios') || p === 'iphone' || p === 'ipad' || p.includes('mac')) return 'ios';
  if (p.includes('android')) return 'android';
  if (p.includes('web') || p.includes('desktop') || p.includes('windows') || p.includes('linux')) {
    return 'web';
  }
  return 'unknown';
}

/**
 * Текущая цветовая схема из Bridge (можно использовать для первоначальной настройки темы).
 */
export function getSystemColorScheme(): MaxColorScheme {
  return window.WebApp?.colorScheme === 'dark' ? 'dark' : 'light';
}

export function isVersionAtLeast(version: string): boolean {
  const fn = window.WebApp?.isVersionAtLeast;
  if (typeof fn !== 'function') return false;
  try {
    return fn(version);
  } catch {
    return false;
  }
}

export function setHeaderColor(hex: string): void {
  try {
    window.WebApp?.setHeaderColor?.(hex);
  } catch {
    /* ignore */
  }
}

export function setBackgroundColor(hex: string): void {
  try {
    window.WebApp?.setBackgroundColor?.(hex);
  } catch {
    /* ignore */
  }
}

export function hapticSelection(): void {
  try {
    window.WebApp?.HapticFeedback?.selectionChanged?.();
  } catch {
    /* ignore */
  }
}

/**
 * Хелпер: полное имя пользователя для отображения.
 */
export function formatUserName(user?: MaxUser): string {
  if (!user) return 'Гость';
  return [user.first_name, user.last_name].filter(Boolean).join(' ').trim() || 'Гость';
}

export { escapeBoundary };