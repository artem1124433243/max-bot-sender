import { useEffect, useState } from 'react';
import { fetchRun } from './runApi';
import type { BackendRunLog, BackendRunResult } from '../model/types';

interface RunDetailsState {
  results: BackendRunResult[];
  logs: BackendRunLog[];
  isLoading: boolean;
  isError: boolean;
}

export function useRunDetails(runId: number | null) {
  const [state, setState] = useState<RunDetailsState>({
    results: [],
    logs: [],
    isLoading: runId !== null,
    isError: false,
  });

  useEffect(() => {
    if (runId === null) {
      setState({ results: [], logs: [], isLoading: false, isError: false });
      return;
    }

    let cancelled = false;
    setState({ results: [], logs: [], isLoading: true, isError: false });

    fetchRun(runId)
      .then((data) => {
        if (cancelled) return;
        setState({
          results: data.results,
          logs: data.logs ?? [],
          isLoading: false,
          isError: false,
        });
      })
      .catch(() => {
        if (cancelled) return;
        setState({ results: [], logs: [], isLoading: false, isError: true });
      });

    return () => {
      cancelled = true;
    };
  }, [runId]);

  return state;
}
