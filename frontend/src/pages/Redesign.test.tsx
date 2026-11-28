/* Redesign C: home, the two record books, and one continuous record for mother and baby. */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../App';
import { api, ApiError } from '../lib/api';
import { formatDate } from '../lib/format';
import { AuthProvider } from '../lib/auth';
import { DraftProvider } from '../lib/draft';
import { t } from '../lib/i18n';
import { todayIso } from '../lib/register';
import type { BabyDetail, CareEntry, HouseholdSummary, MotherDetail, MotherRow, RecordRow } from '../lib/types';

const due = (id: number, due_state: HouseholdSummary['due_state'], over: Partial<HouseholdSummary> = {}): HouseholdSummary => ({
  id, mother_name: `महिला ${id}`, baby_name: '', baby_sex: 'girl', village: 'V', delivery_type: 'home',
  age_days: 3, next_visit_day: 3, next_visit_due: '2026-11-28', due_state, ...over,
});
const babies: RecordRow[] = [
  { id: 4, mother_id: 7, mother_name: 'पूजा देवी', baby_name: '', baby_sex: 'boy', twin_order: null, birth_date: '2026-11-25',
    age_days: 3, status: 'pending', next_visit_day: 3, next_visit_due: '2026-11-28' },
];
const mothers: MotherRow[] = [
  { id: 8, name: 'लक्ष्मी देवी', village: 'मानपुरा', status: 'pregnant', edd: '2027-01-12', baby_count: 0 },
  { id: 7, name: 'पूजा देवी', village: 'मानपुरा', status: 'mother', edd: null, baby_count: 1 },
];
const woman = (over: Partial<MotherDetail> = {}): MotherDetail => ({
  id: 8, name: 'लक्ष्मी देवी', village: 'मानपुरा', note: '', status: 'pregnant',
  pregnancies: [{ id: 1, registered_on: '2026-10-01', edd: '2027-01-12', delivery_date: null, delivery_place: null }],
  babies: [], visits: [],
  entries: [
    { id: 2, kind: 'anc', entry_date: '2026-11-20', value: null, note: 'दूसरी जाँच', pregnancy_id: 1 },
    { id: 1, kind: 'anc', entry_date: '2026-10-05', value: null, note: 'पहली जाँच', pregnancy_id: 1 },
  ],
  ...over,
});
const delivered = woman({
  id: 7, name: 'पूजा देवी', status: 'mother',
  pregnancies: [{ id: 1, registered_on: '2026-09-01', edd: null, delivery_date: '2026-11-25', delivery_place: 'home' }],
  babies,
  entries: [
    { id: 3, kind: 'pnc', entry_date: '2026-11-27', value: null, note: 'घर गई', pregnancy_id: 1 },
    { id: 1, kind: 'anc', entry_date: '2026-10-05', value: null, note: 'जाँच', pregnancy_id: 1 },
  ],
  visits: [{ visit_id: 12, household_id: 4, visit_day: 3, saved_on: '2026-11-28', baby_name: '', twin_order: null }],
});
const babyDetail: BabyDetail = {
  id: 4, mother_id: 7, mother_name: 'पूजा देवी', baby_name: '', baby_sex: 'boy', birth_date: '2026-11-25',
  delivery_place: 'home', village: 'मानपुरा', family_note: '', twin_order: null, age_days: 3, hbnc_closed: false,
  can_correct: false, visits: [{ visit_day: 3, due_date: '2026-11-28', state: 'due_today' }],
};
const notes: CareEntry[] = [
  { id: 1, kind: 'weight', entry_date: '2026-11-27', value: '2.9', note: '' },
  { id: 2, kind: 'immunisation', entry_date: '2026-11-26', value: 'BCG', note: 'कार्ड पर' },
  { id: 3, kind: 'hbyc', entry_date: '2026-11-28', value: null, note: 'घर गई' },
];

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
    due(1, 'overdue'), due(2, 'due', { baby_name: 'मुन्नी' }), due(3, 'later', { twin_order: 2 }),
  ]);
  vi.spyOn(api, 'records').mockResolvedValue(babies);
  vi.spyOn(api, 'mothers').mockResolvedValue(mothers);
  vi.spyOn(api, 'mother').mockImplementation(async (id) => (id === 7 ? delivered : woman()));
  vi.spyOn(api, 'baby').mockResolvedValue(babyDetail);
  vi.spyOn(api, 'babyVisits').mockResolvedValue([{ visit_id: 12, visit_day: 3, saved_on: '2026-11-28', reviews_resolved: 0 }]);
  vi.spyOn(api, 'babyEntries').mockResolvedValue(notes);
  vi.spyOn(api, 'form').mockResolvedValue([]);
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
const items = (name: string) => within(screen.getByRole('list', { name })).getAllByRole('listitem').map((li) => li.textContent ?? '');
const field = (name: string) => screen.getByRole('textbox', { name }) as HTMLInputElement;

