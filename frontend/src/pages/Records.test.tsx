/* P7 step 2: all babies, search, and one baby's profile with the saved visits. */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api, ApiError } from '../lib/api';
import { DraftProvider } from '../lib/draft';
import { t, type TranslationKey } from '../lib/i18n';
import type { BabyDetail, RecordRow, SavedVisitRow, VisitOutput } from '../lib/types';
import Baby from './Baby';
import Output from './Output';
import Records from './Records';
import VisitRecord from './VisitRecord';

const row = (id: number, over: Partial<RecordRow> = {}): RecordRow => ({
  id, mother_name: `माँ ${id}`, baby_name: '', twin_order: null, birth_date: '2026-11-25', age_days: 3, status: 'pending',
  next_visit_day: 3, next_visit_due: '2026-11-28', ...over,
});
const rows = [
  row(1, { mother_name: 'मीरा' }),
  row(2, { mother_name: 'Geeta', baby_name: 'Munni', age_days: 50, status: 'over_42', next_visit_day: null, next_visit_due: null }),
  row(3, { mother_name: 'सीता', status: 'all_done', age_days: 44, next_visit_day: null, next_visit_due: null, twin_order: 2 }),
];

const detail = (over: Partial<BabyDetail> = {}): BabyDetail => ({
  id: 4, mother_name: 'मीरा', baby_name: 'गुड़िया', baby_sex: 'girl', birth_date: '2026-11-18',
  delivery_place: 'home', village: 'मानपुरा', family_note: '', twin_order: null, age_days: 10,
  hbnc_closed: false, can_correct: false,
  visits: [
    { visit_day: 3, due_date: '2026-11-21', state: 'done' },
    { visit_day: 7, due_date: '2026-11-25', state: 'overdue' },
  ],
  ...over,
});
const saved: SavedVisitRow[] = [
  { visit_id: 12, visit_day: 3, saved_on: '2026-11-28', reviews_resolved: 2 },
  { visit_id: 11, visit_day: 1, saved_on: '2026-11-19', reviews_resolved: null },
];

let at = '';
function Spy() {
  at = useLocation().pathname;
  return null;
}

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'records').mockResolvedValue(rows);
  vi.spyOn(api, 'baby').mockResolvedValue(detail());
  vi.spyOn(api, 'babyVisits').mockResolvedValue(saved);
  vi.spyOn(api, 'babyEntries').mockResolvedValue([]);
  vi.spyOn(api, 'mothers').mockResolvedValue([]);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function open(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <DraftProvider>
        <Routes>
          <Route path="/records" element={<Records />} />
          <Route path="/baby/:householdId" element={<Baby />} />
          <Route path="/visit/:visitId/output" element={<Output />} />
          <Route path="/record/visit/:visitId" element={<VisitRecord />} />
          <Route path="*" element={<p>other page</p>} />
        </Routes>
        <Spy />
      </DraftProvider>
    </MemoryRouter>,
  );
}
const cards = () => screen.queryAllByRole('listitem').map((li) => li.textContent ?? '');
const search = (text: string) =>
  fireEvent.change(screen.getByRole('searchbox', { name: t('records.search') }), { target: { value: text } });
const tap = (name: string) => fireEvent.click(screen.getByRole('button', { name }));

test('records lists every baby with age, next visit and a status in words', async () => {
  open('/records?show=babies');
  await screen.findByText('मीरा');
  const [three, two, one] = cards(); // newest saved first
  expect(one).toContain('मीरा'); // the mother leads the card
  expect(one).toContain('3 दिन');
  expect(one).toContain('जन्म 25 नव');
  expect(one).toContain('अगली विज़िट: दिन 3');
  expect(one).toContain('विज़िट बाकी');
  expect(two).toContain('Munni');
  expect(two).toContain('42 दिन पूरे');
  expect(two).not.toContain('अगली विज़िट');
  expect(three).toContain('(जुड़वाँ 2)');
  expect(three).toContain('सब पूरी');
});

test('a late baby past 42 days still shows the visit that was missed', async () => {
  vi.mocked(api.records).mockResolvedValue([row(5, { status: 'over_42', age_days: 45, next_visit_day: 28 })]);
  open('/records?show=babies');
  await screen.findByText('माँ 5');
  expect(cards()[0]).toContain('अगली विज़िट: दिन 28');
  expect(cards()[0]).toContain('42 दिन पूरे');
});

test.each([
  ['munni', ['Munni']], ['  MUN ', ['Munni']], ['geeta', ['Munni']], ['मीरा।', ['मीरा']],
  ['जुड़वाँ 2', ['सीता (जुड़वाँ 2)']],
])('searching %s filters by baby or mother name, with no call', async (typed, expected) => {
  open('/records?show=babies');
  await screen.findByText('मीरा');
  search(typed);
  expect(cards()).toHaveLength(expected.length);
  expected.forEach((name, i) => expect(cards()[i]).toContain(name));
  expect(api.records).toHaveBeenCalledTimes(1);
});

test('no match and no babies each say so', async () => {
  open('/records?show=babies');
  await screen.findByText('मीरा');
  search('zzz');
  expect(screen.getByText(t('records.noMatch'))).toBeTruthy();
  cleanup();
  vi.mocked(api.records).mockResolvedValue([]);
  open('/records?show=babies');
  await screen.findByText(t('records.none'));
  expect(screen.queryByText(t('records.noMatch'))).toBeNull();
});

