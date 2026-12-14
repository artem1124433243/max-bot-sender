import { useState } from 'react';
import type { FormEvent } from 'react';
import { Sidebar } from '@/widgets/sidebar';
import { Topbar } from '@/widgets/topbar';
import { IconChevronDown, IconSearch } from '@/shared/ui/icons';
import { ROUTES } from '@/shared/lib/routes';
import { backendApi } from '@/shared/api/backend';
import { useContentPlan } from '@/entities/content-plan';
import type { PlanItem, PlanItemStatus } from '@/entities/content-plan';
import styles from './ContentPlanPage.module.css';

const A = `${import.meta.env.BASE_URL}design`;
const MONTHS_SHORT = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];

type PeriodKey = 'week' | 'next' | 'all';
type StatusKey = PlanItemStatus | 'all';
type TypeKey = 'all' | 'post';

const PERIOD_OPTIONS: Array<{ value: PeriodKey; label: string }> = [
  { value: 'week', label: 'Текущая неделя' },
  { value: 'next', label: 'Следующая неделя' },
  { value: 'all', label: 'Все' },
];

const STATUS_OPTIONS: Array<{ value: StatusKey; label: string }> = [
  { value: 'all', label: 'Все статусы' },
  { value: 'sent', label: 'Опубликовано' },
  { value: 'failed', label: 'С ошибками' },
  { value: 'pending', label: 'Ожидают' },
];

const TYPE_OPTIONS: Array<{ value: TypeKey; label: string }> = [
  { value: 'all', label: 'Все типы' },
  { value: 'post', label: 'Пост' },
];

const MATERIAL_STATUS: Record<PlanItemStatus, { label: string; tone: string }> = {
  sent: { label: 'Успешно', tone: 'pillBlue' },
  failed: { label: 'Ошибка', tone: 'pillRed' },
  pending: { label: 'Успешно', tone: 'pillBlue' },
};

const PUBLISH_STATUS: Record<PlanItemStatus, { label: string; tone: string }> = {
  sent: { label: 'Опубликовано', tone: 'pubGreen' },
  failed: { label: 'Не выполнено', tone: 'pubRed' },
  pending: { label: 'Запланировано', tone: 'pubBlue' },
};

function pad(value: number): string {
  return String(value).padStart(2, '0');
}

function todayIso(): string {
  const now = new Date();
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

function parseIso(value: string): Date {
  const [year, month, day] = value.split('-').map(Number);
  return new Date(year, month - 1, day);
}

function startOfWeek(value: Date): Date {
  const date = new Date(value);
  const shift = (date.getDay() + 6) % 7;
  date.setDate(date.getDate() - shift);
  date.setHours(0, 0, 0, 0);
  return date;
}

function addDays(value: Date, days: number): Date {
  const date = new Date(value);
  date.setDate(date.getDate() + days);
  return date;
}

function dateParts(value: string): { day: string; month: string } {
  const date = parseIso(value);
  return { day: String(date.getDate()), month: MONTHS_SHORT[date.getMonth()] ?? '' };
}

interface DropdownProps<T extends string> {
  label: string;
  value: T;
  options: Array<{ value: T; label: string }>;
  onChange: (value: T) => void;
}

function Dropdown<T extends string>({ label, value, options, onChange }: DropdownProps<T>) {
  const current = options.find((option) => option.value === value)?.label ?? '';

  return (
    <details className={styles.dropdown}>
      <summary className={styles.dropdownSummary}>
        <span className={styles.filterLabel}>{label}</span>
        <span className={styles.filterValue}>{current}</span>
        <span className={styles.caret}>
          <IconChevronDown size={26} />
        </span>
      </summary>
      <div className={styles.menu}>
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            className={option.value === value ? `${styles.menuItem} ${styles.menuItemActive}` : styles.menuItem}
            onClick={(event) => {
              onChange(option.value);
              event.currentTarget.closest('details')?.removeAttribute('open');
            }}
          >
            {option.label}
          </button>
        ))}
      </div>
    </details>
  );
}

