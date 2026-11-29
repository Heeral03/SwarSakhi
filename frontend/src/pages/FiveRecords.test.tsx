/* P11: one saved visit shown as five records. Invented data. */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api, ApiError } from '../lib/api';
import * as clipboard from '../lib/clipboard';
import { DraftProvider } from '../lib/draft';
import { formatFullDate } from '../lib/format';
import { t } from '../lib/i18n';
import type { HouseholdSummary, RecordBlock, SavedVisit, VisitRecords } from '../lib/types';
import FiveRecords from './FiveRecords';

const TITLES = ['फॉर्म की एंट्री', 'ASHA डायरी', 'बच्चे का इतिहास', 'अगली विज़िट', 'इस महीने का काम'];
const KEYS: RecordBlock['key'][] = ['form_line', 'diary_line', 'history_entry', 'next_visit', 'monthly_effect'];
const records: VisitRecords = {
  visit_id: 12,
  blocks: KEYS.map((key, index) => ({
    key, title: TITLES[index], status: key === 'diary_line' ? 'draft' : 'generated',
    text: key === 'history_entry' ? null : `${index + 1}. पहली पंक्ति: (हाथ से भरो)\n\n  दूसरी  पंक्ति`,
    copyable: key !== 'history_entry', sources: key === 'form_line' ? ['cord'] : [], source_labels: key === 'form_line' ? ['नाल'] : [],
    note: key === 'diary_line' ? 'फॉर्मेट जाँचा नहीं' : null,
    link: key === 'history_entry' ? '/baby/4' : null,
  })),
};
const visit: SavedVisit = {
  id: 12, household_id: 4, mother_name: 'पूजा देवी', baby_name: '', visit_day: 3, recap_text: 'नाल सूखी है।',
  saved_at: '2026-11-28T06:00:00', next_visit_day: 7, next_visit_date: '2026-12-02', next_visit_state: 'upcoming',
  fields: [{
    id: 'cord', label: 'Cord', label_hi: 'नाल', kind: 'text', unit: '', yes_no: false, value: 'नाल सूखी है।',
    number: null, polarity: null, quote: null, source: 'ai_verified', status: 'confirmed', added_signs: [],
  }],
};
const house = (id: number, due_state: HouseholdSummary['due_state'], mother_name: string): HouseholdSummary => ({
  id, mother_name, baby_name: '', village: 'V', delivery_type: 'home', age_days: 3, next_visit_day: 3,
  next_visit_due: '2026-11-28', due_state,
});

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'visit').mockResolvedValue(visit);
  vi.spyOn(api, 'visitRecords').mockResolvedValue(records);
  // This baby is still listed as due: it must not be offered as the next house.
  vi.spyOn(api, 'households').mockResolvedValue([
    house(4, 'due', 'पूजा देवी'), house(5, 'later', 'बाद वाली'), house(6, 'overdue', 'रानी देवी'),
  ]);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

let at = '';
let cameWith: unknown;
function Spy() {
  const location = useLocation();
  at = location.pathname;
  cameWith = location.state;
  return null;
}

async function open() {
  render(
    <MemoryRouter initialEntries={['/visit/12/records']}>
      <DraftProvider>
        <Routes>
          <Route path="/visit/:visitId/records" element={<FiveRecords />} />
          <Route path="*" element={<p>other page</p>} />
        </Routes>
        <Spy />
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: TITLES[0] });
}
const card = (index: number) => within(screen.getByRole('region', { name: TITLES[index] }));
const unfold = (index: number) => fireEvent.click(card(index).getByRole('button', { expanded: false }));
const tap = (name: string) => fireEvent.click(screen.getByRole('button', { name }));

test('the heading says whose visit it is, which day and the date', async () => {
  await open();
  expect(screen.getByRole('heading', { level: 1 }).textContent).toBe('एक विज़िट, पाँच रिकॉर्ड');
  expect(screen.getByText(/पूजा देवी का बच्चा/, { selector: 'p' }).textContent).toBe(
    `पूजा देवी का बच्चा · ${t('home.visitDay', { day: 3 })} · ${formatFullDate('2026-11-28')}`,
  );
  expect(screen.getByText(t('saved.banner'))).toBeTruthy();
});

test('five closed cards in order, each with only its name and a status in words', async () => {
  await open();
  const regions = screen.getAllByRole('region');
  expect(regions.map((region) => region.getAttribute('aria-label'))).toEqual(TITLES);
  expect(regions.map((region) => region.textContent)).toEqual(
    TITLES.map((title, index) => `${title}${index === 1 ? 'मसौदा' : 'तैयार'}`),
  );
  expect(screen.queryByTestId('record-text')).toBeNull();
  expect(screen.queryByRole('button', { name: new RegExp(`^${t('copy')}`) })).toBeNull();
});

