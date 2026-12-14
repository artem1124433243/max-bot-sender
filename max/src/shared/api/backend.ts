import { getInitData } from '@/shared/sdk';
import { ApiClient } from '@/shared/api/client';

const BASE_URL = import.meta.env.VITE_RUNS_API_URL?.trim() || '/api/v1';

export const backendApi = new ApiClient({
  baseUrl: BASE_URL,
  timeout: 10000,
  getInitData: () => getInitData(),
});
