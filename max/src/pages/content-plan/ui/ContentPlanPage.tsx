import { useSearchParams } from 'react-router-dom';
import { Sidebar } from '@/widgets/sidebar';
import { Topbar } from '@/widgets/topbar';
import { Badge } from '@/shared/ui/Badge/Badge';
import { ROUTES } from '@/shared/lib/routes';
import { useContentPlan } from '@/entities/content-plan';
import type { PlanItemStatus } from '@/entities/content-plan';
import { JournalFilter } from '@/features/journal-filter';
import { parseJournalFilter } from '@/features/journal-filter';
import { shortText } from '@/entities/publication';
import styles from './ContentPlanPage.module.css';

const MONTHS_SHORT = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];

const ITEM_STATUS: Record<PlanItemStatus, { label: string; tone: 'success' | 'danger' | 'info' }> = {
  sent: { label: 'Опубликовано', tone: 'success' },
  failed: { label: 'С ошибками', tone: 'danger' },
  pending: { label: 'Ожидает', tone: 'info' },
};

const FILTER_MAP: Record<string, PlanItemStatus | undefined> = {
  all: undefined,
  sent: 'sent',
  failed: 'failed',
};

function formatDate(value: string): string {
  const [year, month, day] = value.split('-');
  if (!year || !month || !day) return value;
  return `${day} ${MONTHS_SHORT[Number(month) - 1] ?? ''} ${year}`;
}

export function ContentPlanPage() {
  const [searchParams] = useSearchParams();
  const filter = parseJournalFilter(searchParams.get('status'));
  const status = FILTER_MAP[filter];
  const { data, isLoading, isError, errorMessage } = useContentPlan(status);

  const items = data?.items ?? [];
  const summary = data?.summary;
  const plan = data?.plan;

  return (
    <div className={styles.page}>
      <Sidebar />

      <main className={styles.main}>
        <div className={styles.topbarWrap}>
          <Topbar title="Контент-план" subtitle="Материалы активного плана публикаций" />
        </div>

        <div className={styles.summary}>
          <div className={styles.summaryCard}>
            <span className={styles.summaryLabel}>Публикаций в плане</span>
            <b className={styles.summaryValue}>{summary?.items ?? 0}</b>
          </div>
          <div className={`${styles.summaryCard} ${styles.summaryBlue}`}>
            <span className={styles.summaryLabel}>Каналов</span>
            <b className={styles.summaryValue}>{summary?.channels ?? 0}</b>
          </div>
          <div className={`${styles.summaryCard} ${styles.summaryGreen}`}>
            <span className={styles.summaryLabel}>Отправлено</span>
            <b className={styles.summaryValue}>{summary?.sent ?? 0}</b>
          </div>
          <div className={`${styles.summaryCard} ${styles.summaryPink}`}>
            <span className={styles.summaryLabel}>Ошибок</span>
            <b className={styles.summaryValue}>{summary?.failed ?? 0}</b>
          </div>
        </div>

        <JournalFilter value={filter} basePath={ROUTES.contentPlan} />

        {isError && <p className={styles.state}>{errorMessage ?? 'Не удалось загрузить контент-план.'}</p>}
        {!isError && isLoading && <p className={styles.state}>Загружаем контент-план…</p>}
        {!isError && !isLoading && items.length === 0 && (
          <p className={styles.state}>{plan?.status === 'missing' ? 'Контент-план не загружен.' : 'Материалов нет.'}</p>
        )}

        {!isError && items.length > 0 && (
          <ul className={styles.list}>
            {items.map((item) => {
              const statusConfig = ITEM_STATUS[item.status];
              return (
                <li key={item.id} className={styles.row}>
                  <div className={styles.dateCol}>
                    <b className={styles.dateDay}>{formatDate(item.publish_date)}</b>
                    <span className={styles.dateTime}>
                      {item.publications_total} каналов
                    </span>
                  </div>

                  <div className={styles.body}>
                    <p className={styles.title}>{item.title}</p>
                    <p className={styles.content}>{shortText(item.content, 120)}</p>
                    <div className={styles.stats}>
                      {item.publications_sent ? (
                        <span className={styles.statsSent}>Успешно: {item.publications_sent}</span>
                      ) : null}
                      {item.publications_failed ? (
                        <span className={styles.statsFailed}>Ошибок: {item.publications_failed}</span>
                      ) : null}
                      {!item.publications_total ? <span>Ещё не отправлялся</span> : null}
                    </div>
                  </div>

                  <Badge size="sm" tone={statusConfig.tone}>
                    {statusConfig.label}
                  </Badge>
                </li>
              );
            })}
          </ul>
        )}
      </main>
    </div>
  );
}
