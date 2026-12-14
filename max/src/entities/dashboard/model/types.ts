import type { BackendRun } from '@/entities/run';

export type DashboardRobotState = 'success' | 'error' | 'waiting' | 'processing';

export interface DashboardPlan {
  id?: number;
  period_start?: string;
  period_end?: string;
  status: 'actual' | 'expired' | 'planned' | 'missing';
  label: string;
  note: string;
  items?: number;
}

export interface DashboardData {
  channels: { total: number; active: number };
  robot: {
    state: DashboardRobotState;
    schedule_enabled: boolean;
    next_run_at: string | null;
    timezone: string;
  };
  last_run: BackendRun | null;
  prev_run: BackendRun | null;
  plan: DashboardPlan;
  journal: { date: string | null; updated_at: string | null; publications: number };
  publications: { total: number; sent: number; failed: number };
  recent_runs: BackendRun[];
}
