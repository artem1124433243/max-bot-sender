import { useCallback, useEffect, useState } from 'react';
import { fetchDashboard } from './dashboardApi';
import type { DashboardData } from '../model/types';

interface DashboardState {
  data: DashboardData | null;
  isLoading: boolean;
  isError: boolean;
  errorMessage: string | null;
}

export function useDashboard() {
  const [state, setState] = useState<DashboardState>({
    data: null,
    isLoading: true,
    isError: false,
    errorMessage: null,
  });
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState((prev) => ({ ...prev, isLoading: true, isError: false }));

    fetchDashboard()
      .then((data) => {
        if (cancelled) return;
        setState({ data, isLoading: false, isError: false, errorMessage: null });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        const message = error instanceof Error ? error.message : 'Не удалось загрузить данные';
        setState({ data: null, isLoading: false, isError: true, errorMessage: message });
      });

    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const reload = useCallback(() => setReloadKey((key) => key + 1), []);

  return { ...state, reload };
}