// --- home ---

test('home has the two record books with real counts', async () => {
  await open('/');
  const book = (name: string) => screen.getByRole('button', { name: new RegExp(`^${name}`) });
  await waitFor(() => expect(book('माताएँ').textContent).toBe('माताएँ2गर्भावस्था और ANC रिकॉर्ड'));
  expect(book('बच्चे').textContent).toBe('बच्चे1HBNC और HBYC रिकॉर्ड');
  fireEvent.click(book('माताएँ'));
  expect(at).toBe('/records?show=mothers');
});

test('a count that did not load shows a dash, never a zero', async () => {
  vi.mocked(api.mothers).mockRejectedValue(new Error('offline'));
  await open('/');
  await screen.findByText('महिला 1');
  expect(screen.getByRole('button', { name: /^माताएँ/ }).textContent).toContain('–');
});

test('the home list leads with the mother, and later visits are folded away', async () => {
  await open('/');
  await screen.findByText('महिला 1');
  const now = items(t('home.dueNow'));
  expect(now).toHaveLength(2);
  expect(now[0]).toMatch(/महिला 1बेटी · .*विज़िट दिन 3 · 28 नवंबर/);
  expect(now[0]).toContain(t('pill.overdue'));
  expect(now[1]).toContain('बच्चा: मुन्नी');
  const later = screen.getByText(t('home.dueLater', { count: 1 })).closest('details')!;
  expect(later.open).toBe(false);
  expect(later.textContent).toContain('महिला 3 (जुड़वाँ 2)');
});

test('home offers both ways to add someone', async () => {
  await open('/');
  tap('गर्भवती महिला जोड़ो');
  expect(at).toBe('/mother/new');
});

// --- records ---

test('records shows mothers first, then babies, each with what matters', async () => {
  await open('/records');
  const list = await screen.findByRole('list', { name: t('cat.mothers') });
  expect(screen.getByRole('button', { name: /^माताएँ/ }).getAttribute('aria-pressed')).toBe('true');
  const rows = within(list).getAllByRole('listitem').map((li) => li.textContent);
  expect(rows[0]).toContain('लक्ष्मी देवी');
  expect(rows[0]).toContain(t('pill.pregnant'));
  expect(rows[0]).toContain('संभावित प्रसव: 12 जनवरी');
  expect(rows[1]).toContain('बच्चे: 1');

  tap(/^बच्चे/);
  expect(at).toBe('/records?show=babies');
  const [first] = items(t('cat.babies'));
  expect(first).toContain('पूजा देवी');
  expect(first).toContain('बेटा');
  expect(first).toContain('जन्म 25 नव');
  expect(first).toContain(t('pill.pending'));
});

test('the add button and search follow the list that is showing', async () => {
  await open('/records?show=mothers');
  await screen.findByRole('list', { name: t('cat.mothers') });
  fireEvent.change(screen.getByRole('searchbox'), { target: { value: 'पूजा' } });
  expect(items(t('cat.mothers'))).toHaveLength(1);
  tap(t('home.addPregnant'));
  expect(at).toBe('/mother/new');
});

// --- the mother's profile ---

const part = (name: string) => within(screen.getByRole('group', { name: t('mother.sections') })).getByRole('button', { name });

test('a pregnant woman’s overview shows the date as written and what can be added', async () => {
  await open('/mother/8');
  await screen.findByRole('heading', { name: 'लक्ष्मी देवी' });
  expect(screen.getByTestId('edd').textContent).toBe('12 जनवरी');
  expect(screen.getByRole('button', { name: t('mother.addAnc') })).toBeTruthy();
  expect(screen.getByRole('button', { name: t('mother.delivery') })).toBeTruthy();
  expect(screen.queryByRole('button', { name: t('mother.addPnc') })).toBeNull();
  expect(screen.getByRole('navigation', { name: t('tabs.label') })).toBeTruthy();
  expect(document.body.textContent).not.toMatch(/अगली ANC|due|overdue/i); // nothing is scheduled
});

test('after delivery: the babies are on her page, with PNC and a way to add another', async () => {
  await open('/mother/7');
  await screen.findByRole('heading', { name: 'पूजा देवी' });
  expect(screen.getByRole('button', { name: t('mother.addPnc') })).toBeTruthy();
  expect(screen.queryByRole('button', { name: t('mother.addAnc') })).toBeNull();
  fireEvent.click(within(screen.getByRole('list', { name: t('mother.babies') })).getByRole('button'));
  expect(at).toBe('/baby/4');
});

