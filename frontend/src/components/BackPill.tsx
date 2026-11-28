import { ArrowLeft } from 'lucide-react';
import { t } from '../lib/i18n';

/** "Back" at the top of a profile, small so the record itself gets the room. */
export default function BackPill({ onClick }: { onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="mb-3 inline-flex min-h-tap items-center gap-2 rounded-full border border-border bg-surface pl-3 pr-4 font-semibold text-primary"
    >
      <ArrowLeft aria-hidden="true" size={20} />
      {t('back')}
    </button>
  );
}
