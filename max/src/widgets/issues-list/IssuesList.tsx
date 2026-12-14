import { Link } from 'react-router-dom';
import type { BackendRunResult } from '@/entities/run';
import { parseBackendDate } from '@/entities/run';
import styles from './IssuesList.module.css';

const A = `${import.meta.env.BASE_URL}design`;

interface IssuesListProps {
  runNumber: number | null;
  items: BackendRunResult[];
  selectedId: number | null;
  isLoading: boolean;
}

export function IssuesList({ runNumber, items, selectedId, isLoading }: IssuesListProps) {
  return (
    <section className={styles.wrap}>
      {runNumber !== null && (
        <Link to={`/runs/${runNumber}/errors`} className={styles.back}>
          <span className={styles.backArrow} aria-hidden="true">
            ←
          </span>
          Вернуться к запуску N{runNumber}
        </Link>
      )}

      {isLoading && <p className={styles.empty}>Загружаем ошибки…</p>}

      {!isLoading && items.length === 0 && (
        <p className={styles.empty}>Ошибок нет: бэкенд не передал результаты по каналам.</p>
      )}

      {items.length > 0 && (
        <ul className={styles.list}>
          {items.map((item) => {
            const date = parseBackendDate(item.created_at);
            const isActive = item.id === selectedId;
            const name = item.channel_title ?? `Канал #${item.channel_id ?? '—'}`;

            return (
              <li key={item.id}>
                <Link
                  to={`?run=${item.run_id}&item=${item.id}`}
                  className={isActive ? `${styles.row} ${styles.rowActive}` : styles.row}
                >
                  <span className={styles.date}>
                    <b className={styles.dateDay}>{date?.day ?? '—'}</b>
                    <span className={styles.dateMonth}>{date?.monthShort ?? ''}</span>
                  </span>
                  <span className={styles.divider} />
                  <img className={styles.icon} src={`${A}/icon-school.svg`} alt="" width={27} height={26} />
                  <span className={styles.name}>{name}</span>
                  <span className={styles.pill}>Ошибка</span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
