import { useSearchParams } from 'react-router-dom';
import { Sidebar } from '@/widgets/sidebar';
import { Topbar } from '@/widgets/topbar';
import { RunsFilters } from '@/features/runs-filter';
import { IssuesList } from '@/widgets/issues-list';
import { IssuesDetail } from '@/widgets/issues-detail';
import { useRuns } from '@/entities/run';
import { useRunDetails } from '@/entities/run';
import { parseStatus } from '@/shared/lib/filters';
import styles from './IssuesPage.module.css';

export function IssuesPage() {
  const [searchParams] = useSearchParams();
  const status = parseStatus(searchParams.get('status'));
  const { runs } = useRuns({ status: status === 'all' ? undefined : status });

  const requestedRun = Number(searchParams.get('run'));
  const run =
    runs.find((item) => item.number === requestedRun) ??
    runs.find((item) => item.errors > 0) ??
    runs[0];

  const { results, isLoading } = useRunDetails(run ? Number(run.id) : null);
  const failed = results.filter((item) => item.status === 'failed');

  const requestedItem = Number(searchParams.get('item'));
  const selected = failed.find((item) => item.id === requestedItem) ?? failed[0] ?? null;

  return (
    <div className={styles.page}>
      <Sidebar />

      <main className={styles.main}>
        <div className={styles.topbarWrap}>
          <Topbar title="Ошибки" subtitle="Каналы, не получившие публикацию" />
        </div>

        <RunsFilters basePath="/issues" />

        <div className={styles.layout}>
          <IssuesList
            runNumber={run ? run.number : null}
            items={failed}
            selectedId={selected ? selected.id : null}
            isLoading={isLoading}
          />
          <IssuesDetail item={selected} />
        </div>
      </main>
    </div>
  );
}
