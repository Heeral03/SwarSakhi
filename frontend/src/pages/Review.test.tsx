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

async function open(shown: Draft = draft, first = 'Bleeding') {
  render(
    <MemoryRouter initialEntries={['/visit/1/review']}>
      <DraftProvider initial={shown}>
        <Routes>
          <Route path="/visit/:householdId/review" element={<Review />} />
          <Route path="/visit/:visitId/records" element={<p>saved page</p>} />
        </Routes>
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: first });
}

const card = (name: string) => within(screen.getByRole('region', { name }));
const shownCards = () => screen.queryAllByRole('region').map((r) => r.getAttribute('aria-label'));
const saveButton = () => screen.queryByRole('button', { name: t('review.confirm') }) as HTMLButtonElement | null;
const topLine = () => screen.getByTestId('top-line').textContent;
const click = (name: string, button: string) =>
  fireEvent.click(card(name).getByRole('button', { name: button }));
function dictate(name: string, text: string) {
  if (!card(name).queryByRole('textbox')) click(name, t('field.speak'));
  fireEvent.change(card(name).getByRole('textbox'), { target: { value: text } });
  fireEvent.click(card(name).getByRole('button', { name: t('field.save') }));
}
/** Answers the three doubts, in the order they are shown. */
function resolveAll() {
  click('Bleeding', t('yesno.absent'));
  dictate('Cord', 'naal sookhi hai');
  click('Temperature (°F)', t('field.notTaken'));
}
const list = () => within(screen.getByRole('list', { name: t('review.listTitle') }));
const row = (name: string) => list().getByRole('button', { name: `${t('field.change')}: ${name}` });
const openRow = (name: string) => fireEvent.click(screen.getByRole('button', { name: `${t('field.change')}: ${name}` }));

test('one doubt is shown at a time, and Save appears only when none is left', async () => {
  await open();
  expect(shownCards()).toEqual(['Bleeding']);
  expect([topLine(), saveButton()]).toEqual([t('review.summary', { count: 3 }), null]);

  click('Bleeding', t('yesno.absent'));
  expect(shownCards()).toEqual(['Cord']);
  expect([topLine(), saveButton()]).toEqual([t('review.summary', { count: 2 }), null]);

  dictate('Cord', 'naal sookhi hai');
  expect(shownCards()).toEqual(['Temperature (°F)']);
  expect([topLine(), saveButton()]).toEqual([t('review.summaryOne'), null]);

  click('Temperature (°F)', t('field.notTaken'));
  expect(shownCards()).toEqual([]);
  expect([topLine(), saveButton()!.disabled]).toEqual([t('review.allGood'), false]);
});

test('the list before saving shows each value with her words, and folds what was not said', async () => {
  await open();
  resolveAll();
  expect(row('Bleeding').textContent).toContain(t('yesno.absent'));
  expect(row('Bleeding').textContent).toContain('Maa ko zyada bleeding nahi hai.'); // the cut word stays visible
  expect(row('Cord').textContent).toContain('naal sookhi hai');
  expect(row('Temperature (°F)').textContent).toContain(t('field.notTaken'));
  expect(row('Feeding').textContent).toContain('Doodh pee raha hai.');
  const unsaid = screen.getByText(t('review.groupUnsaid', { count: 1 })).closest('details') as HTMLDetailsElement;
  expect(unsaid.open).toBe(false);
  expect(unsaid.textContent).toContain('Eyes');
});

test('tapping a row opens that one card, and Back to the list returns', async () => {
  await open();
  resolveAll();
  openRow('Bleeding');
  expect(shownCards()).toEqual(['Bleeding']);
  expect(saveButton()).toBeNull(); // one thing at a time
  const word = () => card('Bleeding').getByTestId('yes-no-word').textContent;
  expect(word()).toBe(t('yesno.absent'));
  click('Bleeding', t('yesno.present'));
  expect(word()).toBe(t('yesno.present'));
  expect(card('Bleeding').getByText(t('pill.edited'))).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: t('review.done') }));
  expect(row('Bleeding').textContent).toContain(t('yesno.present'));
});

test('something not said can be opened and filled from the list', async () => {
  await open();
  resolveAll();
  openRow('Eyes');
  expect(card('Eyes').getAllByRole('button').map((b) => b.textContent)).toEqual([t('field.speak')]);
  expect(card('Eyes').getByText(t('pill.empty'))).toBeTruthy();
  dictate('Eyes', 'aankhen saaf');
  fireEvent.click(screen.getByRole('button', { name: t('review.done') }));
  expect(row('Eyes').textContent).toContain('aankhen saaf');
});

test('Not taken resolves a missing required field, and Correct is not offered for it', async () => {
  await open();
  click('Bleeding', t('yesno.absent'));
  expect(card('Cord').queryByRole('button', { name: t('field.accept') })).toBeNull();
  click('Cord', t('field.notTaken'));
  expect(topLine()).toBe(t('review.summaryOne'));
});

