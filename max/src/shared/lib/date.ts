function pad(value: number): string {
  return String(value).padStart(2, '0');
}

/** Текущая дата и время в формате «15.11.2026 09:18». */
export function formatDateTime(date: Date): string {
  const day = pad(date.getDate());
  const month = pad(date.getMonth() + 1);
  const hours = pad(date.getHours());
  const minutes = pad(date.getMinutes());

  return `${day}.${month}.${date.getFullYear()} ${hours}:${minutes}`;
}
