import { Route, Routes, useLocation } from 'react-router-dom';
import { DashboardPage } from '@/pages/dashboard';
import { RunsPage } from '@/pages/runs';
import { RunsSearchPage } from '@/pages/runs-search';
import { IssuesPage } from '@/pages/issues';
import { JournalPage } from '@/pages/journal';
import { ContentPlanPage } from '@/pages/content-plan';
import { NotFoundPage } from '@/pages/not-found';
import styles from '../App.module.css';

export function AppRoutes() {
  const { pathname } = useLocation();
  const isWide =
    pathname === '/' ||
    pathname.startsWith('/runs') ||
    pathname.startsWith('/issues') ||
    pathname.startsWith('/journals') ||
    pathname.startsWith('/content-plan');

  return (
    <div className={isWide ? `${styles.app} ${styles.wide}` : styles.app}>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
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
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </div>
  );
}
