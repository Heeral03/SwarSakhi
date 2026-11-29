/* The simple app: one home page with four choices, one place for each action, one page per record. */
import { act, cleanup, fireEvent, render, renderHook, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../App';
import { api, ApiError } from '../lib/api';
import { AuthProvider } from '../lib/auth';
import * as clipboard from '../lib/clipboard';
import { DraftProvider } from '../lib/draft';
import { formatDate } from '../lib/format';
import { t, type TranslationKey } from '../lib/i18n';
import { todayIso } from '../lib/register';
import replies from '../test/fixtures/records.json';
import { todayCard, todayView } from '../test/today';
import type {
  BabyDetail, CareEntry, HouseholdSummary, MotherDetail, MotherRow, RecordRow, SavedField, SavedVisit, VisitOutput, VisitRecords,
} from '../lib/types';
import { useLoad } from '../lib/useLoad';

const due = (id: number, due_state: HouseholdSummary['due_state'], over: Partial<HouseholdSummary> = {}): HouseholdSummary => ({
  id, mother_name: `महिला ${id}`, baby_name: '', baby_sex: 'girl', village: 'V', delivery_type: 'home',
  age_days: 3, next_visit_day: 3, next_visit_due: '2026-11-28', due_state, ...over,
});
const babies: RecordRow[] = [1, 2, 9].map((id) => ({
  id, mother_id: 7, mother_name: `महिला ${id}`, baby_name: id === 2 ? 'Munni' : '', baby_sex: 'boy', twin_order: null,
  birth_date: '2026-11-25', age_days: 3, status: 'pending', next_visit_day: 3, next_visit_due: '2026-11-28',
}));
const mothers: MotherRow[] = [
  { id: 7, name: 'पूजा देवी', village: 'मानपुरा', status: 'mother', edd: null, baby_count: 1 },
  { id: 8, name: 'लक्ष्मी देवी', village: 'मानपुरा', status: 'pregnant', edd: '2027-01-12', baby_count: 0 },
];
const pregnant: MotherDetail = {
  id: 8, name: 'लक्ष्मी देवी', village: 'मानपुरा', note: 'नीला दरवाज़ा', status: 'pregnant',
  pregnancies: [{ id: 1, registered_on: '2026-10-01', edd: '2027-01-12', delivery_date: null, delivery_place: null }],
  babies: [], visits: [],
  entries: [{ id: 1, kind: 'anc', entry_date: '2026-10-05', value: null, note: 'पहली जाँच', pregnancy_id: 1 }],
};
const delivered: MotherDetail = {
  id: 7, name: 'पूजा देवी', village: 'मानपुरा', note: '', status: 'mother',
  pregnancies: [{ id: 2, registered_on: '2026-09-01', edd: null, delivery_date: '2026-11-25', delivery_place: 'home' }],
  babies: [babies[0]],
  entries: [{ id: 3, kind: 'pnc', entry_date: '2026-11-27', value: null, note: 'घर गई', pregnancy_id: 2 }],
  visits: [{ visit_id: 12, household_id: 4, visit_day: 3, saved_on: '2026-11-28', baby_name: '', twin_order: null }],
};
const babyDetail: BabyDetail = {
  id: 4, mother_id: 7, mother_name: 'पूजा देवी', baby_name: '', baby_sex: 'not_told', birth_date: '2026-11-25',
  delivery_place: 'home', village: 'मानपुरा', family_note: '', twin_order: null, age_days: 3, hbnc_closed: false,
  can_correct: false, visits: [{ visit_day: 3, due_date: '2026-11-28', state: 'due_today' }],
};
const notes: CareEntry[] = [
  { id: 3, kind: 'hbyc', entry_date: '2026-11-28', value: null, note: 'घर गई' },
  { id: 1, kind: 'weight', entry_date: '2026-11-27', value: '2.9', note: '' },
  { id: 2, kind: 'immunisation', entry_date: '2026-11-26', value: 'BCG', note: 'कार्ड पर' },
];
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
    field('baby_danger_signs', 'खतरे के लक्षण', {
      yes_no: true, polarity: 'present', value: 'दूध नहीं पी रहा।', added_signs: ['सांस तेज़'], source: 'typed_edit',
    }),
    field('eyes', 'आँखें'),
  ],
};
const output: VisitOutput = {
  visit_id: 12, household_id: 4, mother_name: 'पूजा देवी', baby_name: '', visit_day: 3, follow_ups: [],
  blocks: [
    { title: 'बच्चा', lines: ['नाल: सूखी'], text: 'नाल: सूखी' },
    { title: 'माँ', lines: ['खून: नहीं'], text: 'खून: नहीं' },
  ],
};

