/**
 * Загрузка скрипта MAX Bridge (max-web-app.js) и детект его готовности.
 */

let scriptLoading: Promise<void> | null = null;
let scriptLoaded = false;
let scriptFailed = false;

const MIN_WAIT_MS = 250;

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function waitForWebApp(timeoutMs: number): Promise<void> {
  return new Promise((resolve, reject) => {
    const startedAt = Date.now();
    const check = () => {
      const wa = window.WebApp;
      if (wa && typeof wa.ready === 'function') {
        resolve();
        return;
      }
      if (Date.now() - startedAt >= timeoutMs) {
        reject(new Error('WebApp not found after script load'));
        return;
      }
      setTimeout(check, 50);
    };
    check();
  });
}

/**
 * Добавляет <script src="..."> в <head> и ждёт появления window.WebApp.
 * Повторные вызовы не вызывают повторной загрузки.
 */
export function loadBridgeScript(url: string): Promise<void> {
  if (scriptLoaded) return Promise.resolve();
  if (scriptFailed) return Promise.reject(new Error('MAX Bridge script previously failed to load'));

  if (scriptLoading) return scriptLoading;

  scriptLoading = (async () => {
    if (document.getElementById('max-bridge-script')) {
      scriptLoaded = true;
      return;
    }

    const script = document.createElement('script');
    script.id = 'max-bridge-script';
    script.src = url;
    script.async = true;
    script.defer = true;

    try {
      await new Promise<void>((resolve, reject) => {
        script.onload = () => resolve();
        script.onerror = () => reject(new Error(`Failed to load script: ${url}`));
        document.head.appendChild(script);
      });

      // Даём скрипту время выполниться и выставить window.WebApp.
      await waitForWebApp(3000);
      // Небольшая пауза, чтобы Bridge успел внутренне инициализироваться.
      await delay(MIN_WAIT_MS);

      scriptLoaded = true;
    } catch (error) {
      scriptFailed = true;
      throw error;
    }
  })();

  return scriptLoading;
}