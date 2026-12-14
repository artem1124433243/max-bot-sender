import { RunCard } from '@/entities/run';
import type { Run } from '@/entities/run';
import styles from './RunsList.module.css';

interface RunsListProps {
  runs: Run[];
}

export function RunsList({ runs }: RunsListProps) {
  return (
    <div className={styles.list}>
      {runs.map((run) => (
        <RunCard key={run.id} run={run} />
      ))}
    </div>
  );
}