test('an open card shows its text, where it came from, and copies exactly what is shown', async () => {
  const copy = vi.spyOn(clipboard, 'copyText').mockResolvedValue(true);
  await open();
  unfold(0);
  const shown = card(0).getByTestId('record-text').textContent;
  expect(shown).toBe(records.blocks[0].text);
  expect(card(0).getByText(`${t('five.source')}: नाल`)).toBeTruthy();
  tap(`${t('copy')}: ${TITLES[0]}`);
  await waitFor(() => expect(copy).toHaveBeenCalledWith(shown));
  expect(api.visitRecords).toHaveBeenCalledTimes(1); // copying never makes the text again
  unfold(1);
  expect(card(1).getByText('फॉर्मेट जाँचा नहीं')).toBeTruthy();
  expect(card(1).getByText(t('five.source'))).toBeTruthy();
});

test('blank lines to fill by hand are grey; the text itself is unchanged', async () => {
  await open();
  unfold(0);
  const lines = [...card(0).getByTestId('record-text').children];
  expect(lines.map((line) => line.textContent).join('')).toBe(records.blocks[0].text);
  expect(lines.map((line) => line.className.includes('text-muted'))).toEqual([true, false, false]);
});

test('a card with nothing in it has no copy button', async () => {
  await open();
  unfold(2);
  expect(card(2).getByText(t('five.empty'))).toBeTruthy();
  expect(card(2).queryByRole('button', { name: new RegExp(`^${t('copy')}`) })).toBeNull();
  expect(card(2).getByRole('link', { name: t('five.openBaby') }).getAttribute('href')).toBe('/baby/4');
});

test('the full copy page is reached from the first card only, and knows the way back', async () => {
  await open();
  expect(screen.queryByRole('link')).toBeNull();
  unfold(0);
  fireEvent.click(card(0).getByRole('link', { name: t('five.fullCopy') }));
  expect(at).toBe('/record/visit/12');
  expect(cameWith).toEqual({ backTo: '/visit/12/records' });
});

test('two buttons: the next waiting house by name, or back to Today', async () => {
  await open();
  const next = await screen.findByRole('button', { name: t('five.nextHouse', { name: 'रानी देवी' }) });
  fireEvent.click(next);
  expect(at).toBe('/visit/6');
  cleanup();
  await open();
  tap(t('five.backToday'));
  expect(at).toBe('/today');
});

test('with no other house waiting there is only the way back to Today', async () => {
  vi.mocked(api.households).mockResolvedValue([house(4, 'due', 'पूजा देवी'), house(5, 'later', 'बाद वाली')]);
  await open();
  await waitFor(() => expect(api.households).toHaveBeenCalled());
  expect(screen.queryByRole('button', { name: /अगला घर/ })).toBeNull();
  expect(screen.getByRole('button', { name: t('five.backToday') })).toBeTruthy();
});

test('opening the page only reads', async () => {
  const writes = [vi.spyOn(api, 'confirm'), vi.spyOn(api, 'extract'), vi.spyOn(api, 'addBabyEntry')];
  await open();
  cleanup();
  await open();
  for (const write of writes) expect(write).not.toHaveBeenCalled();
});

test('if the records cannot be made it still says the visit is saved, and can try again', async () => {
  vi.mocked(api.visitRecords).mockRejectedValueOnce(new ApiError(503));
  render(
    <MemoryRouter initialEntries={['/visit/12/records']}>
      <DraftProvider>
        <Routes><Route path="/visit/:visitId/records" element={<FiveRecords />} /></Routes>
      </DraftProvider>
    </MemoryRouter>,
  );
  expect((await screen.findByRole('alert')).textContent).toBe(t('five.loadError'));
  expect(screen.getByRole('button', { name: t('five.backToday') })).toBeTruthy();
  tap(t('retry'));
  await screen.findByRole('region', { name: TITLES[4] });
});

test('mock mode shows the same five cards, marked as a demo', async () => {
  vi.stubEnv('VITE_USE_MOCK', '1');
  vi.resetModules();
  const mock = await import('../lib/api');
  expect(mock.USE_MOCK).toBe(true);
  vi.spyOn(mock.api, 'visit').mockResolvedValue(visit);
  vi.spyOn(mock.api, 'households').mockResolvedValue([]);
  // The records are read from the backend in mock mode too: they are views of the saved visit.
  const read = vi.spyOn(mock.api, 'visitRecords').mockResolvedValue(records);
  const Page = (await import('./FiveRecords')).default;
  const Provider = (await import('../lib/draft')).DraftProvider;
  render(
    <MemoryRouter initialEntries={['/visit/12/records']}>
      <Provider>
        <Routes><Route path="/visit/:visitId/records" element={<Page />} /></Routes>
      </Provider>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: TITLES[0] });
  expect(screen.getAllByRole('region').map((region) => region.getAttribute('aria-label'))).toEqual(TITLES);
  expect(screen.getByText(t('demo.notice'))).toBeTruthy();
  expect(read).toHaveBeenCalledWith(12, 'hi');
  vi.unstubAllEnvs();
  vi.resetModules();
});
