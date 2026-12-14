import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom';
import { Sidebar } from '@/widgets/sidebar';
import { Topbar } from '@/widgets/topbar';
import { RunsFilters } from '@/features/runs-filter';
import { RunsList } from '@/widgets/runs-list';
import { RunDetail } from '@/widgets/run-detail';
import { NotFoundState } from '@/shared/ui/NotFoundState/NotFoundState';
import { useRuns } from '@/entities/run';
import { isRunTab, ROUTES } from '@/shared/lib/routes';
import { parseStatus } from '@/shared/lib/filters';
import styles from './RunsPage.module.css';

export function RunsPage() {
  const { runId, tab } = useParams();
  const { pathname } = useLocation();
  const [searchParams] = useSearchParams();
  const status = parseStatus(searchParams.get('status'));
  const period = searchParams.get('period') === '30d' ? '30d' : searchParams.get('period') === 'all' ? 'all' : '7d';

  const isSearch = pathname === '/runs/search';
  const query = isSearch ? searchParams.get('q') ?? undefined : undefined;

  const { runs, isLoading, isError } = useRuns({
    period,
    status: status === 'all' ? undefined : status,
    q: query,
  });

  const run = runId ? runs.find((item) => item.id === runId) : runs[0];

  if (runId && !run) {
    return <NotFoundState />;
  }

  if (tab !== undefined && !isRunTab(tab)) {
    return <NotFoundState />;
  }

  const activeTab = isRunTab(tab) ? tab : 'results';
  const showAll = pathname.endsWith('/all');

  return (
    <div className={styles.page}>
      <Sidebar />

      <main className={styles.main}>
        <div className={styles.topbarWrap}>
          <Topbar title="Запуски" subtitle="История автоматической рассылки" />
        </div>

        {!isSearch && <RunsFilters />}

        {isError && <p className={styles.emptyState}>Бэкенд недоступен — запуски не загрузились.</p>}
        {!isError && !isLoading && runs.length === 0 && (
          <p className={styles.emptyState}>Запусков за выбранный период нет.</p>
        )}

        {runId && (
          <Link to={ROUTES.runs} className={styles.back}>
            ← Все запуски
          </Link>
        )}

        <div className={runId ? `${styles.layout} ${styles.layoutRun}` : styles.layout}>
          <div className={styles.listWrap}>
            <RunsList runs={runs} />
          </div>
          {run && <RunDetail run={run} tab={activeTab} showAll={showAll} />}
        </div>
      </main>
    </div>
  );
}
