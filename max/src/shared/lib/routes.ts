export const RUN_TABS = ['results', 'errors', 'logs'] as const;

export type RunTab = (typeof RUN_TABS)[number];

export function isRunTab(value: string | undefined): value is RunTab {
  return value !== undefined && (RUN_TABS as readonly string[]).includes(value);
}

export const ROUTES = {
  dashboard: '/',
  runs: '/runs',
  runsAll: '/runs/all',
  runsFiltersPeriod: '/runs/filters/period',
  runsFiltersStatus: '/runs/filters/status',
  runsSearch: '/runs/search',
  run: (id: string) => `/runs/${id}`,
  runTab: (id: string, tab: RunTab) => `/runs/${id}/${tab}`,
  runTabAll: (id: string, tab: RunTab) => `/runs/${id}/${tab}/all`,
  journal: '/journals',
  journalExport: `${import.meta.env.BASE_URL}api/v1/publications/export.csv`,
  contentPlan: '/content-plan',
  issues: '/issues',
} as const;
