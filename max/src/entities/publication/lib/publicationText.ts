import type { PublicationStatus } from '../model/types';

const STATUS_LABELS: Record<PublicationStatus, string> = {
  sent: 'Успешно',
  failed: 'Ошибка',
  pending: 'В очереди',
  skipped: 'Пропущено',
};

export function publicationStatusLabel(status: PublicationStatus): string {
  return STATUS_LABELS[status] ?? 'Неизвестно';
}

const DEFAULT_ERROR = 'Публикация не выполнена';

const FRIENDLY_ERRORS: Array<[RegExp, string]> = [
  [/timeout|таймаут|время ожидания|timed out/i, 'Сервер MAX не ответил вовремя'],
  [/401|unauthorized|неверный токен|токен/i, 'Бот не авторизован в MAX'],
  [/no_rights|403|forbidden|доступ|не добавлен|участник/i, 'У бота нет доступа к каналу'],
  [/not[._ ]?found|404|не найден/i, 'Не удалось получить доступ к каналу (канал недоступен)'],
  [/429|rate limit|слишком много запросов/i, 'MAX ограничил частоту запросов'],
  [/50\d|сервер/i, 'Ошибка на стороне MAX, повторим позже'],
  [/network|econn|сеть|соединени/i, 'Нет связи с сервером MAX'],
];

export function humanizeError(message: string | null | undefined): string {
  const raw = (message ?? '').trim();
  if (!raw) return DEFAULT_ERROR;

  for (const [pattern, friendly] of FRIENDLY_ERRORS) {
    if (pattern.test(raw)) return friendly;
  }

  const cleaned = raw
    .replace(/\b(HTTP|status)\s*[=:]?\s*\d{3}\b/gi, '')
    .replace(/\s*\(([^)]*traceback[^)]*)\)/gi, '')
    .replace(/\s{2,}/g, ' ')
    .trim();

  return cleaned || DEFAULT_ERROR;
}

export function shortText(value: string | null | undefined, limit = 96): string {
  const text = (value ?? '').trim();
  if (!text) return '—';
  return text.length > limit ? `${text.slice(0, limit - 1)}…` : text;
}
