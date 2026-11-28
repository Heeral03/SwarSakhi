/* Everything she saves can be found again, with every saved value. And the SwarSakhi brand. */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../App';
import { api, ApiError } from '../lib/api';
import { AuthProvider } from '../lib/auth';
import { DraftProvider } from '../lib/draft';
import { t, type TranslationKey } from '../lib/i18n';
import type { BabyDetail, HouseholdSummary, MotherDetail, RecordRow, SavedField, SavedVisit } from '../lib/types';

const baby: BabyDetail = {
  id: 4, mother_id: 7, mother_name: 'पूजा देवी', baby_name: '', baby_sex: 'not_told', birth_date: '2026-11-25',
  delivery_place: 'home', village: 'मानपुरा', family_note: '', twin_order: null, age_days: 3, hbnc_closed: false,
  can_correct: false, visits: [{ visit_day: 3, due_date: '2026-11-28', state: 'due_today' }],
};
const woman: MotherDetail = {
  id: 7, name: 'पूजा देवी', village: 'मानपुरा', note: 'नीला दरवाज़ा', status: 'pregnant',
  pregnancies: [{ id: 1, registered_on: '2026-11-01', edd: null, delivery_date: null, delivery_place: null }],
  babies: [], visits: [],
  entries: [{ id: 5, kind: 'anc', entry_date: '2026-11-20', value: null, note: 'कार्ड देखा', pregnancy_id: 1 }],
};
const field = (id: string, label_hi: string, over: Partial<SavedField> = {}): SavedField => ({
  id, label: id, label_hi, kind: 'text', unit: '', yes_no: false, value: null, number: null, polarity: null,
  quote: null, source: 'ai_verified', status: 'confirmed', added_signs: [], ...over,
});
const visit: SavedVisit = {
  id: 12, household_id: 4, mother_name: 'पूजा देवी', baby_name: '', visit_day: 3, recap_text: 'नाल सूखी है। वज़न 2.9 है।',
  saved_at: '2026-11-28T06:00:00', next_visit_day: 7, next_visit_date: '2026-12-02', next_visit_state: 'upcoming',
  fields: [
    field('cord', 'नाल', { value: 'नाल सूखी है।' }),
    field('baby_weight', 'बच्चे का वज़न', { kind: 'number', unit: 'kg', value: '2.9', number: '2.9', source: 'typed_edit' }),
    field('baby_temperature', 'बच्चे का तापमान', { kind: 'number', unit: '°F', source: 'skipped', status: 'missing' }),
    field('baby_danger_signs', 'बच्चे में खतरे के लक्षण', {
      yes_no: true, polarity: 'present', value: 'दूध नहीं पी रहा।', added_signs: ['सांस तेज़'], source: 'typed_edit',
    }),
    field('eyes', 'आँखें'),
  ],
};
const records: RecordRow[] = [1, 2, 9].map((id) => ({
  id, mother_name: `महिला ${id}`, baby_name: '', twin_order: null, birth_date: '2026-11-25', age_days: 3,
  status: 'pending', next_visit_day: 3, next_visit_due: '2026-11-28',
}));
const dueRows: HouseholdSummary[] = [1, 2, 3, 4, 5].map((id) => ({
  id, mother_name: `घर ${id}`, baby_name: '', village: 'V', delivery_type: 'home', age_days: 3,
  next_visit_day: 3, next_visit_due: '2026-11-28', due_state: 'due',
}));

let at = '';
function Spy() {
  at = useLocation().pathname;
  return null;
}

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'me').mockResolvedValue({ asha_id: 1, name: 'आशा देवी', village_or_ward: 'मानपुरा' });
  vi.spyOn(api, 'households').mockResolvedValue(dueRows);
  vi.spyOn(api, 'mothers').mockResolvedValue([]);
  vi.spyOn(api, 'records').mockResolvedValue(records);
  vi.spyOn(api, 'baby').mockResolvedValue(baby);
  vi.spyOn(api, 'babyVisits').mockResolvedValue([]);
  vi.spyOn(api, 'babyEntries').mockResolvedValue([]);
  vi.spyOn(api, 'mother').mockResolvedValue(woman);
  vi.spyOn(api, 'visit').mockResolvedValue(visit);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

