import { getLang } from './i18n';

/** "2026-11-28" as "28 नवंबर" or "28 November". Built from parts, so no time zone shift. */
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number);
  const locale = getLang() === 'hi' ? 'hi-IN' : 'en-IN';
  return new Date(year, month - 1, day).toLocaleDateString(locale, { day: 'numeric', month: 'long' });
}
