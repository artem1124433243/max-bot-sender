import type { BackendRunResult } from '@/entities/run';
import { formatIssueDateTime } from '@/entities/run';
import { humanizeError, shortText } from '@/entities/publication';
import { IconAlertCircle, IconClock, IconFile, IconMegaphone } from '@/shared/ui/icons';
import styles from './IssuesDetail.module.css';

interface IssuesDetailProps {
  item: BackendRunResult | null;
}

export function IssuesDetail({ item }: IssuesDetailProps) {
  if (!item) {
    return (
      <section className={styles.card}>
        <p className={styles.empty}>Выберите канал с ошибкой в списке слева.</p>
      </section>
    );
  }

  const name = item.channel_title ?? `Канал #${item.channel_id ?? '—'}`;

  return (
    <section className={styles.card}>
      <header className={styles.head}>
        <h2 className={styles.title}>{name}</h2>
        <span className={styles.badge}>Публикация не выполнена</span>
      </header>

      <p className={styles.channel}>Канал: «{name}»</p>

      <h3 className={styles.sectionTitle}>Подробности ошибки</h3>

      <dl className={styles.rows}>
        <div className={styles.row}>
          <dt className={styles.term}>
            <IconClock width={24} height={24} />
            Дата и время
          </dt>
          <dd className={styles.value}>{formatIssueDateTime(item.created_at)}</dd>
        </div>

        <div className={styles.row}>
          <dt className={styles.term}>
            <IconFile width={24} height={24} />
            Материал
          </dt>
          <dd className={styles.value}>
            {item.material_title ?? shortText(item.publication_content, 60)}
          </dd>
        </div>

        <div className={styles.row}>
          <dt className={styles.term}>
            <IconMegaphone width={24} height={24} />
            Тип публикации
          </dt>
          <dd className={styles.value}>Пост в канал</dd>
        </div>

        <div className={styles.row}>
          <dt className={styles.term}>
            <IconAlertCircle width={24} height={24} />
            Причина ошибки
          </dt>
          <dd className={styles.value}>{humanizeError(item.message)}</dd>
        </div>
      </dl>
    </section>
  );
}