async function open(path: string | { pathname: string; state: unknown }) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <DraftProvider>
        <AuthProvider autoDemo={false}>
          <App />
          <Spy />
        </AuthProvider>
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByRole('button', { name: t('top.logout') });
}
const tap = (name: string | RegExp) => fireEvent.click(screen.getByRole('button', { name }));
/** The saved-details card as [label, value] pairs. */
const details = () => {
  const card = screen.getByRole('region', { name: t('saved.details') });
  const labels = [...card.querySelectorAll('dt')];
  return labels.map((dt) => [dt.textContent, dt.nextElementSibling?.textContent]);
};

// --- the brand and the home page ---

test('the app is SwarSakhi, with the logo on the header and the home page', async () => {
  await open('/');
  expect(screen.getAllByRole('img', { name: /SwarSakhi/ }).length).toBeGreaterThanOrEqual(1);
  expect(screen.getByText('Aap boliye, documentation hum sambhal lenge.')).toBeTruthy();
});

test('the login page shows the full logo', async () => {
  vi.mocked(api.me).mockRejectedValue(new ApiError(401));
  vi.spyOn(api, 'demoAccounts').mockResolvedValue([]);
  render(<MemoryRouter><DraftProvider><AuthProvider autoDemo={false}><App /></AuthProvider></DraftProvider></MemoryRouter>);
  const logo = await screen.findByRole('img', { name: 'SwarSakhi: Aap boliye, documentation hum sambhal lenge.' });
  expect(logo.getAttribute('src')).toBe('/logo.png');
});

test('home has three clearly headed parts in order: saved records, add new, visits', async () => {
  await open('/');
  await screen.findByText('घर 1');
  const headings = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent);
  expect(headings).toEqual([t('home.savedTitle'), t('home.addTitle'), 'आज किसके घर जाना है?']);
});

test('home shows three visits and offers the rest', async () => {
  await open('/');
  await screen.findByText('घर 1');
  const shown = () => within(screen.getByRole('list', { name: t('home.dueNow') })).getAllByRole('listitem').length;
  expect(shown()).toBe(3);
  tap(t('home.showAll', { count: 2 }));
  expect(shown()).toBe(5);
});

test('the first tab is called Home', async () => {
  await open('/');
  const tabs = within(screen.getByRole('navigation', { name: t('tabs.label') })).getAllByRole('link');
  expect(tabs.map((a) => a.textContent)).toEqual(['होम', 'रिकॉर्ड', 'रिपोर्ट']);
});

// --- saved records ---

test('records put the newest saved first, and say so', async () => {
  await open('/records?show=babies');
  await screen.findByText('महिला 9');
  const names = within(screen.getByRole('list', { name: t('cat.babies') })).getAllByRole('listitem').map((li) => li.textContent);
  expect(names.map((n) => n?.match(/महिला \d/)?.[0])).toEqual(['महिला 9', 'महिला 2', 'महिला 1']);
  expect(screen.getByRole('heading', { name: t('home.savedTitle') })).toBeTruthy();
  expect(screen.getByText(t('records.newestFirst'))).toBeTruthy();
});

test('a baby’s page lists every saved detail, empty ones included', async () => {
  await open('/baby/4');
  await screen.findByRole('region', { name: t('saved.details') });
  const labels: TranslationKey[] = [
    'saved.motherName', 'saved.babyName', 'saved.sex', 'register.birthDate', 'register.place', 'register.village',
    'register.note',
  ];
  expect(details()).toEqual(labels.map((key, i) => [t(key), [
    'पूजा देवी', t('saved.notWritten'), t('sex.not_told'), '25 नवंबर', t('place.home'), 'मानपुरा', t('saved.notWritten'),
  ][i]]));
});

test('a mother’s page lists her saved details and her saved notes together', async () => {
  await open('/mother/7');
  await screen.findByRole('region', { name: t('saved.details') });
  const found = Object.fromEntries(details());
  expect(found[t('mother.name')]).toBe('पूजा देवी');
  expect(found[t('register.village')]).toBe('मानपुरा');
  expect(found[t('register.note')]).toBe('नीला दरवाज़ा');
  expect(found[t('mother.eddLabel')]).toBe(t('saved.notWritten'));
  const notes = screen.getByRole('list', { name: t('mother.notes') });
  expect(notes.textContent).toContain('ANC विज़िट');
  expect(notes.textContent).toContain('कार्ड देखा');
});

