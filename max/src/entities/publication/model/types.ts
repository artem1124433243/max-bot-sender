export type PublicationStatus = 'pending' | 'sent' | 'failed' | 'skipped';

export interface Publication {
  id: number;
  publishDate: string;
  content: string;
  channelId: number;
  status: PublicationStatus;
  error: string | null;
  createdAt: string;
  sentAt: string | null;
  channelTitle: string | null;
}

/** Ответ backend: плоская структура публикации. */
export interface BackendPublication {
  id: number;
  publish_date: string;
  content: string;
  channel_id: number;
  item_id: number | null;
  item_title: string | null;
  status: PublicationStatus;
  error: string | null;
  max_message_id: string | null;
  created_at: string;
  sent_at: string | null;
  channel_title: string | null;
}

export interface PublicationsParams {
  status?: PublicationStatus;
  date?: string;
  limit?: number;
}
