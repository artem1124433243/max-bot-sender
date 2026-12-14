import { useEffect, useState } from 'react';
import { fetchPublications } from './publicationApi';
import type { BackendPublication, PublicationsParams } from '../model/types';

interface PublicationsState {
  items: BackendPublication[];
  isLoading: boolean;
  isError: boolean;
  errorMessage: string | null;
}

export function usePublications(params: PublicationsParams = {}) {
  const { status, date, limit = 100 } = params;
  const [state, setState] = useState<PublicationsState>({
    items: [],
    isLoading: true,
    isError: false,
    errorMessage: null,
  });

  useEffect(() => {
    let cancelled = false;
    setState({ items: [], isLoading: true, isError: false, errorMessage: null });

    fetchPublications({ status, date, limit })
      .then((items) => {
        if (cancelled) return;
        setState({ items, isLoading: false, isError: false, errorMessage: null });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        const message = error instanceof Error ? error.message : 'Не удалось загрузить журнал';
        setState({ items: [], isLoading: false, isError: true, errorMessage: message });
      });

    return () => {
      cancelled = true;
    };
  }, [status, date, limit]);

  return state;
}
