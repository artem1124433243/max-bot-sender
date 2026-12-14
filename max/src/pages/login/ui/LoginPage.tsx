import { useState } from 'react';
import type { FormEvent } from 'react';
import { useAuth } from '@/shared/auth/AuthProvider';
import styles from './LoginPage.module.css';

const A = `${import.meta.env.BASE_URL}design`;

export function LoginPage() {
  const { state, login, cancelPending } = useAuth();
  const [token, setToken] = useState('');

  const pending = state.status === 'pending' ? state.pending : undefined;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await login(token);
  }

  return (
    <div className={styles.page}>
      <div className={styles.card}>
        <img className={styles.logo} src={`${A}/logo.svg`} alt="Пульс — робот публикаций" />

        {pending ? (
          <div className={styles.pending}>
            <div className={styles.spinner} aria-hidden="true" />
            <h1 className={styles.title}>Подтвердите вход в MAX</h1>
            <p className={styles.text}>
              Мы отправили сообщение в бота с кнопками «Подтвердить» и «Отклонить».
            </p>
            <dl className={styles.meta}>
              <div>
                <dt>IP</dt>
                <dd>{pending.ip_mask}</dd>
              </div>
              <div>
                <dt>Город</dt>
                <dd>{pending.city}</dd>
              </div>
            </dl>
            <p className={styles.note}>Если сообщение не пришло — откройте чат с ботом «Пульс».</p>
            <button type="button" className={styles.secondary} onClick={cancelPending}>
              Отменить
            </button>
          </div>
        ) : (
          <form className={styles.form} onSubmit={submit}>
            <h1 className={styles.title}>Вход в панель</h1>
            <p className={styles.text}>
              Введите персональный токен. Его можно получить в боте командой /token или кнопкой
              «Мой токен».
            </p>
            <label className={styles.field}>
              <span>Токен</span>
              <input
                autoFocus
                required
                value={token}
                onChange={(event) => setToken(event.target.value)}
                placeholder="Вставьте токен"
                autoComplete="off"
              />
            </label>
            {state.status === 'loading' && <p className={styles.loading}>Проверяем токен…</p>}
            {state.status === 'anonymous' && state.error && (
              <p className={styles.error}>{state.error}</p>
            )}
            <button type="submit" className={styles.primary} disabled={state.status === 'loading'}>
              Войти
            </button>
            <p className={styles.note}>
              После ввода токена MAX попросит подтвердить вход кнопкой в боте.
            </p>
          </form>
        )}
      </div>
    </div>
  );
}