test('a dictated number is read by the backend, and is refused when there is none', async () => {
  const parse = vi.spyOn(api, 'parseNumber')
    .mockResolvedValueOnce({ numbers: [], checks: {} })
    .mockResolvedValueOnce({ numbers: ['98', '6'], checks: { '98': [], '6': [] } });
  await open();
  click('Bleeding', t('yesno.absent'));
  click('Cord', t('field.notTaken'));

  dictate('Temperature (°F)', 'bukhar nahi hai');
  await waitFor(() => expect(card('Temperature (°F)').getByText(t('field.numberNotFound'))).toBeTruthy());
  expect(saveButton()).toBeNull();

  dictate('Temperature (°F)', '98 point 6');
  // Two numbers: the app asks, it never picks.
  const choice = await waitFor(() => card('Temperature (°F)').getByRole('button', { name: '98' }));
  expect(saveButton()).toBeNull();
  fireEvent.click(choice);

  expect(row('Temperature (°F)').textContent).toContain('98 °F');
  expect(saveButton()!.disabled).toBe(false);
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
  fireEvent.click(saveButton()!);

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
  fireEvent.click(saveButton()!);

  await screen.findByText(t('review.saveError'));
  expect(row('Bleeding').textContent).toContain(t('yesno.absent'));
  expect(saveButton()!.disabled).toBe(false);
});

test('a dictated number with a warning stays on screen until Correct', async () => {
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
  expect(saveButton()).toBeNull();

  click('Temperature (°F)', t('field.accept'));
  expect(saveButton()!.disabled).toBe(false);
  fireEvent.click(saveButton()!);
  await waitFor(() => expect(send).toHaveBeenCalled());
  expect(send.mock.calls[0][0].fields.find((f) => f.id === 'temp')?.acknowledged).toBe(true);
});

test('a card opened from the list cannot be left while it needs an answer', async () => {
  vi.spyOn(api, 'parseNumber').mockResolvedValue({ numbers: ['99'], checks: { '99': ['number_out_of_range'] } });
  form.push({ id: 'mtemp', label: 'Mother temp', kind: 'number', required: false, unit: '', yes_no: false });
  try {
    await open();
    resolveAll();
    openRow('Mother temp');
    dictate('Mother temp', '99');
    await waitFor(() => expect(card('Mother temp').getByText(t('warning.number_out_of_range'))).toBeTruthy());
    expect((screen.getByRole('button', { name: t('review.done') }) as HTMLButtonElement).disabled).toBe(true);
    expect(saveButton()).toBeNull();
    click('Mother temp', t('field.accept'));
    expect((screen.getByRole('button', { name: t('review.done') }) as HTMLButtonElement).disabled).toBe(false);
  } finally {
    form.pop();
  }
});

test('every doubt offers at most two answers', async () => {
  await open();
  expect(card('Bleeding').getAllByRole('button').map((b) => b.textContent)).toEqual([t('yesno.present'), t('yesno.absent')]);
  click('Bleeding', t('yesno.absent'));
  expect(card('Cord').getAllByRole('button').map((b) => b.textContent)).toEqual([t('field.speak'), t('field.notTaken')]);
  click('Cord', t('field.notTaken'));
  expect(card('Temperature (°F)').getAllByRole('button').map((b) => b.textContent)).toEqual([t('field.speak'), t('field.notTaken')]);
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
    vi.mocked(api.form).mockResolvedValue([{ ...dangerRow, required: state.required }, ...form]);
    const shown: Draft = {
      ...draft,
      recapText: RECAP,
      result: {
        ...draft.result!,
        fields: [...draft.result!.fields, state.field],
        gaps: [...draft.result!.gaps, ...state.gaps],
      },
    };
    await open(shown, 'Danger signs'); // it is first in this form

    const danger = screen.getByRole('region', { name: 'Danger signs' });
    const note = within(danger).getByText(t('review.dangerNote'));
    const recap = within(danger).getByTestId('full-recap');
    expect(recap.textContent).toBe(RECAP); // every word and line break
    expect(recap.className).toContain('overflow-y-auto');
    expect(danger.querySelector('details')).toBeNull();
    expect(note.closest('details')).toBeNull(); // not folded away
    for (const button of within(danger).getAllByRole('button')) {
      expect(recap.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    expect(screen.getAllByText(t('review.dangerNote'))).toHaveLength(1);
    // Flagged or not, this card waits for her, and there is no Save until she moves on.
    expect(screen.getByTestId('top-line').textContent).toBe(t('review.summary', { count: 4 }));
    expect(saveButton()).toBeNull();
  },
);

test('with no doubt at all, Save still waits until she has passed the danger-sign card', async () => {
  vi.mocked(api.form).mockResolvedValue([dangerRow]);
  const clean: Draft = { ...draft, recapText: RECAP, result: { visit_day: 3, fields: [said], gaps: [] } };
  await open(clean, 'Danger signs');
  expect(saveButton()).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: t('review.next') }));
  expect(saveButton()!.disabled).toBe(false);
});

test('an empty doubt is not called "correct": the button says to leave it empty', async () => {
  vi.mocked(api.form).mockResolvedValue([form[4]]);
  const cleared: Draft = {
    ...draft,
    result: { visit_day: 3, gaps: [], fields: [{ ...empty('eyes'), status: 'cleared', reason: 'quote_not_found' }] },
  };
  await open(cleared, 'Eyes');
  expect(card('Eyes').queryByRole('button', { name: t('field.accept') })).toBeNull();
  click('Eyes', 'खाली रहने दो');
  expect(saveButton()!.disabled).toBe(false);
});

test('her words are shown once, as the whole sentence with any cut word in it', async () => {
  await open();
  const text = screen.getByRole('region', { name: 'Bleeding' }).textContent!;
  expect(text).toContain('Maa ko zyada bleeding nahi hai.');
  expect(text).not.toContain(t('field.youSaid')); // the bare quote is not repeated under it
});
