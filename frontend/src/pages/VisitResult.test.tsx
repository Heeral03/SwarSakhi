/* P13 part C: the result page after Save. The replies in the fixture are made by the backend;
   a backend test fails if they fall out of date. Invented data. */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api, ApiError } from '../lib/api';
import * as clipboard from '../lib/clipboard';
import { DraftProvider } from '../lib/draft';
import { formatFullDate } from '../lib/format';
import { setLang, t } from '../lib/i18n';
import replies from '../test/fixtures/records.json';
import type { HouseholdSummary, SavedVisit, VisitRecords } from '../lib/types';
import VisitResult from './VisitResult';

const records = replies.hi as VisitRecords;
const visit: SavedVisit = {
  id: 12, household_id: 4, mother_name: 'पूजा देवी', baby_name: '', visit_day: 7, recap_text: 'x',
  saved_at: '2026-03-10T06:00:00', next_visit_day: null, next_visit_date: null, next_visit_state: null, fields: [],
};
const house = (id: number, due_state: HouseholdSummary['due_state'], mother_name: string): HouseholdSummary => ({
  id, mother_name, baby_name: '', village: 'V', delivery_type: 'home', age_days: 3, next_visit_day: 3,
  next_visit_due: '2026-03-10', due_state,
});

beforeEach(() => {
  setLang('hi');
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
  setLang('hi');
});

let at = '';
function Spy() {
  at = useLocation().pathname;
  return null;
}

async function open(reply: VisitRecords = records) {
  render(
    <MemoryRouter initialEntries={['/visit/12/records']}>
      <DraftProvider>
        <Routes>
          <Route path="/visit/:visitId/records" element={<VisitResult />} />
          <Route path="*" element={<p>other page</p>} />
        </Routes>
        <Spy />
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: reply.summary.title });
}
const more = () => screen.getByRole('button', { name: t('result.moreRecords', { count: 4 }) });
const tap = (name: string) => fireEvent.click(screen.getByRole('button', { name }));

test('the top says the date, the baby, the visit day and that it is saved', async () => {
  await open();
  const header = screen.getByRole('banner', { hidden: true });
  expect(header.textContent).toBe(`${formatFullDate('2026-03-10')}पूजा देवी का बच्चादिन 7 · सेव हो गई`);
});

test('card one is at most eight rows, with her own words under the answer', async () => {
  await open();
  const rows = within(screen.getByTestId('summary')).getAllByRole('term');
  expect(rows.map((row) => row.textContent)).toEqual(records.summary.lines.map((line) => line.label));
  expect(rows.length).toBeLessThanOrEqual(8);
  expect(screen.getByTestId('summary').textContent).toContain('“naal sookhi hai”');
  expect(screen.getByText(records.summary.more_note!)).toBeTruthy();
});

test('there is no fill-by-hand list, show or hide button, or source line', async () => {
  await open();
  const main = screen.getByRole('main');
  expect(main.textContent).not.toContain('(हाथ से भरो)');
  expect(within(main).queryByRole('button', { name: /^(दिखाओ|छिपाओ)/ })).toBeNull();
  expect(main.textContent).not.toContain('आपकी दर्ज की गई जानकारी से');
  expect(within(main).queryAllByRole('link')).toHaveLength(0);
});

test('the form PDF is the one main button, and the copy is the rows of card one', async () => {
  const copy = vi.spyOn(clipboard, 'copyText').mockResolvedValue(true);
  await open();
  const primary = screen.getAllByRole('button').filter((button) => button.className.includes('bg-primary '));
  expect(primary.map((button) => button.textContent)).toEqual(['फॉर्म PDF डाउनलोड करो']);
  tap('सारांश कॉपी करो');
  await waitFor(() => expect(copy).toHaveBeenCalledWith(records.summary.text));
  expect(records.summary.text.split('\n')).toHaveLength(records.summary.lines.length);
  expect(api.visitRecords).toHaveBeenCalledTimes(1);
});

test('the other four records wait behind one row, each closed with a title and a status', async () => {
  await open();
  // Only card 1 and card 2 until she asks.
  expect(screen.getAllByRole('region')).toHaveLength(2);
  fireEvent.click(more());
  const titles = records.blocks.map((block) => block.title);
  const cards = titles.map((title) => screen.getByRole('region', { name: title }));
  expect(cards.map((c) => c.textContent)).toEqual(
    titles.map((title, index) => `${title}${index === 0 ? 'मसौदा' : 'तैयार'}`));
});