test('records has a big button to add a baby, and each card opens that baby', async () => {
  open('/records?show=babies');
  await screen.findByText('मीरा');
  const add = screen.getByRole('button', { name: t('home.addBaby') });
  expect(add.className).toContain('min-h-[56px]');
  fireEvent.click(within(screen.getAllByRole('listitem')[1]).getByRole('button'));
  expect(at).toBe('/baby/2');
});

test('the add button goes to the register page', async () => {
  open('/records?show=babies');
  tap(t('home.addBaby'));
  expect(at).toBe('/register');
});

test('the profile shows the baby, the next date big, and each saved visit', async () => {
  open('/baby/4');
  await screen.findByRole('heading', { name: 'गुड़िया' });
  const saved_ = screen.getByRole('region', { name: t('saved.details') });
  expect(saved_.textContent).toContain(`${t('saved.motherName')}मीरा`);
  expect(saved_.textContent).toContain(`${t('register.birthDate')}18 नवंबर`);
  const next = screen.getByTestId('next-date');
  expect(next.textContent).toBe('25 नवंबर');
  expect(next.className).toContain('text-[32px]');
  tap(t('baby.visitsTab'));
  const visits = await screen.findByRole('list', { name: t('profile.visits') });
  expect(within(visits).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
    expect.stringMatching(/^दिन 3, 28 नव/), expect.stringMatching(/^दिन 1, 19 नव/),
  ]);
  expect(screen.getAllByRole('button', { name: new RegExp(t('profile.view')) })).toHaveLength(2);
});

test('the two top buttons start the due visit or go back to the records', async () => {
  open('/baby/4');
  await screen.findByRole('button', { name: 'आज की विज़िट बोलो' });
  const names = screen.getAllByRole('button').map((b) => b.textContent);
  expect(names.slice(0, 2)).toEqual(['पीछे', 'आज की विज़िट बोलो']);
  tap('आज की विज़िट बोलो');
  expect(at).toBe('/visit/4');
  cleanup();
  open('/baby/4');
  await screen.findByRole('heading', { name: 'गुड़िया' });
  tap('पीछे');
  expect(at).toBe('/records');
});

const nothingDue: [Partial<BabyDetail>, TranslationKey][] = [
  [{ visits: [{ visit_day: 7, due_date: '2026-12-05', state: 'upcoming' }] }, 'profile.notYet'],
  [{ visits: [{ visit_day: 3, due_date: '2026-11-21', state: 'done' }] }, 'pill.allDone'],
  [{ hbnc_closed: true, visits: [] }, 'pill.over42'],
];
test.each(nothingDue)('with no visit due there is no speak button, and it says why', async (over, why) => {
  vi.mocked(api.baby).mockResolvedValue(detail(over));
  open('/baby/4');
  await screen.findByText(t(why));
  expect(screen.queryByRole('button', { name: 'आज की विज़िट बोलो' })).toBeNull();
  expect(screen.getByRole('button', { name: 'पीछे' })).toBeTruthy();
});

test('a baby with no saved visit says so in Hindi', async () => {
  vi.mocked(api.babyVisits).mockResolvedValue([]);
  open('/baby/4?tab=visits');
  await screen.findByText('इस बच्चे की अभी कोई विज़िट सेव नहीं हुई।');
});

test('if the visits cannot load, the profile says so and can retry', async () => {
  vi.mocked(api.babyVisits).mockRejectedValueOnce(new Error('offline')).mockResolvedValue(saved);
  open('/baby/4?tab=visits');
  await screen.findByText(t('profile.visitsError'));
  expect(screen.queryByText(t('profile.noVisits'))).toBeNull(); // never "none" when unknown
  tap(t('retry'));
  await screen.findByRole('list', { name: t('profile.visits') });
});

test('a visit opens what was saved, then its copy page, and back leads home to this baby', async () => {
  vi.spyOn(api, 'visit').mockResolvedValue({
    id: 12, household_id: 4, mother_name: 'मीरा', baby_name: 'गुड़िया', visit_day: 3, recap_text: 'x', saved_at: null,
    next_visit_day: null, next_visit_date: null, next_visit_state: null, fields: [],
  });
  vi.spyOn(api, 'output').mockResolvedValue({
    visit_id: 12, household_id: 4, mother_name: 'मीरा', baby_name: 'गुड़िया', visit_day: 3, blocks: [], follow_ups: [],
  } satisfies VisitOutput);
  open('/baby/4?tab=visits');
  await screen.findByRole('list', { name: t('profile.visits') });
  fireEvent.click(screen.getAllByRole('button', { name: new RegExp(t('profile.view')) })[0]);
  expect(at).toBe('/record/visit/12');
  fireEvent.click(await screen.findByRole('button', { name: t('visit.openCopy') }));
  expect(at).toBe('/visit/12/output');
  fireEvent.click(await screen.findByRole('link', { name: t('back') }));
  await waitFor(() => expect(at).toBe('/record/visit/12'));
  await screen.findByRole('button', { name: t('visit.openCopy') });
  tap(t('back'));
  await waitFor(() => expect(at).toBe('/baby/4'));
});

test('a baby that is not hers shows only that it was not found', async () => {
  vi.mocked(api.baby).mockRejectedValue(new ApiError(404));
  vi.mocked(api.babyVisits).mockRejectedValue(new ApiError(404));
  open('/baby/99');
  await screen.findByText(t('baby.loadError'));
  expect(screen.queryByRole('list')).toBeNull();
  expect(screen.queryByText(t('profile.visitsError'))).toBeNull();
});
