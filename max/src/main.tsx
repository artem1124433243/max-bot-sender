import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from '@/app/App';
import { isDemoMode, installDemoBridge } from '@/shared/sdk/demo';
import '@/app/styles/global.css';

const container = document.getElementById('root');

if (!container) {
  throw new Error('Root element #root not found');
}

// Демо-режим (только разработка): эмулируем MAX Bridge, чтобы открыть
// интерфейс в обычном браузере без бота MAX.
if (isDemoMode()) {
  installDemoBridge();
}

// Инициализация приложения.
// SDK.ready() вызывается асинхронно внутри useMaxApp до рендера контента,
// а сплэш-экран закрывается только после готовности Bridge.
createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);