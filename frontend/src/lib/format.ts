import { getLang } from './i18n';

/** "2026-12-03" as "3 दिसं" or "3 Dec", for lists of dates. */
export function formatShortDate(iso: string): string {
  const [, month, day] = iso.split('-').map(Number);
  return `${day} ${SHORT_MONTHS[getLang()][month - 1]}`;
}

const SHORT_MONTHS = {
  hi: ['जन', 'फ़र', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुल', 'अग', 'सितं', 'अक्तू', 'नवं', 'दिसं'], // TODO(verify) Hindi
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
};
const WEEKDAYS = {
  hi: ['रविवार', 'सोमवार', 'मंगलवार', 'बुधवार', 'गुरुवार', 'शुक्रवार', 'शनिवार'], // TODO(verify) Hindi
  en: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
};

/** "2026-11-29" as "रविवार, 29 नवंबर 2026" or "Sunday, 29 Nov 2026". */
export function formatWeekdayDate(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number);
  return `${WEEKDAYS[getLang()][new Date(Date.UTC(year, month - 1, day)).getUTCDay()]}, ${formatFullDate(iso)}`;
}

/** "2026-11-28" as "28 नवंबर" or "28 November". Built from parts, so no time zone shift. */
export function formatDate(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number);
  const locale = getLang() === 'hi' ? 'hi-IN' : 'en-IN';
  return new Date(year, month - 1, day).toLocaleDateString(locale, { day: 'numeric', month: 'long' });
}

// The same month names as the backend's records (record_words.py): one date style per language.
const MONTHS = {
  hi: ['जनवरी', 'फ़रवरी', 'मार्च', 'अप्रैल', 'मई', 'जून', 'जुलाई', 'अगस्त', 'सितंबर', 'अक्तूबर', 'नवंबर', 'दिसंबर'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
};

/** "2026-11-29" as "29 नवंबर 2026" or "29 Nov 2026". */
export function formatFullDate(iso: string): string {
  const [year, month, day] = iso.split('-').map(Number);
  return `${day} ${MONTHS[getLang()][month - 1]} ${year}`;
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
