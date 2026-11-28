/** "2026-11-28" as "28 Nov". Built from parts, so the time zone cannot shift the day. */
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number);
  return new Date(year, month - 1, day).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
}
