import { BrowserRouter } from 'react-router-dom';
import { useMaxApp } from '@/shared/hooks/useMaxApp';
import { AppRoutes } from './router/AppRoutes';
import styles from './App.module.css';

export default function App() {
  const max = useMaxApp();

  if (max.state.status === 'loading') {
    return (
      <div className={styles.notice}>
        <span className={styles.loadingText}>Загрузка…</span>
      </div>
    );
  }

  if (max.state.status === 'unavailable' && !max.isInMax) {
    return (
      <div className={styles.notice}>
        <h1 className={styles.noticeTitle}>Вне МАКС</h1>
        <p className={styles.noticeText}>
          Приложение работает внутри бота мессенджера МАКС. Откройте его через чат-бота, чтобы увидеть
          данные.
        </p>
      </div>
    );
  }

  if (max.state.status === 'error') {
    return (
      <div className={styles.notice}>
        <h1 className={styles.noticeTitle}>Что-то пошло не так</h1>
        <p className={styles.noticeText}>
          {max.error ?? max.state.reason ?? 'Неизвестная ошибка.'}
        </p>
        <button type="button" className={styles.retry} onClick={max.reload}>
          Повторить
        </button>
      </div>
    );
  }

  return (
    <BrowserRouter basename={import.meta.env.BASE_URL}>
      <AppRoutes />
    </BrowserRouter>
  );
}
