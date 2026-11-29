/* P3F: the ASHA adds danger signs in her own words on the danger-sign card. */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api } from '../lib/api';
import { DraftProvider, type Draft } from '../lib/draft';
import { t } from '../lib/i18n';
import type { ExtractedField, FormField } from '../lib/types';
import Review from './Review';

const empty = (id: string): ExtractedField => ({
  id, value: null, quote: null, display_text: null, sentence_text: null, polarity: null,
  status: 'empty', reason: null, warnings: [],
});

const form: FormField[] = [
  { id: 'baby_danger_signs', label: 'Danger signs', kind: 'text', required: true, unit: '', yes_no: true },
  { id: 'mother_bleeding', label: 'Bleeding', kind: 'text', required: true, unit: '', yes_no: true },
  { id: 'cord', label: 'Cord', kind: 'text', required: false, unit: '', yes_no: false },
];

const FOUND = 'Baccha doodh nahi pee raha hai.';
/** Filled and not flagged, so Confirm is open before she adds anything. */
const filled: ExtractedField = {
  ...empty('baby_danger_signs'), value: FOUND, quote: 'doodh nahi pee raha', display_text: FOUND,
  sentence_text: FOUND, polarity: 'present', status: 'verified_exact',
};

function draftWith(danger: ExtractedField, missing = false): Draft {
  return {
    householdId: 1, babyName: 'Mock Baby', fixes: {},
    recapText: `${FOUND} Saans tez chal rahi hai.`,
    result: {
      visit_day: 3,
      fields: [
        danger,
        { ...empty('mother_bleeding'), value: 'Bleeding nahi hai.', quote: 'Bleeding nahi', polarity: 'absent',
          display_text: 'Bleeding nahi hai.', sentence_text: 'Bleeding nahi hai.', status: 'verified_exact' },
        empty('cord'),
      ],
      gaps: missing ? [{ field_key: 'baby_danger_signs', kind: 'missing', message_key: 'gap.missing' }] : [],
    },
  };
}

