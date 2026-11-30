import { CircleAlert, Delete } from 'lucide-react';
import { useRef, useState } from 'react';
import Avatar from '../components/Avatar';
import Button from '../components/Button';
import DemoNotice from '../components/DemoNotice';
import { api, ApiError } from '../lib/api';
import { useAuth } from '../lib/auth';
import { t } from '../lib/i18n';
import { ashaName, ashaVillage } from '../lib/register';
import { useLoad } from '../lib/useLoad';

const PIN_LENGTH = 4;
const key =
  'flex min-h-[56px] items-center justify-center rounded-card border border-border bg-surface shadow-card text-heading-md font-semibold disabled:text-muted';

function message(error: unknown): string {
  if (error instanceof ApiError && error.status === 401) return t('login.wrong');
  if (error instanceof ApiError && error.status === 429 && error.waitSeconds !== null) {
    return t('login.locked', { minutes: Math.ceil(error.waitSeconds / 60) });
  }
  return t('login.failed');
}

/** Demo login: tap a name, then four digits. No text box, so no password manager appears. */
export default function Login() {
  const { login } = useAuth();
  const accounts = useLoad(api.demoAccounts);
  const [chosen, setChosen] = useState<number | null>(null);
  const [pin, setPin] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Taps can arrive before the screen redraws, so the digits are also kept here.
  const typed = useRef('');
  const sending = useRef(false);

  function reset(next = '') {
    typed.current = next;
    setPin(next);
  }

  async function press(digit: string) {
    if (chosen === null || sending.current) return;
    setError(null);
    reset(typed.current + digit);
    if (typed.current.length < PIN_LENGTH) return;
    sending.current = true;
    setBusy(true);
    try {
      await login(chosen, typed.current);
    } catch (failure) {
      setError(message(failure));
      reset();
      sending.current = false;
      setBusy(false);
    }
  }

  const digit = (value: string) => (
    <button key={value} type="button" className={key} disabled={busy} onClick={() => press(value)}>
      {value}
    </button>
  );

  return (
    <main className="lg:grid lg:max-w-[920px] lg:grid-cols-2 lg:items-start lg:gap-12 lg:pt-6">
      <div>
      <img src="/logo.png" alt={t('brand.logo')} width={720} height={536} className="mx-auto mb-2 h-auto w-full max-w-[260px]" />
      <h1 className="text-center">{t('login.help')}</h1>
      <p className="my-3 rounded-card bg-soft px-3 py-2 text-center text-small text-primary">
        {t('login.demo')}
      </p>
      <DemoNotice />
      </div>
      <div>
      {!accounts.data && !accounts.failed && <p className="text-muted">{t('loading')}</p>}
      {accounts.failed && (
        <div className="space-y-3">
          <p role="alert">{t('auth.loadFailed')}</p>
          <Button onClick={accounts.reload}>{t('retry')}</Button>
        </div>
      )}
      {accounts.data?.length === 0 && <p className="text-muted">{t('login.noAccounts')}</p>}
      <div className="space-y-2">
        {accounts.data?.map((account) => (
          <button
            key={account.asha_id}
            type="button"
            aria-pressed={chosen === account.asha_id}
            disabled={busy}
            onClick={() => {
              setChosen(account.asha_id);
              setError(null);
              reset();
            }}
            className={`flex min-h-[56px] w-full items-center gap-3 rounded-card border-2 px-4 py-2 text-left shadow-card ${
              chosen === account.asha_id ? 'border-primary bg-soft' : 'border-transparent bg-surface'
            }`}
          >
            <Avatar name={ashaName(account)} />
            <span className="min-w-0">
              <span className="block font-bold">{ashaName(account)}</span>
              <span className="block text-small text-muted">{ashaVillage(account)}</span>
            </span>
          </button>
        ))}
      </div>
      {error && (
        <p role="alert" className="mt-3 flex gap-2 rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
          <CircleAlert aria-hidden="true" size={24} className="mt-1 shrink-0" />
          <span>{error}</span>
        </p>
      )}
      {chosen !== null && (
        <div className="mt-3">
          <div aria-hidden="true" className="flex justify-center gap-4 py-2">
            {Array.from({ length: PIN_LENGTH }, (_, i) => (
              <span
                key={i}
                data-testid="pin-dot"
                data-filled={i < pin.length}
                className={`h-5 w-5 rounded-full border-2 border-primary ${i < pin.length ? 'bg-primary' : 'bg-bg'}`}
              />
            ))}
          </div>
          <p role="status" className="sr-only">
            {busy ? t('login.checking') : t('login.entered', { count: pin.length })}
          </p>
          <div className="grid grid-cols-3 gap-2">
            {['1', '2', '3', '4', '5', '6', '7', '8', '9'].map(digit)}
            <span />
            {digit('0')}
            <button
              type="button"
              className={`${key} flex-col !text-small`}
              disabled={busy}
              onClick={() => reset(typed.current.slice(0, -1))}
            >
              <Delete aria-hidden="true" size={20} />
              {t('login.erase')}
            </button>
          </div>
        </div>
      )}
      {Boolean(accounts.data?.length) && (
        <section aria-label={t('login.demoPins')} className="mt-4 rounded-card border border-border px-3 py-2 text-small">
          <h2 className="!text-base">{t('login.demoPins')}</h2>
          {accounts.data?.map((account) => (
            <p key={account.asha_id}>{`${ashaName(account)}: ${account.pin}`}</p>
          ))}
        </section>
      )}
      </div>
    </main>
  );
}
