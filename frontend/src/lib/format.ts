import { getLang } from './i18n';

/** "2026-12-03" as "3 दिस॰" or "3 Dec", for lists of dates. */
export function formatShortDate(iso: string): string {
  return format(iso, 'short');
}

/** "2026-11-28" as "28 नवंबर" or "28 November". Built from parts, so no time zone shift. */
export function formatDate(iso: string): string {
  return format(iso, 'long');
}

function format(iso: string, monthStyle: 'long' | 'short'): string {
  const [year, month, day] = iso.split('-').map(Number);
  const locale = getLang() === 'hi' ? 'hi-IN' : 'en-IN';
  return new Date(year, month - 1, day).toLocaleDateString(locale, { day: 'numeric', month: monthStyle });
}