/** The lines a card shows, written the way the server writes the copy text. */
function onScreen(region: HTMLElement): string[] {
  const text = (element: Element | null | undefined) => element?.textContent ?? '';
  const columns = [...region.querySelectorAll('[data-testid=column]')].map(text);
  const rows = [...region.querySelectorAll('[data-testid=record-table] dl > div')].map((row) => {
    const values = [...row.querySelectorAll('dd')];
    if (columns.length) return `${text(row.querySelector('dt'))}: ${values.map(text).join(' → ')}`;
    const parts = [...values[0].children].map(text);
    const hasWords = parts.length > 1 && values[0].children[parts.length - 1].className === 'block';
    const said = hasWords ? [...parts.slice(0, -2), `${parts.at(-2)}: ${parts.at(-1)}`] : parts;
    return `${text(row.querySelector('dt'))}: ${said.join(' · ')}`;
  });
  const headings = [...region.querySelectorAll('[data-testid=record-table] h3')].map(text);
  return [...headings, ...(columns.length ? [columns.join(' → ')] : []), ...rows];
}

test.each(['hi', 'en'] as const)('in %s, what each record shows is what it copies', async (lang) => {
  const real = replies[lang] as VisitRecords;
  setLang(lang);
  vi.mocked(api.visitRecords).mockResolvedValue(real);
  await open(real);
  fireEvent.click(more());
  for (const block of real.blocks) {
    const region = screen.getByRole('region', { name: block.title });
    fireEvent.click(region.querySelector('h2 button') as HTMLButtonElement);
    expect(onScreen(region).sort()).toEqual(block.text!.split('\n').filter(Boolean).sort());
  }
});

test('the history record links to the baby', async () => {
  await open();
  fireEvent.click(more());
  const history = screen.getByRole('region', { name: records.blocks[1].title });
  fireEvent.click(history.querySelector('h2 button') as HTMLButtonElement);
  expect(within(history).getByRole('link', { name: t('five.openBaby') })).toBeTruthy();
});

test('two buttons: the next waiting house by name, or back to Today', async () => {
  await open();
  fireEvent.click(await screen.findByRole('button', { name: t('five.nextHouse', { name: 'रानी देवी' }) }));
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
  for (const write of writes) expect(write).not.toHaveBeenCalled();
});

test('if the records cannot be made it still says the visit is saved, and can try again', async () => {
  vi.mocked(api.visitRecords).mockRejectedValueOnce(new ApiError(503));
  render(
    <MemoryRouter initialEntries={['/visit/12/records']}>
      <DraftProvider>
        <Routes><Route path="/visit/:visitId/records" element={<VisitResult />} /></Routes>
      </DraftProvider>
    </MemoryRouter>,
  );
  expect((await screen.findByRole('alert')).textContent).toBe(t('five.loadError'));
  expect(screen.getByRole('button', { name: t('five.backToday') })).toBeTruthy();
  tap(t('retry'));
  await screen.findByRole('region', { name: records.summary.title });
});

test('mock mode shows the same page, marked as a demo', async () => {
  vi.stubEnv('VITE_USE_MOCK', '1');
  vi.resetModules();
  const mock = await import('../lib/api');
  expect(mock.USE_MOCK).toBe(true);
  vi.spyOn(mock.api, 'visit').mockResolvedValue(visit);
  vi.spyOn(mock.api, 'households').mockResolvedValue([]);
  // The records are read from the backend in mock mode too: they are views of the saved visit.
  const read = vi.spyOn(mock.api, 'visitRecords').mockResolvedValue(records);
  const Page = (await import('./VisitResult')).default;
  const Provider = (await import('../lib/draft')).DraftProvider;
  render(
    <MemoryRouter initialEntries={['/visit/12/records']}>
      <Provider>
        <Routes><Route path="/visit/:visitId/records" element={<Page />} /></Routes>
      </Provider>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: records.summary.title });
  expect(screen.getByText(t('demo.notice'))).toBeTruthy();
  expect(read).toHaveBeenCalledWith(12, 'hi');
  vi.unstubAllEnvs();
  vi.resetModules();
});

