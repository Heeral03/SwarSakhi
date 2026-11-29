/* P13 part D: "still to fill" and the one-question screen. Invented data. */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import StillToFill from '../components/StillToFill';
import { api, ApiError } from '../lib/api';
import { setLang, t } from '../lib/i18n';
import replies from '../test/fixtures/records.json';
import type { FormQuestion, VisitRecords } from '../lib/types';
import Questions from './Questions';

const real = replies.hi as VisitRecords;
const question = (key: string, type: FormQuestion['type'], over: Partial<FormQuestion> = {}): FormQuestion => ({
  key, type, label: `सवाल ${key}`, group: 'माँ से पूछो', unit: null, answer: null, answer_words: null, ...over,
});
const questions = [
  question('a_meals', 'number', { unit: 'बार' }), question('a_crying', 'yes_no'), question('a_warm', 'yes_no_na'),
  question('action_taken', 'text'), question('a_pads', 'number', { answer: '2', answer_words: '2 पैड' }),
];
const reply = (over: Partial<VisitRecords> = {}): VisitRecords => ({
  ...real, questions, ask_now: ['a_meals', 'a_crying'], extra_note: null, checks: [],
  still_to_fill: questions.slice(0, 4), ...over,
});

let at = '';
function Spy() {
  const location = useLocation();
  at = location.pathname + location.search;
  return null;
}

beforeEach(() => {
  setLang('hi');
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'visitRecords').mockResolvedValue(reply());
  vi.spyOn(api, 'formAnswer').mockImplementation(async (_id, key, value) => ({ key, value, warnings: [] }));
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  setLang('hi');
});

async function open(query = '') {
  render(
    <MemoryRouter initialEntries={[`/visit/12/questions${query}`]}>
      <Routes>
        <Route path="/visit/:visitId/questions" element={<Questions />} />
        <Route path="*" element={<p>result page</p>} />
      </Routes>
      <Spy />
    </MemoryRouter>,
  );
  await screen.findByRole('heading', { level: 1 });
}
const tap = (name: string) => fireEvent.click(screen.getByRole('button', { name }));
const heading = (text: string) => screen.findByRole('heading', { name: text });
const box = () => screen.getByRole('textbox') as HTMLInputElement;
const next = () => tap('आगे');

test('one question at a time with progress, and nothing is chosen or filled for her', async () => {
  await open();
  expect(screen.getByTestId('progress').textContent).toBe('1 / 2');
  expect(box().value).toBe('');
  expect(box().inputMode).toBe('decimal');
  expect(screen.getByRole('button', { name: 'नहीं पूछा' }).getAttribute('aria-pressed')).toBe('false');
  next();
  await heading('सवाल a_crying');
  expect(screen.getByTestId('progress').textContent).toBe('2 / 2');
  for (const name of ['हाँ', 'नहीं', 'नहीं पूछा']) {
    expect(screen.getByRole('button', { name }).getAttribute('aria-pressed')).toBe('false');
  }
  expect(screen.queryByRole('button', { name: 'लागू नहीं' })).toBeNull();
  expect(api.formAnswer).not.toHaveBeenCalled(); // nothing chosen, nothing saved
});

test('answers save as she goes, and the note box comes last', async () => {
  await open();
  fireEvent.change(box(), { target: { value: '3' } });
  next();
  await heading('सवाल a_crying');
  expect(api.formAnswer).toHaveBeenLastCalledWith(12, 'a_meals', '3');
  tap('नहीं');
  next();
  await heading(t('q.extra'));
  expect(api.formAnswer).toHaveBeenLastCalledWith(12, 'a_crying', 'no');
  expect(screen.queryByTestId('progress')).toBeNull();
  expect(box().maxLength).toBe(200);
  fireEvent.change(box(), { target: { value: 'दादी साथ थीं' } });
  next();
  await waitFor(() => expect(at).toBe('/visit/12/records'));
  expect(api.formAnswer).toHaveBeenLastCalledWith(12, 'extra_note', 'दादी साथ थीं');
});

test('"enough for now" is on every question, keeps what she chose and goes back', async () => {
  await open();
  next();
  await heading('सवाल a_crying');
  tap('हाँ');
  tap('अभी के लिए बस');
  await waitFor(() => expect(at).toBe('/visit/12/records'));
  expect(api.formAnswer).toHaveBeenCalledExactlyOnceWith(12, 'a_crying', 'yes');
});

