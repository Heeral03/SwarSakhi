import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api } from '../lib/api';
import { DraftProvider } from '../lib/draft';
import { t } from '../lib/i18n';
import type { HouseholdSummary, SavedVisit } from '../lib/types';
import Home from './Home';
import Saved from './Saved';

beforeEach(() => vi.spyOn(window, 'scrollTo').mockImplementation(() => {}));
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const baby = (id: number, due_state: HouseholdSummary['due_state']): HouseholdSummary => ({
  id, mother_name: `Mother ${id}`, baby_name: `Baby ${id}`, village: 'V', delivery_type: 'home',
  age_days: 3, next_visit_day: 3, next_visit_due: '2026-03-24', due_state,
});

test('Home is a Hindi question and one big button per baby, in the order given', async () => {
  vi.spyOn(api, 'households').mockResolvedValue([baby(1, 'overdue'), baby(2, 'due')]);
  vi.spyOn(api, 'mothers').mockResolvedValue([]);
  vi.spyOn(api, 'records').mockResolvedValue([]);
  render(<MemoryRouter><Home /></MemoryRouter>);
  await screen.findByText('Mother 1'); // the list leads with the mother
  expect(screen.getByRole('heading', { name: 'आज किसके घर जाना है?' })).toBeTruthy();
  const rows = screen.getAllByRole('listitem');
  expect(rows).toHaveLength(2);
  for (const row of rows) expect(row.querySelectorAll('button')).toHaveLength(1);
  expect(rows[0].textContent).toContain(t('pill.overdue'));
  expect(rows[0].textContent).toContain(`${t('home.visitDay', { day: 3 })} · 24 मार्च`);
});

test('Saved says done, shows the next date, and has three buttons', async () => {
  vi.spyOn(api, 'visit').mockResolvedValue({
    id: 1, household_id: 1, mother_name: 'M', baby_name: 'Baby 1', visit_day: 3, recap_text: 'x',
    saved_at: null, next_visit_day: 7, next_visit_date: '2026-03-28', next_visit_state: 'upcoming', fields: [],
  } satisfies SavedVisit);
  render(
    <MemoryRouter initialEntries={['/saved/1']}>
      <DraftProvider>
        <Routes><Route path="/saved/:visitId" element={<Saved />} /></Routes>
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByText('28 मार्च');
  expect(screen.getByRole('heading', { name: t('saved.title') })).toBeTruthy();
  expect(screen.getAllByRole('button').map((b) => b.textContent)).toEqual([
    t('saved.copyBlocks'), t('saved.seeDetails'), t('saved.home'),
  ]);
});
