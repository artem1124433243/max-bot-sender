import { Link } from 'react-router-dom';
import type { Run } from '@/entities/run';
import type { RunTab } from '@/shared/lib/routes';
import { Badge } from '@/shared/ui/Badge/Badge';
import { IconChevronDown, IconClock, IconMonitor } from '@/shared/ui/icons';
import { ROUTES } from '@/shared/lib/routes';
import { useRunDetails } from '@/entities/run';
import { parseBackendDate } from '@/entities/run';
import { humanizeError } from '@/entities/publication';
import styles from './RunDetail.module.css';

const A = `${import.meta.env.BASE_URL}design`;

interface RunDetailProps {
  run: Run;
  tab: RunTab;
  showAll: boolean;
}

const TAB_LABELS: Array<{ key: RunTab; label: (errors: number) => string }> = [
  { key: 'results', label: () => 'Результаты' },
  { key: 'errors', label: (errors) => `Ошибки (${errors})` },
  { key: 'logs', label: () => 'Логи' },
];

export function RunDetail({ run, tab, showAll }: RunDetailProps) {
  const { results, logs, isLoading } = useRunDetails(Number(run.id));

  const failed = results.filter((item) => item.status === 'failed');

  const progress = run.channels > 0 ? Math.round((run.published / run.channels) * 100) : 0;
  const hasErrors = run.errors > 0;
  const isEmpty = !isLoading && results.length === 0;

  return (
    <section className={styles.detail}>
      <header className={styles.head}>
        <h2 className={styles.title}>{`Запуск N ${run.number}`}</h2>
        <Badge size="lg" tone={hasErrors ? 'danger' : 'success'}>
          {hasErrors ? `${run.errors} ошибок` : 'Успешно'}
        </Badge>
      </header>
      <p className={styles.sub}>{`${run.day} ${run.month} ${run.year}, ${run.time}`}</p>

      <div className={styles.tiles}>
        <div className={`${styles.tile} ${styles.blue}`}>
          <img className={styles.tileIcon} src={`${A}/icon-megaphone.png`} alt="" width={30} height={29} />
          <b className={styles.tileValue}>{run.channels}</b>
          <span className={styles.tileLabel}>Каналов</span>
        </div>
        <div className={`${styles.tile} ${styles.green}`}>
          <img className={styles.tileIcon} src={`${A}/icon-success.png`} alt="" width={30} height={30} />
          <b className={styles.tileValue}>{run.published}</b>
          <span className={styles.tileLabel}>Каналов</span>
        </div>
        <div className={`${styles.tile} ${styles.pink}`}>
          <img className={styles.tileIcon} src={`${A}/icon-error.png`} alt="" width={30} height={30} />
          <b className={styles.tileValue}>{run.errors}</b>
          <span className={styles.tileLabel}>Ошибок</span>
        </div>
      </div>

      <div className={styles.progressHead}>
        <b>Прогресс выполнения</b>
        <span>
          {run.published} из {run.channels}
        </span>
      </div>
      <div className={styles.progress}>
        <div className={styles.progressFill} style={{ width: `${progress}%` }} />
      </div>

      <div className={styles.meta}>
        <span className={styles.metaItem}>
          <IconClock width={22} height={22} /> Завершено: {run.completedAt}
        </span>
        <span className={styles.metaItem}>
          <IconMonitor /> Длительность: {run.durationLabel}
        </span>
      </div>

      <div className={styles.tabs} role="tablist">
        {TAB_LABELS.map(({ key, label }) => (
          <Link
            key={key}
            to={ROUTES.runTab(run.id, key)}
            className={key === tab ? `${styles.tab} ${styles.tabActive}` : styles.tab}
            role="tab"
            aria-selected={key === tab}
          >
            {label(run.errors)}
          </Link>
        ))}
      </div>

      {isEmpty && (
        <p className={styles.empty}>Бэкенд не передал результаты по каналам за этот запуск.</p>
      )}

      {tab === 'results' && !isEmpty && (
        <ul className={styles.results}>
          {(showAll ? results : results.slice(0, 6)).map((item) => {
            const failedItem = item.status === 'failed';
            return (
              <li key={item.id} className={styles.row}>
                <img className={styles.rowIcon} src={`${A}/icon-school.png`} alt="" width={27} height={26} />
                <span className={styles.rowName}>
                  {item.channel_title ?? `Канал #${item.channel_id ?? '—'}`}
                  {failedItem && <span className={styles.rowError}>{humanizeError(item.message)}</span>}
                </span>
                <Badge size="sm" tone={failedItem ? 'danger' : 'success'}>
                  {failedItem ? 'Ошибка' : 'Успешно'}
                </Badge>
              </li>
            );
          })}
        </ul>
      )}

      {tab === 'errors' && !isEmpty && (
        <ul className={styles.results}>
          {(showAll ? failed : failed.slice(0, 6)).map((item) => (
            <li key={item.id} className={styles.row}>
              <img className={styles.rowIcon} src={`${A}/icon-school.png`} alt="" width={27} height={26} />
              <span className={styles.rowName}>
                {item.channel_title ?? `Канал #${item.channel_id ?? '—'}`}
                <span className={styles.rowError}>{humanizeError(item.message)}</span>
              </span>
              <Badge size="sm" tone="danger">
                Ошибка
              </Badge>
            </li>
          ))}
          {failed.length === 0 && <p className={styles.empty}>В этом запуске ошибок нет.</p>}
        </ul>
      )}

      {tab === 'logs' && !isEmpty && (
        <ul className={styles.results}>
          {(showAll ? logs : logs.slice(0, 8)).map((item, index) => {
            const date = parseBackendDate(item.time);
            return (
              <li key={`${item.time}-${index}`} className={styles.logRow}>
                <span
                  className={
                    item.level === 'error' ? `${styles.logMessage} ${styles.logError}` : styles.logMessage
                  }
                >
                  {item.message}
                </span>
                <span className={styles.logTime}>{date?.time ?? '—'}</span>
              </li>
            );
          })}
        </ul>
      )}

      {showAll ? (
        <Link to={ROUTES.runTab(run.id, tab)} className={styles.more}>
          Свернуть <IconChevronDown size={22} className={styles.moreIconUp} />
        </Link>
      ) : (
        <Link to={ROUTES.runTabAll(run.id, tab)} className={styles.more}>
          Показать все <IconChevronDown size={22} />
        </Link>
      )}
    </section>
  );
}
