/* P8 step 5: unnamed babies on the existing pages, and the empty Today page. */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api } from '../lib/api';
import { DraftProvider, useDraft } from '../lib/draft';
import { t } from '../lib/i18n';
import type { HouseholdSummary, SavedVisit } from '../lib/types';
import { todayCard, todayView } from '../test/today';
import Today from './Today';
import Recap from './Recap';
import VisitResult from './VisitResult';
import replies from '../test/fixtures/records.json';
import type { VisitRecords } from '../lib/types';

const unnamed = { baby_name: '', mother_name: 'मीरा' };
const NAME = 'मीरा का बच्चा';
const row: HouseholdSummary = {
  id: 4, ...unnamed, village: 'V', delivery_type: 'home', age_days: 3, next_visit_day: 3,
  next_visit_due: '2026-12-03', due_state: 'due',
};

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'households').mockResolvedValue([row]);
  vi.spyOn(api, 'mothers').mockResolvedValue([]);
  vi.spyOn(api, 'records').mockResolvedValue([]);
  vi.spyOn(api, 'form').mockResolvedValue([]);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

let checkedFor: string | undefined;
function Spy() {
  checkedFor = useDraft().draft?.babyName;
  return null;
}

function at(path: string, route: string, page: React.ReactElement) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <DraftProvider>
        <Routes>
          <Route path={route} element={page} />
          <Route path="*" element={<p>other page</p>} />
        </Routes>
        <Spy />
      </DraftProvider>
    </MemoryRouter>,
  );
}

test('a new ASHA with no babies is told nothing is due today', async () => {
  vi.spyOn(api, 'today').mockResolvedValue(todayView());
  at('/today', '/today', <Today />);
  await screen.findByText(t('home.nothingNow'));
  // Only the four counts, all zero; no house.
  expect(screen.getAllByRole('listitem').map((li) => li.textContent)).toEqual(
    ['0देर हो गई', '0आज की विज़िट', '0आज पूरी हुई', '0आगे']);
});

test('Today leads with the mother, and the recap page names an unnamed baby after her', async () => {
  vi.spyOn(api, 'today').mockResolvedValue(todayView({ due_today: [todayCard(4, unnamed)] }));
  at('/today', '/today', <Today />);
  await screen.findByText('मीरा'); // the list leads with the mother
  cleanup();

  vi.spyOn(api, 'extract').mockResolvedValue({ visit_day: 3, fields: [], gaps: [] });
  at('/visit/4', '/visit/:householdId', <Recap />);
  await screen.findByText(new RegExp(NAME));
  fireEvent.change(screen.getByRole('textbox'), { target: { value: 'naal sookhi hai' } });
  fireEvent.click(screen.getByRole('button', { name: t('recap.check') }));
  await waitFor(() => expect(checkedFor).toBe(NAME)); // the review page shows this
});

test('the result page names an unnamed baby after the mother', async () => {
  vi.spyOn(api, 'visit').mockResolvedValue({
    id: 1, household_id: 4, ...unnamed, visit_day: 3, recap_text: 'x', saved_at: null,
    next_visit_day: null, next_visit_date: null, next_visit_state: null, fields: [],
  } satisfies SavedVisit);
  vi.spyOn(api, 'visitRecords').mockResolvedValue(replies.hi as VisitRecords);
  at('/visit/1/records', '/visit/:visitId/records', <VisitResult />);
  await screen.findByText(new RegExp(NAME));
});

