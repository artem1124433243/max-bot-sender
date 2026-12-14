import { backendApi } from '@/shared/api/backend';
import type { ContentPlanData, PlanItemStatus } from '../model/types';

export async function fetchContentPlan(status?: PlanItemStatus): Promise<ContentPlanData> {
  return backendApi.get<ContentPlanData>('/plans/current', status ? { status } : undefined);
}
