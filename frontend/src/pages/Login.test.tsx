/* P8 step 2: the login screen, the route guard, the top bar and logout. */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from '../App';
import { api, apiFetch, ApiError, onSessionLost } from '../lib/api';
import { AuthProvider } from '../lib/auth';
import { DraftProvider, useDraft } from '../lib/draft';
import { t } from '../lib/i18n';
import type { Me } from '../lib/types';

const ASHA: Me = { asha_id: 1, name: 'आशा देवी', village_or_ward: 'मानपुरा' };
const OTHER: Me = { asha_id: 2, name: 'सुनीता', village_or_ward: 'रामगढ़' };
const ACCOUNTS = [{ ...ASHA, pin: '1111' }, { ...OTHER, pin: '2222' }];

let where = '';
let draftText: string | undefined;
function Spy() {
  where = useLocation().pathname;
  const { draft, setRecapText } = useDraft();
  draftText = draft?.recapText;
  return <button type="button" onClick={() => setRecapText(1, 'meri baat')}>spy: write a draft</button>;
}

beforeEach(() => {
  vi.spyOn(api, 'mothers').mockResolvedValue([]);
  vi.spyOn(api, 'reportVisits').mockResolvedValue([]);
  vi.spyOn(api, 'monthly').mockReturnValue(new Promise(() => {}));
  vi.spyOn(api, 'records').mockResolvedValue([]);
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
  vi.spyOn(api, 'me').mockRejectedValue(new ApiError(401));
  vi.spyOn(api, 'demoAccounts').mockResolvedValue(ACCOUNTS);
  vi.spyOn(api, 'households').mockResolvedValue([]);
  vi.spyOn(api, 'logout').mockResolvedValue(undefined);
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function open(path = '/', autoDemo = false) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <DraftProvider>
        <AuthProvider autoDemo={autoDemo}>
          <App />
          <Spy />
        </AuthProvider>
      </DraftProvider>
    </MemoryRouter>,
  );
}

const button = (name: string | RegExp) => screen.getByRole('button', { name }) as HTMLButtonElement;
const tap = (name: string | RegExp) => fireEvent.click(button(name));
const typePin = (pin: string) => [...pin].forEach((digit) => tap(digit));
const filled = () => screen.getAllByTestId('pin-dot').filter((d) => d.dataset.filled === 'true').length;
function chooseName(name = ASHA.name) {
  tap(new RegExp(`^${name}`));
}
async function logIn(account = ASHA) {
  await screen.findByRole('button', { name: new RegExp(`^${account.name}`) });
  chooseName(account.name);
  typePin('1111');
  await screen.findByRole('button', { name: t('top.logout') });
}

test.each(['/', '/visit/1', '/visit/1/review', '/visit/3/records', '/saved/3', '/record/visit/3', '/today', '/register', '/baby/2'])(
  'without a session %s goes to the login screen',
  async (path) => {
    const households = vi.mocked(api.households);
    open(path);
    await screen.findByText(t('login.help'));
    expect(where).toBe('/login');
    expect(households).not.toHaveBeenCalled();
  },
);

test('the login screen says it is a demo, shows the demo PINs and has no text box', async () => {
  open();
  await screen.findByRole('button', { name: /^आशा देवी/ });
  expect(screen.getByText('अपना नाम चुनो और PIN डालो')).toBeTruthy();
  expect(screen.getByText('यह डेमो है। यहाँ सिर्फ नकली डेटा है।')).toBeTruthy();
  const pins = screen.getByRole('region', { name: t('login.demoPins') });
  expect(pins.textContent).toContain('आशा देवी: 1111');
  expect(pins.textContent).toContain('सुनीता: 2222');
  expect(button(/^सुनीता/).textContent).toContain('रामगढ़');
  expect(document.querySelectorAll('input, textarea, form')).toHaveLength(0); // no password manager
  expect(screen.getByRole('button', { name: t('lang.switch') })).toBeTruthy();
  expect(screen.queryByRole('button', { name: t('top.logout') })).toBeNull();
});

test('the PIN pad fills dots, erases one digit, and logs in on the fourth', async () => {
  const send = vi.spyOn(api, 'login').mockResolvedValue(ASHA);
  open();
  await screen.findByRole('button', { name: /^आशा देवी/ });
  expect(screen.queryByTestId('pin-dot')).toBeNull(); // the pad comes after the name
  chooseName();
  expect(button(/^आशा देवी/).getAttribute('aria-pressed')).toBe('true');
  for (const digit of '0123456789') expect(button(digit).className).toContain('min-h-[56px]');

  typePin('112');
  expect(filled()).toBe(3);
  tap(t('login.erase'));
  expect(filled()).toBe(2);
  expect(send).not.toHaveBeenCalled();
  typePin('11');

  await screen.findByRole('button', { name: t('top.logout') });
  expect(send).toHaveBeenCalledExactlyOnceWith(1, '1111');
  await waitFor(() => expect(where).toBe('/'));
  const bar = screen.getByTestId('top-bar');
  expect(bar.textContent).toContain('आशा देवी');
  expect(bar.textContent).toContain('मानपुरा');
});

