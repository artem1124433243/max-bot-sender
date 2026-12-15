import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { useNow } from '@/shared/hooks/useNow';
import { formatDateTime } from '@/shared/lib/date';
import { useAuth } from '@/shared/auth/AuthProvider';
import styles from './Topbar.module.css';

const A = `${import.meta.env.BASE_URL}design`;

interface TopbarProps {
  title: string;
  subtitle: string;
  size?: 'lg' | 'xl';
  online?: boolean;
  actions?: ReactNode;
}

export function Topbar({ title, subtitle, size = 'xl', online = true, actions }: TopbarProps) {
  const now = useNow();
  const { state, logout } = useAuth();
  const canOpenAdmin = state.user?.is_chief || state.user?.role === 'curator';

  return (
    <header className={styles.topbar}>
      <div className={styles.titleBlock}>
        <h1 className={size === 'lg' ? `${styles.title} ${styles.titleLg}` : styles.title}>{title}</h1>
        <p className={styles.subtitle}>{subtitle}</p>
      </div>

      <div className={styles.right}>
        <span className={styles.systemBadge}>
          <span className={online ? styles.systemDot : `${styles.systemDot} ${styles.systemDotOff}`} />
          {online ? 'Система работает' : 'Система не работает'}
        </span>
        <span className={styles.divider} aria-hidden="true" />
        <time className={styles.clock} dateTime={now.toISOString()}>
          <img src={`${A}/icon-clock.svg`} alt="" width={20} height={20} />
          {formatDateTime(now)}
        </time>
        {canOpenAdmin && (
          <Link to="/admin" className={styles.accountButton}>
            Админ панель
          </Link>
        )}
        <button type="button" className={styles.accountButton} onClick={logout}>
          Выйти
        </button>
        {actions}
      </div>
    </header>
  );
}
