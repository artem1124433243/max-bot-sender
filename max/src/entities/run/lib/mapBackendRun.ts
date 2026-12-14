import type { Run } from '../model/types';
import type { BackendRun } from '../model/types';

const MONTHS = [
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

interface ParsedDate {
  day: string;
  year: string;
  month: string;
  monthShort: string;
  time: string;
}

function parseSqliteDate(value: string | null): ParsedDate | null {
  if (!value) return null;

  const match = value.match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  if (!match) return null;

  const [, year, month, day, hours, minutes] = match;
  const monthIndex = Number(month) - 1;
  const monthName = MONTHS[monthIndex] ?? '';

  return {
    day,
    year,
    month: monthName,
    monthShort: monthName.slice(0, 3),
    time: `${hours}:${minutes}`,
  };
}

function getDurationLabel(startedAt: string, finishedAt: string | null): string {
  if (!finishedAt) return '—';

  const start = Date.parse(startedAt.replace(' ', 'T'));
  const finish = Date.parse(finishedAt.replace(' ', 'T'));

  if (Number.isNaN(start) || Number.isNaN(finish) || finish < start) return '—';

  const minutes = Math.round((finish - start) / 60000);
  return `${minutes} мин`;
}

export function mapBackendRun(run: BackendRun): Run {
  const started = parseSqliteDate(run.started_at) ?? {
    day: '—',
    year: '',
    month: '',
    monthShort: '',
    time: '—',
  };
  const finished = parseSqliteDate(run.finished_at);

  return {
    id: String(run.id),
    number: run.id,
    status: run.status,
    day: started.day,
    year: started.year,
    month: started.month,
    monthShort: started.monthShort,
    time: started.time,
    channels: run.channels_total,
    published: run.channels_sent,
    errors: run.channels_failed,
    completedAt: finished?.time ?? '—',
    durationLabel: getDurationLabel(run.started_at, run.finished_at),
  };
}
