/* P12 part A: the whole five-records screen is in one language. The replies in the fixture are
   made by the backend; a backend test fails if they fall out of date. */
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../App';
import { api } from '../lib/api';
import { AuthProvider } from '../lib/auth';
import { DraftProvider } from '../lib/draft';
import { setLang, t, type Lang } from '../lib/i18n';
import replies from '../test/fixtures/records.json';
import type { SavedVisit, VisitRecords } from '../lib/types';

/** People's names are not translated. The visit and the next house use these. */
const NAMES = ['सीता', 'मुन्नी', 'रानी देवी', 'आशा देवी', 'मानपुरा'];
const visit: SavedVisit = {
  id: 1, household_id: 1, mother_name: 'सीता', baby_name: 'मुन्नी', visit_day: 7, recap_text: 'x',
  saved_at: '2026-03-10T06:00:00', next_visit_day: null, next_visit_date: null, next_visit_state: null, fields: [],
};

beforeEach(() => {
  setLang('hi');
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'me').mockResolvedValue({ asha_id: 1, name: 'आशा देवी', village_or_ward: 'मानपुरा' });
  vi.spyOn(api, 'visit').mockResolvedValue(visit);
  vi.spyOn(api, 'visitRecords').mockImplementation(async (_id, lang) => replies[lang] as VisitRecords);
  vi.spyOn(api, 'households').mockResolvedValue([{
    id: 6, mother_name: 'रानी देवी', baby_name: '', village: 'मानपुरा', delivery_type: 'home', age_days: 3,
    next_visit_day: 3, next_visit_due: '2026-03-10', due_state: 'due',
  }]);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  setLang('hi');
});

/** Every card open, and every "show" list too. */
function openAll() {
  const closed = () => document.querySelector<HTMLButtonElement>('main button[aria-expanded="false"]');
  for (let button = closed(); button; button = closed()) fireEvent.click(button);
}

/** All the words on the screen under the top bar, one piece at a time, labels included. */
function words(): string[] {
  const main = screen.getByRole('main');
  const walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
  const found: string[] = [];
  while (walker.nextNode()) found.push(walker.currentNode.textContent ?? '');
  for (const element of main.querySelectorAll('[aria-label]')) found.push(element.getAttribute('aria-label') ?? '');
  return found.map((piece) => piece.trim()).filter(Boolean);
}

/** Without her quoted words and people's names. */
const ours = (pieces: string[]) =>
  NAMES.reduce((text, name) => text.split(name).join(''), pieces.join('\n').replace(/“[^”]*”/g, ''));

async function show(lang: Lang) {
  render(
    <MemoryRouter initialEntries={['/visit/1/records']}>
      <DraftProvider>
        <AuthProvider autoDemo={false}>
          <App />
        </AuthProvider>
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: replies[lang].blocks[0].title });
  await screen.findByRole('button', { name: t('five.nextHouse', { name: 'रानी देवी' }) });
  openAll();
}

test('the English screen has no Hindi of ours', async () => {
  setLang('en');
  await show('en');
  expect(ours(words()).match(/[ऀ-ॿ]+/g)).toBeNull();
});

test('the Hindi screen has no English of ours, apart from units and short names', async () => {
  await show('hi');
  const text = ours(words())
    .replace(/ASHA|PDF|kg|°F|°C/g, '')
    .replace(/^(\d+\. )?[ABCD]\.?(?= |$)/gm, ''); // the form's heading letters
  expect(text.match(/[A-Za-z]+/g)).toBeNull();
});

test('switching the language changes every string except her words and names', async () => {
  await show('hi');
  const hindi = words();
  fireEvent.click(screen.getByRole('button', { name: 'English' }));
  await screen.findByRole('region', { name: replies.en.blocks[0].title });
  await screen.findByRole('button', { name: t('five.nextHouse', { name: 'रानी देवी' }) });
  openAll();
  const english = words();
  expect(api.visitRecords).toHaveBeenLastCalledWith(1, 'en');
  // What stays the same may hold only names, quoted words, numbers and marks: no word of ours.
  const same = hindi.filter((piece) => english.includes(piece));
  // Units are written the same in both languages.
  const letters = (piece: string) => /[\u0900-\u097FA-Za-z]/.test(ours([piece]).replace(/°[FC]/g, ''));
  expect(same.filter(letters)).toEqual([]);
  const quotes = (pieces: string[]) => pieces.join('\n').match(/“[^”]*”/g)?.sort();
  expect(quotes(english)).toEqual(quotes(hindi));
});
