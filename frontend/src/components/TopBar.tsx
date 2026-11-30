import { LogOut } from 'lucide-react';
import { useState } from 'react';
import { useAuth } from '../lib/auth';
import { t } from '../lib/i18n';
import { ashaName, ashaVillage } from '../lib/register';

const button =
  'flex min-h-tap shrink-0 items-center justify-center rounded-2xl bg-white/10 font-semibold text-white hover:bg-white/20 focus-visible:!outline-white disabled:opacity-60';

/** The app's green header: who is logged in, the language switch and logout, on one row. */
export default function TopBar({ onToggle }: { onToggle: () => void }) {
  const { state, logout } = useAuth();
  const [leaving, setLeaving] = useState(false);
  const [failed, setFailed] = useState(false);
  const asha = state.status === 'in' ? state.asha : null;

  async function leave() {
    setLeaving(true);
    setFailed(false);
    try {
      await logout();
    } catch {
      setFailed(true); // the cookie is still good, so say so and stay
    } finally {
      setLeaving(false);
    }
  }

  return (
    <header data-testid="top-bar" className="-mx-4 mb-4 flex flex-wrap items-center gap-2 lg:mx-0 lg:gap-3 lg:px-6 rounded-b-3xl bg-primary px-4 py-3 text-white shadow-card">
      {/* The logo's own cream behind it, so the dark artwork shows on the green bar. */}
      <img
        src="/logo-mark.png"
        alt={t('login.title')}
        className="h-12 w-12 shrink-0 rounded-2xl bg-[#FEFAEF] max-[359px]:hidden"
      />
      <p className="min-w-0 flex-1 break-words leading-normal">
        <span className="block font-bold">{asha ? ashaName(asha) : t('login.title')}</span>
        {asha && <span className="block text-small text-soft">{ashaVillage(asha)}</span>}
      </p>
      <button type="button" onClick={onToggle} className={`${button} px-3 text-small`}>
        {t('lang.switch')}
      </button>
      {asha && (
        <button type="button" onClick={leave} disabled={leaving} className={`${button} flex-col px-2 text-[14px] leading-normal lg:flex-row lg:gap-2 lg:px-4 lg:text-small`}>
          <LogOut aria-hidden="true" size={18} />
          {t('top.logout')}
        </button>
      )}
      {failed && <p role="alert" className="w-full rounded-2xl bg-attention-bg px-3 py-1 text-attention-text">{t('top.logoutFailed')}</p>}
    </header>
  );
}
