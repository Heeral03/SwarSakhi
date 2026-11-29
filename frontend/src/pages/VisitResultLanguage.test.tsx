/* The whole result page is in one language, names and villages included. Only her quoted
   words stay as she said them. */
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../App';
import { api } from '../lib/api';
import { AuthProvider } from '../lib/auth';
import { DraftProvider } from '../lib/draft';
import { getLang, setLang, t, type Lang } from '../lib/i18n';
import replies from '../test/fixtures/records.json';
import type { SavedVisit, VisitRecords } from '../lib/types';

/** What the server sends: stored names stay, display names follow the language. */
const named = () => ({
  mother_name: 'सीता', baby_name: 'मुन्नी', mother_display_name: getLang() === 'hi' ? 'सीता' : 'Sita',
  display_name: getLang() === 'hi' ? 'मुन्नी' : 'Munni',
});
const nextHouse = () => (getLang() === 'hi' ? 'रानी देवी' : 'Rani Devi');

beforeEach(() => {
  setLang('hi');
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'me').mockResolvedValue({
    asha_id: 1, name: 'आशा देवी', village_or_ward: 'मानपुरा', name_hi: 'आशा देवी', name_en: 'Asha Devi',
    village_hi: 'मानपुरा', village_en: 'Manpura',
  });
  vi.spyOn(api, 'visit').mockImplementation(async () => ({
    id: 1, household_id: 1, ...named(), visit_day: 7, recap_text: 'x', saved_at: '2026-03-10T06:00:00',
    next_visit_day: null, next_visit_date: null, next_visit_state: null, fields: [],
  }) as SavedVisit);
  vi.spyOn(api, 'visitRecords').mockImplementation(async (_id, lang) => replies[lang] as VisitRecords);
  vi.spyOn(api, 'households').mockImplementation(async () => [{
    id: 6, mother_name: 'रानी देवी', mother_display_name: nextHouse(), baby_name: '', village: 'मानपुरा',
    delivery_type: 'home', age_days: 3, next_visit_day: 3, next_visit_due: '2026-03-10', due_state: 'due',
  }]);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  setLang('hi');
});

/** Every closed row and card, opened. */
function openAll() {
  const closed = () => document.querySelector<HTMLButtonElement>('main button[aria-expanded="false"]');
  for (let button = closed(); button; button = closed()) fireEvent.click(button);
}

/** All the words on the screen, header included, one piece at a time, labels too. */
function words(): string[] {
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const found: string[] = [];
  while (walker.nextNode()) found.push(walker.currentNode.textContent ?? '');
  for (const element of document.body.querySelectorAll('[aria-label]')) found.push(element.getAttribute('aria-label') ?? '');
  return found.map((piece) => piece.trim()).filter(Boolean);
}

/** Without her quoted words and the language button. */
const ours = (pieces: string[]) =>
  pieces.filter((piece) => piece !== 'English' && piece !== 'हिन्दी').join('\n').replace(/“[^”]*”/g, '');

async function ready(lang: Lang) {
  await screen.findByRole('region', { name: replies[lang].summary.title });
  await screen.findByRole('button', { name: t('five.nextHouse', { name: nextHouse() }) });
  openAll();
}

async function show(lang: Lang) {
  setLang(lang);
  render(
    <MemoryRouter initialEntries={['/visit/1/records']}>
      <DraftProvider>
        <AuthProvider autoDemo={false}>
          <App />
        </AuthProvider>
      </DraftProvider>
    </MemoryRouter>,
  );
  await ready(lang);
}

test('the English screen has no Hindi of ours, no Hindi name and no Hindi village', async () => {
  await show('en');
  expect(ours(words()).match(/[ऀ-ॿ]+/g)).toBeNull();
  const all = words().join('\n');
  for (const name of ['Munni', 'Rani Devi', 'Asha Devi', 'Manpura']) expect(all).toContain(name);
});

test('the Hindi screen has no English of ours, apart from units and short names', async () => {
  await show('hi');
  const text = ours(words()).replace(/SwarSakhi|ASHA|PDF|kg|°F|°C/g, '');
  expect(text.match(/[A-Za-z]+/g)).toBeNull();
});

test('switching the language changes every string, name and village; only her words stay', async () => {
  await show('hi');
  const hindi = words();
  fireEvent.click(screen.getByRole('button', { name: 'English' }));
  await ready('en');
  const english = words();
  expect(api.visitRecords).toHaveBeenLastCalledWith(1, 'en');
  const same = hindi.filter((piece) => english.includes(piece));
  const letters = (piece: string) => /[ऀ-ॿA-Za-z]/.test(ours([piece]).replace(/SwarSakhi|°[FC]/g, ''));
  expect(same.filter(letters)).toEqual([]);
  const quotes = (pieces: string[]) => [...new Set(pieces.join('\n').match(/“[^”]*”/g))].sort();
  expect(quotes(english)).toEqual(quotes(hindi));
});
