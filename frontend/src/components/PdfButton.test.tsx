/* P12 part C: the form PDF button, on the form card and the baby's profile. */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import FiveRecords from '../pages/FiveRecords';
import replies from '../test/fixtures/records.json';
import { api, ApiError, onSessionLost } from '../lib/api';
import * as download from '../lib/download';
import { DraftProvider } from '../lib/draft';
import { setLang, t } from '../lib/i18n';
import type { BabyDetail, SavedVisit, VisitRecords } from '../lib/types';
import BabyProfile from './BabyProfile';
import PdfButton from './PdfButton';

const file = { blob: new Blob(['%PDF']), name: 'HBNC_form_4_2026-11-29.pdf' };
const baby: BabyDetail = {
  id: 4, mother_id: 7, mother_name: 'पूजा देवी', baby_name: '', baby_sex: 'girl', birth_date: '2026-11-25',
  delivery_place: 'home', village: 'मानपुरा', family_note: '', twin_order: null, age_days: 3, hbnc_closed: false,
  can_correct: false, visits: [],
};

beforeEach(() => {
  setLang('hi');
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'babyVisits').mockResolvedValue([]);
  vi.spyOn(api, 'babyEntries').mockResolvedValue([]);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  setLang('hi');
});

const tap = () => fireEvent.click(screen.getByRole('button', { name: 'PDF डाउनलोड करो' }));

test('a tap gets this baby’s form in the language on screen and saves it under its name', async () => {
  const get = vi.spyOn(api, 'formPdf').mockResolvedValue(file);
  const save = vi.spyOn(download, 'saveFile').mockImplementation(() => {});
  render(<PdfButton householdId={4} />);
  tap();
  await waitFor(() => expect(save).toHaveBeenCalledWith(file.blob, file.name));
  expect(get).toHaveBeenCalledWith(4, 'hi');
  expect(screen.queryByRole('alert')).toBeNull();
});

test('if the download fails there is one plain line, and she can try again', async () => {
  vi.spyOn(api, 'formPdf').mockRejectedValueOnce(new ApiError(503)).mockResolvedValue(file);
  const save = vi.spyOn(download, 'saveFile').mockImplementation(() => {});
  render(<PdfButton householdId={4} />);
  tap();
  expect((await screen.findByRole('alert')).textContent).toBe(t('pdf.failed'));
  expect(save).not.toHaveBeenCalled();
  tap();
  await waitFor(() => expect(save).toHaveBeenCalled());
  expect(screen.queryByRole('alert')).toBeNull();
});

test('the file keeps the server’s name; a refusal is an error and a lost login is noticed', async () => {
  const headers = { 'Content-Disposition': 'attachment; filename="HBNC_form_4_2026-11-29.pdf"' };
  const fetched = vi.fn(async (_url: string) => new Response('%PDF', { status: 200, headers }));
  vi.stubGlobal('fetch', fetched);
  expect((await api.formPdf(4, 'en')).name).toBe('HBNC_form_4_2026-11-29.pdf');
  expect(fetched.mock.calls[0][0]).toMatch(/\/api\/households\/4\/form\.pdf\?lang=en$/);
  const lost = vi.fn();
  const stop = onSessionLost(lost);
  vi.stubGlobal('fetch', vi.fn(async () => new Response('', { status: 401 })));
  await expect(api.formPdf(4, 'en')).rejects.toBeInstanceOf(ApiError);
  expect(lost).toHaveBeenCalled();
  stop();
});

test('the baby’s profile has the button', async () => {
  render(<MemoryRouter><BabyProfile baby={baby} /></MemoryRouter>);
  expect(screen.getByRole('button', { name: 'PDF डाउनलोड करो' })).toBeTruthy();
});

test('the form card has the button, for the baby of that visit', async () => {
  const visit: SavedVisit = {
    id: 12, household_id: 4, mother_name: 'सीता', baby_name: '', visit_day: 7, recap_text: 'x',
    saved_at: '2026-03-10T06:00:00', next_visit_day: null, next_visit_date: null, next_visit_state: null, fields: [],
  };
  vi.spyOn(api, 'visit').mockResolvedValue(visit);
  vi.spyOn(api, 'households').mockResolvedValue([]);
  vi.spyOn(api, 'visitRecords').mockResolvedValue(replies.hi as VisitRecords);
  const get = vi.spyOn(api, 'formPdf').mockResolvedValue(file);
  vi.spyOn(download, 'saveFile').mockImplementation(() => {});
  render(
    <MemoryRouter initialEntries={['/visit/12/records']}>
      <DraftProvider>
        <Routes><Route path="/visit/:visitId/records" element={<FiveRecords />} /></Routes>
      </DraftProvider>
    </MemoryRouter>,
  );
  const form = await screen.findByRole('region', { name: replies.hi.blocks[0].title });
  fireEvent.click(within(form).getByRole('button', { name: 'PDF डाउनलोड करो' }));
  await waitFor(() => expect(get).toHaveBeenCalledWith(4, 'hi'));
  expect(screen.getAllByRole('button', { name: 'PDF डाउनलोड करो' })).toHaveLength(1);
});
