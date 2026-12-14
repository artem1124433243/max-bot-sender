import { backendApi } from '@/shared/api/backend';
import type { DashboardData } from '../model/types';

export async function fetchDashboard(): Promise<DashboardData> {
  return backendApi.get<DashboardData>('/dashboard');
}