test('a second tap cannot send the PIN twice', async () => {
  const send = vi.spyOn(api, 'login').mockReturnValue(new Promise(() => {}));
  open();
  await screen.findByRole('button', { name: /^आशा देवी/ });
  chooseName();
  typePin('11111');
  expect(send).toHaveBeenCalledTimes(1);
  expect(button('1').disabled).toBe(true);
});

test.each([
  [new ApiError(401), () => t('login.wrong')],
  [new ApiError(429, 570), () => t('login.locked', { minutes: 10 })],
  [new Error('offline'), () => t('login.failed')],
])('a failed login says why in words with an icon (%s)', async (failure, message) => {
  vi.spyOn(api, 'login').mockRejectedValue(failure);
  open();
  await screen.findByRole('button', { name: /^आशा देवी/ });
  chooseName();
  typePin('9999');

  const alert = await screen.findByRole('alert');
  expect(alert.textContent).toBe(message());
  expect(alert.querySelector('svg')).toBeTruthy();
  expect(alert.className).not.toMatch(/red/);
  expect(filled()).toBe(0);
});

test('logout is one tap, goes to login, and drops the draft', async () => {
  vi.spyOn(api, 'login').mockResolvedValue(ASHA);
  open();
  await logIn();
  tap('spy: write a draft');
  expect(draftText).toBe('meri baat');

  tap(t('top.logout'));

  await screen.findByText(t('login.help'));
  expect(api.logout).toHaveBeenCalledTimes(1);
  expect([where, draftText]).toEqual(['/login', undefined]);
  expect(screen.queryByRole('dialog')).toBeNull();
});

test('a failed logout stays signed in and says so', async () => {
  vi.mocked(api.me).mockResolvedValue(ASHA);
  vi.mocked(api.logout).mockRejectedValue(new Error('offline'));
  open();
  await screen.findByRole('button', { name: t('top.logout') });
  tap(t('top.logout'));
  expect((await screen.findByRole('alert')).textContent).toBe(t('top.logoutFailed'));
  expect(where).toBe('/');
});

let loseSession: () => void;
async function expireOn(path: string) {
  vi.mocked(api.me).mockResolvedValue(ASHA);
  open(path);
  await screen.findByRole('button', { name: t('top.logout') });
  tap('spy: write a draft');
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{}', { status: 401 })));
  loseSession = () => void apiFetch('/api/households').catch(() => {});
  await act(async () => loseSession());
  await screen.findByText(t('login.help'));
}

test('when the session ends she logs in again and is back where she was, draft kept', async () => {
  vi.spyOn(api, 'login').mockResolvedValue(ASHA);
  await expireOn('/report');
  expect(draftText).toBe('meri baat');
  await logIn(ASHA);
  await waitFor(() => expect(where).toBe('/report'));
  expect(draftText).toBe('meri baat');
});

test('if another ASHA logs in after that, the draft and the page are dropped', async () => {
  vi.spyOn(api, 'login').mockResolvedValue(OTHER);
  await expireOn('/report');
  await logIn(OTHER);
  await waitFor(() => expect(where).toBe('/'));
  expect(draftText).toBeUndefined();
});

test('mock mode signs in to the first demo account by itself', async () => {
  const send = vi.spyOn(api, 'login').mockResolvedValue(ASHA);
  open('/', true);
  await screen.findByRole('button', { name: t('top.logout') });
  expect(send).toHaveBeenCalledExactlyOnceWith(1, '1111');
  tap(t('top.logout'));
  await screen.findByText(t('login.help'));
  expect(send).toHaveBeenCalledTimes(1); // logging out stays logged out
});

test('if the server cannot be reached it says so and can retry', async () => {
  vi.mocked(api.me).mockRejectedValueOnce(new Error('offline')).mockResolvedValue(ASHA);
  open();
  expect((await screen.findByRole('alert')).textContent).toBe(t('auth.loadFailed'));
  tap(t('retry'));
  await screen.findByRole('button', { name: t('top.logout') });
});

test('requests carry the cookie, a 204 is fine, and only data requests end the session', async () => {
  const lost = vi.fn();
  const stop = onSessionLost(lost);
  const fetcher = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
  vi.stubGlobal('fetch', fetcher);
  await expect(apiFetch('/api/auth/logout', { method: 'POST' })).resolves.toBeUndefined();
  expect(fetcher.mock.calls[0][1]?.credentials).toBe('include');

  fetcher.mockImplementation(async () => new Response('{}', { status: 401 }));
  await expect(apiFetch('/api/auth/login', { method: 'POST' })).rejects.toThrow();
  await expect(apiFetch('/api/auth/me')).rejects.toThrow();
  expect(lost).not.toHaveBeenCalled();
  await expect(apiFetch('/api/visits/1')).rejects.toThrow();
  expect(lost).toHaveBeenCalledTimes(1);
  stop();
});

test('the top bar can wrap on a narrow phone and its buttons are big', async () => {
  vi.mocked(api.me).mockResolvedValue(ASHA);
  open();
  const bar = within(await screen.findByTestId('top-bar'));
  await waitFor(() => expect(bar.getAllByRole('button')).toHaveLength(2));
  for (const each of bar.getAllByRole('button')) expect(each.className).toContain('min-h-tap');
  expect(screen.getByTestId('top-bar').className).toContain('flex-wrap');
});
