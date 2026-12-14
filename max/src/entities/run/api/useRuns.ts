import { useCallback, useEffect, useState } from 'react';
import { fetchRuns } from './runApi';
import type { RunsParams } from './runApi';
import { mapBackendRun } from '../lib/mapBackendRun';
import type { Run } from '../model/types';

interface RunsState {
  runs: Run[];
  isLoading: boolean;
  isError: boolean;
}

export function useRuns(params: RunsParams = {}) {
  const { limit = 50, period, status, q } = params;
  const [state, setState] = useState<RunsState>({ runs: [], isLoading: true, isError: false });
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState((prev) => ({ ...prev, isLoading: true, isError: false }));

    fetchRuns({ limit, period, status, q })
      .then((items) => {
        if (cancelled) return;
        setState({ runs: items.map(mapBackendRun), isLoading: false, isError: false });
      })
      .catch(() => {
        if (cancelled) return;
        setState({ runs: [], isLoading: false, isError: true });
      });

    return () => {
      cancelled = true;
    };
  }, [limit, period, status, q, reloadKey]);

  const reload = useCallback(() => setReloadKey((key) => key + 1), []);

  return { ...state, reload };
}