let at = '';
function Spy() {
  const location = useLocation();
  at = location.pathname + location.search;
  return null;
}

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'me').mockResolvedValue({ asha_id: 1, name: 'आशा देवी', village_or_ward: 'मानपुरा' });
  vi.spyOn(api, 'households').mockResolvedValue([
    due(1, 'overdue'), due(2, 'due', { baby_name: 'मुन्नी' }), due(3, 'later'), due(4, 'due', { twin_order: 2 }),
  ]);
  vi.spyOn(api, 'today').mockResolvedValue(todayView({
    overdue: [todayCard(1, { days_late: 2 })],
    due_today: [todayCard(2, { baby_name: 'मुन्नी' }), todayCard(4, { twin_order: 2 })],
  }));
  vi.spyOn(api, 'records').mockResolvedValue(babies);
  vi.spyOn(api, 'mothers').mockResolvedValue(mothers);
  vi.spyOn(api, 'mother').mockImplementation(async (id) => (id === 7 ? delivered : pregnant));
  vi.spyOn(api, 'baby').mockResolvedValue(babyDetail);
  vi.spyOn(api, 'babyVisits').mockResolvedValue([{ visit_id: 12, visit_day: 3, saved_on: '2026-11-28', reviews_resolved: 0 }]);
  vi.spyOn(api, 'babyEntries').mockResolvedValue(notes);
  vi.spyOn(api, 'visit').mockResolvedValue(visit);
  vi.spyOn(api, 'output').mockResolvedValue(output);
  vi.spyOn(api, 'form').mockResolvedValue([]);
  vi.spyOn(api, 'monthly').mockResolvedValue({
    month: todayIso().slice(0, 7), as_of: todayIso(), visits_done: 1, overdue_now: 0, babies_visited: 1,
    danger_sign_present: 0, with_not_taken: 0,
  });
  vi.spyOn(api, 'reportVisits').mockResolvedValue([
    { visit_id: 12, household_id: 4, visit_day: 3, saved_on: '2026-11-28', mother_name: 'पूजा देवी', baby_name: '', twin_order: null },
  ]);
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
const menu = (key: TranslationKey) => screen.getByRole('button', { name: new RegExp(`^${t(key)}`) });
const items = (name: string) => within(screen.getByRole('list', { name })).getAllByRole('listitem').map((li) => li.textContent ?? '');
const box = (name: string) => screen.getByRole('textbox', { name }) as HTMLInputElement;
const heading = (name: string) => screen.findByRole('heading', { name });
const details = () => {
  const card = screen.getByRole('region', { name: t('saved.details') });
  return Object.fromEntries([...card.querySelectorAll('dt')].map((dt) => [dt.textContent, dt.nextElementSibling?.textContent]));
};

// --- home ---

test('home has exactly four choices, in the order of her day, and nothing else to tap', async () => {
  await open('/');
  const list = within(screen.getByRole('navigation', { name: t('home.menu') })).getAllByRole('button');
  expect(list.map((b) => b.querySelector('span span')?.textContent)).toEqual(['आज की विज़िट', 'रिकॉर्ड', 'रिपोर्ट', 'नया जोड़ो']);
  expect(within(screen.getByRole('main')).getAllByRole('button')).toHaveLength(4);
  expect(screen.queryAllByRole('link')).toHaveLength(0); // no tab bar
  expect(screen.queryByText(/आपने जो भी सेव किया/)).toBeNull();
  expect(screen.getByText('Aap boliye, documentation hum sambhal lenge.')).toBeTruthy();
});

