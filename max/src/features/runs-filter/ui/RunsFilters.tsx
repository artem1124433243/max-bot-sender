import { Link, useSearchParams } from 'react-router-dom';
import { IconChevronDown, IconSearch } from '@/shared/ui/icons';
import {
  PERIOD_OPTIONS,
  STATUS_OPTIONS,
  getOptionLabel,
  parsePeriod,
  parseStatus,
} from '@/shared/lib/filters';
import type { PeriodValue, StatusValue } from '@/shared/lib/filters';
import { ROUTES } from '@/shared/lib/routes';
import { withToken } from '@/shared/auth/session';
import styles from './RunsFilters.module.css';

function buildQuery(basePath: string, period: PeriodValue, status: StatusValue): string {
  const params = new URLSearchParams();
  if (period !== '7d') params.set('period', period);
  if (status !== 'all') params.set('status', status);
  const query = params.toString();
  return query ? `${basePath}?${query}` : basePath;
}

interface RunsFiltersProps {
  basePath?: string;
}

export function RunsFilters({ basePath = ROUTES.runs }: RunsFiltersProps) {
  const [searchParams] = useSearchParams();
  const period = parsePeriod(searchParams.get('period'));
  const status = parseStatus(searchParams.get('status'));

  return (
    <div className={styles.filters}>
      <details key={`period-${period}`} className={styles.dropdown}>
        <summary className={styles.summary}>
          <span className={styles.label}>Период</span>
          <span className={styles.value}>{getOptionLabel(PERIOD_OPTIONS, period)}</span>
          <span className={styles.caret}>
            <IconChevronDown size={26} />
          </span>
        </summary>
        <div className={styles.menu}>
          <div className={styles.menuTitle}>Период</div>
          {PERIOD_OPTIONS.map((option) => (
            <Link
              key={option.value}
              to={buildQuery(basePath, option.value, status)}
              className={
                option.value === period ? `${styles.option} ${styles.optionActive}` : styles.option
              }
            >
              {option.label}
            </Link>
          ))}
        </div>
      </details>

      <details key={`status-${status}`} className={styles.dropdown}>
        <summary className={styles.summary}>
          <span className={styles.label}>Статус</span>
          <span className={styles.value}>{getOptionLabel(STATUS_OPTIONS, status)}</span>
          <span className={styles.caret}>
            <IconChevronDown size={26} />
          </span>
        </summary>
        <div className={styles.menu}>
          <div className={styles.menuTitle}>Статус</div>
          {STATUS_OPTIONS.map((option) => (
            <Link
              key={option.value}
              to={buildQuery(basePath, period, option.value)}
              className={
                option.value === status ? `${styles.option} ${styles.optionActive}` : styles.option
              }
            >
              {option.label}
            </Link>
          ))}
        </div>
      </details>

      <Link to={ROUTES.runsSearch} className={styles.search}>
        <span className={styles.searchIcon}>
          <IconSearch />
        </span>
        <span>Поиск по дате или номеру</span>
      </Link>

      <a href={withToken(ROUTES.journalExport)} className={styles.export} download>
        <img src={`${import.meta.env.BASE_URL}design/icon-journal.svg`} alt="" width={27} height={22} />
        Скачать журнал
      </a>
    </div>
  );
}
