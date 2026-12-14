import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Sidebar } from '@/widgets/sidebar';
import { Topbar } from '@/widgets/topbar';
import { RunsList } from '@/widgets/runs-list';
import { RunDetail } from '@/widgets/run-detail';
import { useRuns } from '@/entities/run';
import { IconSearch } from '@/shared/ui/icons';
import styles from './RunsSearchPage.module.css';

export function RunsSearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [term, setTerm] = useState(searchParams.get('q') ?? '');

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams(searchParams);
      if (term.trim()) {
        params.set('q', term.trim());
      } else {
        params.delete('q');
      }
      setSearchParams(params, { replace: true });
    }, 400);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [term]);

  const query = searchParams.get('q') ?? undefined;
  const { runs, isLoading, isError } = useRuns({ q: query });

  const [runId, setRunId] = useState<string | null>(null);
  useEffect(() => {
    if (runs.length > 0) {
      setRunId((prev) => (prev && runs.some((r) => r.id === prev) ? prev : runs[0].id));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runs]);

  const run = runId ? runs.find((item) => item.id === runId) : null;

  return (
    <div className={styles.page}>
      <Sidebar />

      <main className={styles.main}>
        <div className={styles.topbarWrap}>
          <Topbar title="Запуски" subtitle="Поиск по дате или номеру" />
        </div>

        <div className={styles.search}>
          <span className={styles.searchIcon}>
            <IconSearch />
          </span>
          <input
            className={styles.input}
            value={term}
            onChange={(event) => setTerm(event.target.value)}
            placeholder="14.12.2026, 14.12 или номер запуска"
            type="search"
          />
        </div>
        <p className={styles.hint}>
          Вводите дату (дд.мм.гггг, дд.мм) или номер запуска — результаты обновляются сразу.
        </p>

        {isError && <p className={styles.state}>Бэкенд недоступен — запуски не загрузились.</p>}
        {!isError && !isLoading && runs.length === 0 && query && (
          <p className={styles.state}>По запросу ничего не найдено.</p>
        )}

        <div className={styles.layout}>
          <RunsList runs={runs} />
          {run && <RunDetail run={run} tab="results" showAll={false} />}
        </div>
      </main>
    </div>
  );
}
