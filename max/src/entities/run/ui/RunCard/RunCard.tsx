import { Link } from 'react-router-dom';
import type { Run } from '../../model/types';
import { Badge } from '@/shared/ui/Badge/Badge';
import { ROUTES } from '@/shared/lib/routes';
import styles from './RunCard.module.css';

interface RunCardProps {
  run: Run;
}

export function RunCard({ run }: RunCardProps) {
  const hasErrors = run.errors > 0;

  return (
    <Link to={ROUTES.run(run.id)} className={styles.card}>
      <span className={styles.when}>
        <b className={styles.day}>{run.day}</b>
        <span className={styles.month}>{run.monthShort}</span>
        <span className={styles.time}>{run.time}</span>
      </span>

      <span className={styles.divider} aria-hidden="true" />

      <span className={styles.body}>
        <span className={styles.head}>
          <b className={styles.title}>{`Запуск N ${run.number}`}</b>
          <Badge tone={hasErrors ? 'danger' : 'success'}>
            {hasErrors ? `${run.errors} ошибок` : 'Успешно'}
          </Badge>
        </span>
        <span className={styles.meta}>
          <span>Обработка каналов: {run.channels}</span>
          <span className={styles.nums}>
            {run.published}/{run.channels} · {run.errors} ошибок
          </span>
        </span>
      </span>
    </Link>
  );
}