test('after a note is saved she is told, and sees it on the same screen', async () => {
  const added = { id: 6, kind: 'anc' as const, entry_date: '2026-11-28', value: null, note: 'नई बात', pregnancy_id: 1 };
  vi.mocked(api.mother).mockResolvedValueOnce(woman).mockResolvedValue({ ...woman, entries: [added, ...woman.entries] });
  vi.spyOn(api, 'addMotherEntry').mockResolvedValue(added);
  await open('/mother/7');
  await screen.findByRole('region', { name: t('saved.details') });
  tap(t('mother.addAnc'));
  tap(t('entry.today'));
  tap(t('register.save'));
  await screen.findByText('नई बात');
  expect(screen.getByTestId('saved-banner').textContent).toContain('सेव हो गया');
});

test('a new pregnant woman’s page says it is saved and where to find it', async () => {
  await open({ pathname: '/mother/7', state: { justSaved: true } });
  const banner = await screen.findByTestId('saved-banner');
  expect(banner.textContent).toContain('सेव हो गया');
  expect(banner.textContent).toContain(t('saved.findIt', { place: t('cat.mothers') }));
});

test('after adding a baby it says where it is kept and opens its saved details', async () => {
  await open({ pathname: '/baby/4', state: { justSaved: true } });
  const banner = await screen.findByTestId('saved-banner');
  expect(banner.textContent).toContain(t('saved.findIt', { place: t('cat.babies') }));
  tap(t('saved.seeDetails'));
  await screen.findByRole('region', { name: t('saved.details') });
});

test('after saving a visit she can open what was saved', async () => {
  await open('/saved/12');
  await screen.findByText(t('saved.findIt', { place: t('cat.babies') }));
  tap(t('saved.seeDetails'));
  expect(at).toBe('/record/visit/12');
});

test('a saved visit shows every recorded answer and her whole recap', async () => {
  await open('/record/visit/12');
  await screen.findByRole('heading', { name: 'पूजा देवी का बच्चा' });
  const rows = within(screen.getByRole('list', { name: t('visit.recorded') })).getAllByRole('listitem').map((li) => li.textContent ?? '');
  expect(rows).toHaveLength(4); // the four with something recorded
  expect(rows[0]).toContain('नाल');
  expect(rows[0]).toContain('नाल सूखी है।');
  expect(rows[1]).toContain('2.9 kg');
  expect(rows[1]).toContain(t('visit.youChanged'));
  expect(rows[2]).toContain(t('field.notTaken'));
  expect(rows[3]).toContain(t('yesno.present'));
  expect(rows[3]).toContain('दूध नहीं पी रहा।');
  expect(rows[3]).toContain('सांस तेज़');
  expect(rows[3]).toContain(t('sign.addedByYou'));
  const unsaid = screen.getByText(t('visit.unsaid', { count: 1 })).closest('details')!;
  expect(unsaid.textContent).toContain('आँखें');
  expect(screen.getByTestId('full-recap').textContent).toBe(visit.recap_text);
  expect(screen.getByRole('navigation', { name: t('tabs.label') })).toBeTruthy();
  tap(t('visit.openCopy'));
  expect(at).toBe('/visit/12/output');
});

test('back from a saved visit goes to that baby’s visits', async () => {
  await open('/record/visit/12');
  await screen.findByRole('heading', { name: 'पूजा देवी का बच्चा' });
  tap(t('back'));
  await waitFor(() => expect(at).toBe('/baby/4'));
});

test('a visit that is not hers shows only that it was not found', async () => {
  vi.mocked(api.visit).mockRejectedValue(new ApiError(404));
  await open('/record/visit/99');
  await screen.findByText(t('visit.loadError'));
  expect(screen.queryByRole('list', { name: t('visit.recorded') })).toBeNull();
});

test('reloading keeps the screen, but a different record never shows the old one', async () => {
  const { useLoad } = await import('../lib/useLoad');
  const { renderHook, act } = await import('@testing-library/react');
  const first = () => Promise.resolve('first');
  const never = () => new Promise<string>(() => {});
  const hook = renderHook(({ load }) => useLoad(load), { initialProps: { load: first as () => Promise<string> } });
  await waitFor(() => expect(hook.result.current.data).toBe('first'));
  act(() => hook.result.current.reload());
  expect(hook.result.current.data).toBe('first');
  hook.rerender({ load: never });
  expect(hook.result.current.data).toBeNull();
});
