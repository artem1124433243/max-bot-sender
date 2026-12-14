import { backendApi } from '@/shared/api/backend';
import type { BackendPublication, PublicationsParams } from '../model/types';

export async function fetchPublications(
  params: PublicationsParams = {},
): Promise<BackendPublication[]> {
  const query: Record<string, string | number> = { limit: params.limit ?? 100 };

  if (params.status) query.status = params.status;
  if (params.date) query.date = params.date;

  const data = await backendApi.get<{ items: BackendPublication[] }>('/publications', query);
  return data.items;
}