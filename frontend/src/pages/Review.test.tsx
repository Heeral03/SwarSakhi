import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api } from '../lib/api';
import { DraftProvider, type Draft } from '../lib/draft';
import type { ExtractedField, FormField } from '../lib/types';
import Review from './Review';

const empty = (id: string): ExtractedField => ({
  id, value: null, quote: null, display_text: null, sentence_text: null, polarity: null,
  status: 'empty', reason: null, warnings: [],
});

const form: FormField[] = [
  { id: 'bleeding', label: 'Bleeding', kind: 'text', required: true, unit: '', yes_no: true },
  { id: 'cord', label: 'Cord', kind: 'text', required: true, unit: '', yes_no: false },
  { id: 'temp', label: 'Temperature', kind: 'number', required: true, unit: '°F', yes_no: false },
];

const draft: Draft = {
  householdId: 1,
  babyName: 'Mock Baby',
  recapText: 'Maa ko zyada bleeding nahi hai.',
  fixes: {},
  result: {
    visit_day: 3,
    fields: [
      { ...empty('bleeding'), value: 'Maa ko zyada bleeding nahi hai.', quote: 'bleeding nahi',
        display_text: 'Maa ko zyada bleeding nahi hai.', sentence_text: 'Maa ko zyada bleeding nahi hai.',
        polarity: 'absent', status: 'verified_exact', warnings: ['negation_next_to_quote'] },
      empty('cord'),
      empty('temp'),
    ],
    gaps: [
      { field_key: 'bleeding', kind: 'needs_check', message_key: 'gap.needs_check' },
      { field_key: 'cord', kind: 'missing', message_key: 'gap.missing' },
      { field_key: 'temp', kind: 'missing', message_key: 'gap.missing' },
    ],
  },
};

