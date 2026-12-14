import { useEffect, useState } from 'react';

/**
 * Текущее время, обновляется раз в секунду.
 * Используется для часов в топбаре.
 */
export function useNow(intervalMs = 1000): Date {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), intervalMs);
    return () => window.clearInterval(timer);
  }, [intervalMs]);

  return now;
}
