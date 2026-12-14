import { ApiClient } from '@/shared/api/client';

const BASE_URL = import.meta.env.VITE_RUNS_API_URL?.trim() || '/api/v1';

export const backendApi = new ApiClient({
  baseUrl: BASE_URL,
  timeout: 20000,
  onUnauthorized: () => {
    window.dispatchEvent(new Event('pulse:unauthorized'));
  },
});
