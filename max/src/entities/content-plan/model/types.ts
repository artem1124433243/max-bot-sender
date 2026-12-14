export type PlanStatus = 'actual' | 'expired' | 'planned' | 'missing';

export type PlanItemStatus = 'sent' | 'failed' | 'pending';

export interface PlanInfo {
  id?: number;
  period_start?: string;
  period_end?: string;
  status: PlanStatus;
  label: string;
  note: string;
  items?: number;
}

export interface PlanItem {
  id: number;
  plan_id: number;
  publish_date: string;
  time?: string;
  title: string;
  content: string;
  publications_total: number;
  publications_sent: number | null;
  publications_failed: number | null;
  status: PlanItemStatus;
}

export interface ContentPlanSummary {
  items: number;
  channels: number;
  publications: number;
  sent: number;
  failed: number;
}

export interface ContentPlanData {
  plan: PlanInfo;
  items: PlanItem[];
  summary: ContentPlanSummary;
}
