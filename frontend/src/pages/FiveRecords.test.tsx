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
import replies from '../test/fixtures/records.json';
import FiveRecords from './FiveRecords';

const TITLES = ['फॉर्म की एंट्री', 'ASHA डायरी', 'बच्चे का इतिहास', 'अगली विज़िट', 'इस महीने का काम'];
const KEYS: RecordBlock['key'][] = ['form_line', 'diary_line', 'history_entry', 'next_visit', 'monthly_effect'];
const records: VisitRecords = {
  visit_id: 12,
  blocks: KEYS.map((key, index) => ({
    key, title: TITLES[index], status: key === 'diary_line' ? 'draft' : 'generated',
    text: key === 'history_entry' ? null : `पंक्ति ${index + 1}: मान`,
    sections: key === 'history_entry' ? [] : [{
      heading: null, columns: null, hand_title: null,
      lines: [{ label: `पंक्ति ${index + 1}`, value: 'मान', words: null, words_caption: null, blank: false, hand: false, compare: null }],
    }],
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

test('five cards in order, each with its name and a status in words; only the form is open', async () => {
  await open();
  const regions = screen.getAllByRole('region');
  expect(regions.map((region) => region.getAttribute('aria-label'))).toEqual(TITLES);
  expect(regions.slice(1).map((region) => region.textContent)).toEqual(
    TITLES.slice(1).map((title, index) => `${title}${index === 0 ? 'मसौदा' : 'तैयार'}`),
  );
  expect(regions[0].textContent).toContain(`${TITLES[0]}तैयार`);
  expect(screen.getAllByTestId('record-table')).toHaveLength(1);
  expect(card(0).getByRole('button', { expanded: true })).toBeTruthy();
  expect(screen.getAllByRole('button', { name: new RegExp(`^${t('copy')}`) })).toHaveLength(1);
});

test('an open card says where it came from, and copies the server text without asking again', async () => {
  const copy = vi.spyOn(clipboard, 'copyText').mockResolvedValue(true);
  await open();
  expect(card(0).getByText(`${t('five.source')}: नाल`)).toBeTruthy();
  tap(`${t('copy')}: ${TITLES[0]}`);
  await waitFor(() => expect(copy).toHaveBeenCalledWith(records.blocks[0].text));
  expect(api.visitRecords).toHaveBeenCalledTimes(1); // copying never makes the text again
  unfold(1);
  expect(card(1).getByText('फॉर्मेट जाँचा नहीं')).toBeTruthy();
  expect(card(1).getByText(t('five.source'))).toBeTruthy();
});

/** The lines a card shows, written the way the server writes the copy text. */
function onScreen(region: HTMLElement): string[] {
  const text = (element: Element | null | undefined) => element?.textContent ?? '';
  const columns = [...region.querySelectorAll('[data-testid=column]')].map(text);
  const rows = [...region.querySelectorAll('[data-testid=record-table] dl > div')].map((row) => {
    const values = [...row.querySelectorAll('dd')];
    if (columns.length) {
      return `${text(row.querySelector('dt'))}: ${values.map(text).join(' → ')}`;
    }
    const [dd] = values;
    const parts = [...dd.children].map(text);
    const hasWords = parts.length > 1 && dd.children[parts.length - 1].className === 'block';
    const said = hasWords ? [...parts.slice(0, -2), `${parts.at(-2)}: ${parts.at(-1)}`] : parts;
    return `${text(row.querySelector('dt'))}: ${said.join(' · ')}`;
  });
  const headings = [...region.querySelectorAll('[data-testid=record-table] h3')].map(text);
  return [...headings, ...(columns.length ? [columns.join(' → ')] : []), ...rows];
}

test.each(['hi', 'en'] as const)('in %s, what each card shows is what it copies', async (lang) => {
  const real = replies[lang] as VisitRecords;
  vi.mocked(api.visitRecords).mockResolvedValue(real);
  render(
    <MemoryRouter initialEntries={['/visit/12/records']}>
      <DraftProvider>
        <Routes><Route path="/visit/:visitId/records" element={<FiveRecords />} /></Routes>
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: real.blocks[0].title });
  for (const block of real.blocks) {
    const region = screen.getByRole('region', { name: block.title });
    const head = region.querySelector('h2 button') as HTMLButtonElement;
    if (head.getAttribute('aria-expanded') === 'false') fireEvent.click(head);
    const hidden = block.sections.flatMap((section) => section.lines.filter((line) => line.hand));
    for (const label of hidden.map((line) => line.label)) expect(region.textContent).not.toContain(label);
    for (const toggle of region.querySelectorAll('[data-testid=record-table] button')) fireEvent.click(toggle);
    const listed = [...region.querySelectorAll('li')].map((item) => item.textContent);
    expect(listed).toEqual(hidden.map((line) => line.label));
    // Copied: every line on screen, plus each folded row written out as "to fill by hand".
    const byHand = hidden.map((line) => `${line.label}: ${line.value}`);
    expect([...onScreen(region), ...byHand].sort()).toEqual(block.text!.split('\n').filter(Boolean).sort());
  }
});

test('the rows to fill by hand are one grey line with a button, not a repeated phrase', async () => {
  vi.mocked(api.visitRecords).mockResolvedValue(replies.hi as VisitRecords);
  render(
    <MemoryRouter initialEntries={['/visit/12/records']}>
      <DraftProvider>
        <Routes><Route path="/visit/:visitId/records" element={<FiveRecords />} /></Routes>
      </DraftProvider>
    </MemoryRouter>,
  );
  const form = await screen.findByRole('region', { name: replies.hi.blocks[0].title });
  expect(form.textContent).not.toContain('(हाथ से भरो)');
  expect(within(form).getAllByRole('heading', { level: 3 })).toHaveLength(5);
  const shows = within(form).getAllByRole('button', { name: new RegExp(`^${t('five.show')}`) });
  expect(shows).toHaveLength(4);
  expect(shows.map((button) => button.textContent)).toEqual(Array(4).fill('दिखाओ'));
  fireEvent.click(shows[0]);
  expect(within(form).getAllByRole('listitem')).toHaveLength(4);
  expect(form.textContent).not.toContain('(हाथ से भरो)');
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
  fireEvent.click(card(0).getByRole('button', { name: new RegExp(TITLES[0]), expanded: true }));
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
