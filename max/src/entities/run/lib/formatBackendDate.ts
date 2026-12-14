const MONTHS_FULL = [
  'января',
  'февраля',
  'марта',
  'апреля',
  'мая',
  'июня',
  'июля',
  'августа',
  'сентября',
  'октября',
  'ноября',
  'декабря',
];

export interface BackendDate {
  day: string;
  monthShort: string;
  monthFull: string;
  year: string;
  time: string;
}

export function parseBackendDate(value: string | null | undefined): BackendDate | null {
  if (!value) return null;

  const match = value.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  if (!match) return null;

  const [, year, month, day, hours, minutes] = match;
  const monthFull = MONTHS_FULL[Number(month) - 1] ?? '';

  return {
    day,
    monthShort: monthFull.slice(0, 3),
    monthFull,
    year,
    time: `${hours}:${minutes}`,
  };
}

export function formatIssueDateTime(value: string | null | undefined): string {
  const parsed = parseBackendDate(value);
  if (!parsed) return '—';
  return `${parsed.day} ${parsed.monthFull} ${parsed.year}, ${parsed.time}`;
}