test('the first choice counts today’s and late houses, and shows a dash if unknown', async () => {
  await open('/');
  await waitFor(() => expect(screen.getByTestId('menu-count').textContent).toBe('3'));
  cleanup();
  vi.mocked(api.households).mockRejectedValue(new Error('offline'));
  await open('/');
  expect(screen.getByTestId('menu-count').textContent).toBe('–');
});

test.each([
  ['menu.today', '/today'], ['menu.records', '/records'], ['menu.report', '/report'], ['menu.add', '/add'],
] as const)('%s opens its own page, with one way back home', async (key, path) => {
  await open('/');
  fireEvent.click(menu(key));
  expect(at).toBe(path);
  const links = screen.getAllByRole('link');
  expect(links.map((a) => a.textContent)).toEqual([t('back')]);
  fireEvent.click(links[0]);
  expect(at).toBe('/');
});

// --- today ---

test('today’s visits lead with late houses, by the mother; the button starts that visit', async () => {
  await open('/today');
  await screen.findByText('महिला 1');
  expect(items(t('today.overdue'))[0]).toContain('देर, 2 दिन');
  expect(items(t('today.due'))[0]).toContain('बच्चा: मुन्नी');
  expect(items(t('today.due'))[1]).toContain('महिला 4 (जुड़वाँ 2)');
  tap(`${t('today.start')}: महिला 1`);
  expect(at).toBe('/visit/1');
});

test('the speak page says whose house it is, the step, and goes back to today', async () => {
  await open('/visit/1');
  await screen.findByRole('textbox', { name: t('recap.label') });
  expect(screen.getByText(t('baby.of', { mother: 'महिला 1' }))).toBeTruthy();
  expect(within(screen.getByRole('list', { name: t('steps.label') })).getByText(new RegExp(t('steps.speak'))).closest('li')?.getAttribute('aria-current')).toBe('step');
  expect(screen.getByRole('link', { name: t('recap.about') }).getAttribute('href')).toBe('/baby/1');
  expect(screen.getByRole('link', { name: t('back') }).getAttribute('href')).toBe('/today');
});

test('an old saved link opens the result page of that visit', async () => {
  vi.spyOn(api, 'visitRecords').mockResolvedValue(replies.hi as VisitRecords);
  await open('/saved/12');
  await screen.findByRole('region', { name: replies.hi.summary.title });
  expect(at).toBe('/visit/12/records');
});

// --- add new ---

test('add new has two choices only', async () => {
  await open('/add');
  expect(within(screen.getByRole('main')).getAllByRole('button')).toHaveLength(2);
  fireEvent.click(menu('add.pregnant'));
  expect(at).toBe('/mother/new');
});

test('a pregnant woman needs only a name; a known name is asked about; then it says saved', async () => {
  const asked = new ApiError(409, null, {
    problem: 'mother_exists', mothers: [{ id: 7, name: 'पूजा देवी', village: 'मानपुरा', baby_count: 1, pregnant: false }],
  });
  const send = vi.spyOn(api, 'registerPregnancy').mockRejectedValueOnce(asked).mockResolvedValue(pregnant);
  await open('/mother/new');
  expect((screen.getByLabelText(t('mother.edd')) as HTMLInputElement).value).toBe('');
  const more = screen.getByText(t('register.more')).closest('details') as HTMLDetailsElement;
  expect(more.open).toBe(false);
  fireEvent.change(box(t('mother.name')), { target: { value: 'पूजा देवी' } });
  tap(t('register.save'));
  expect((await screen.findByRole('alert')).textContent).toContain(t('mother.which'));
  tap(t('mother.other'));
  await waitFor(() => expect(at).toBe('/mother/8'));
  expect(send.mock.calls[1][0]).toEqual({ name: 'पूजा देवी', village: 'मानपुरा', note: '', edd: null, new_mother: true });
  expect((await screen.findByTestId('saved-banner')).textContent).toContain(t('saved.findIt', { place: t('cat.mothers') }));
});

