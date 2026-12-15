import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { DashboardPage } from '@/pages/dashboard';
import { RunsPage } from '@/pages/runs';
import { RunsSearchPage } from '@/pages/runs-search';
import { IssuesPage } from '@/pages/issues';
import { JournalPage } from '@/pages/journal';
import { ContentPlanPage } from '@/pages/content-plan';
import { AdminPage } from '@/pages/admin';
import { LoginPage } from '@/pages/login';
import { NotFoundPage } from '@/pages/not-found';
import { useAuth } from '@/shared/auth/AuthProvider';
import styles from '../App.module.css';

function Loading() {
  return (
    <div className={styles.notice}>
      <span className={styles.loadingText}>Загрузка…</span>
    </div>
  );
}

export function AppRoutes() {
  const { state } = useAuth();
  const { pathname } = useLocation();
  const canOpenAdmin = state.user?.is_chief || state.user?.role === 'curator';

  if (state.status === 'loading') return <Loading />;
  if (state.status === 'pending') return <LoginPage />;
  if (state.status === 'anonymous') {
    if (pathname !== '/login') return <Navigate to="/login" replace />;
    return <LoginPage />;
  }

  const isWide = pathname !== '/login';

  return (
    <div className={isWide ? `${styles.app} ${styles.wide}` : styles.app}>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/login" element={<Navigate to="/" replace />} />
        <Route path="/runs" element={<RunsPage />} />
        <Route path="/runs/search" element={<RunsSearchPage />} />
        <Route path="/runs/all" element={<RunsPage />} />
        <Route path="/runs/filters/period" element={<RunsPage />} />
        <Route path="/runs/filters/status" element={<RunsPage />} />
        <Route path="/runs/:runId" element={<RunsPage />} />
        <Route path="/runs/:runId/:tab/all" element={<RunsPage />} />
        <Route path="/runs/:runId/:tab" element={<RunsPage />} />
        <Route path="/journals" element={<JournalPage />} />
        <Route path="/content-plan" element={<ContentPlanPage />} />
        <Route path="/issues" element={<IssuesPage />} />
        <Route path="/admin" element={canOpenAdmin ? <AdminPage /> : <Navigate to="/" replace />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </div>
  );
}
