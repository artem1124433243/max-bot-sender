import { useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { Sidebar } from '@/widgets/sidebar';
import { Topbar } from '@/widgets/topbar';
import { IconChevronDown, IconSearch } from '@/shared/ui/icons';
import { RichEditor } from '@/shared/ui/RichEditor';
import { ROUTES } from '@/shared/lib/routes';
import { backendApi } from '@/shared/api/backend';
import { withToken } from '@/shared/auth/session';
import { useContentPlan } from '@/entities/content-plan';
import type { Channel, PlanItem, PlanItemStatus } from '@/entities/content-plan';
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

interface EditorForm {
  publish_date: string;
  title: string;
  content: string;
  channel_ids: number[];
  image: string;
  image_name: string;
}

function pad(value: number): string {
  return String(value).padStart(2, '0');
}

function todayIso(): string {
  const now = new Date();
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

function defaultPublishAt(): string {
  return `${todayIso()}T09:00`;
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

function activeChannels(channels: Channel[]): number[] {
  return channels.filter((channel) => channel.is_active).map((channel) => channel.id);
}

export function ContentPlanPage() {
  const { data, isLoading, isError, errorMessage, refetch } = useContentPlan();
  const [period, setPeriod] = useState<PeriodKey>('week');
  const [status, setStatus] = useState<StatusKey>('all');
  const [type, setType] = useState<TypeKey>('all');
  const [query, setQuery] = useState('');
  const [isEditorOpen, setEditorOpen] = useState(false);
  const [editing, setEditing] = useState<PlanItem | null>(null);
  const [isSaving, setSaving] = useState(false);
  const [isRunning, setRunning] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [form, setForm] = useState<EditorForm>({
    publish_date: defaultPublishAt(),
    title: '',
    content: '',
    channel_ids: [],
    image: '',
    image_name: '',
  });

  const plan = data?.plan;
  const summary = data?.summary;
  const allItems = data?.items ?? [];
  const channels = useMemo(() => data?.channels ?? [], [data?.channels]);
  const channelsTotal = summary?.channels ?? 0;
  const activeCount = channels.filter((channel) => channel.is_active).length;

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

  function openCreate() {
    setEditing(null);
    setSaveError(null);
    setForm({
      publish_date: defaultPublishAt(),
      title: '',
      content: '',
      channel_ids: activeChannels(channels),
      image: '',
      image_name: '',
    });
    setEditorOpen(true);
  }

  function openEdit(item: PlanItem) {
    setEditing(item);
    setSaveError(null);
    setForm({
      publish_date: item.publish_at ?? `${item.publish_date}T${item.time ?? '09:00'}`,
      title: item.title,
      content: item.content,
      channel_ids: item.channel_ids.length ? item.channel_ids : activeChannels(channels),
      image: '',
      image_name: item.image_name || '',
    });
    setEditorOpen(true);
  }

  function closeEditor() {
    if (isSaving) return;
    setEditorOpen(false);
    setEditing(null);
    setSaveError(null);
  }

  function toggleChannel(id: number) {
    setForm((current) => ({
      ...current,
      channel_ids: current.channel_ids.includes(id)
        ? current.channel_ids.filter((value) => value !== id)
        : [...current.channel_ids, id],
    }));
  }

  function pickImage(file: File | undefined) {
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setSaveError('Выберите файл изображения');
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setSaveError('Изображение больше 10 МБ');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      setForm((current) => ({
        ...current,
        image: String(reader.result || ''),
        image_name: file.name,
      }));
      setSaveError(null);
    };
    reader.readAsDataURL(file);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!form.channel_ids.length) {
      setSaveError('Выберите хотя бы один канал');
      return;
    }
    if (!form.image_name && !form.image && editing?.image) {
      // keep existing image
    }
    setSaving(true);
    setSaveError(null);
    try {
      const payload: Record<string, unknown> = {
        publish_date: form.publish_date,
        title: form.title,
        content: form.content,
        channel_ids: form.channel_ids,
        image_name: form.image_name,
      };
      if (form.image) payload.image = form.image;
      if (!form.image && editing && !form.image_name) payload.image = '';

      if (editing) {
        await backendApi.put(`/plans/items/${editing.id}`, payload);
      } else {
        await backendApi.post('/plans/items', payload);
      }
      setEditorOpen(false);
      setEditing(null);
      setPeriod('all');
      setNotice(editing ? 'Публикация обновлена' : 'Материал добавлен');
      refetch();
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : 'Не удалось сохранить материал');
    } finally {
      setSaving(false);
    }
  }

  async function runItem(item: PlanItem) {
    setSaving(true);
    setRunning(true);
    setNotice(null);
    try {
      const result = await backendApi.post<{
        status: string;
        total?: number;
        sent?: number;
        failed?: number;
      }>(`/plans/items/${item.id}/run`);
      setNotice(
        `Публикация: ${result.status}. Каналов: ${result.total ?? 0}, успешно: ${result.sent ?? 0}, ошибок: ${result.failed ?? 0}`,
      );
      refetch();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Не удалось опубликовать материал');
    } finally {
      setSaving(false);
      setRunning(false);
    }
  }

  async function deleteItem(item: PlanItem) {
    if (!window.confirm('Удалить материал из контент-плана?')) return;
    try {
      await backendApi.delete(`/plans/items/${item.id}`);
      setNotice('Материал удалён');
      refetch();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Не удалось удалить материал');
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
                {allItems.length} публикаций · {channelsTotal} каналов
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
            <b className={styles.metricValue}>{activeCount}</b>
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
              placeholder="Поиск по материалам"
            />
          </label>
          <button type="button" className={styles.addButton} onClick={openCreate}>
            <span className={styles.addIcon}>+</span>
            Добавить материал
          </button>
        </div>

        {notice && <p className={styles.notice}>{notice}</p>}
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
              const itemChannels = item.channel_ids.length || channelsTotal;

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
                    {itemChannels} каналов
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
                      <button
                        type="button"
                        onClick={(event) => {
                          event.currentTarget.closest('details')?.removeAttribute('open');
                          openEdit(item);
                        }}
                      >
                        Настройки публикации
                      </button>
                      <button
                        type="button"
                        disabled={isRunning}
                        onClick={(event) => {
                          event.currentTarget.closest('details')?.removeAttribute('open');
                          void runItem(item);
                        }}
                      >
                        Опубликовать сейчас
                      </button>
                      <a
                        href={withToken(`${ROUTES.journalExport}?date=${item.publish_date}`)}
                        download
                      >
                        Скачать журнал за дату
                      </a>
                      <button
                        type="button"
                        className={styles.dangerItem}
                        onClick={(event) => {
                          event.currentTarget.closest('details')?.removeAttribute('open');
                          void deleteItem(item);
                        }}
                      >
                        Удалить
                      </button>
                    </div>
                  </details>
                </div>
              );
            })}
          </div>
        )}
      </main>

      {isEditorOpen && (
        <div className={styles.overlay} onClick={closeEditor}>
          <form className={styles.modal} onClick={(event) => event.stopPropagation()} onSubmit={submit}>
            <h3 className={styles.modalTitle}>
              {editing ? 'Настройки публикации' : 'Добавить материал'}
            </h3>

            <div className={styles.modalGrid}>
              <label className={styles.field}>
                <span>Дата и время публикации</span>
                <input
                  type="datetime-local"
                  step={60}
                  required
                  value={form.publish_date}
                  onChange={(event) => setForm({ ...form, publish_date: event.target.value })}
                />
                <small className={styles.hint}>Выберите дату и время, когда материал должен выйти</small>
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
            </div>

            <div className={styles.field}>
              <span>Содержимое</span>
              <RichEditor
                value={form.content}
                onChange={(content) => setForm((current) => ({ ...current, content }))}
                placeholder="Текст публикации. Можно использовать **жирный**, *курсив*, ## заголовок, > цитату."
              />
            </div>

            <div className={styles.field}>
              <span>Каналы публикации ({form.channel_ids.length} из {activeCount})</span>
              <div className={styles.channelPicker}>
                {channels.map((channel) => (
                  <label
                    key={channel.id}
                    className={[
                      styles.channelOption,
                      !channel.is_active ? styles.channelOptionOff : '',
                      form.channel_ids.includes(channel.id) ? styles.channelOptionChecked : '',
                    ]
                      .filter(Boolean)
                      .join(' ')}
                  >
                    <input
                      type="checkbox"
                      disabled={!channel.is_active}
                      checked={form.channel_ids.includes(channel.id)}
                      onChange={() => toggleChannel(channel.id)}
                    />
                    <span>{channel.title}</span>
                    <small>{channel.max_chat_id}</small>
                  </label>
                ))}
                {channels.length === 0 && <p className={styles.hint}>В реестре нет каналов.</p>}
              </div>
              <div className={styles.channelActions}>
                <button
                  type="button"
                  onClick={() => setForm({ ...form, channel_ids: activeChannels(channels) })}
                >
                  Выбрать все
                </button>
                <button type="button" onClick={() => setForm({ ...form, channel_ids: [] })}>
                  Снять все
                </button>
              </div>
            </div>

            <div className={styles.field}>
              <span>Картинка</span>
              <div className={styles.imageRow}>
                <input
                  type="file"
                  accept="image/*"
                  onChange={(event) => pickImage(event.target.files?.[0])}
                />
                {(form.image || (editing?.image && form.image_name)) && (
                  <>
                    <img
                      className={styles.imagePreview}
                      src={
                        form.image ||
                        withToken(`${import.meta.env.BASE_URL}api/v1/uploads/${editing?.image}`)
                      }
                      alt="Превью"
                    />
                    <button
                      type="button"
                      className={styles.removeImage}
                      onClick={() => setForm({ ...form, image: '', image_name: '' })}
                    >
                      Убрать
                    </button>
                  </>
                )}
              </div>
              <p className={styles.hint}>PNG, JPEG, GIF, WebP или BMP, до 10 МБ.</p>
            </div>

            {saveError && <p className={styles.modalError}>{saveError}</p>}

            <div className={styles.modalActions}>
              <button type="button" className={styles.cancelButton} onClick={closeEditor}>
                Отмена
              </button>
              <button type="submit" className={styles.saveButton} disabled={isSaving}>
                {isSaving ? 'Сохраняем…' : editing ? 'Сохранить' : 'Добавить'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