test.each([
  [() => t('mother.same', { village: 'मानपुरा', count: 1 }), { mother_id: 7 }],
  [() => t('mother.other'), { new_mother: true }],
])('adding a baby with a known mother name asks which woman (%#)', async (answer, sent) => {
  const asked = new ApiError(409, null, {
    problem: 'mother_exists', mothers: [{ id: 7, name: 'पूजा देवी', village: 'मानपुरा', baby_count: 1, pregnant: false }],
  });
  const send = vi.spyOn(api, 'register').mockRejectedValueOnce(asked).mockRejectedValue(new Error('stop'));
  await open('/register');
  fireEvent.change(box(t('register.mother')), { target: { value: 'पूजा देवी' } });
  fireEvent.change(screen.getByLabelText(t('register.birthDate')), { target: { value: todayIso() } });
  tap(t('place.home'));
  tap(t('register.save'));
  await screen.findByRole('alert');
  tap(answer());
  await waitFor(() => expect(send).toHaveBeenCalledTimes(2));
  expect(send.mock.calls[1][0]).toMatchObject(sent);
});

// --- records ---

test('records: mothers or babies, newest saved first, with search and no other buttons', async () => {
  await open('/records');
  await screen.findByText('लक्ष्मी देवी');
  expect(items(t('cat.mothers'))[0]).toContain('लक्ष्मी देवी');
  expect(screen.getByRole('button', { name: 'माताएँ (2)' }).getAttribute('aria-pressed')).toBe('true');
  expect(screen.queryByRole('button', { name: new RegExp(t('home.addPregnant')) })).toBeNull();
  tap('बच्चे (3)');
  expect(at).toBe('/records?show=babies');
  expect(items(t('cat.babies')).map((row) => row.match(/महिला \d/)?.[0])).toEqual(['महिला 9', 'महिला 2', 'महिला 1']);
  fireEvent.change(screen.getByRole('searchbox', { name: t('records.search') }), { target: { value: ' mun। ' } });
  expect(items(t('cat.babies'))).toHaveLength(1);
  fireEvent.click(within(screen.getByRole('list', { name: t('cat.babies') })).getByRole('button'));
  expect(at).toBe('/baby/2');
});

test('records that did not load say so, never that there are none', async () => {
  vi.mocked(api.mothers).mockRejectedValue(new Error('offline'));
  await open('/records');
  await screen.findByText(t('records.loadError'));
  expect(screen.queryByText(t('records.noMothers'))).toBeNull();
});

// --- the baby's page ---

test('a baby’s page shows everything saved, with no second way to start a visit', async () => {
  await open('/baby/4');
  await heading('पूजा देवी का बच्चा');
  expect(screen.getByTestId('next-date').textContent).toBe(formatDate('2026-11-28'));
  expect(screen.getByText(t('profile.inToday'))).toBeTruthy();
  expect(screen.queryByRole('button', { name: /विज़िट बोलो/ })).toBeNull();
  expect(details()).toMatchObject({
    [t('saved.motherName')]: 'पूजा देवी', [t('saved.babyName')]: t('saved.notWritten'),
    [t('saved.sex')]: t('sex.not_told'), [t('register.village')]: 'मानपुरा', [t('register.note')]: t('saved.notWritten'),
  });
  await screen.findByRole('list', { name: t('profile.visits') });
  await screen.findByRole('list', { name: t('note.babyTitle') });
  const written = items(t('note.babyTitle'));
  expect(written[0]).toContain('HBYC');
  expect(written[1]).toContain('2.9 kg');
  expect(written[2]).toContain('BCG');
  expect(document.body.textContent).not.toMatch(/अगला टीका|कम वज़न|सामान्य|normal/i);
  expect(screen.getAllByRole('button', { name: t('note.add') })).toHaveLength(1);
});

