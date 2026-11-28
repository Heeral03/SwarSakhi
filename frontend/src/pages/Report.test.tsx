/* P7 step 3: the report tab. */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api } from '../lib/api';
import * as clipboard from '../lib/clipboard';
import { t } from '../lib/i18n';
import { formatMonth, monthsBack } from '../lib/format';
import type { MonthlySummary } from '../lib/types';
import Report from './Report';

const counts = (month: string, over: Partial<MonthlySummary> = {}): MonthlySummary => ({
  month, as_of: '2026-11-28', visits_done: 6, overdue_now: 4, babies_visited: 3,
  danger_sign_present: 1, with_not_taken: 2, ...over,
});

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date(2026, 10, 28, 12));
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'reportVisits').mockResolvedValue([]);
  vi.spyOn(api, 'monthly').mockImplementation(async (month) =>
    month === '2026-11' ? counts(month) : counts(month, { visits_done: 0, babies_visited: 0, danger_sign_present: 0, with_not_taken: 0 }));
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

const figures = () =>
  within(screen.getByRole('list', { name: t('report.title') })).getAllByRole('listitem')
    .map((li) => [li.querySelector('[data-testid=count]')!.textContent, li.querySelector('[data-testid=label]')!.textContent]);

test('months are worked out from the phone date, also in January', () => {
  expect([monthsBack(0, new Date(2026, 0, 31)), monthsBack(1, new Date(2026, 0, 31))]).toEqual(['2026-01', '2025-12']);
  expect(monthsBack(1, new Date(2026, 2, 31))).toBe('2026-02');
});

test('it shows five big numbers, each with a short Hindi label', async () => {
  render(<MemoryRouter><Report /></MemoryRouter>);
  await screen.findByText('नवंबर 2026');
  expect(api.monthly).toHaveBeenCalledWith('2026-11');
  await waitFor(() => expect(figures()).toEqual([
    ['6', 'हो चुकी विज़िट'],
    ['4', 'अभी देर वाली विज़िट (28 नवंबर तक)'],
    ['3', 'जिन बच्चों की विज़िट हुई'],
    ['1', 'विज़िट जिनमें खतरे का निशान ‘है’ लिखा'],
    ['2', 'विज़िट जिनमें कोई ज़रूरी बात ‘नहीं लिया’'],
  ]));
  expect(screen.getAllByTestId('count')[0].className).toContain('text-[28px]');
  expect(screen.getByText('यह सरकारी रिपोर्ट नहीं है')).toBeTruthy();
});

test('the switch shows last month, with zeros shown as zeros', async () => {
  render(<MemoryRouter><Report /></MemoryRouter>);
  await screen.findByRole('list', { name: t('report.title') });
  const last = screen.getByRole('button', { name: t('report.lastMonth') });
  fireEvent.click(last);
  await screen.findByText(formatMonth('2026-10')); // the spelling is the browser's own
  expect(api.monthly).toHaveBeenLastCalledWith('2026-10');
  expect(last.getAttribute('aria-pressed')).toBe('true');
  await waitFor(() => expect(figures().map(([n]) => n)).toEqual(['0', '4', '0', '0', '0']));
});

test('copy gives plain text with every count and says it is not official', async () => {
  const copy = vi.spyOn(clipboard, 'copyText').mockResolvedValue(true);
  render(<MemoryRouter><Report /></MemoryRouter>);
  await screen.findByRole('list', { name: t('report.title') });
  fireEvent.click(screen.getByRole('button', { name: t('report.copyCounts') }));
  await screen.findByText(t('output.copied'));
  expect(copy).toHaveBeenCalledWith([
    'महीने का हिसाब: नवंबर 2026',
    'हो चुकी विज़िट: 6',
    'अभी देर वाली विज़िट (28 नवंबर तक): 4',
    'जिन बच्चों की विज़िट हुई: 3',
    'विज़िट जिनमें खतरे का निशान ‘है’ लिखा: 1',
    'विज़िट जिनमें कोई ज़रूरी बात ‘नहीं लिया’: 2',
    'यह सरकारी रिपोर्ट नहीं है',
  ].join('\n'));
});

test('no words about risk or advice are added', async () => {
  render(<MemoryRouter><Report /></MemoryRouter>);
  await screen.findByRole('list', { name: t('report.title') });
  expect(document.body.textContent).not.toMatch(/जोखिम|सलाह|रेफ़र|risk|urgent/i);
});

test('while loading or after a failure there is nothing to copy, and it can retry', async () => {
  vi.mocked(api.monthly).mockRejectedValueOnce(new Error('offline'));
  render(<MemoryRouter><Report /></MemoryRouter>);
  expect(screen.queryByRole('button', { name: t('report.copyCounts') })).toBeNull();
  await screen.findByText(t('report.loadError'));
  expect(screen.queryByRole('list', { name: t('report.title') })?.children.length ?? 0).toBe(0);
  fireEvent.click(screen.getByRole('button', { name: t('retry') }));
  await screen.findByRole('list', { name: t('report.title') });
});