beforeEach(() => {
  vi.spyOn(api, 'form').mockResolvedValue(form);
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

async function open(draft: Draft = draftWith(filled)) {
  render(
    <MemoryRouter initialEntries={['/visit/1/review']}>
      <DraftProvider initial={draft}>
        <Routes>
          <Route path="/visit/:householdId/review" element={<Review />} />
          <Route path="/visit/:visitId/records" element={<p>saved page</p>} />
        </Routes>
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: 'Danger signs' });
}

const region = (name = 'Danger signs') => screen.getByRole('region', { name });
const danger = () => within(region());
const box = () => danger().getByRole('textbox', { name: t('sign.label') }) as HTMLTextAreaElement;
const addButton = () => danger().getByRole('button', { name: t('sign.add') }) as HTMLButtonElement;
const type = (text: string) => fireEvent.change(box(), { target: { value: text } });
const add = (text: string) => {
  type(text);
  fireEvent.click(addButton());
};
const remove = (sign: string) =>
  fireEvent.click(danger().getByRole('button', { name: `${t('sign.remove')}: ${sign}` }));
const tap = (polarity: 'present' | 'absent') =>
  fireEvent.click(danger().getByRole('button', { name: t(`yesno.${polarity}`) }));
const word = () => danger().getByTestId('yes-no-word').textContent;
const pressed = () => danger().queryAllByRole('button', { pressed: true }).map((b) => b.textContent);
/** The way off the danger-sign card: "next" the first time, "back to the list" after that. */
const confirm = () =>
  screen.getByRole('button', { name: new RegExp(`^(${t('review.next')}|${t('review.done')})$`) }) as HTMLButtonElement;
const saveButton = () => screen.getByRole('button', { name: t('review.confirm') }) as HTMLButtonElement;
const lines = () => danger().queryAllByTestId('added-sign').map((li) => li.textContent);
const sending = () =>
  vi.spyOn(api, 'confirm').mockResolvedValue({
    visit_id: 7, next_visit_day: 7, next_visit_date: '2026-03-24', next_visit_state: 'upcoming',
  });
async function send(spy: ReturnType<typeof sending>) {
  fireEvent.click(confirm());
  fireEvent.click(saveButton());
  await waitFor(() => expect(spy).toHaveBeenCalled());
  return spy.mock.calls[0][0];
}

const openRow = (name: string) => fireEvent.click(screen.getByRole('button', { name: `${t('field.change')}: ${name}` }));

test('only the danger-sign card has the box to add a sign', async () => {
  await open();
  expect(box()).toBeTruthy();
  expect(box().placeholder).toBe(t('recap.placeholder'));
  fireEvent.click(confirm());
  openRow('Bleeding');
  expect(screen.queryAllByRole('textbox')).toHaveLength(0);
  expect(screen.queryByRole('button', { name: t('sign.add') })).toBeNull();
});

test('an added sign is trimmed, shown as added by her, and clears the box', async () => {
  await open();
  add('  Saans tez   chal rahi hai \n');
  expect(lines()).toHaveLength(1);
  expect(lines()[0]).toContain('Saans tez chal rahi hai');
  expect(lines()[0]).toContain(t('sign.addedByYou'));
  expect(box().value).toBe('');
});

test('adding a sign takes the answer back, and Confirm waits for a new tap', async () => {
  await open();
  expect(confirm().disabled).toBe(false);
  expect(word()).toBe(t('yesno.present'));

  add('Saans tez chal rahi hai');

  expect(word()).toBe(t('yesno.unknown'));
  expect(pressed()).toEqual([]);
  expect(confirm().disabled).toBe(true);
  expect(danger().getByText(t('field.pickYesNo'))).toBeTruthy();
  tap('present');
  expect(confirm().disabled).toBe(false);
});

test('removing a sign takes the answer back again', async () => {
  await open();
  add('Saans tez chal rahi hai');
  add('sust sa hai');
  tap('present');

  remove('Saans tez chal rahi hai');

  expect(lines()).toHaveLength(1);
  expect(lines()[0]).toContain('sust sa hai');
  expect([word(), confirm().disabled]).toEqual([t('yesno.unknown'), true]);
  tap('present');
  expect(confirm().disabled).toBe(false);
  remove('sust sa hai'); // the last one: she still has to tap again
  expect([lines(), word(), confirm().disabled]).toEqual([[], t('yesno.unknown'), true]);
  tap('absent'); // with no added sign, "no" is allowed
  expect(confirm().disabled).toBe(false);
});

test('"no" with an added sign shows a plain message and keeps Confirm disabled', async () => {
  await open();
  add('Saans tez chal rahi hai');
  tap('absent');
  expect(danger().getByText(t('sign.conflict'))).toBeTruthy();
  expect(confirm().disabled).toBe(true);
  tap('present');
  expect(danger().queryByText(t('sign.conflict'))).toBeNull();
  expect(confirm().disabled).toBe(false);
});

test('blank text cannot be added, and long text is kept, not cut', async () => {
  await open();
  expect(addButton().disabled).toBe(true);
  type('   \n ');
  expect(addButton().disabled).toBe(true);
  expect(confirm().disabled).toBe(false);

  const long = 'क'.repeat(121);
  add(long);
  expect(lines()).toEqual([]);
  expect(box().value).toBe(long); // dictated words are never silently shortened
  expect(box().maxLength).toBe(-1);
  expect(danger().getByRole('alert').textContent).toBe(t('sign.tooLong', { max: 120 }));

  add(`  ${'क'.repeat(120)}  `);
  expect(lines()).toHaveLength(1);
});

test('text still in the box blocks Confirm, so it cannot be lost', async () => {
  await open();
  type('Saans tez chal rahi hai');
  expect(confirm().disabled).toBe(true);
  expect(danger().getByText(t('sign.pending'))).toBeTruthy();
  expect(word()).toBe(t('yesno.present')); // nothing added yet, so the answer stands

  type('');
  expect(confirm().disabled).toBe(false);
});

test('numbers in a sign stay words, and nothing asks the backend about the text', async () => {
  const parse = vi.spyOn(api, 'parseNumber');
  await open();
  add('saans 70 baar, recap mein nahi tha');
  expect(lines()[0]).toContain('saans 70 baar, recap mein nahi tha');
  expect(parse).not.toHaveBeenCalled();
});

test('"not taken" is not offered while an added sign is there', async () => {
  await open(draftWith(empty('baby_danger_signs'), true));
  const notTaken = () => danger().queryByRole('button', { name: t('field.notTaken') });
  expect(notTaken()).toBeTruthy();
  add('Saans tez chal rahi hai');
  expect(notTaken()).toBeNull();
  remove('Saans tez chal rahi hai');
  expect(notTaken()).toBeTruthy();
});

test('adding a sign undoes an earlier "not taken"', async () => {
  await open(draftWith(empty('baby_danger_signs'), true));
  fireEvent.click(danger().getByRole('button', { name: t('field.notTaken') }));
  expect(confirm().disabled).toBe(false);
  add('Saans tez chal rahi hai');
  expect(confirm().disabled).toBe(true);
  tap('present');
  const spy = sending();
  const body = await send(spy);
  expect(body.skipped).toEqual([]);
  expect(body.fields[0]).toMatchObject({ source: 'dictated_fix', polarity: 'present', value: null });
});

test('the other answers do not change when a sign is added or removed', async () => {
  await open();
  fireEvent.click(confirm());
  const others = () => screen.getByRole('button', { name: `${t('field.change')}: Bleeding` }).outerHTML;
  const before = others();
  openRow('Danger signs');
  add('Saans tez chal rahi hai');
  remove('Saans tez chal rahi hai');
  tap('present');
  fireEvent.click(confirm());
  expect(others()).toBe(before);
});

test('Confirm sends the signs and what she added and removed, for this field only', async () => {
  const spy = sending();
  await open();
  add('Saans tez chal rahi hai');
  add('galat line');
  add('sust sa hai');
  remove('galat line');
  tap('present');

  const body = await send(spy);
  const [sent, ...rest] = body.fields;
  expect(sent).toMatchObject({ id: 'baby_danger_signs', source: 'typed_edit', polarity: 'present', value: FOUND });
  expect(sent.added_signs).toEqual(['Saans tez chal rahi hai', 'sust sa hai']);
  expect(sent.sign_events?.map((e) => [e.action, e.text, e.index])).toEqual([
    ['added', 'Saans tez chal rahi hai', 0],
    ['added', 'galat line', 1],
    ['added', 'sust sa hai', 2],
    ['removed', 'galat line', 1],
  ]);
  expect(sent.sign_events?.every((e) => !Number.isNaN(Date.parse(e.time)))).toBe(true);
  for (const field of rest) {
    expect(field).not.toHaveProperty('added_signs');
    expect(field).not.toHaveProperty('sign_events');
  }
});

test('a visit where she added nothing sends no sign lists', async () => {
  const spy = sending();
  await open();
  const body = await send(spy);
  for (const field of body.fields) {
    expect(field).not.toHaveProperty('added_signs');
    expect(field).not.toHaveProperty('sign_events');
  }
});
