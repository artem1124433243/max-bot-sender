import { Link } from 'react-router-dom';
import { ROUTES } from '@/shared/lib/routes';
import styles from './JournalFilter.module.css';

export type JournalFilterValue = 'all' | 'sent' | 'failed';

const OPTIONS: Array<{ value: JournalFilterValue; label: string }> = [
  { value: 'all', label: 'Все публикации' },
  { value: 'sent', label: 'Успешные' },
  { value: 'failed', label: 'С ошибками' },
];

export function parseJournalFilter(value: string | null): JournalFilterValue {
  return value === 'sent' || value === 'failed' ? value : 'all';
}

interface JournalFilterProps {
  value: JournalFilterValue;
  basePath?: string;
}

export function JournalFilter({ value, basePath = ROUTES.journal }: JournalFilterProps) {
  return (
    <div className={styles.filters}>
      {OPTIONS.map((option) => {
        const to =
          option.value === 'all' ? basePath : `${basePath}?status=${option.value}`;
        const isActive = option.value === value;

        return (
          <Link
            key={option.value}
            to={to}
            className={isActive ? `${styles.filter} ${styles.filterActive}` : styles.filter}
          >
            {option.label}
          </Link>
        );
      })}
    </div>
  );
}
