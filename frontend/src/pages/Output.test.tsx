import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api } from '../lib/api';
import * as clipboard from '../lib/clipboard';
import { t } from '../lib/i18n';
import type { VisitOutput } from '../lib/types';
import Output from './Output';

const output: VisitOutput = {
  visit_id: 1, household_id: 1, mother_name: 'Mock Mother', baby_name: 'Mock Baby', visit_day: 3,
  blocks: [
    { title: 'Baby', lines: ['Baby weight: 2.8 kg'], text: 'Baby weight: 2.8 kg' },
    { title: 'Mother', lines: ["Mother's bleeding: Nahi hai"], text: "Mother's bleeding: Nahi hai" },
  ],
  follow_ups: [
    { kind: 'next_visit', field_id: null, label: null, value: null, visit_day: 7, due_date: '2026-03-24', state: 'upcoming' },
    { kind: 'not_taken', field_id: 'x', label: 'Baby danger signs', value: 'nahi liya', visit_day: null, due_date: null, state: null },
    { kind: 'accepted_flag', field_id: 'y', label: 'Baby weight', value: '2.8 kg', visit_day: null, due_date: null, state: null },
  ],
};

beforeEach(() => {
  vi.spyOn(api, 'output').mockResolvedValue(output);
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

async function open() {
  render(
    <MemoryRouter initialEntries={['/visit/1/output']}>
      <Routes>
        <Route path="/visit/:visitId/output" element={<Output />} />
      </Routes>
    </MemoryRouter>,
  );
  await screen.findByRole('region', { name: 'Baby' });
}

test('shows the blocks and the follow-ups in plain words', async () => {
  await open();
  expect(screen.getByRole('heading', { name: 'Mock Baby' })).toBeTruthy();
  expect(screen.getByText('24 मार्च')).toBeTruthy();
  expect(screen.getByText(t('output.notTaken', { label: 'Baby danger signs' }))).toBeTruthy();
  expect(screen.getByText(t('output.accepted', { label: 'Baby weight', value: '2.8 kg' }))).toBeTruthy();
});

test('one block and all blocks can be copied, and the message goes after 2 seconds', async () => {
  const copy = vi.spyOn(clipboard, 'copyText').mockResolvedValue(true);
  await open();
  vi.useFakeTimers();

  await act(async () => void fireEvent.click(screen.getByRole('button', { name: `${t('copy')}: Mother` })));
  expect(copy).toHaveBeenLastCalledWith("Mother's bleeding: Nahi hai");
  expect(screen.getByText(t('output.copied'))).toBeTruthy();
  act(() => void vi.advanceTimersByTime(1999));
  expect(screen.getByText(t('output.copied'))).toBeTruthy();
  act(() => void vi.advanceTimersByTime(1));
  expect(screen.queryByText(t('output.copied'))).toBeNull();

  await act(async () => void fireEvent.click(screen.getByRole('button', { name: t('output.copyAll') })));
  expect(copy).toHaveBeenLastCalledWith("Baby\nBaby weight: 2.8 kg\n\nMother\nMother's bleeding: Nahi hai");
});

test('a failed copy never says it worked', async () => {
  vi.spyOn(clipboard, 'copyText').mockResolvedValue(false);
  await open();
  await act(async () => void fireEvent.click(screen.getByRole('button', { name: `${t('copy')}: Baby` })));
  expect(screen.getByText(t('output.copyFailed'))).toBeTruthy();
  expect(screen.queryByText(t('output.copied'))).toBeNull();
});

test('an accepted empty field reads as a plain sentence', async () => {
  vi.spyOn(api, 'output').mockResolvedValue({
    ...output,
    follow_ups: [{ kind: 'accepted_flag', field_id: 'eyes', label: 'Eyes', value: '-', visit_day: null, due_date: null, state: null }],
  });
  await open();
  expect(screen.getByText(t('output.acceptedEmpty', { label: 'Eyes' }))).toBeTruthy();
  expect(screen.queryByText(/\(-\)/)).toBeNull();
});

test('a sign she added is shown and copied with its mark', async () => {
  const text = 'Baby danger signs: Hai (doodh nahi pee raha); saans tez (ASHA ne joda)';
  vi.mocked(api.output).mockResolvedValue({
    ...output, blocks: [{ title: 'Baby', lines: [text], text }],
  });
  const copy = vi.spyOn(clipboard, 'copyText').mockResolvedValue(true);
  await open();

  expect(screen.getByText(text)).toBeTruthy();
  await act(async () => void fireEvent.click(screen.getByRole('button', { name: `${t('copy')}: Baby` })));
  expect(copy).toHaveBeenLastCalledWith(text);
});
