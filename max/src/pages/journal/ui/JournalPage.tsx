import { useSearchParams } from 'react-router-dom';
import { Sidebar } from '@/widgets/sidebar';
import { Topbar } from '@/widgets/topbar';
import { Badge } from '@/shared/ui/Badge/Badge';
import { IconAlertCircle, IconCheckCircle } from '@/shared/ui/icons';
import { usePublications } from '@/entities/publication';
import { JournalFilter, parseJournalFilter } from '@/features/journal-filter';
import { parseBackendDate } from '@/entities/run';
import { humanizeError, shortText } from '@/entities/publication';
import { ROUTES } from '@/shared/lib/routes';
import { withToken } from '@/shared/auth/session';
import styles from './JournalPage.module.css';

const A = `${import.meta.env.BASE_URL}design`;

const MONTHS_SHORT = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];

function formatDate(value: string): string {
  const [year, month, day] = value.split('-');
  if (!year || !month || !day) return value;
  return `${day} ${MONTHS_SHORT[Number(month) - 1] ?? ''}`;
}

export function JournalPage() {
  const [searchParams] = useSearchParams();
  const filter = parseJournalFilter(searchParams.get('status'));

  const { items, isLoading, isError, errorMessage } = usePublications({
    status: filter === 'all' ? undefined : filter,
    limit: 200,
  });

  const sentCount = items.filter((item) => item.status === 'sent').length;
  const failedCount = items.filter((item) => item.status === 'failed').length;

  return (
    <div className={styles.page}>
      <Sidebar />

      <main className={styles.main}>
        <div className={styles.topbarWrap}>
          <Topbar
            title="Журнал публикаций"
            subtitle="История отправки материалов по каналам"
          />
        </div>

        <div className={styles.summary}>
          <div className={styles.summaryCard}>
            <span className={styles.summaryLabel}>Публикаций</span>
            <b className={styles.summaryValue}>{items.length}</b>
          </div>
          <div className={`${styles.summaryCard} ${styles.summaryGreen}`}>
            <span className={styles.summaryLabel}>Успешно</span>
            <b className={styles.summaryValue}>{sentCount}</b>
          </div>
          <div className={`${styles.summaryCard} ${styles.summaryPink}`}>
            <span className={styles.summaryLabel}>С ошибками</span>
            <b className={styles.summaryValue}>{failedCount}</b>
          </div>
        </div>

        <JournalFilter value={filter} />

        {isError && (
          <p className={styles.state}>
            {errorMessage ?? 'Не удалось загрузить журнал публикаций.'}
          </p>
        )}

        {!isError && isLoading && <p className={styles.state}>Загружаем журнал…</p>}

        {!isError && !isLoading && items.length === 0 && (
          <p className={styles.state}>Публикаций за выбранный фильтр нет.</p>
        )}

        {!isError && items.length > 0 && (
          <ul className={styles.list}>
            {items.map((item) => {
              const time = parseBackendDate(item.sent_at ?? item.created_at)?.time ?? '—';
              const isFailed = item.status === 'failed';
              const channel = item.channel_title ?? `Канал #${item.channel_id}`;
              const material = item.item_title ?? shortText(item.content);

              return (
                <li
                  key={item.id}
                  className={isFailed ? `${styles.row} ${styles.rowFailed}` : styles.row}
                >
                  <div className={styles.dateCol}>
                    <b className={styles.dateDay}>{formatDate(item.publish_date)}</b>
                    <span className={styles.dateTime}>{time}</span>
                  </div>

                  <div className={styles.body}>
                    <div className={styles.channelRow}>
                      <img src={`${A}/icon-school.svg`} alt="" width={22} height={21} />
                      <span className={styles.channel}>{channel}</span>
                    </div>
                    <p className={styles.material}>{material}</p>

                    {isFailed && (
                      <p className={styles.error}>
                        <IconAlertCircle width={19} height={19} />
                        {humanizeError(item.error)}
                      </p>
                    )}
                    {!isFailed && item.status === 'sent' && (
                      <p className={styles.success}>
                        <IconCheckCircle width={19} height={19} />
                        Материал опубликован
                      </p>
                    )}
                  </div>

                  <Badge size="sm" tone={isFailed ? 'danger' : 'success'}>
                    {isFailed ? 'Ошибка' : item.status === 'sent' ? 'Успешно' : 'В очереди'}
                  </Badge>
                </li>
              );
            })}
          </ul>
        )}

        {!isError && !isLoading && (
          <a href={withToken(ROUTES.journalExport)} className={styles.download} download>
            <img src={`${A}/icon-download.svg`} alt="" width={37} height={29} />
            Скачать журнал
          </a>
        )}
      </main>
    </div>
  );
}
