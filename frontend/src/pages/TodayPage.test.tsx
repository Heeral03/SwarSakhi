/* P13 part B: the Today page, the visit schedule and the Records line. Invented data. */
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import VisitSchedule from '../components/VisitSchedule';
import { api } from '../lib/api';
import { formatShortDate, formatWeekdayDate } from '../lib/format';
import { setLang, t } from '../lib/i18n';
import { todayCard, todayView } from '../test/today';
import Records from './Records';
import Today from './Today';

const view = todayView({
  overdue: [todayCard(1, { days_late: 3, visit_day: 7, due_date: '2026-11-26', mother_display_name: 'Meera' })],
  due_today: [todayCard(2, { visit_day: 14 }), todayCard(3, { visit_day: 7 })],
  done_today: [todayCard(4, { visit_day: 21, visit_id: 88 })],
  coming: [todayCard(5, { visit_day: 28, due_date: '2026-12-06' })],
});

let at = '';
function Spy() {
  at = useLocation().pathname;
  return null;
}

beforeEach(() => {
  setLang('hi');
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'today').mockResolvedValue(view);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  setLang('hi');
});

async function open() {
  render(<MemoryRouter initialEntries={['/today']}><Today /><Spy /></MemoryRouter>);
  await screen.findByTestId('count-overdue');
}

test('the date is written out with its weekday in both languages', () => {
  expect(formatWeekdayDate('2026-11-29')).toBe('रविवार, 29 नवंबर 2026');
  expect(formatShortDate('2026-11-29')).toBe('29 नवं');
  setLang('en');
  expect(formatWeekdayDate('2026-11-29')).toBe('Sunday, 29 Nov 2026');
});

test('the date is the heading, then the counts, then the sections in order', async () => {
  await open();
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('रविवार, 29 नवंबर 2026');
  expect(['overdue', 'due_today', 'done_today', 'coming'].map((b) => screen.getByTestId(`count-${b}`).textContent))
    .toEqual(['1देर हो गई', '2आज की विज़िट', '1आज पूरी हुई', '1आगे']);
  expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent))
    .toEqual(['देर हो गई', 'आज की विज़िट', 'आज पूरी हुई']);
  const coming = screen.getByText('आगे (1)').closest('details')!;
  expect(coming.open).toBe(false);
});

test('each card says the visit and its state in words, and has one button', async () => {
  await open();
  fireEvent.click(screen.getByText('आगे (1)'));
  const cards = ['today.overdue', 'today.due', 'today.done', 'today.coming'].flatMap((key) =>
    within(screen.getByRole('list', { name: t(key as 'today.due') })).getAllByRole('listitem'));
  expect(cards).toHaveLength(5);
  for (const card of cards) expect(within(card).getAllByRole('button')).toHaveLength(1);
  expect(cards[0].textContent).toContain('दिन 7 · 26 नवं');
  expect(cards[0].textContent).toContain('देर, 3 दिन');
  expect(cards[1].textContent).toContain('आज');
  expect(cards[3].textContent).toContain('हो गई');
  expect(cards[4].textContent).toContain('आगे');
  expect(cards.map((c) => within(c).getByRole('button').textContent)).toEqual(
    ['विज़िट शुरू करो', 'विज़िट शुरू करो', 'विज़िट शुरू करो', 'रिकॉर्ड देखो', 'बच्चे की जानकारी']);
});

test.each([
  ['महिला 2', 'today.start', '/visit/2'],
  ['महिला 4', 'today.open', '/visit/88/records'],
] as const)('the button for %s goes the right way', async (name, button, path) => {
  await open();
  fireEvent.click(screen.getByRole('button', { name: `${t(button)}: ${name}` }));
  expect(at).toBe(path);
});

test('the English Today page has no Hindi, and a name in the chosen language', async () => {
  setLang('en');
  vi.mocked(api.today).mockResolvedValue(todayView({
    overdue: [todayCard(1, { mother_name: 'मीरा', mother_display_name: 'Meera', days_late: 1 })],
  }));
  await open();
  expect(document.body.textContent).toContain('Meera');
  expect(document.body.textContent).toContain('Late, 1 day');
  expect(document.body.textContent!.match(/[ऀ-ॿ]+/g)).toBeNull();
});

test('the schedule gives each visit one state in words', () => {
  render(<VisitSchedule visits={[
    { visit_day: 3, due_date: '2026-11-18', state: 'done', done_on: '2026-11-22' },
    { visit_day: 7, due_date: '2026-11-22', state: 'overdue', days_late: 7 },
    { visit_day: 14, due_date: '2026-11-29', state: 'due_today' },
    { visit_day: 21, due_date: '2026-12-06', state: 'upcoming' },
  ]} />);
  expect(screen.getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    'दिन 3 · 18 नवंहो गई, 22 नवं', 'दिन 7 · 22 नवंदेर, 7 दिन', 'दिन 14 · 29 नवंआज', 'दिन 21 · 6 दिसंआगे, 6 दिसं',
  ]);
});

test('a records row shows the last and the next visit', async () => {
  vi.spyOn(api, 'mothers').mockResolvedValue([]);
  const row = { mother_name: 'महिला', baby_name: '', twin_order: null, age_days: 14, status: 'pending' as const };
  vi.spyOn(api, 'records').mockResolvedValue([
    { id: 1, ...row, last_visit_day: 7, last_visit_on: '2026-11-22', next_visit_day: 14, next_visit_due: '2026-11-29' },
    { id: 2, ...row, last_visit_day: null, last_visit_on: null, next_visit_day: null, next_visit_due: null },
  ]);
  render(<MemoryRouter initialEntries={['/records?show=babies']}><Records /></MemoryRouter>);
  await screen.findByText('पिछली: दिन 7, 22 नवं · अगली: दिन 14, 29 नवं');
  expect(screen.getByText('पिछली: अभी नहीं · अगली: कोई नहीं')).toBeTruthy();
});
