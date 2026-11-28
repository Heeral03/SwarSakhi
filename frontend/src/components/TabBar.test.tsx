/* P7 step 1: the bottom tabs. */
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../App';
import { api, ApiError } from '../lib/api';
import { AuthProvider } from '../lib/auth';
import { DraftProvider } from '../lib/draft';
import { t } from '../lib/i18n';

const never = () => new Promise<never>(() => {});

beforeEach(() => {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'me').mockResolvedValue({ asha_id: 1, name: 'आशा देवी', village_or_ward: 'मानपुरा' });
  for (const call of ['households', 'mothers', 'mother', 'babyEntries', 'records', 'baby', 'babyVisits', 'monthly', 'visit', 'output', 'form', 'demoAccounts'] as const) {
    vi.spyOn(api, call).mockImplementation(never);
  }
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

async function open(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <DraftProvider>
        <AuthProvider autoDemo={false}><App /></AuthProvider>
      </DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByRole('button', { name: t('top.logout') });
}

const bar = () => screen.queryByRole('navigation', { name: t('tabs.label') });
const tabs = () => within(bar()!).getAllByRole('link');
const active = () => tabs().filter((link) => link.getAttribute('aria-current') === 'page');

test.each([
  ['/', 'tabs.today'], ['/records', 'tabs.records'], ['/baby/4', 'tabs.records'], ['/report', 'tabs.report'],
] as const)('on %s the tabs show, and %s is marked', async (path, key) => {
  await open(path);
  expect(tabs().map((link) => link.textContent)).toEqual(['होम', 'रिकॉर्ड', 'रिपोर्ट']);
  expect(active().map((link) => link.textContent)).toEqual([t(key)]); // the word is there
  for (const link of tabs()) {
    expect(link.className).toContain('min-h-[56px]');
    expect(link.querySelector('svg')).toBeTruthy();
  }
  // Marked by weight and a bar as well as by colour.
  expect(active()[0].className).toContain('font-bold');
  expect(active()[0].className).toContain('border-primary');
  const quiet = tabs().find((link) => !link.hasAttribute('aria-current'))!;
  expect(quiet.className).not.toContain('font-bold');
});

test.each(['/visit/4', '/visit/4/review', '/saved/3', '/visit/3/output', '/register'])(
  'on %s there are no tabs',
  async (path) => {
    await open(path);
    expect(bar()).toBeNull();
  },
);

test('there are no tabs on the login screen', async () => {
  vi.mocked(api.me).mockRejectedValue(new ApiError(401));
  render(
    <MemoryRouter initialEntries={['/login']}>
      <DraftProvider><AuthProvider autoDemo={false}><App /></AuthProvider></DraftProvider>
    </MemoryRouter>,
  );
  await screen.findByText(t('login.help'));
  expect(bar()).toBeNull();
});

test('a tab opens its page; the header keeps the name, language and logout', async () => {
  await open('/');
  fireEvent.click(within(bar()!).getByRole('link', { name: t('tabs.records') }));
  expect(active()[0].textContent).toBe(t('tabs.records'));
  fireEvent.click(within(bar()!).getByRole('link', { name: t('tabs.report') }));
  expect(screen.getByRole('heading', { name: t('report.title') })).toBeTruthy();
  const header = screen.getByTestId('top-bar');
  expect(header.textContent).toContain('आशा देवी');
  expect(within(header).getAllByRole('button')).toHaveLength(2);
  expect(screen.queryByRole('button', { name: /menu|मेनू/i })).toBeNull();
});
