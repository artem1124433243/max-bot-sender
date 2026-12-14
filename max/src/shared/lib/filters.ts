export type PeriodValue = '7d' | '30d' | 'all';
export type StatusValue = 'all' | 'ok' | 'errors';

export interface FilterOption<T extends string> {
  value: T;
  label: string;
}

export const PERIOD_OPTIONS: FilterOption<PeriodValue>[] = [
  { value: '7d', label: 'За последние 7 дней' },
  { value: '30d', label: 'За последние 30 дней' },
  { value: 'all', label: 'За всё время' },
];

export const STATUS_OPTIONS: FilterOption<StatusValue>[] = [
  { value: 'all', label: 'Все статусы' },
  { value: 'ok', label: 'Успешно' },
  { value: 'errors', label: 'С ошибками' },
];

export function parsePeriod(value: string | null): PeriodValue {
  return PERIOD_OPTIONS.some((option) => option.value === value) ? (value as PeriodValue) : '7d';
}

export function parseStatus(value: string | null): StatusValue {
  return STATUS_OPTIONS.some((option) => option.value === value) ? (value as StatusValue) : 'all';
}

export function getOptionLabel<T extends string>(options: FilterOption<T>[], value: T): string {
  return options.find((option) => option.value === value)?.label ?? '';
}
