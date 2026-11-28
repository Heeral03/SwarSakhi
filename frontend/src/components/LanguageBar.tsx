import { t } from '../lib/i18n';

/**
 * The one button that switches between Hindi and English. It sits at the top right, on the
 * same row as the back link, so it costs no extra height. Screens without a back link leave
 * that row empty (see PageHeader).
 */
export default function LanguageBar({ onToggle }: { onToggle: () => void }) {
  return (
    <button
      type="button"
      onClick={onToggle}
      className="absolute right-4 top-2 z-10 min-h-tap rounded-card border border-border bg-surface px-4 font-semibold text-primary"
    >
      {t('lang.switch')}
    </button>
  );
}