beforeEach(() => {
  vi.spyOn(api, 'form').mockResolvedValue(form);
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

async function open() {
  render(
    <MemoryRouter initialEntries={['/visit/1/review']}>
      <DraftProvider initial={draft}>
        <Routes>
          <Route path="/visit/:householdId/review" element={<Review />} />
          <Route path="/saved/:visitId" element={<p>saved page</p>} />
        </Routes>
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: 'Bleeding' });
}

const card = (name: string) => within(screen.getByRole('region', { name }));
const confirm = () => screen.getByRole('button', { name: 'Confirm karo' }) as HTMLButtonElement;
const click = (name: string, button: string) =>
  fireEvent.click(card(name).getByRole('button', { name: button }));
function dictate(name: string, text: string) {
  fireEvent.change(card(name).getByRole('textbox'), { target: { value: text } });
  fireEvent.click(card(name).getByRole('button', { name: 'Save' }));
}

test('Confirm stays disabled until every flag is resolved', async () => {
  await open();
  expect(confirm().disabled).toBe(true);
  expect(screen.getByText('3 cheezein baaki hain')).toBeTruthy();

  click('Bleeding', 'Nahi hai');
  expect(screen.getByText('2 cheezein baaki hain')).toBeTruthy();
  dictate('Cord', 'naal sookhi hai');
  expect(confirm().disabled).toBe(true);
  click('Temperature (°F)', 'Nahi liya');

  expect(confirm().disabled).toBe(false);
  expect(screen.queryByText(/cheezein baaki hain/)).toBeNull();
});

test('yes/no buttons change the big word and mark the card', async () => {
  await open();
  const word = () => card('Bleeding').getByTestId('yes-no-word').textContent;
  expect(word()).toBe('Nahi hai');

  click('Bleeding', 'Hai');

  expect(word()).toBe('Hai');
  expect(card('Bleeding').getByText('Aapne badla')).toBeTruthy();
});

test('new words on a yes/no field clear the answer until it is tapped again', async () => {
  await open();
  click('Bleeding', 'Nahi hai');
  click('Bleeding', 'Badlo');
  dictate('Bleeding', 'maa ko bleeding hai');

  expect(card('Bleeding').getByTestId('yes-no-word').textContent).toBe('Pata nahi');
  expect(screen.getByText('3 cheezein baaki hain')).toBeTruthy();
  click('Bleeding', 'Hai');
  expect(screen.getByText('2 cheezein baaki hain')).toBeTruthy();
});

test('"Nahi liya" resolves a missing required field, and "Sahi hai" is not offered for it', async () => {
  await open();
  expect(card('Cord').queryByRole('button', { name: 'Sahi hai' })).toBeNull();

  click('Cord', 'Nahi liya');

  expect(card('Cord').getByText('Nahi liya')).toBeTruthy();
  expect(card('Cord').queryByRole('textbox')).toBeNull();
  expect(screen.getByText('2 cheezein baaki hain')).toBeTruthy();
});

test('a dictated number is read by the backend, and is refused when there is none', async () => {
  const parse = vi.spyOn(api, 'parseNumber')
    .mockResolvedValueOnce({ numbers: [], checks: {} })
    .mockResolvedValueOnce({ numbers: ['98', '6'], checks: { '98': [], '6': [] } });
  await open();

  dictate('Temperature (°F)', 'bukhar nahi hai');
  await waitFor(() => expect(card('Temperature (°F)').getByText('Number nahi mila')).toBeTruthy());
  expect(screen.getByText('3 cheezein baaki hain')).toBeTruthy();

  dictate('Temperature (°F)', '98 point 6');
  // Two numbers: the app asks, it never picks.
  const choice = await waitFor(() => card('Temperature (°F)').getByRole('button', { name: '98' }));
  expect(screen.getByText('3 cheezein baaki hain')).toBeTruthy();
  fireEvent.click(choice);

  expect(card('Temperature (°F)').getByTestId('value').textContent).toBe('98 °F');
  expect(screen.getByText('2 cheezein baaki hain')).toBeTruthy();
  expect(parse).toHaveBeenLastCalledWith('98 point 6', 'temp');
});

test('Confirm sends the resolved fields and opens the saved page', async () => {
  const send = vi.spyOn(api, 'confirm').mockResolvedValue({
    visit_id: 7, next_visit_day: 7, next_visit_date: '2026-03-24', next_visit_state: 'upcoming',
  });
  await open();
  click('Bleeding', 'Nahi hai');
  dictate('Cord', 'naal sookhi hai');
  click('Temperature (°F)', 'Nahi liya');
  fireEvent.click(confirm());

  await screen.findByText('saved page');
  const body = send.mock.calls[0][0];
  expect(body.recap_text).toBe(draft.recapText); // the original recap is sent unchanged
  expect(body.skipped).toEqual(['temp']);
  expect(body.fields.map((f) => [f.id, f.source, f.value, f.polarity])).toEqual([
    ['bleeding', 'typed_edit', 'Maa ko zyada bleeding nahi hai.', 'absent'],
    ['cord', 'dictated_fix', 'naal sookhi hai', null],
    ['temp', 'skipped', null, null],
  ]);
  expect(body.fields[0].ai.warnings).toEqual(['negation_next_to_quote']);
});

test('a failed save keeps the screen and what she did', async () => {
  vi.spyOn(api, 'confirm').mockRejectedValue(new Error('offline'));
  await open();
  click('Bleeding', 'Nahi hai');
  click('Cord', 'Nahi liya');
  click('Temperature (°F)', 'Nahi liya');
  fireEvent.click(confirm());

  await screen.findByText('Save nahi hua. Check karke phir try karo.');
  expect(card('Bleeding').getByText('Aapne badla')).toBeTruthy();
  expect(confirm().disabled).toBe(false);
});

test('a dictated number with a warning stays orange until "Sahi hai"', async () => {
  vi.spyOn(api, 'parseNumber').mockResolvedValue({
    numbers: ['37'], checks: { '37': ['unit_mismatch', 'number_out_of_range'] },
  });
  const send = vi.spyOn(api, 'confirm').mockRejectedValue(new Error('offline'));
  await open();
  click('Bleeding', 'Nahi hai');
  click('Cord', 'Nahi liya');

  dictate('Temperature (°F)', '37 celsius');
  await waitFor(() => expect(card('Temperature (°F)').getByText('Unit alag lag raha hai, dekho')).toBeTruthy());
  expect(card('Temperature (°F)').getByText('Ye number bahut alag hai, dekho')).toBeTruthy();
  expect(card('Temperature (°F)').getByTestId('value').textContent).toBe('37 °F'); // never converted
  expect(card('Temperature (°F)').queryByRole('textbox')).toBeNull();
  expect(confirm().disabled).toBe(true);

  click('Temperature (°F)', 'Sahi hai');
  expect(confirm().disabled).toBe(false);
  fireEvent.click(confirm());
  await waitFor(() => expect(send).toHaveBeenCalled());
  expect(send.mock.calls[0][0].fields.find((f) => f.id === 'temp')?.acknowledged).toBe(true);
});

test('a doubtful yes/no offers only "Hai" and "Nahi hai"', async () => {
  await open();
  const names = card('Bleeding').getAllByRole('button').map((b) => b.textContent);
  expect(names).toEqual(['Hai', 'Nahi hai']);
  expect(screen.getByText('3 cheezein baaki hain')).toBeTruthy();

  click('Bleeding', 'Hai');
  expect(card('Bleeding').getByTestId('yes-no-word').textContent).toBe('Hai');
  expect(screen.getByText('2 cheezein baaki hain')).toBeTruthy();
});