test('its one button asks what to write, then keeps exactly what was typed', async () => {
  const send = vi.spyOn(api, 'addBabyEntry').mockRejectedValue(new ApiError(422, null, [{ field: 'value', problem: 'not_a_number' }]));
  await open('/baby/4');
  await screen.findByRole('list', { name: t('note.babyTitle') });
  tap(t('note.add'));
  const choices = within(screen.getByRole('group', { name: t('note.which') })).getAllByRole('button').map((b) => b.textContent);
  expect(choices).toEqual([t('note.hbyc'), t('note.weight'), t('note.vaccine'), t('field.cancel')]);
  tap(t('note.weight'));
  const date = screen.getByLabelText(t('entry.date')) as HTMLInputElement;
  expect(date.value).toBe(''); // nothing she did not say
  tap(t('entry.today'));
  fireEvent.change(box(t('entry.weight')), { target: { value: 'चार' } });
  tap(t('register.save'));
  expect((await screen.findByRole('alert')).textContent).toBe(t('entry.badNumber'));
  expect(box(t('entry.weight')).value).toBe('चार');
  expect(send).toHaveBeenCalledWith(4, { kind: 'weight', entry_date: todayIso(), value: 'चार', note: '' });
});

test('if the notes cannot load it never says there are none', async () => {
  vi.mocked(api.babyEntries).mockRejectedValue(new Error('offline'));
  await open('/baby/4');
  await screen.findByText(t('entry.loadError'));
  expect(screen.queryByText(t('note.none'))).toBeNull();
});

test('the baby’s page leads to the mother, and a saved visit opens by tapping it', async () => {
  await open('/baby/4');
  const visits = await screen.findByRole('list', { name: t('profile.visits') });
  fireEvent.click(within(visits).getByRole('button'));
  expect(at).toBe('/record/visit/12');
  cleanup();
  await open('/baby/4');
  await heading('पूजा देवी का बच्चा');
  tap(t('baby.openMother'));
  expect(at).toBe('/mother/7');
});

// --- the mother's page ---

test('a pregnant woman: date as written, details, history, and one button for ANC or delivery', async () => {
  await open('/mother/8');
  await heading('लक्ष्मी देवी');
  expect(screen.getByTestId('edd').textContent).toBe('12 जनवरी');
  expect(details()[t('register.note')]).toBe('नीला दरवाज़ा');
  expect(items(t('mother.history'))).toEqual([expect.stringContaining('पहली जाँच'), expect.stringContaining(t('mother.registered'))]);
  expect(within(screen.getByRole('main')).getAllByRole('button').map((b) => b.textContent)).toEqual([t('back'), t('note.add')]);
  tap(t('note.add'));
  expect(within(screen.getByRole('group', { name: t('note.which') })).getAllByRole('button').map((b) => b.textContent))
    .toEqual([t('entry.anc'), t('mother.delivery'), t('field.cancel')]);
});

test('after a note is saved she is told, and sees it on the same page', async () => {
  const added = { id: 6, kind: 'anc' as const, entry_date: todayIso(), value: null, note: 'नई बात', pregnancy_id: 1 };
  vi.mocked(api.mother).mockResolvedValueOnce(pregnant).mockResolvedValue({ ...pregnant, entries: [added, ...pregnant.entries] });
  const send = vi.spyOn(api, 'addMotherEntry').mockResolvedValue(added);
  await open('/mother/8');
  await heading('लक्ष्मी देवी');
  tap(t('note.add'));
  tap(t('entry.anc'));
  tap(t('entry.today'));
  fireEvent.change(box(t('entry.note')), { target: { value: 'नई बात' } });
  const save = screen.getByRole('button', { name: t('register.save') });
  fireEvent.click(save);
  fireEvent.click(save);
  await screen.findByText('नई बात');
  expect(screen.getByTestId('saved-banner').textContent).toContain('सेव हो गया');
  expect(send).toHaveBeenCalledExactlyOnceWith(8, { kind: 'anc', entry_date: todayIso(), value: '', note: 'नई बात' });
});

test('delivery needs a date and a place', async () => {
  const send = vi.spyOn(api, 'recordDelivery').mockResolvedValue(delivered);
  await open('/mother/8');
  await heading('लक्ष्मी देवी');
  tap(t('note.add'));
  tap(t('mother.delivery'));
  const save = () => screen.getByRole('button', { name: t('register.save') }) as HTMLButtonElement;
  fireEvent.change(screen.getByLabelText(t('mother.deliveryDate')), { target: { value: '2026-11-27' } });
  expect(save().disabled).toBe(true);
  tap(t('place.home'));
  fireEvent.click(save());
  await waitFor(() => expect(send).toHaveBeenCalledWith(8, '2026-11-27', 'home'));
});

