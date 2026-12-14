import { Link } from 'react-router-dom';
import { ROUTES } from '@/shared/lib/routes';
import styles from './NotFoundState.module.css';

export function NotFoundState() {
  return (
    <div className={styles.page}>
      <div className={styles.card}>
        <span className={styles.code}>404</span>
        <h1 className={styles.title}>Страница ещё не готова</h1>
        <p className={styles.text}>
          Этот раздел пока не реализован. Здесь начнётся разработка новой страницы.
        </p>
        <Link to={ROUTES.dashboard} className={styles.link}>
          Вернуться на главную
        </Link>
      </div>
    </div>
  );
}
