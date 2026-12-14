import { useEffect, useState } from 'react';
import { fetchContentPlan } from './contentPlanApi';
import type { ContentPlanData, PlanItemStatus } from '../model/types';

interface ContentPlanState {
  data: ContentPlanData | null;
  isLoading: boolean;
  isError: boolean;
  errorMessage: string | null;
}

export function useContentPlan(status?: PlanItemStatus) {
  const [version, setVersion] = useState(0);
  const [state, setState] = useState<ContentPlanState>({
    data: null,
    isLoading: true,
    isError: false,
    errorMessage: null,
  });

  useEffect(() => {
    let cancelled = false;
    setState((prev) => ({ ...prev, isLoading: true, isError: false }));

    fetchContentPlan(status)
      .then((data) => {
        if (cancelled) return;
        setState({ data, isLoading: false, isError: false, errorMessage: null });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        const message = error instanceof Error ? error.message : 'Не удалось загрузить контент-план';
        setState({ data: null, isLoading: false, isError: true, errorMessage: message });
      });

    return () => {
      cancelled = true;
    };
  }, [status, version]);

  return {
    ...state,
    refetch: () => setVersion((value) => value + 1),
  };
}