test('after delivery: baby, one joined history, and the button opens PNC directly', async () => {
  await open('/mother/7');
  await heading('पूजा देवी');
  expect(items(t('mother.babies'))).toHaveLength(1);
  const history = items(t('mother.history'));
  expect(history.map((row) => row.slice(0, 14))).toEqual([
    expect.stringContaining('HBNC'), expect.stringContaining('PNC'),
    expect.stringContaining(t('saved.delivery')), expect.stringContaining('गर्भावस्था'),
  ]);
  tap(t('note.add'));
  expect(screen.queryByRole('group', { name: t('note.which') })).toBeNull();
  expect(screen.getByRole('region', { name: t('entry.pnc') })).toBeTruthy();
  tap(t('field.cancel'));
  fireEvent.click(within(screen.getByRole('list', { name: t('mother.history') })).getByRole('button'));
  expect(at).toBe('/record/visit/12');
});

// --- a saved visit, and the report ---

test('a saved visit: copy all in one tap, then every answer and the whole recap', async () => {
  const copy = vi.spyOn(clipboard, 'copyText').mockResolvedValue(true);
  await open('/record/visit/12');
  await heading('पूजा देवी का बच्चा');
  fireEvent.click(await screen.findByRole('button', { name: t('output.copyAll') }));
  await screen.findByText(t('output.copied'));
  expect(copy).toHaveBeenCalledWith('बच्चा\nनाल: सूखी\n\nमाँ\nखून: नहीं');
  expect(screen.getByText(t('visit.copyParts')).closest('details')?.open).toBe(false);

  const rows = items(t('visit.recorded'));
  expect(rows).toHaveLength(4);
  expect(rows[1]).toContain('2.9 kg');
  expect(rows[1]).toContain(t('visit.youChanged'));
  expect(rows[2]).toContain(t('field.notTaken'));
  for (const part of [t('yesno.present'), 'दूध नहीं पी रहा।', 'सांस तेज़', t('sign.addedByYou')]) expect(rows[3]).toContain(part);
  expect(screen.getByText(t('visit.unsaid', { count: 1 })).closest('details')?.textContent).toContain('आँखें');
  expect(screen.getByTestId('full-recap').textContent).toBe(visit.recap_text);
});

test('a visit that is not hers shows only that it was not found', async () => {
  vi.mocked(api.visit).mockRejectedValue(new ApiError(404));
  vi.mocked(api.output).mockRejectedValue(new ApiError(404));
  await open('/record/visit/99');
  await screen.findByText(t('visit.loadError'));
  expect(screen.queryByRole('list', { name: t('visit.recorded') })).toBeNull();
  expect(screen.queryByRole('button', { name: t('output.copyAll') })).toBeNull();
});

test('the report lists the month’s visits to open and copy, and back returns to it', async () => {
  await open('/report');
  const list = await screen.findByRole('list', { name: t('report.visitsTitle') });
  await waitFor(() => expect(within(list).getAllByRole('listitem')).toHaveLength(1));
  expect(list.textContent).toContain('पूजा देवी');
  fireEvent.click(within(list).getByRole('button'));
  expect(at).toBe('/record/visit/12');
  await heading('पूजा देवी का बच्चा');
  tap(t('back'));
  expect(at).toBe('/report');
});

test('reloading keeps the screen, but a different record never shows the old one', async () => {
  const first = () => Promise.resolve('first');
  const never = () => new Promise<string>(() => {});
  const hook = renderHook(({ load }) => useLoad(load), { initialProps: { load: first as () => Promise<string> } });
  await waitFor(() => expect(hook.result.current.data).toBe('first'));
  act(() => hook.result.current.reload());
  expect(hook.result.current.data).toBe('first');
  hook.rerender({ load: never });
  expect(hook.result.current.data).toBeNull();
});
