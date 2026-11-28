/* P8 step 5: unnamed babies on the existing pages, and the empty Today page. */
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { api } from '../lib/api';
import { DraftProvider, useDraft } from '../lib/draft';
import { t } from '../lib/i18n';
import type { HouseholdSummary, SavedVisit } from '../lib/types';
import Home from './Home';
import Output from './Output';
import Recap from './Recap';
import Saved from './Saved';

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

test('a new ASHA with no babies sees one short line and the button to add one', async () => {
  vi.mocked(api.households).mockResolvedValue([]);
  at('/', '/', <Home />);
  await screen.findByText('अभी कोई विज़िट बाकी नहीं है। नया बच्चा हो तो जोड़ो।');
  expect(screen.getByRole('button', { name: t('home.addBaby') })).toBeTruthy();
  expect(screen.queryAllByRole('listitem')).toHaveLength(0);
});

test('Today leads with the mother, and the recap page names an unnamed baby after her', async () => {
  at('/', '/', <Home />);
  await screen.findByText('मीरा'); // the list leads with the mother
  cleanup();

  vi.spyOn(api, 'extract').mockResolvedValue({ visit_day: 3, fields: [], gaps: [] });
  at('/visit/4', '/visit/:householdId', <Recap />);
  await screen.findByText(new RegExp(NAME));
  fireEvent.change(screen.getByRole('textbox'), { target: { value: 'naal sookhi hai' } });
  fireEvent.click(screen.getByRole('button', { name: t('recap.check') }));
  await waitFor(() => expect(checkedFor).toBe(NAME)); // the review page shows this
});

test('the saved page names an unnamed baby after the mother', async () => {
  vi.spyOn(api, 'visit').mockResolvedValue({
    id: 1, household_id: 4, ...unnamed, visit_day: 3, recap_text: 'x', saved_at: null,
    next_visit_day: null, next_visit_date: null, next_visit_state: null, fields: [],
  } satisfies SavedVisit);
  at('/saved/1', '/saved/:visitId', <Saved />);
  await screen.findByText(new RegExp(NAME));
});

test('the copy page names an unnamed baby after the mother', async () => {
  vi.spyOn(api, 'output').mockResolvedValue({
    visit_id: 1, household_id: 4, ...unnamed, visit_day: 3, blocks: [], follow_ups: [],
  });
  at('/visit/1/output', '/visit/:visitId/output', <Output />);
  await screen.findByRole('heading', { name: NAME });
});
