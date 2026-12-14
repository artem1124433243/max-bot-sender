import { backendApi } from '@/shared/api/backend';
import type { BackendRun, BackendRunDetails } from '../model/types';
import type { PeriodValue, StatusValue } from '@/shared/lib/filters';

export interface RunsParams {
  limit?: number;
  period?: PeriodValue;
  status?: StatusValue;
  q?: string;
}

export async function fetchRuns(params: RunsParams = {}): Promise<BackendRun[]> {
  const query: Record<string, string | number> = { limit: params.limit ?? 50 };

  if (params.period) query.period = params.period;
  if (params.status) query.status = params.status;
  if (params.q) query.q = params.q;

  const data = await backendApi.get<{ items: BackendRun[] }>('/runs', query);
  return data.items;
}

export async function fetchRun(runId: number): Promise<BackendRunDetails> {
  return backendApi.get<BackendRunDetails>(`/runs/${runId}`);
}
