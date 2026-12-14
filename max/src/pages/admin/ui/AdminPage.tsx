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
  organization: string | null;
  curator_email: string | null;
  is_active: number;
}

interface ChannelForm {
  title: string;
  max_chat_id: string;
  organization: string;
  curator_email: string;
}

const EMPTY_CHANNEL: ChannelForm = {
  title: '',
  max_chat_id: '',
  organization: '',
  curator_email: '',
};

const ROLE_LABELS: Record<AuthUser['role'], string> = {
  chief_admin: 'Главный админ',
  admin: 'Админ',
  user: 'Пользователь',
};

export function AdminPage() {
  const { state, logout } = useAuth();
  const me = state.user;
  const isChief = me?.is_chief ?? false;

  const [users, setUsers] = useState<AuthUser[]>([]);
  const [channels, setChannels] = useState<Channel[]>([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [identifier, setIdentifier] = useState('');
  const [firstName, setFirstName] = useState('');
  const [makeAdmin, setMakeAdmin] = useState(false);

  const [channelForm, setChannelForm] = useState<ChannelForm>(EMPTY_CHANNEL);
  const [editingChannel, setEditingChannel] = useState<Channel | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [usersResponse, channelsResponse] = await Promise.all([
        backendApi.get<{ items: AuthUser[] }>('/admin/users'),
        backendApi.get<{ items: Channel[] }>('/channels'),
      ]);
      setUsers(usersResponse.items);
      setChannels(channelsResponse.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось загрузить админку');
    } finally {
      setLoading(false);
    }
  }, []);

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

  async function addUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await run(
      () =>
        backendApi.post('/admin/users', {
          identifier,
          first_name: firstName,
          role: makeAdmin ? 'admin' : 'user',
          has_access: true,
        }),
      makeAdmin ? 'Администратор добавлен' : 'Пользователь добавлен',
    );
    setIdentifier('');
    setFirstName('');
    setMakeAdmin(false);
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
      organization: channel.organization ?? '',
      curator_email: channel.curator_email ?? '',
    });
  }

  return (
    <div className={styles.page}>
      <Sidebar />
      <main className={styles.main}>
        <div className={styles.topbarWrap}>
          <Topbar title="Админка" subtitle="Доступы, администраторы и реестр каналов" />
        </div>

        {message && <p className={styles.success}>{message}</p>}
        {error && <p className={styles.error}>{error}</p>}
        {loading && <p className={styles.state}>Загружаем данные…</p>}

        <div className={styles.columns}>
          <section className={styles.card}>
            <div className={styles.cardHead}>
              <h2>Пользователи</h2>
              <span>{users.length}</span>
            </div>

            <div className={styles.list}>
              {users.map((user) => (
                <div key={user.id} className={styles.userRow}>
                  <div className={styles.userInfo}>
                    <b>{user.first_name || user.phone || `ID ${user.id}`}</b>
                    <span>
                      {user.phone || 'телефон не привязан'}
                      {user.user_id ? ` · MAX ${user.user_id}` : ''}
                    </span>
                  </div>
                  <span className={styles.role}>{ROLE_LABELS[user.role]}</span>
                  <span className={user.has_access ? styles.accessOn : styles.accessOff}>
                    {user.has_access ? 'Доступ есть' : 'Нет доступа'}
                  </span>
                  <div className={styles.actions}>
                    {!user.is_chief && (
                      <>
                        <button
                          type="button"
                          onClick={() =>
                            run(
                              () => backendApi.post(`/admin/users/${user.id}/access`, {
                                has_access: !user.has_access,
                              }),
                              user.has_access ? 'Доступ отозван' : 'Доступ выдан',
                            )
                          }
                        >
                          {user.has_access ? 'Отозвать' : 'Выдать'}
                        </button>
                        {isChief && !user.is_admin && (
                          <button
                            type="button"
                            onClick={() =>
                              run(
                                () => backendApi.post(`/admin/users/${user.id}/role`, { role: 'admin' }),
                                'Назначен администратором',
                              )
                            }
                          >
                            Сделать админом
                          </button>
                        )}
                        {isChief && user.is_admin && (
                          <button
                            type="button"
                            onClick={() =>
                              run(
                                () => backendApi.post(`/admin/users/${user.id}/role`, { role: 'user' }),
                                'Снят с администраторов',
                              )
                            }
                          >
                            Снять админа
                          </button>
                        )}
                        <button
                          type="button"
                          className={styles.danger}
                          onClick={() =>
                            run(
                              () => backendApi.delete(`/admin/users/${user.id}`),
                              'Пользователь удалён',
                            )
                          }
                        >
                          Удалить
                        </button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <form className={styles.form} onSubmit={addUser}>
              <h3>Добавить пользователя</h3>
              <div className={styles.formGrid}>
                <input
                  required
                  value={identifier}
                  onChange={(event) => setIdentifier(event.target.value)}
                  placeholder="Телефон +7… или ID MAX"
                />
                <input
                  value={firstName}
                  onChange={(event) => setFirstName(event.target.value)}
                  placeholder="Имя"
                />
                {isChief && (
                  <label className={styles.checkbox}>
                    <input
                      type="checkbox"
                      checked={makeAdmin}
                      onChange={(event) => setMakeAdmin(event.target.checked)}
                    />
                    Сразу администратор
                  </label>
                )}
                <button type="submit">Добавить</button>
              </div>
            </form>
          </section>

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
                    <span>
                      {channel.max_chat_id}
                      {channel.organization ? ` · ${channel.organization}` : ''}
                    </span>
                  </div>
                  <span className={channel.is_active ? styles.accessOn : styles.accessOff}>
                    {channel.is_active ? 'Активен' : 'Выключен'}
                  </span>
                  <div className={styles.actions}>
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
                  </div>
                </div>
              ))}
            </div>

            <button
              type="button"
              className={styles.loadRegistry}
              onClick={() => run(() => backendApi.post('/channels/load'), 'Реестр загружен')}
            >
              Загрузить реестр из файла
            </button>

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
                  required
                  value={channelForm.max_chat_id}
                  onChange={(event) =>
                    setChannelForm({ ...channelForm, max_chat_id: event.target.value })
                  }
                  placeholder="MAX chat ID"
                />
                <input
                  value={channelForm.organization}
                  onChange={(event) =>
                    setChannelForm({ ...channelForm, organization: event.target.value })
                  }
                  placeholder="Организация"
                />
                <input
                  value={channelForm.curator_email}
                  onChange={(event) =>
                    setChannelForm({ ...channelForm, curator_email: event.target.value })
                  }
                  placeholder="E-mail куратора"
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
            </form>
          </section>
        </div>

        <div className={styles.footerBar}>
          <span>
            Вы вошли как <b>{me?.first_name || me?.phone || 'пользователь'}</b> ({me?.role})
          </span>
          <button type="button" className={styles.cancel} onClick={logout}>
            Выйти
          </button>
        </div>
      </main>
    </div>
  );
}
