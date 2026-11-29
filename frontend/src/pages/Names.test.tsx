/* P13 part A: names and villages follow the chosen language on every screen. */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../App';
import { api, apiFetch } from '../lib/api';
import { AuthProvider } from '../lib/auth';
import { DraftProvider } from '../lib/draft';
import { getLang, setLang, t, type Lang } from '../lib/i18n';
import type { BabyDetail, MotherDetail } from '../lib/types';

/** What the server sends for each language: the stored fields never change. */
const shown = (lang: Lang) => ({
  display_name: lang === 'hi' ? 'मुन्नी' : 'Munni',
  mother_display_name: lang === 'hi' ? 'मीरा देवी' : 'Meera Devi',
  display_village: lang === 'hi' ? 'मानपुरा' : 'Manpura',
});
const stored = { mother_name: 'मीरा देवी', baby_name: 'मुन्नी', village: 'मानपुरा', twin_order: null };
const woman = (lang: Lang) => ({
  id: 7, name: 'मीरा देवी', village: 'मानपुरा', display_name: shown(lang).mother_display_name,
  display_village: shown(lang).display_village, status: 'mother' as const,
});
const lang = () => getLang();

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'me').mockResolvedValue({
    asha_id: 1, name: 'आशा देवी', village_or_ward: 'मानपुरा', name_hi: 'आशा देवी', name_en: 'Asha Devi',
    village_hi: 'मानपुरा', village_en: 'Manpura',
  });
  vi.spyOn(api, 'households').mockImplementation(async () => [{
    id: 4, ...stored, ...shown(lang()), delivery_type: 'home', age_days: 3, next_visit_day: 3,
    next_visit_due: '2026-03-10', due_state: 'due',
  }]);
  vi.spyOn(api, 'records').mockImplementation(async () => [{
    id: 4, ...stored, ...shown(lang()), age_days: 3, status: 'pending', next_visit_day: 3, next_visit_due: '2026-03-10',
  }]);
  vi.spyOn(api, 'mothers').mockImplementation(async () => [{ ...woman(lang()), edd: null, baby_count: 1 }]);
  vi.spyOn(api, 'mother').mockImplementation(async () => ({
    ...woman(lang()), note: '', pregnancies: [], babies: [], entries: [], visits: [],
  }) as MotherDetail);
  vi.spyOn(api, 'baby').mockImplementation(async () => ({
    id: 4, ...stored, ...shown(lang()), baby_sex: 'girl', birth_date: '2026-03-07', delivery_place: 'home',
    family_note: '', age_days: 3, hbnc_closed: false, can_correct: false, visits: [],
  }) as BabyDetail);
  vi.spyOn(api, 'babyVisits').mockResolvedValue([]);
  vi.spyOn(api, 'babyEntries').mockResolvedValue([]);
  vi.spyOn(api, 'reportVisits').mockImplementation(async () => [
    { visit_id: 1, household_id: 4, visit_day: 3, saved_on: '2026-03-10', ...stored, ...shown(lang()) },
  ]);
  vi.spyOn(api, 'monthly').mockResolvedValue({
    month: '2026-03', as_of: '2026-03-10', visits_done: 1, overdue_now: 0, babies_visited: 1,
    danger_sign_present: 0, with_not_taken: 0,
  });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  setLang('hi');
});

function open(path: string, language: Lang) {
  setLang(language);
  render(
    <MemoryRouter initialEntries={[path]}>
      <DraftProvider>
        <AuthProvider autoDemo={false}>
          <App />
        </AuthProvider>
      </DraftProvider>
    </MemoryRouter>,
  );
}

const everything = () => document.body.textContent ?? '';

test.each([
  ['/records?show=mothers', 'Meera Devi'],
  ['/records?show=babies', 'Meera Devi'],
  ['/mother/7', 'Meera Devi'],
  ['/baby/4', 'Munni'],
  ['/report', 'Meera Devi'],
  ['/visit/4', 'Munni'],
])('%s in English shows no Hindi name or village', async (path, expected) => {
  open(path, 'en');
  await waitFor(() => expect(everything()).toContain(expected));
  expect(everything()).toContain('Asha Devi');
  expect(everything()).toContain('Manpura');
  // The language button is the one Hindi word on an English screen.
  expect(everything().replace(t('lang.switch'), '').match(/[ऀ-ॿ]+/g)).toBeNull();
});

test('switching the language changes the header and the list names', async () => {
  open('/records?show=mothers', 'hi');
  await screen.findByRole('button', { name: /मीरा देवी/ });
  expect(everything()).toContain('आशा देवी');
  fireEvent.click(screen.getByRole('button', { name: 'English' }));
  await screen.findByRole('button', { name: /Meera Devi/ });
  expect(everything()).toContain('Asha Devi');
  expect(everything()).not.toContain('आशा देवी');
});

test('a Hindi name still finds her on the English screen', async () => {
  open('/records?show=mothers', 'en');
  await screen.findByRole('button', { name: /Meera Devi/ });
  fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'मीरा' } });
  expect(screen.getByRole('button', { name: /Meera Devi/ })).toBeTruthy();
});

test('every request asks for the chosen language, once', async () => {
  const fetched = vi.fn(async () => new Response('[]', { status: 200 }));
  vi.stubGlobal('fetch', fetched);
  setLang('en');
  await apiFetch('/api/households');
  await apiFetch('/api/reports/monthly?month=2026-03');
  await apiFetch('/api/visits/1/records?lang=hi');
  expect(fetched.mock.calls.map((call) => String((call as unknown[])[0]).split('/api/')[1])).toEqual([
    'households?lang=en', 'reports/monthly?month=2026-03&lang=en', 'visits/1/records?lang=hi',
  ]);
});
