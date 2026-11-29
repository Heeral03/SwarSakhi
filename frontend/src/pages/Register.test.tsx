/* P8 step 4: registering a baby, the confirmation page and the way in from Today. */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../App';
import { todayCard, todayView } from '../test/today';
import { api, ApiError } from '../lib/api';
import { AuthProvider } from '../lib/auth';
import { DraftProvider } from '../lib/draft';
import { t, type TranslationKey } from '../lib/i18n';
import { todayIso } from '../lib/register';
import type { BabyDetail, HouseholdSummary, Me } from '../lib/types';

const ASHA: Me = { asha_id: 1, name: 'आशा देवी', village_or_ward: 'मानपुरा' };

const daysAgo = (days: number) => {
  const now = new Date();
  return todayIso(new Date(now.getFullYear(), now.getMonth(), now.getDate() - days));
};

const detail = (over: Partial<BabyDetail> = {}): BabyDetail => ({
  id: 9, mother_name: 'मीरा', baby_name: '', baby_sex: 'not_told', birth_date: '2026-11-30',
  delivery_place: 'home', village: 'मानपुरा', family_note: '', twin_order: null, age_days: 3, hbnc_closed: false,
  can_correct: true,
  visits: [
    { visit_day: 1, due_date: '2026-12-01', state: 'overdue', days_late: 2 },
    { visit_day: 3, due_date: '2026-12-03', state: 'due_today' },
    { visit_day: 7, due_date: '2026-12-07', state: 'upcoming' },
  ],
  ...over,
});

const row: HouseholdSummary = {
  id: 4, mother_name: 'गीता', baby_name: '', village: 'V', delivery_type: 'home', age_days: 3,
  next_visit_day: 3, next_visit_due: '2026-12-03', due_state: 'due',
};

let where = '';
function Spy() {
  where = useLocation().pathname;
  return null;
}

