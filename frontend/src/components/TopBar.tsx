import { LogOut } from 'lucide-react';
import { useState } from 'react';
import { useAuth } from '../lib/auth';
import { t } from '../lib/i18n';

const button =
  'flex min-h-tap items-center gap-2 rounded-card border border-border bg-surface px-3 font-semibold text-primary disabled:text-muted';

/**
 * Who is logged in, the language switch and logout. On a narrow phone the buttons wrap onto
 * their own line, so the name is never squeezed.
 */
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
    <header data-testid="top-bar" className="mb-2 flex flex-wrap items-center justify-end gap-2">
      {asha && (
        <p className="mr-auto min-w-[9rem] flex-1 break-words">
          <span className="block font-semibold">{asha.name}</span>
          <span className="block text-small text-muted">{asha.village_or_ward}</span>
        </p>
      )}
      <button type="button" onClick={onToggle} className={button}>
        {t('lang.switch')}
      </button>
      {asha && (
        <button type="button" onClick={leave} disabled={leaving} className={button}>
          <LogOut aria-hidden="true" size={18} />
          {t('top.logout')}
        </button>
      )}
      {failed && <p role="alert" className="w-full text-attention-text">{t('top.logoutFailed')}</p>}
    </header>
  );
}
