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
const confirm = () => screen.getByRole('button', { name: t('review.confirm') }) as HTMLButtonElement;
const click = (name: string, button: string) =>
  fireEvent.click(card(name).getByRole('button', { name: button }));
function dictate(name: string, text: string) {
  fireEvent.change(card(name).getByRole('textbox'), { target: { value: text } });
  fireEvent.click(card(name).getByRole('button', { name: t('field.save') }));
}

test('Confirm stays disabled until every flag is resolved', async () => {
  await open();
  expect(confirm().disabled).toBe(true);
  expect(screen.getByText(t('review.remaining', { count: 3 }))).toBeTruthy();

  click('Bleeding', t('yesno.absent'));
  expect(screen.getByText(t('review.remaining', { count: 2 }))).toBeTruthy();
  dictate('Cord', 'naal sookhi hai');
  expect(confirm().disabled).toBe(true);
  click('Temperature (°F)', t('field.notTaken'));

  expect(confirm().disabled).toBe(false);
  expect(screen.queryByText(t('review.remaining', { count: 0 }).replace('0 ', ''))).toBeNull();
});

test('yes/no buttons change the big word and mark the card', async () => {
  await open();
  const word = () => card('Bleeding').getByTestId('yes-no-word').textContent;
  expect(word()).toBe(t('yesno.absent'));

  click('Bleeding', t('yesno.present'));

  expect(word()).toBe(t('yesno.present'));
  expect(card('Bleeding').getByText(t('pill.edited'))).toBeTruthy();
});

test('new words on a yes/no field clear the answer until it is tapped again', async () => {
  await open();
  click('Bleeding', t('yesno.absent'));
  click('Bleeding', t('field.change'));
  dictate('Bleeding', 'maa ko bleeding hai');

  expect(card('Bleeding').getByTestId('yes-no-word').textContent).toBe(t('yesno.unknown'));
  expect(screen.getByText(t('review.remaining', { count: 3 }))).toBeTruthy();
  click('Bleeding', t('yesno.present'));
  expect(screen.getByText(t('review.remaining', { count: 2 }))).toBeTruthy();
});

test('Not taken resolves a missing required field, and Correct is not offered for it', async () => {
  await open();
  expect(card('Cord').queryByRole('button', { name: t('field.accept') })).toBeNull();

  click('Cord', t('field.notTaken'));

  expect(card('Cord').getByText(t('field.notTaken'))).toBeTruthy();
  expect(card('Cord').queryByRole('textbox')).toBeNull();
  expect(screen.getByText(t('review.remaining', { count: 2 }))).toBeTruthy();
});

test('a dictated number is read by the backend, and is refused when there is none', async () => {
  const parse = vi.spyOn(api, 'parseNumber')
    .mockResolvedValueOnce({ numbers: [], checks: {} })
    .mockResolvedValueOnce({ numbers: ['98', '6'], checks: { '98': [], '6': [] } });
  await open();

  dictate('Temperature (°F)', 'bukhar nahi hai');
  await waitFor(() => expect(card('Temperature (°F)').getByText(t('field.numberNotFound'))).toBeTruthy());
  expect(screen.getByText(t('review.remaining', { count: 3 }))).toBeTruthy();

  dictate('Temperature (°F)', '98 point 6');
  // Two numbers: the app asks, it never picks.
  const choice = await waitFor(() => card('Temperature (°F)').getByRole('button', { name: '98' }));
  expect(screen.getByText(t('review.remaining', { count: 3 }))).toBeTruthy();
  fireEvent.click(choice);

  expect(card('Temperature (°F)').getByTestId('value').textContent).toBe('98 °F');
  expect(screen.getByText(t('review.remaining', { count: 2 }))).toBeTruthy();
  expect(parse).toHaveBeenLastCalledWith('98 point 6', 'temp');
});

test('Confirm sends the resolved fields and opens the saved page', async () => {
  const send = vi.spyOn(api, 'confirm').mockResolvedValue({
    visit_id: 7, next_visit_day: 7, next_visit_date: '2026-03-24', next_visit_state: 'upcoming',
  });
  await open();
  click('Bleeding', t('yesno.absent'));
  dictate('Cord', 'naal sookhi hai');
  click('Temperature (°F)', t('field.notTaken'));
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
  click('Bleeding', t('yesno.absent'));
  click('Cord', t('field.notTaken'));
  click('Temperature (°F)', t('field.notTaken'));
  fireEvent.click(confirm());

  await screen.findByText(t('review.saveError'));
  expect(card('Bleeding').getByText(t('pill.edited'))).toBeTruthy();
  expect(confirm().disabled).toBe(false);
});

test('a dictated number with a warning stays orange until Correct', async () => {
  vi.spyOn(api, 'parseNumber').mockResolvedValue({
    numbers: ['37'], checks: { '37': ['unit_mismatch', 'number_out_of_range'] },
  });
  const send = vi.spyOn(api, 'confirm').mockRejectedValue(new Error('offline'));
  await open();
  click('Bleeding', t('yesno.absent'));
  click('Cord', t('field.notTaken'));

  dictate('Temperature (°F)', '37 celsius');
  await waitFor(() => expect(card('Temperature (°F)').getByText(t('warning.unit_mismatch'))).toBeTruthy());
  expect(card('Temperature (°F)').getByText(t('warning.number_out_of_range'))).toBeTruthy();
  expect(card('Temperature (°F)').getByTestId('value').textContent).toBe('37 °F'); // never converted
  expect(card('Temperature (°F)').queryByRole('textbox')).toBeNull();
  expect(confirm().disabled).toBe(true);

  click('Temperature (°F)', t('field.accept'));
  expect(confirm().disabled).toBe(false);
  fireEvent.click(confirm());
  await waitFor(() => expect(send).toHaveBeenCalled());
  expect(send.mock.calls[0][0].fields.find((f) => f.id === 'temp')?.acknowledged).toBe(true);
});

test('a doubtful yes/no offers only Yes and No', async () => {
  await open();
  const names = card('Bleeding').getAllByRole('button').map((b) => b.textContent);
  expect(names).toEqual([t('yesno.present'), t('yesno.absent')]);
  expect(screen.getByText(t('review.remaining', { count: 3 }))).toBeTruthy();

  click('Bleeding', t('yesno.present'));
  expect(card('Bleeding').getByTestId('yes-no-word').textContent).toBe(t('yesno.present'));
  expect(screen.getByText(t('review.remaining', { count: 2 }))).toBeTruthy();
});
