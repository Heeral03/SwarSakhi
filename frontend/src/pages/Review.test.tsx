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
  { id: 'feeding', label: 'Feeding', kind: 'text', required: false, unit: '', yes_no: false },
  { id: 'eyes', label: 'Eyes', kind: 'text', required: false, unit: '', yes_no: false },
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
      { ...empty('feeding'), value: 'Doodh pee raha hai.', quote: 'doodh pee raha',
        display_text: 'Doodh pee raha hai.', sentence_text: 'Doodh pee raha hai.', status: 'verified_exact' },
      empty('eyes'),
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

async function open(shown: Draft = draft) {
  render(
    <MemoryRouter initialEntries={['/visit/1/review']}>
      <DraftProvider initial={shown}>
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
/** The bottom button: "{n} बाकी" while disabled, "पक्का करो" when ready. */
const confirm = () =>
  screen.getByRole('button', { name: new RegExp(`${t('review.confirm')}|बाकी`) }) as HTMLButtonElement;
const click = (name: string, button: string) =>
  fireEvent.click(card(name).getByRole('button', { name: button }));
function dictate(name: string, text: string) {
  if (!card(name).queryByRole('textbox')) click(name, t('field.speak'));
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
  expect(confirm().textContent).toBe(t('review.confirm'));
});

test('yes/no buttons change the big word and mark the card', async () => {
  await open();
  const word = () => card('Bleeding').getByTestId('yes-no-word').textContent;
  expect(word()).toBe(t('yesno.absent'));

  click('Bleeding', t('yesno.present'));

  expect(word()).toBe(t('yesno.present'));
  expect(card('Bleeding').getByText(t('pill.edited'))).toBeTruthy();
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
    ['feeding', 'ai_verified', 'Doodh pee raha hai.', null],
    ['eyes', 'ai_verified', null, null],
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

const details = (title: string) => screen.getByText(title).closest('details') as HTMLDetailsElement;
const buttons = (name: string) => card(name).getAllByRole('button').map((b) => b.textContent);

test('cards are grouped, and the two other groups start closed', async () => {
  await open();
  const first = screen.getByRole('region', { name: t('review.groupLook') });
  expect(within(first).getAllByRole('region').map((r) => r.getAttribute('aria-label'))).toEqual([
    'Bleeding', 'Cord', 'Temperature (°F)',
  ]);
  const fine = details(t('review.groupFine', { count: 1 }));
  const unsaid = details(t('review.groupUnsaid', { count: 1 }));
  expect([fine.open, unsaid.open]).toEqual([false, false]);
  expect(unsaid.contains(screen.getByRole('region', { name: 'Eyes' }))).toBe(true);
});

test('an empty optional card is grey with one button, "speak"', async () => {
  await open();
  expect(buttons('Eyes')).toEqual([t('field.speak')]);
  expect(card('Eyes').getByText(t('pill.empty'))).toBeTruthy();
  expect(screen.getByRole('region', { name: 'Eyes' }).className).not.toContain('attention');
});

test('flagged and missing cards have at most two buttons', async () => {
  await open();
  expect(buttons('Cord')).toEqual([t('field.speak'), t('field.notTaken')]);
  expect(buttons('Temperature (°F)')).toEqual([t('field.speak'), t('field.notTaken')]);
  expect(buttons('Bleeding')).toHaveLength(2);
});

test('the top line and the bottom button follow what is left', async () => {
  await open();
  const top = () => screen.getByTestId('top-line').textContent;
  const bar = () => screen.getByRole('button', { name: new RegExp(`${t('review.confirm')}|बाकी`) }) as HTMLButtonElement;
  expect(top()).toBe(t('review.summary', { count: 3 }));
  expect([bar().textContent, bar().disabled]).toEqual([t('review.remaining', { count: 3 }), true]);

  click('Bleeding', t('yesno.absent'));
  click('Cord', t('field.notTaken'));
  expect(top()).toBe(t('review.summaryOne'));
  click('Temperature (°F)', t('field.notTaken'));

  expect(top()).toBe(t('review.allGood'));
  expect([bar().textContent, bar().disabled]).toEqual([t('review.confirm'), false]);
});

test('a complete change inside a folded group does not force it open', async () => {
  await open();
  const fine = details(t('review.groupFine', { count: 1 }));
  click('Feeding', t('field.change'));
  dictate('Feeding', '');
  expect(fine.open).toBe(false); // blank on an optional field is complete
});

test('a blocking card in a folded group keeps the group open', async () => {
  vi.spyOn(api, 'parseNumber').mockResolvedValue({ numbers: ['99'], checks: { '99': ['number_out_of_range'] } });
  form.push({ id: 'mtemp', label: 'Mother temp', kind: 'number', required: false, unit: '', yes_no: false });
  try {
    await open();
    const unsaid = details(t('review.groupUnsaid', { count: 2 }));
    dictate('Mother temp', '99');
    await waitFor(() => expect(unsaid.open).toBe(true));
  } finally {
    form.pop();
  }
});

// The danger-sign card holds one quote, so the whole recap is shown on it for her to compare.
const RECAP = 'Baccha doodh nahi pee raha hai.\nSaans tez chal rahi hai.';
const dangerRow: FormField = {
  id: 'baby_danger_signs', label: 'Danger signs', kind: 'text', required: true, unit: '', yes_no: true,
};
const said: ExtractedField = {
  ...empty('baby_danger_signs'), value: 'Koi khatre ka nishan nahi hai.', quote: 'nishan nahi hai',
  display_text: 'Koi khatre ka nishan nahi hai.', sentence_text: 'Koi khatre ka nishan nahi hai.',
  polarity: 'absent', status: 'verified_exact',
};
const states = {
  filled: { field: said, gaps: [], required: true },
  flagged: {
    field: { ...said, polarity: 'present' as const, warnings: ['polarity_present_with_negation'] },
    gaps: [{ field_key: 'baby_danger_signs', kind: 'needs_check' as const, message_key: 'gap.needs_check' }],
    required: true,
  },
  empty: { field: empty('baby_danger_signs'), gaps: [], required: false },
  'empty and required': {
    field: empty('baby_danger_signs'),
    gaps: [{ field_key: 'baby_danger_signs', kind: 'missing' as const, message_key: 'gap.missing' }],
    required: true,
  },
};

test.each(Object.entries(states))(
  'the danger-sign card shows the note and the full recap when %s',
  async (_name, state) => {
    vi.mocked(api.form).mockResolvedValue([...form, { ...dangerRow, required: state.required }]);
    const shown: Draft = {
      ...draft,
      recapText: RECAP,
      result: {
        ...draft.result!,
        fields: [...draft.result!.fields, state.field],
        gaps: [...draft.result!.gaps, ...state.gaps],
      },
    };
    await open(shown);

    const danger = screen.getByRole('region', { name: 'Danger signs' });
    const note = within(danger).getByText(t('review.dangerNote'));
    const recap = within(danger).getByTestId('full-recap');
    expect(recap.textContent).toBe(RECAP); // every word and line break
    expect(recap.className).toContain('overflow-y-auto');
    expect(danger.querySelector('details')).toBeNull();
    expect(note.closest('details')).toBeNull(); // not folded away in a group
    for (const button of within(danger).getAllByRole('button')) {
      expect(recap.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    expect(screen.getAllByText(t('review.dangerNote'))).toHaveLength(1); // no other card has it
    // The note changes nothing about what is still left to do.
    const left = 3 + state.gaps.length;
    expect(screen.getByText(t('review.remaining', { count: left }))).toBeTruthy();
  },
);
