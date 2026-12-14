/**
 * Мок-эндпоинт POST /api/validate — образец контракта проверки initData.
 *
 * На продакшене здесь же живут рабочие запросы (реестр каналов, контент-план,
 * журнал публикаций и т.д.). В этом файле показан ТОЛЬКО механизм валидации
 * подписи initData по секретному токену бота.
 *
 * Токен бота хранится ТОЛЬКО на сервере (переменная окружения BOT_TOKEN).
 * В клиентский код он никогда не попадает.
 *
 * Запуск:
 *   cd server && npm install && BOT_TOKEN=xxx npm start
 */

import express from 'express';
import cors from 'cors';
import crypto from 'node:crypto';

const app = express();
app.use(express.json({ limit: '1mb' }));

// В продакшене CORS ужесточите до домена вашего мини-аппа.
// В режиме webview CORS обычно не мешает, но для отладки в браузере нужен.
app.use(
  cors({
    origin: true,
    credentials: true,
  }),
);

const BOT_TOKEN = process.env.BOT_TOKEN;
const PORT = Number(process.env.PORT || 3000);

/**
 * Проверяет подпись initData по секретному токену бота.
 * Алгоритм взят из Telegram Mini Apps (MAX совместим с тем же механизмом):
 *  1. secret = HMAC_SHA256(key="WebAppData", data=bot_token)
 *  2. hash = HMAC_SHA256(key=secret, data=sortable_string)
 *  3. сравнить hash с полем hash из initData.
 */
function verifyInitData(initData) {
  const params = new URLSearchParams(initData);
  const hash = params.get('hash');
  if (!hash) return false;
  params.delete('hash');

  // Сортируем ключи и собираем строку key=value\nkey=value...
  const dataCheckString = [...params.keys()]
    .sort()
    .map((key) => `${encodeURIComponent(key)}=${encodeURIComponent(params.get(key) ?? '')}`)
    .join('\n');

  const secretKey = crypto
    .createHmac('sha256', 'WebAppData')
    .update(BOT_TOKEN ?? '')
    .digest();

  const computedHash = crypto.createHmac('sha256', secretKey).update(dataCheckString).digest('hex');

  return computedHash === hash;
}

app.get('/api/health', (_req, res) => {
  res.json({ ok: true, time: new Date().toISOString() });
});

/**
 * Контракт: { init_data: string } -> { ok, user, auth_date, start_param }
 *
 * Ошибки:
 *  400 — init_data обязателен
 *  401 — подпись не прошла проверку
 *  500 — токен бота не задан (ошибка конфигурации сервера)
 */
app.post('/api/validate', (req, res) => {
  const initData = req.body?.init_data;

  if (typeof initData !== 'string' || initData.trim() === '') {
    return res.status(400).json({ ok: false, message: 'Параметр init_data обязателен.' });
  }

  if (!BOT_TOKEN) {
    return res
      .status(500)
      .json({ ok: false, message: 'Сервер не настроен: не задан секретный токен бота (BOT_TOKEN).' });
  }

  if (!verifyInitData(initData)) {
    return res.status(401).json({ ok: false, message: 'Подпись initData не прошла проверку.' });
  }

  const params = new URLSearchParams(initData);
  let user = null;
  try {
    const rawUser = params.get('user');
    user = rawUser ? JSON.parse(rawUser) : null;
  } catch {
    user = null;
  }

  return res.json({
    ok: true,
    user: user
      ? {
          id: user.id,
          username: user.username,
          first_name: user.first_name,
        }
      : null,
    auth_date: Number(params.get('auth_date') ?? 0),
    start_param: params.get('start_param'),
  });
});

app.get('/', (_req, res) => {
  res.json({
    service: 'max-publisher-api (mock)',
    endpoints: ['GET /api/health', 'POST /api/validate'],
  });
});

// Обработчик несуществующих маршрутов
app.use((_req, res) => {
  res.status(404).json({ ok: false, message: 'Not found' });
});

app.listen(PORT, () => {
  console.log(`[mock-api] listening on http://localhost:${PORT}`);
  console.log(`[mock-api] BOT_TOKEN ${BOT_TOKEN ? 'configured' : 'MISSING (validate вернёт 500)'}`);
});