import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { Sidebar } from '@/widgets/sidebar';
import { Topbar } from '@/widgets/topbar';
import { useAuth } from '@/shared/auth/AuthProvider';
import { backendApi } from '@/shared/api/backend';
import type { AuthUser } from '@/shared/auth/session';
import styles from './AdminPage.module.css';

interface Channel {
  id: number;
  title: string;
  max_chat_id: string;
  link: string | null;
  organization: string | null;
  curator_email: string | null;
  is_active: number;
}

interface Curator extends AuthUser {
  channel_ids: number[];
}

interface DiscoveredChannel {
  chat_id: string;
  title: string;
  link: string | null;
  is_channel: number;
}

interface ChannelForm {
  title: string;
  max_chat_id: string;
  link: string;
}

const EMPTY_CHANNEL: ChannelForm = {
  title: '',
  max_chat_id: '',
  link: '',
};

interface CuratorForm {
  first_name: string;
  max_contact: string;
  channel_ids: number[];
}

const EMPTY_CURATOR: CuratorForm = {
  first_name: '',
  max_contact: '',
  channel_ids: [],
};

const ROLE_LABELS: Record<AuthUser['role'], string> = {
  chief_admin: 'Главный админ',
  curator: 'Куратор',
};

export function AdminPage() {
  const { state, logout } = useAuth();
  const me = state.user;
  const isChief = me?.is_chief ?? false;

  const [curators, setCurators] = useState<Curator[]>([]);
  const [channels, setChannels] = useState<Channel[]>([]);
  const [discovered, setDiscovered] = useState<DiscoveredChannel[]>([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [curatorForm, setCuratorForm] = useState<CuratorForm>(EMPTY_CURATOR);
  const [editingCurator, setEditingCurator] = useState<Curator | null>(null);

  const [channelForm, setChannelForm] = useState<ChannelForm>(EMPTY_CHANNEL);
  const [editingChannel, setEditingChannel] = useState<Channel | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (isChief) {
        const [usersResponse, channelsResponse, discoveredResponse] = await Promise.all([
          backendApi.get<{ items: Curator[] }>('/admin/users'),
          backendApi.get<{ items: Channel[] }>('/channels'),
          backendApi.get<{ items: DiscoveredChannel[] }>('/channels/discovered'),
        ]);
        setCurators(usersResponse.items);
        setChannels(channelsResponse.items);
        setDiscovered(discoveredResponse.items);
      } else {
        const channelsResponse = await backendApi.get<{ items: Channel[] }>('/channels');
        setCurators([]);
        setChannels(channelsResponse.items);
        setDiscovered([]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось загрузить админку');
    } finally {
      setLoading(false);
    }
  }, [isChief]);

  useEffect(() => {
    void load();
  }, [load]);

  async function run(action: () => Promise<unknown>, success: string) {
    setError(null);
    setMessage(null);
    try {
      await action();
      setMessage(success);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось выполнить действие');
    }
  }

  function resetCuratorForm() {
    setEditingCurator(null);
    setCuratorForm(EMPTY_CURATOR);
  }

  async function saveCurator(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const payload = {
      first_name: curatorForm.first_name,
      max_contact: curatorForm.max_contact,
      channel_ids: curatorForm.channel_ids,
    };
    if (editingCurator) {
      await run(
        () => backendApi.put(`/admin/users/${editingCurator.id}`, payload),
        'Куратор обновлён',
      );
    } else {
      await run(() => backendApi.post('/admin/users', payload), 'Куратор добавлен');
    }
    resetCuratorForm();
  }

  function startEditCurator(curator: Curator) {
    setEditingCurator(curator);
    setCuratorForm({
      first_name: curator.first_name,
      max_contact: curator.phone || (curator.user_id ? String(curator.user_id) : ''),
      channel_ids: curator.channel_ids,
    });
  }

  function toggleCuratorChannel(channelId: number) {
    setCuratorForm((current) => ({
      ...current,
      channel_ids: current.channel_ids.includes(channelId)
        ? current.channel_ids.filter((value) => value !== channelId)
        : [...current.channel_ids, channelId],
    }));
  }

  function channelTitles(ids: number[]): string[] {
    return ids
      .map((id) => channels.find((channel) => channel.id === id))
      .filter((channel): channel is Channel => Boolean(channel))
      .map((channel) => `${channel.title} · ID ${channel.max_chat_id}`);
  }

  async function addChannel(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await run(() => backendApi.post('/channels', channelForm), 'Канал добавлен');
    setChannelForm(EMPTY_CHANNEL);
  }

  async function saveChannel(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingChannel) return;
    await run(
      () => backendApi.put(`/channels/${editingChannel.id}`, channelForm),
      'Канал обновлён',
    );
    setEditingChannel(null);
    setChannelForm(EMPTY_CHANNEL);
  }

  function editChannel(channel: Channel) {
    setEditingChannel(channel);
    setChannelForm({
      title: channel.title,
      max_chat_id: channel.max_chat_id,
      link: channel.link ?? '',
    });
  }

  async function copyId(value: string) {
    try {
      await navigator.clipboard.writeText(value);
      setMessage(`ID ${value} скопирован`);
      setError(null);
    } catch {
      setError('Не удалось скопировать ID');
    }
  }

  return (
    <div className={styles.page}>
      <Sidebar />
      <main className={styles.main}>
        <div className={styles.topbarWrap}>
          <Topbar
            title={isChief ? 'Админка' : 'Реестр каналов'}
            subtitle={isChief ? 'Кураторы, назначение каналов и реестр' : 'Добавление своих каналов'}
          />
        </div>

        {message && <p className={styles.success}>{message}</p>}
        {error && <p className={styles.error}>{error}</p>}
        {loading && <p className={styles.state}>Загружаем данные…</p>}

        <div className={`${styles.columns} ${!isChief ? styles.single : ''}`}>
          {isChief && (
          <section className={styles.card}>
            <div className={styles.cardHead}>
              <h2>Кураторы</h2>
              <span>{curators.length}</span>
            </div>

            <div className={styles.list}>
              {curators.map((curator) => {
                const titles = channelTitles(curator.channel_ids);
                return (
                  <div key={curator.id} className={styles.userRow}>
                    <div className={styles.userInfo}>
                      <b>{curator.first_name}</b>
                      {curator.email && <span>{curator.email}</span>}
                      <span>
                        {[
                          curator.phone ? `MAX телефон ${curator.phone}` : '',
                          curator.user_id ? `MAX ID ${curator.user_id}` : '',
                        ]
                          .filter(Boolean)
                          .join(' · ') ||
                          (curator.email
                            ? `MAX не привязан — куратору нужно открыть бота и отправить /bind ${curator.email}`
                            : 'MAX не привязан — укажите телефон или ID MAX')}
                      </span>
                    </div>
                    <span className={curator.has_access ? styles.accessOn : styles.accessOff}>
                      {curator.has_access ? 'Доступ есть' : 'Нет доступа'}
                    </span>
                    <div className={styles.channelBadges}>
                      {titles.length ? (
                        titles.map((title) => (
                          <span key={title} className={styles.channelBadge}>
                            {title}
                          </span>
                        ))
                      ) : (
                        <span className={styles.hint}>Каналы не назначены</span>
                      )}
                    </div>
                    <div className={styles.actions}>
                      <button type="button" onClick={() => startEditCurator(curator)}>
                        Изменить
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          run(
                            () => backendApi.post(`/admin/users/${curator.id}/access`, {
                              has_access: !curator.has_access,
                            }),
                            curator.has_access ? 'Доступ отозван' : 'Доступ выдан',
                          )
                        }
                      >
                        {curator.has_access ? 'Отозвать' : 'Выдать'}
                      </button>
                      <button
                        type="button"
                        className={styles.danger}
                        onClick={() =>
                          run(
                            () => backendApi.delete(`/admin/users/${curator.id}`),
                            'Куратор удалён',
                          )
                        }
                      >
                        Удалить
                      </button>
                    </div>
                  </div>
                );
              })}
              {!curators.length && !loading && (
                <p className={styles.hint}>Кураторов пока нет — добавьте первого ниже.</p>
              )}
            </div>

            <form className={styles.form} onSubmit={saveCurator}>
              <h3>{editingCurator ? 'Изменить куратора' : 'Добавить куратора'}</h3>
              <div className={styles.formGrid}>
                <input
                  required
                  value={curatorForm.first_name}
                  onChange={(event) =>
                    setCuratorForm({ ...curatorForm, first_name: event.target.value })
                  }
                  placeholder="Имя"
                />
                <input
                  value={curatorForm.max_contact}
                  onChange={(event) =>
                    setCuratorForm({ ...curatorForm, max_contact: event.target.value })
                  }
                  placeholder="Телефон или ID MAX"
                />
              </div>
              <div className={styles.fieldLabel}>
                Каналы куратора ({curatorForm.channel_ids.length} из {channels.length})
              </div>
              <div className={styles.channelPicker}>
                {channels.map((channel) => (
                  <label
                    key={channel.id}
                    className={
                      curatorForm.channel_ids.includes(channel.id)
                        ? `${styles.channelOption} ${styles.channelOptionChecked}`
                        : styles.channelOption
                    }
                  >
                    <input
                      type="checkbox"
                      checked={curatorForm.channel_ids.includes(channel.id)}
                      onChange={() => toggleCuratorChannel(channel.id)}
                    />
                    <span>{channel.title}</span>
                    <small>ID {channel.max_chat_id}</small>
                  </label>
                ))}
                {!channels.length && (
                  <p className={styles.hint}>Сначала добавьте каналы в реестр справа.</p>
                )}
              </div>
              <div className={styles.formActions}>
                <button type="submit">{editingCurator ? 'Сохранить' : 'Добавить куратора'}</button>
                {editingCurator && (
                  <button type="button" className={styles.cancel} onClick={resetCuratorForm}>
                    Отмена
                  </button>
                )}
              </div>
            </form>
          </section>
          )}

          <section className={styles.card}>
            <div className={styles.cardHead}>
              <h2>Реестр каналов</h2>
              <span>{channels.length}</span>
            </div>

            <div className={styles.list}>
              {channels.map((channel) => (
                <div key={channel.id} className={styles.channelRow}>
                  <div className={styles.userInfo}>
                    <b>{channel.title}</b>
                    <span>ID {channel.max_chat_id}</span>
                    {channel.link && (
                      <a className={styles.linkLine} href={channel.link} target="_blank" rel="noreferrer">
                        {channel.link}
                      </a>
                    )}
                  </div>
                  <span className={channel.is_active ? styles.accessOn : styles.accessOff}>
                    {channel.is_active ? 'Активен' : 'Выключен'}
                  </span>
                  <div className={styles.actions}>
                    <button type="button" onClick={() => void copyId(channel.max_chat_id)}>
                      Копировать ID
                    </button>
                    {isChief && (
                      <>
                        <button type="button" onClick={() => editChannel(channel)}>
                          Изменить
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            run(
                              () => backendApi.post(`/channels/${channel.id}/toggle`, {
                                has_access: !channel.is_active,
                              }),
                              channel.is_active ? 'Канал выключен' : 'Канал включён',
                            )
                          }
                        >
                          {channel.is_active ? 'Выключить' : 'Включить'}
                        </button>
                        <button
                          type="button"
                          className={styles.danger}
                          onClick={() =>
                            run(() => backendApi.delete(`/channels/${channel.id}`), 'Канал удалён')
                          }
                        >
                          Удалить
                        </button>
                      </>
                    )}
                  </div>
                </div>
              ))}
              {!channels.length && !loading && (
                <p className={styles.hint}>В реестре пока нет каналов.</p>
              )}
            </div>

            {isChief && (
              <button
                type="button"
                className={styles.loadRegistry}
                onClick={() => run(() => backendApi.post('/channels/load'), 'Реестр загружен')}
              >
                Загрузить реестр из файла
              </button>
            )}

            <form className={styles.form} onSubmit={editingChannel ? saveChannel : addChannel}>
              <h3>{editingChannel ? 'Изменить канал' : 'Добавить канал'}</h3>
              <div className={styles.formGrid}>
                <input
                  required
                  value={channelForm.title}
                  onChange={(event) => setChannelForm({ ...channelForm, title: event.target.value })}
                  placeholder="Название"
                />
                <input
                  value={channelForm.max_chat_id}
                  onChange={(event) =>
                    setChannelForm({ ...channelForm, max_chat_id: event.target.value })
                  }
                  placeholder="ID канала (если известен)"
                />
                <input
                  value={channelForm.link}
                  onChange={(event) => setChannelForm({ ...channelForm, link: event.target.value })}
                  placeholder="Ссылка на канал"
                />
                <button type="submit">{editingChannel ? 'Сохранить' : 'Добавить'}</button>
                {editingChannel && (
                  <button
                    type="button"
                    className={styles.cancel}
                    onClick={() => {
                      setEditingChannel(null);
                      setChannelForm(EMPTY_CHANNEL);
                    }}
                  >
                    Отмена
                  </button>
                )}
              </div>
              <p className={styles.hint}>
                Можно указать ID или ссылку: если бот уже добавлен в канал, его ID определится
                автоматически.
                {isChief &&
                  ' Иначе добавьте бота администратором в канал — он пришлёт ID в чат главному администратору и канал появится в списке «Найдены ботом» ниже.'}
              </p>
            </form>
          </section>

          {isChief && (
          <section className={`${styles.card} ${styles.wide} ${styles.discoveredCard}`}>
            <div className={styles.cardHead}>
              <h2>Найдены ботом</h2>
              <span>{discovered.length}</span>
            </div>
            <div className={styles.list}>
              {discovered.map((item) => (
                <div key={item.chat_id} className={`${styles.channelRow} ${styles.discoveredRow}`}>
                  <div className={styles.userInfo}>
                    <b>{item.title}</b>
                    <span className={styles.discoveredId}>ID {item.chat_id}</span>
                    {item.link && (
                      <a
                        className={styles.linkLine}
                        href={item.link}
                        target="_blank"
                        rel="noreferrer"
                      >
                        {item.link}
                      </a>
                    )}
                  </div>
                  <div className={styles.actions}>
                    <button type="button" onClick={() => void copyId(item.chat_id)}>
                      Копировать ID
                    </button>
                    <button
                      type="button"
                      className={styles.promote}
                      onClick={() =>
                        run(
                          () => backendApi.post(`/channels/discovered/${encodeURIComponent(item.chat_id)}`),
                          'Канал добавлен в реестр',
                        )
                      }
                    >
                      Добавить в реестр
                    </button>
                  </div>
                </div>
              ))}
              {!discovered.length && !loading && (
                <p className={styles.hint}>
                  Пока пусто. Добавьте бота в канал или группу — здесь появится ID для реестра.
                </p>
              )}
            </div>
          </section>
          )}
        </div>

        <div className={styles.footerBar}>
          <span>
            Вы вошли как <b>{me?.first_name || me?.email || 'пользователь'}</b> (
            {me ? ROLE_LABELS[me.role] : ''})
          </span>
          <button type="button" className={styles.cancel} onClick={logout}>
            Выйти
          </button>
        </div>
      </main>
    </div>
  );
}
