/* P7 0b: what the recap page does when the day's demo limit is used up. */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { Link, MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api, ApiError, apiFetch } from '../lib/api';
import { DraftProvider, useDraft, type Draft } from '../lib/draft';
import { t } from '../lib/i18n';
import { SAMPLE_RECAP, sampleResult } from '../lib/mock';
import type { FormField, HouseholdSummary } from '../lib/types';
import Recap from './Recap';
import Review from './Review';

const row: HouseholdSummary = {
  id: 4, mother_name: 'M', baby_name: 'B', village: 'V', delivery_type: 'home', age_days: 3,
  next_visit_day: 3, next_visit_due: '2026-12-03', due_state: 'due',
};
const form: FormField[] = sampleResult(3).fields.map((f) => ({
  id: f.id!, label: f.id!, kind: f.id!.endsWith('weight') || f.id!.endsWith('temperature') ? 'number' : 'text',
  required: false, unit: '', yes_no: f.id === 'mother_bleeding',
}));

let draft: Draft | null = null;
function Spy() {
  draft = useDraft().draft;
  return null;
}

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'households').mockResolvedValue([row]);
  vi.spyOn(api, 'form').mockResolvedValue(form);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

async function capped(typed = 'meri apni baat', refusal = new ApiError(429, null, { code: 'daily_cap' })) {
  vi.spyOn(api, 'extract').mockRejectedValue(refusal);
  render(
    <MemoryRouter initialEntries={['/visit/4']}>
      <DraftProvider>
        <Routes>
          <Route path="/visit/:householdId" element={<Recap />} />
          <Route path="/visit/:householdId/review" element={<Review />} />
        </Routes>
        <Spy />
      </DraftProvider>
    </MemoryRouter>,
  );
  const box = await screen.findByRole('textbox', { name: t('recap.label') });
  fireEvent.change(box, { target: { value: typed } });
  fireEvent.click(screen.getByRole('button', { name: t('recap.check') }));
  return screen.findByRole('alert');
}

test('the limit is said in Hindi with a way to try the sample, and her words stay', async () => {
  const alert = await capped();
  expect(alert.textContent).toContain('आज का डेमो लिमिट पूरा हो गया। नमूना रिकैप आज़माओ।');
  expect(alert.textContent).not.toMatch(/429|daily_cap|error/i);
  expect(screen.getByRole('button', { name: t('recap.openSample') })).toBeTruthy();
  expect((screen.getByRole('textbox') as HTMLTextAreaElement).value).toBe('meri apni baat');
});

test('the sample opens on the review page without any call, marked as made up', async () => {
  await capped();
  fireEvent.click(screen.getByRole('button', { name: t('recap.openSample') }));

  await screen.findByRole('heading', { name: t('review.title') });
  expect(api.extract).toHaveBeenCalledTimes(1); // only the refused one
  expect([draft?.recapText, draft?.sample]).toEqual([SAMPLE_RECAP, true]);
  expect(screen.getByText(t('demo.notice'))).toBeTruthy();
});

test('going back from the sample brings her own words back', async () => {
  await capped();
  fireEvent.click(screen.getByRole('button', { name: t('recap.openSample') }));
  await screen.findByRole('heading', { name: t('review.title') });

  fireEvent.click(screen.getByRole('link', { name: t('back') }));

  const box = (await screen.findByRole('textbox', { name: t('recap.label') })) as HTMLTextAreaElement;
  await waitFor(() => expect(box.value).toBe('meri apni baat'));
  expect([draft?.sample, draft?.result]).toEqual([undefined, null]);
});

test('a saved sample is sent as made up, not as an AI answer', async () => {
  const send = vi.spyOn(api, 'confirm').mockRejectedValue(new Error('offline'));
  vi.spyOn(api, 'parseNumber').mockResolvedValue({ numbers: ['3.2'], checks: { '3.2': [] } });
  await capped();
  fireEvent.click(screen.getByRole('button', { name: t('recap.openSample') }));
  await screen.findByRole('heading', { name: t('review.title') });

  // Answer each card as it comes, until the list with Save appears.
  fireEvent.click(await screen.findByRole('button', { name: '3.2' }));
  const save = () => screen.queryByRole('button', { name: t('review.confirm') }) as HTMLButtonElement | null;
  const answer = () =>
    screen.queryByRole('button', { name: t('field.accept') }) ??
    screen.queryByRole('button', { name: t('field.keepEmpty') }) ??
    screen.queryByRole('button', { name: t('review.next') });
  for (let i = 0; i < 10 && !save(); i++) {
    // The number pick is checked by the server, so the next card arrives a moment later.
    await waitFor(() => expect(save() ?? answer()).toBeTruthy());
    if (!save()) fireEvent.click(answer()!);
  }
  await waitFor(() => expect(save()?.disabled).toBe(false));
  fireEvent.click(save()!);

  await waitFor(() => expect(send).toHaveBeenCalled());
  expect(send.mock.calls[0][0].ai_source).toBe('mock');
});

test('with no AI key it says the key is not set and offers the sample', async () => {
  const alert = await capped('meri apni baat', new ApiError(503, null, { code: 'key_not_set' }));
  expect(alert.textContent).toContain(t('recap.keyNotSet'));
  expect(alert.textContent).toContain('LLM_API_KEY');
  expect(screen.getByRole('button', { name: t('recap.openSample') })).toBeTruthy();
});

test('the usual rate limit still says how long to wait', async () => {
  vi.spyOn(api, 'extract').mockRejectedValue(new ApiError(429, 41, 'Rate limit reached. Please wait 41 seconds.'));
  render(
    <MemoryRouter initialEntries={['/visit/4']}>
      <DraftProvider>
        <Routes><Route path="/visit/:householdId" element={<Recap />} /></Routes>
        <Link to="/">x</Link>
      </DraftProvider>
    </MemoryRouter>,
  );
  fireEvent.change(await screen.findByRole('textbox'), { target: { value: 'x y' } });
  fireEvent.click(screen.getByRole('button', { name: t('recap.check') }));
  expect((await screen.findByRole('alert')).textContent).toBe(t('recap.errorRateLimit', { seconds: 41 }));
  expect(screen.queryByRole('button', { name: t('recap.openSample') })).toBeNull();
});

test('a 429 keeps both the wait time and the reason', async () => {
  const reply = (body: unknown, headers = {}) =>
    vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status: 429, headers }));
  vi.stubGlobal('fetch', reply({ detail: { code: 'daily_cap' } }));
  await expect(apiFetch('/x')).rejects.toMatchObject({ waitSeconds: null, detail: { code: 'daily_cap' } });
  vi.stubGlobal('fetch', reply({ detail: 'Please wait 9 seconds.' }));
  await expect(apiFetch('/x')).rejects.toMatchObject({ waitSeconds: 9 });
  vi.stubGlobal('fetch', reply({}, { 'Retry-After': '12' }));
  await expect(apiFetch('/x')).rejects.toMatchObject({ waitSeconds: 12 });
});