test('"not asked" stores nothing', async () => {
  await open();
  tap('नहीं पूछा');
  next();
  await heading('सवाल a_crying');
  expect(api.formAnswer).not.toHaveBeenCalled();
});

test('all questions shows earlier answers in words, and "not asked" clears one', async () => {
  await open('?all=1');
  expect(screen.getByTestId('progress').textContent).toBe('1 / 5');
  for (const key of ['a_crying', 'a_warm', 'action_taken', 'a_pads']) {
    next();
    await heading(`सवाल ${key}`);
    if (key === 'a_warm') expect(screen.getByRole('button', { name: 'लागू नहीं' })).toBeTruthy();
  }
  expect(screen.getByText(t('q.before', { answer: '2 पैड' }))).toBeTruthy();
  expect(box().value).toBe('');
  tap('नहीं पूछा');
  next();
  await heading(t('q.extra'));
  expect(api.formAnswer).toHaveBeenCalledExactlyOnceWith(12, 'a_pads', null);
});

test('her earlier note is in the box, and leaving it alone saves nothing', async () => {
  vi.mocked(api.visitRecords).mockResolvedValue(reply({ ask_now: [], extra_note: 'पुरानी बात' }));
  await open();
  expect(box().value).toBe('पुरानी बात');
  next();
  await waitFor(() => expect(at).toBe('/visit/12/records'));
  expect(api.formAnswer).not.toHaveBeenCalled();
});

test('an odd number is saved and pointed out before she moves on', async () => {
  vi.mocked(api.formAnswer).mockResolvedValue({ key: 'a_meals', value: '40', warnings: ['number_out_of_range'] });
  await open();
  fireEvent.change(box(), { target: { value: '40' } });
  next();
  await screen.findByText(t('q.checkNumber'));
  expect(screen.getByRole('heading').textContent).toBe('सवाल a_meals');
  next();
  await heading('सवाल a_crying');
  expect(api.formAnswer).toHaveBeenCalledTimes(1);
});

test.each([
  [new ApiError(422, null, [{ field: 'a_meals', problem: 'not_a_number' }]), 'q.notNumber'],
  [new Error('offline'), 'q.failed'],
] as const)('a refused or lost answer is said, and she stays', async (failure, message) => {
  vi.mocked(api.formAnswer).mockRejectedValue(failure);
  await open();
  fireEvent.change(box(), { target: { value: 'x' } });
  next();
  await screen.findByText(t(message));
  expect(screen.getByRole('heading').textContent).toBe('सवाल a_meals');
  tap('अभी के लिए बस');
  expect(at).toBe('/visit/12/records');
});

function card(records: VisitRecords) {
  render(<MemoryRouter><StillToFill visitId={12} records={records} /><Spy /></MemoryRouter>);
}

test('the card counts the short list and opens it, or every question', () => {
  card(reply());
  expect(screen.getByRole('heading', { name: 'अभी बाकी' })).toBeTruthy();
  expect(screen.getByText('2 सवाल बाकी')).toBeTruthy();
  tap('जवाब दो');
  expect(at).toBe('/visit/12/questions');
  tap('सब सवाल दिखाओ');
  expect(at).toBe('/visit/12/questions?all=1');
});

test('with the short list done it never claims all is filled while rows are left', () => {
  card(reply({ ask_now: [] }));
  expect(screen.getByText('4 और सवाल बाकी')).toBeTruthy();
  expect(screen.queryByText('सब भर गया')).toBeNull();
  expect(screen.queryByRole('button', { name: 'जवाब दो' })).toBeNull();
});

test('with nothing left it says so in one line, and answers can still be changed', () => {
  card(reply({ ask_now: [], still_to_fill: [] }));
  expect(screen.getByText('सब भर गया')).toBeTruthy();
  expect(screen.getByRole('button', { name: 'सब सवाल दिखाओ' })).toBeTruthy();
});

test('a danger check is a plain line on the result page', () => {
  card(reply({ checks: ["आपने खतरे के निशान 'नहीं' चुना था, पर यहाँ 'हाँ' है। जाँचो।"] }));
  expect(screen.getByRole('alert').textContent).toBe("आपने खतरे के निशान 'नहीं' चुना था, पर यहाँ 'हाँ' है। जाँचो।");
});
