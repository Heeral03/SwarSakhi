import { t } from '../lib/i18n';

/** App name and the one button that switches between Hindi and English. */
export default function LanguageBar({ onToggle }: { onToggle: () => void }) {
  return (
    <div className="mb-2 flex items-center justify-between gap-2">
      <span className="text-small text-muted">{t('app.name')}</span>
      <button
        type="button"
        onClick={onToggle}
        className="min-h-tap rounded-card border border-border bg-surface px-4 font-semibold text-primary"
      >
        {t('lang.switch')}
      </button>
    </div>
  );
}