beforeEach(() => {
  vi.spyOn(api, 'mothers').mockResolvedValue([]);
  vi.spyOn(api, 'records').mockResolvedValue([]);
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'me').mockResolvedValue(ASHA);
  vi.spyOn(api, 'households').mockResolvedValue([row]);
  vi.spyOn(api, 'baby').mockResolvedValue(detail());
  vi.spyOn(api, 'form').mockResolvedValue([]);
  vi.spyOn(api, 'logout').mockResolvedValue(undefined);
  vi.spyOn(api, 'demoAccounts').mockResolvedValue([]);
  vi.spyOn(api, 'babyVisits').mockResolvedValue([]);
  vi.spyOn(api, 'babyEntries').mockResolvedValue([]);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

/** The page right after adding a baby (the same address is the baby's profile otherwise). */
const CONFIRMATION = { pathname: '/baby/9', state: { justSaved: true } };

async function open(path: string | typeof CONFIRMATION = '/register') {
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
  await screen.findByTestId('top-bar');
  await screen.findByRole('button', { name: t('top.logout') });
}

const box = (key: TranslationKey) => screen.getByRole('textbox', { name: t(key) }) as HTMLInputElement;
const write = (key: TranslationKey, value: string) => fireEvent.change(box(key), { target: { value } });
const date = () => screen.getByLabelText(t('register.birthDate')) as HTMLInputElement;
const setDate = (value: string) => fireEvent.change(date(), { target: { value } });
const tap = (name: string) => fireEvent.click(screen.getByRole('button', { name }));
const save = () => screen.getByRole('button', { name: t('register.save') }) as HTMLButtonElement;
const shown = (key: TranslationKey, params = {}) => screen.queryByText(t(key, params));
function fillRequired(days = 3, mother = 'मीरा') {
  write('register.mother', mother);
  setDate(daysAgo(days));
  tap(t('place.home'));
}
const saving = (result: BabyDetail = detail()) => vi.spyOn(api, 'register').mockResolvedValue(result);

test('a new baby is added from one place: Home, then Add new', async () => {
  await open('/');
  fireEvent.click(screen.getByRole('button', { name: new RegExp(`^${t('menu.add')}`) }));
  expect(where).toBe('/add');
  fireEvent.click(screen.getByRole('button', { name: new RegExp(`^${t('add.baby')}`) }));
  expect(where).toBe('/register');
});

test('Add new is there even when the visits did not load', async () => {
  vi.mocked(api.households).mockRejectedValue(new Error('offline'));
  await open('/');
  expect(screen.getByRole('button', { name: new RegExp(`^${t('menu.add')}`) })).toBeTruthy();
});

test('the needed fields come first; the rest is folded under More, with the village filled in', async () => {
  await open();
  const labels: TranslationKey[] = [
    'register.mother', 'register.birthDate', 'register.place', 'register.more',
    'register.babyName', 'register.sex', 'register.village', 'register.note',
  ];
  const more = screen.getByText(t('register.more')).closest('details') as HTMLDetailsElement;
  expect(more.open).toBe(false);
  for (const key of labels.slice(0, 3)) expect(more.contains(screen.getByText(t(key)))).toBe(false);
  for (const key of labels.slice(4)) expect(more.contains(screen.getByText(t(key)))).toBe(true);
  const nodes = labels.map((key) => screen.getByText(t(key)));
  nodes.slice(1).forEach((node, i) => {
    expect(nodes[i].compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
  for (const name of ['sex.girl', 'sex.boy', 'sex.not_told', 'place.home', 'place.institution'] as const) {
    expect(screen.getByRole('button', { name: t(name) }).getAttribute('aria-pressed')).toBe('false');
  }
  expect(box('register.village').value).toBe('मानपुरा');
  expect(date().type).toBe('date');
  expect([date().min, date().max]).toEqual([daysAgo(60), daysAgo(0)]);
});

test('every text box says to speak, and nothing shortens or autocorrects what is said', async () => {
  await open();
  const boxes = screen.getAllByRole('textbox') as HTMLInputElement[];
  expect(boxes).toHaveLength(5); // two for the mother's name; no phone, Aadhaar or other number box
  for (const each of boxes) {
    const hint = (each.getAttribute('aria-describedby') ?? '').split(' ')
      .map((id) => document.getElementById(id)?.textContent).join(' ');
    expect(hint).toContain(t('register.speak'));
    expect(each.maxLength).toBe(-1);
    expect(each.getAttribute('autocomplete')).toBe('off');
    expect(each.getAttribute('autocorrect')).toBe('off');
    expect(each.getAttribute('spellcheck')).toBe('false');
  }
});

test('Save waits for the three required fields and says what is missing next to each', async () => {
  await open();
  expect(save().disabled).toBe(true);
  expect(shown('register.needMother')).toBeTruthy();
  expect(shown('register.needDate')).toBeTruthy();
  expect(shown('register.needPlace')).toBeTruthy();

  write('register.mother', '   ');
  expect(shown('register.needMother')).toBeTruthy();
  write('register.mother', 'मीरा');
  setDate(daysAgo(3));
  expect([shown('register.needMother'), shown('register.needDate'), save().disabled]).toEqual([null, null, true]);
  tap(t('place.institution'));
  expect([shown('register.needPlace'), save().disabled]).toEqual([null, false]);
});

test('it shows the age, and over 42 days it says so but still saves', async () => {
  await open();
  fillRequired(42);
  expect(shown('register.age', { days: 42 })).toBeTruthy();
  expect(shown('register.over42')).toBeNull();
  setDate(daysAgo(43));
  expect(screen.getByText('42 दिन से ज्यादा: HBNC विज़िट अब नहीं बनती')).toBeTruthy();
  expect(save().disabled).toBe(false);
  setDate(daysAgo(60));
  expect(save().disabled).toBe(false);
});

test.each([[-1, 'register.future'], [61, 'register.tooOld']] as const)(
  'a birth date %s days ago blocks Save with a reason',
  async (days, reason) => {
    await open();
    fillRequired();
    setDate(daysAgo(days));
    expect([shown(reason) !== null, save().disabled]).toEqual([true, true]);
  },
);

test.each([
  ['register.note', 'phone 98765 43210', 'register.longNumber'],
  ['register.mother', 'मीरा ९८७६५४३२१०', 'register.longNumber'],
  ['register.babyName', 'क'.repeat(81), 'register.tooLong'],
  ['register.village', 'v'.repeat(81), 'register.tooLong'],
  ['register.note', 'n'.repeat(201), 'register.tooLong'],
] as const)('%s with bad text keeps it, explains, and blocks Save', async (field, text, reason) => {
  await open();
  fillRequired();
  write(field, text);
  const max = field === 'register.note' ? 200 : 80;
  expect(shown(reason, { max })).toBeTruthy();
  expect([box(field).value, save().disabled]).toEqual([text, true]);
});

test('it sends exactly what was said, once, and shows the confirmation page', async () => {
  const send = saving();
  await open();
  fillRequired(3, 'मीरा देवी।');
  write('register.babyName', 'गुड़िया');
  tap(t('sex.girl'));
  write('register.note', 'घर नीले दरवाज़े वाला, 28-11-2026');
  const button = save();
  fireEvent.click(button);
  fireEvent.click(button); // its label has already changed to "saving"

  await waitFor(() => expect(where).toBe('/baby/9'));
  expect(send).toHaveBeenCalledExactlyOnceWith({
    mother_name: 'मीरा देवी।', baby_name: 'गुड़िया', baby_sex: 'girl', birth_date: daysAgo(3),
    delivery_place: 'home', village: 'मानपुरा', family_note: 'घर नीले दरवाज़े वाला, 28-11-2026',
    twin: false, twin_order: null,
  });
  expect(await screen.findByRole('heading', { name: t('baby.added') })).toBeTruthy();
});

test('boy or girl left alone is saved as not told', async () => {
  const send = saving();
  await open();
  fillRequired();
  fireEvent.click(save());
  await waitFor(() => expect(send).toHaveBeenCalled());
  expect(send.mock.calls[0][0].baby_sex).toBe('not_told');
});

test('a duplicate says so and opens the baby that is already there', async () => {
  vi.spyOn(api, 'register').mockRejectedValue(new ApiError(409, null, { problem: 'duplicate_baby', household_id: 4 }));
  await open();
  fillRequired();
  fireEvent.click(save());
  const alert = await screen.findByRole('alert');
  expect(alert.textContent).toContain('यह बच्चा पहले से जुड़ा है');
  tap(t('register.openIt'));
  await waitFor(() => expect(where).toBe('/baby/4'));
  expect(api.baby).toHaveBeenCalledWith(4);
  expect(screen.queryByRole('heading', { name: t('baby.added') })).toBeNull();
});

test('the server can refuse a date the phone allowed, and the reason shows at the field', async () => {
  vi.spyOn(api, 'register').mockRejectedValue(
    new ApiError(422, null, [{ field: 'birth_date', problem: 'in_future' }]),
  );
  await open();
  fillRequired(0);
  fireEvent.click(save());
  await screen.findByText(t('register.future'));
});

test('a failed save keeps everything she said', async () => {
  vi.spyOn(api, 'register').mockRejectedValue(new Error('offline'));
  await open();
  fillRequired();
  fireEvent.click(save());
  expect((await screen.findByRole('alert')).textContent).toBe(t('register.failed'));
  expect([box('register.mother').value, save().disabled]).toEqual(['मीरा', false]);
});

test('switching language keeps what she has filled in, and logout drops it', async () => {
  await open();
  fillRequired();
  tap(t('lang.switch'));
  expect((screen.getByRole('textbox', { name: /Mother/ }) as HTMLInputElement).value).toBe('मीरा');
  tap('हिन्दी');
  expect(date().value).toBe(daysAgo(3));

  tap(t('top.logout'));
  await screen.findByText(t('login.help'));
  cleanup();
  await open();
  expect(box('register.mother').value).toBe('');
});

test('the confirmation page says saved, lists every visit date, and offers one way on', async () => {
  await open(CONFIRMATION);
  await screen.findByText(t('baby.of', { mother: 'मीरा' }), { exact: false });
  const visits = within(screen.getByRole('list', { name: t('baby.visits') })).getAllByRole('listitem');
  expect(visits.map((li) => li.textContent)).toEqual([
    'दिन 1 · 1 दिसंदेर, 2 दिन',
    'दिन 3 · 3 दिसंआज',
    'दिन 7 · 7 दिसंआगे, 7 दिसं',
  ]);
  expect(screen.getByTestId('saved-banner').textContent).toContain(t('saved.findIt', { place: t('cat.babies') }));
  expect(screen.queryByRole('dialog')).toBeNull();
  // No second way to start a visit: that is done from Today's visits.
  expect(screen.queryByRole('button', { name: /विज़िट बोलो/ })).toBeNull();
  tap(t('baby.backToday'));
  expect(where).toBe('/');
});

test('from the confirmation page she can also see what was saved', async () => {
  await open(CONFIRMATION);
  await screen.findByRole('list', { name: t('baby.visits') });
  tap(t('saved.seeDetails'));
  await screen.findByRole('region', { name: t('saved.details') });
});

test('a visit already saved is marked done in the dates', async () => {
  vi.mocked(api.baby).mockResolvedValue(detail({
    visits: [
      { visit_day: 1, due_date: '2026-12-01', state: 'done' },
      { visit_day: 3, due_date: '2026-12-03', state: 'due_today' },
    ],
  }));
  await open(CONFIRMATION);
  await screen.findByText(t('pill.done'));
});

test('a baby too old for visits shows the note and no dates', async () => {
  vi.mocked(api.baby).mockResolvedValue(detail({ hbnc_closed: true, visits: [], age_days: 50 }));
  await open(CONFIRMATION);
  await screen.findByText(t('register.over42'));
  expect(screen.queryByRole('list', { name: t('baby.visits') })).toBeNull();
});

test('a baby that is not hers says it could not be found', async () => {
  vi.mocked(api.baby).mockRejectedValue(new ApiError(404));
  await open(CONFIRMATION);
  await screen.findByText(t('baby.loadError'));
  expect(screen.getByRole('button', { name: t('baby.backToday') })).toBeTruthy();
});

// --- P7 0a: twins ---

const twinBox = () => screen.getByRole('checkbox', { name: t('register.twin') }) as HTMLInputElement;

test('the twin tick asks first or second, and Save waits for the answer', async () => {
  await open();
  fillRequired();
  expect(screen.queryByRole('button', { name: t('twin.first') })).toBeNull();
  expect(twinBox().closest('label')?.className).toContain('min-h-[56px]');

  fireEvent.click(twinBox());
  expect([shown('register.needTwinOrder') !== null, save().disabled]).toEqual([true, true]);
  tap(t('twin.second'));
  expect([shown('register.needTwinOrder'), save().disabled]).toEqual([null, false]);

  fireEvent.click(twinBox()); // unticked: the number is forgotten
  fireEvent.click(twinBox());
  expect(save().disabled).toBe(true);
});

test('a twin is sent with its number; an unticked baby sends none', async () => {
  const send = saving();
  await open();
  fillRequired();
  fireEvent.click(twinBox());
  tap(t('twin.first'));
  fireEvent.click(save());
  await waitFor(() => expect(send).toHaveBeenCalled());
  expect(send.mock.calls[0][0]).toMatchObject({ twin: true, twin_order: 1 });
});

test.each([
  ['twin_order', 'taken', 'register.twinTaken'],
  ['baby_name', 'twin_same_name', 'register.twinSameName'],
] as const)('the server says why a twin cannot be saved: %s %s', async (field, problem, key) => {
  vi.spyOn(api, 'register').mockRejectedValue(new ApiError(422, null, [{ field, problem }]));
  await open();
  fillRequired();
  fireEvent.click(twinBox());
  tap(t('twin.second'));
  fireEvent.click(save());
  await screen.findByText(t(key));
});

test('a duplicate also says how to add a twin', async () => {
  vi.spyOn(api, 'register').mockRejectedValue(new ApiError(409, null, { problem: 'duplicate_baby', household_id: 4 }));
  await open();
  fillRequired();
  fireEvent.click(save());
  expect((await screen.findByRole('alert')).textContent).toContain(t('register.twinHint'));
});

test('twins are told apart on Today and on their own page', async () => {
  vi.spyOn(api, 'today').mockResolvedValue(todayView({
    due_today: [4, 5].map((id) => todayCard(id, { mother_name: 'गीता', twin_order: id - 3 })),
  }));
  await open('/today');
  await screen.findByText('गीता (जुड़वाँ 1)');
  expect(screen.getByText('गीता (जुड़वाँ 2)')).toBeTruthy();
  cleanup();
  vi.mocked(api.baby).mockResolvedValue(detail({ baby_name: 'मुन्नी', twin_order: 2 }));
  vi.spyOn(api, 'babyVisits').mockResolvedValue([]);
  vi.spyOn(api, 'babyEntries').mockResolvedValue([]);
  await open('/baby/9');
  await screen.findByRole('heading', { name: 'मुन्नी (जुड़वाँ 2)' });
});