test('her visit history joins ANC, PNC and her baby’s home visits, newest first', async () => {
  await open('/mother/7');
  await screen.findByRole('heading', { name: 'पूजा देवी' });
  fireEvent.click(part(t('mother.history')));
  const rows = items(t('mother.history'));
  expect(rows.map((r) => r.slice(0, 40))).toEqual([
    expect.stringContaining('HBNC विज़िट, दिन 3'), expect.stringContaining('PNC विज़िट'), expect.stringContaining('ANC विज़िट'),
  ]);
  tap(new RegExp(t('profile.view')));
  expect(at).toBe('/record/visit/12');
});

test('the pregnancy timeline runs from registration to after delivery', async () => {
  await open('/mother/7?tab=timeline');
  await screen.findByRole('heading', { name: 'पूजा देवी' });
  const steps = items(t('mother.timeline'));
  expect(steps).toHaveLength(4);
  expect(steps[0]).toContain(t('mother.registered'));
  expect(steps[1]).toContain('ANC विज़िट');
  expect(steps[2]).toContain('प्रसव: 25 नवंबर · घर पर');
  expect(steps[3]).toContain('PNC विज़िट');
});

test('a note starts with no date filled in, saves what was written, once', async () => {
  const send = vi.spyOn(api, 'addMotherEntry').mockResolvedValue({ id: 9, kind: 'anc', entry_date: '2026-11-28', value: null, note: 'x' });
  await open('/mother/8');
  await screen.findByRole('heading', { name: 'लक्ष्मी देवी' });
  tap(t('mother.addAnc'));
  const date = screen.getByLabelText(t('entry.date')) as HTMLInputElement;
  const save = screen.getByRole('button', { name: t('register.save') }) as HTMLButtonElement;
  expect([date.value, save.disabled]).toEqual(['', true]);
  expect(screen.getByText(t('entry.recordOnly'))).toBeTruthy();

  tap(t('entry.today'));
  fireEvent.change(field(t('entry.note')), { target: { value: 'कार्ड देखा' } });
  fireEvent.click(save);
  fireEvent.click(save);

  await waitFor(() => expect(screen.queryByRole('button', { name: t('register.save') })).toBeNull());
  expect(send).toHaveBeenCalledExactlyOnceWith(8, { kind: 'anc', entry_date: todayIso(), value: '', note: 'कार्ड देखा' });
  await waitFor(() => expect(api.mother).toHaveBeenCalledTimes(2)); // the record is read again
});

test('recording a delivery needs the date and the place', async () => {
  const send = vi.spyOn(api, 'recordDelivery').mockResolvedValue(delivered);
  await open('/mother/8');
  await screen.findByRole('heading', { name: 'लक्ष्मी देवी' });
  tap(t('mother.delivery'));
  const save = () => screen.getByRole('button', { name: t('register.save') }) as HTMLButtonElement;
  fireEvent.change(screen.getByLabelText(t('mother.deliveryDate')), { target: { value: '2026-11-27' } });
  expect(save().disabled).toBe(true);
  tap(t('place.home'));
  fireEvent.click(save());
  await waitFor(() => expect(send).toHaveBeenCalledWith(8, '2026-11-27', 'home'));
});

test('adding her baby fills the register page from her profile', async () => {
  const send = vi.spyOn(api, 'register').mockRejectedValue(new Error('stop here'));
  await open('/mother/7');
  await screen.findByRole('heading', { name: 'पूजा देवी' });
  tap(t('mother.addBaby'));
  const name = (await screen.findByRole('textbox', { name: t('register.mother') })) as HTMLInputElement;
  await waitFor(() => expect(name.value).toBe('पूजा देवी'));
  expect(name.readOnly).toBe(true);
  fireEvent.change(screen.getByLabelText(t('register.birthDate')), { target: { value: todayIso() } });
  tap(t('place.home'));
  tap(t('register.save'));
  await waitFor(() => expect(send).toHaveBeenCalled());
  expect(send.mock.calls[0][0]).toMatchObject({ mother_id: 7, mother_name: 'पूजा देवी', village: 'मानपुरा' });
});

const asked = new ApiError(409, null, {
  problem: 'mother_exists', mothers: [{ id: 7, name: 'पूजा देवी', village: 'मानपुरा', baby_count: 1, pregnant: false }],
});

