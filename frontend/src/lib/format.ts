import { getLang } from './i18n';

/** "2026-12-03" as "3 दिस॰" or "3 Dec", for lists of dates. */
export function formatShortDate(iso: string): string {
  return format(iso, 'short');
}

/** "2026-11-28" as "28 नवंबर" or "28 November". Built from parts, so no time zone shift. */
export function formatDate(iso: string): string {
  return format(iso, 'long');
}

/** The server's time (UTC, sent without a zone) as the phone's date, "YYYY-MM-DD". */
export function localDay(stored: string): string {
  const at = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(stored) ? stored : `${stored}Z`);
  return [at.getFullYear(), at.getMonth() + 1, at.getDate()].map((n) => String(n).padStart(2, '0')).join('-');
}

/** The month `back` months before the phone's month, as "YYYY-MM". */
export function monthsBack(back: number, now = new Date()): string {
  const first = new Date(now.getFullYear(), now.getMonth() - back, 1); // day 1: no overflow
  return `${first.getFullYear()}-${String(first.getMonth() + 1).padStart(2, '0')}`;
}

/** "2026-11" as "नवंबर 2026" or "November 2026". */
export function formatMonth(month: string): string {
  const [year, number] = month.split('-').map(Number);
  const locale = getLang() === 'hi' ? 'hi-IN' : 'en-IN';
  return new Date(year, number - 1, 1).toLocaleDateString(locale, { month: 'long', year: 'numeric' });
}

function format(iso: string, monthStyle: 'long' | 'short'): string {
  const [year, month, day] = iso.split('-').map(Number);
  const locale = getLang() === 'hi' ? 'hi-IN' : 'en-IN';
  return new Date(year, month - 1, day).toLocaleDateString(locale, { day: 'numeric', month: monthStyle });
}
