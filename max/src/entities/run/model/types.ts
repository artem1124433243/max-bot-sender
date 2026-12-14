export type RunStatus = 'running' | 'success' | 'partial' | 'blocked' | 'failed';

export interface Run {
  id: string;
  number: number;
  status: RunStatus;
  day: string;
  year: string;
  month: string;
  monthShort: string;
  time: string;
  channels: number;
  published: number;
  errors: number;
  completedAt: string;
  durationLabel: string;
}

/** Ответ backend: запуск. */
export interface BackendRun {
  id: number;
  started_at: string;
  finished_at: string | null;
  status: RunStatus;
  channels_total: number;
  channels_sent: number;
  channels_failed: number;
  note: string | null;
}

/** Ответ backend: результат обработки одного канала. */
export interface BackendRunResult {
  id: number;
  run_id: number;
  publication_id: number | null;
  channel_id: number | null;
  channel_title: string | null;
  status: 'sent' | 'failed' | 'skipped';
  message: string | null;
  created_at: string;
  material_title: string | null;
  publication_content: string | null;
  item_id: number | null;
}

export interface BackendRunLog {
  time: string;
  message: string;
  level: 'info' | 'error';
}

export interface BackendRunDetails extends BackendRun {
  results: BackendRunResult[];
  logs: BackendRunLog[];
}