test.each([
  [() => t('mother.same', { village: 'मानपुरा', count: 1 }), { mother_id: 7 }],
  [() => t('mother.other'), { new_mother: true }],
])('a known name is asked about when adding a baby (%#)', async (answer, sent) => {
  const send = vi.spyOn(api, 'register').mockRejectedValueOnce(asked).mockRejectedValue(new Error('stop'));
  await open('/register');
  fireEvent.change(field(t('register.mother')), { target: { value: 'पूजा देवी' } });
  fireEvent.change(screen.getByLabelText(t('register.birthDate')), { target: { value: todayIso() } });
  tap(t('place.home'));
  tap(t('register.save'));
  expect((await screen.findByRole('alert')).textContent).toContain(t('mother.which'));
  tap(answer());
  await waitFor(() => expect(send).toHaveBeenCalledTimes(2));
  expect(send.mock.calls[1][0]).toMatchObject(sent);
});

test('adding a pregnant woman asks only for a name, and never works out a date', async () => {
  const send = vi.spyOn(api, 'registerPregnancy').mockRejectedValueOnce(asked).mockResolvedValue(woman());
  await open('/mother/new');
  const save = () => screen.getByRole('button', { name: t('register.save') }) as HTMLButtonElement;
  expect(save().disabled).toBe(true);
  expect((screen.getByLabelText(t('mother.edd')) as HTMLInputElement).value).toBe('');
  expect(screen.queryByRole('navigation', { name: t('tabs.label') })).toBeNull();
  fireEvent.change(field(t('mother.name')), { target: { value: 'पूजा देवी' } });
  fireEvent.click(save());
  await screen.findByRole('alert');
  tap(t('mother.other'));
  await waitFor(() => expect(at).toBe('/mother/8'));
  expect(send.mock.calls[1][0]).toEqual({ name: 'पूजा देवी', village: 'मानपुरा', note: '', edd: null, new_mother: true });
});

// --- the baby's profile ---

const babyPart = (name: string) => part(name);

test('the baby’s page links to the mother and keeps its three parts', async () => {
  await open('/baby/4');
  await screen.findByRole('heading', { name: 'पूजा देवी का बच्चा' });
  tap(t('baby.openMother'));
  expect(at).toBe('/mother/7');
});

test('HBNC and HBYC visits sit together; weight and vaccines are as written', async () => {
  await open('/baby/4');
  await screen.findByRole('heading', { name: 'पूजा देवी का बच्चा' });
  fireEvent.click(babyPart(t('baby.visitsTab')));
  await screen.findByRole('list', { name: t('profile.visits') });
  expect(items(t('baby.hbyc'))[0]).toContain('घर गई');
  fireEvent.click(babyPart(t('baby.growthTab')));
  expect((await screen.findByRole('list', { name: t('baby.weights') })).textContent).toContain('2.9 kg');
  expect(items(t('baby.vaccines'))[0]).toContain('BCG');
  expect(screen.getByText(t('entry.recordOnly'))).toBeTruthy();
  expect(document.body.textContent).not.toMatch(/अगला टीका|कम वज़न|सामान्य|normal|due/i); // no judgement
});

test('writing a weight sends the number as typed and explains a bad one', async () => {
  const send = vi.spyOn(api, 'addBabyEntry').mockRejectedValue(new ApiError(422, null, [{ field: 'value', problem: 'not_a_number' }]));
  await open('/baby/4?tab=growth');
  await screen.findByRole('list', { name: t('baby.weights') });
  tap(t('baby.addWeight'));
  tap(t('entry.today'));
  fireEvent.change(field(t('entry.weight')), { target: { value: 'चार' } });
  tap(t('register.save'));
  expect((await screen.findByRole('alert')).textContent).toBe(t('entry.badNumber'));
  expect(field(t('entry.weight')).value).toBe('चार');
  expect(send).toHaveBeenCalledWith(4, { kind: 'weight', entry_date: todayIso(), value: 'चार', note: '' });
});

test('if the notes cannot load it never says there are none', async () => {
  vi.mocked(api.babyEntries).mockRejectedValue(new Error('offline'));
  await open('/baby/4?tab=growth');
  await screen.findByText(t('entry.loadError'));
  expect(screen.queryByText(t('baby.noWeights'))).toBeNull();
});

test('the timeline is in date order even when she was added after earlier visits', async () => {
  vi.mocked(api.mother).mockResolvedValue(woman({
    pregnancies: [{ id: 1, registered_on: '2026-11-28', edd: '2027-01-12', delivery_date: null, delivery_place: null }],
  }));
  await open('/mother/8?tab=timeline');
  await screen.findByRole('heading', { name: 'लक्ष्मी देवी' });
  const steps = items(t('mother.timeline'));
  expect(steps).toEqual([
    expect.stringContaining(`ANC विज़िट${formatDate('2026-10-05')}`),
    expect.stringContaining(`ANC विज़िट${formatDate('2026-11-20')}`),
    expect.stringContaining(t('mother.registered')), expect.stringContaining('संभावित प्रसव'),
  ]);
});