export function ContentPlanPage() {
  const { data, isLoading, isError, errorMessage, refetch } = useContentPlan();
  const [period, setPeriod] = useState<PeriodKey>('week');
  const [status, setStatus] = useState<StatusKey>('all');
  const [type, setType] = useState<TypeKey>('all');
  const [query, setQuery] = useState('');
  const [isAddOpen, setAddOpen] = useState(false);
  const [isSaving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [form, setForm] = useState({ publish_date: todayIso(), title: '', content: '' });

  const plan = data?.plan;
  const summary = data?.summary;
  const allItems = data?.items ?? [];
  const channels = summary?.channels ?? 0;

  const pendingCount = allItems.filter((item) => item.status === 'pending').length;
  const sentCount = allItems.filter((item) => item.status === 'sent').length;

  const weekStart = startOfWeek(new Date());
  const rangeStart = period === 'next' ? addDays(weekStart, 7) : weekStart;
  const rangeEnd = addDays(rangeStart, 6);
  rangeEnd.setHours(23, 59, 59, 999);

  const byPeriod = allItems.filter((item) => {
    if (period === 'all') return true;
    const date = parseIso(item.publish_date);
    return date >= rangeStart && date <= rangeEnd;
  });

  const byStatus = status === 'all' ? byPeriod : byPeriod.filter((item) => item.status === status);

  const normalizedQuery = query.trim().toLowerCase();
  const items = byStatus.filter((item) => {
    if (type === 'post' && !item.title) return false;
    if (!normalizedQuery) return true;
    const { day, month } = dateParts(item.publish_date);
    return `${item.title} ${item.content} ${day} ${month} ${item.publish_date}`
      .toLowerCase()
      .includes(normalizedQuery);
  });

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setSaveError(null);
    try {
      await backendApi.post('/plans/items', form);
      setAddOpen(false);
      setForm({ publish_date: form.publish_date, title: '', content: '' });
      refetch();
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : 'Не удалось добавить материал');
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className={styles.page}>
      <Sidebar />

      <main className={styles.main}>
        <div className={styles.topbarWrap}>
          <Topbar title="Контент-план" subtitle="План публикаций и материалы для рассылки" />
        </div>

        <div className={styles.summary}>
          <section className={styles.planCard}>
            <img src={`${A}/icon-calendar.svg`} alt="" width={39} height={43} />
            <div className={styles.planCardBody}>
              <div className={styles.planCardTitle}>План на неделю</div>
              <div className={styles.planCardPeriod}>{plan?.label ?? 'Нет активного плана'}</div>
              <div className={styles.planCardNote}>
                {allItems.length} публикаций · {channels} каналов
              </div>
            </div>
          </section>

          <section className={styles.metricCard}>
            <img src={`${A}/icon-megaphone.svg`} alt="" width={44} height={42} />
            <b className={styles.metricValue}>{allItems.length}</b>
            <span className={styles.metricLabel}>Публикаций</span>
          </section>

          <section className={styles.metricCard}>
            <img src={`${A}/icon-clock.svg`} alt="" width={37} height={37} />
            <b className={styles.metricValue}>{pendingCount}</b>
            <span className={styles.metricLabel}>Запланировано</span>
          </section>

          <section className={`${styles.metricCard} ${styles.metricGreen}`}>
            <img src={`${A}/icon-success.svg`} alt="" width={44} height={44} />
            <b className={styles.metricValue}>{channels}</b>
            <span className={styles.metricLabel}>Каналов</span>
          </section>

          <section className={`${styles.metricCard} ${styles.metricGreen}`}>
            <img src={`${A}/icon-check.svg`} alt="" width={44} height={44} />
            <b className={styles.metricValue}>{sentCount}</b>
            <span className={styles.metricLabel}>Опубликовано</span>
          </section>
        </div>

        <div className={styles.filters}>
          <Dropdown label="Период" value={period} options={PERIOD_OPTIONS} onChange={setPeriod} />
          <Dropdown label="Статус" value={status} options={STATUS_OPTIONS} onChange={setStatus} />
          <Dropdown label="Тип" value={type} options={TYPE_OPTIONS} onChange={setType} />

          <label className={styles.search}>
            <IconSearch width={24} height={24} />
            <input
              className={styles.searchInput}
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Поиск по дате или номеру"
            />
          </label>

          <button
            type="button"
            className={styles.addButton}
            onClick={() => setAddOpen(true)}
            disabled={!plan || plan.status === 'missing'}
          >
            <span className={styles.addIcon}>+</span>
            Добавить материал
          </button>
        </div>

        {isError && <p className={styles.state}>{errorMessage ?? 'Не удалось загрузить контент-план.'}</p>}
        {!isError && isLoading && <p className={styles.state}>Загружаем контент-план…</p>}
        {!isError && !isLoading && items.length === 0 && (
          <p className={styles.state}>
            {plan?.status === 'missing' ? 'Контент-план не загружен.' : 'Материалов не найдено.'}
          </p>
        )}

        {!isError && items.length > 0 && (
          <div className={styles.listCard}>
            {items.map((item: PlanItem) => {
              const material = MATERIAL_STATUS[item.status];
              const publication = PUBLISH_STATUS[item.status];
              const { day, month } = dateParts(item.publish_date);

              return (
                <div key={item.id} className={styles.row}>
                  <div className={styles.dateCol}>
                    <b className={styles.dateDay}>{day}</b>
                    <span className={styles.dateMonth}>{month}</span>
                    <span className={styles.dateTime}>{item.time ?? '09:00'}</span>
                  </div>

                  <img className={styles.docIcon} src={`${A}/icon-doc.svg`} alt="" width={48} height={56} />

                  <div className={styles.body}>
                    <p className={styles.title}>{item.title}</p>
                  </div>

                  <span className={`${styles.pill} ${styles[material.tone]}`}>{material.label}</span>

                  <span className={styles.channels}>
                    <img src={`${A}/icon-megaphone-dark.svg`} alt="" width={26} height={26} />
                    {channels} каналов
                  </span>

                  <span className={`${styles.pubPill} ${styles[publication.tone]}`}>
                    {item.status === 'pending' && (
                      <img src={`${A}/icon-clock.svg`} alt="" width={20} height={20} />
                    )}
                    {publication.label}
                  </span>

                  <details className={styles.more}>
                    <summary aria-label="Действия с материалом">•••</summary>
                    <div className={styles.moreMenu}>
                      <a href={`${ROUTES.journalExport}?date=${item.publish_date}`} download>
                        Скачать журнал за дату
                      </a>
                    </div>
                  </details>
                </div>
              );
            })}
          </div>
        )}
      </main>

      {isAddOpen && (
        <div className={styles.overlay} onClick={() => setAddOpen(false)}>
          <form className={styles.modal} onClick={(event) => event.stopPropagation()} onSubmit={submit}>
            <h3 className={styles.modalTitle}>Добавить материал</h3>

            <label className={styles.field}>
              <span>Дата</span>
              <input
                type="date"
                required
                value={form.publish_date}
                onChange={(event) => setForm({ ...form, publish_date: event.target.value })}
              />
            </label>

            <label className={styles.field}>
              <span>Заголовок</span>
              <input
                required
                value={form.title}
                onChange={(event) => setForm({ ...form, title: event.target.value })}
                placeholder="Например, памятка для родителей"
              />
            </label>

            <label className={styles.field}>
              <span>Текст</span>
              <textarea
                required
                rows={4}
                value={form.content}
                onChange={(event) => setForm({ ...form, content: event.target.value })}
                placeholder="Текст публикации"
              />
            </label>

            {saveError && <p className={styles.modalError}>{saveError}</p>}

            <div className={styles.modalActions}>
              <button type="button" className={styles.cancelButton} onClick={() => setAddOpen(false)}>
                Отмена
              </button>
              <button type="submit" className={styles.saveButton} disabled={isSaving}>
                {isSaving ? 'Сохраняем…' : 'Добавить'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
