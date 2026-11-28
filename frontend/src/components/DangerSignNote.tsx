import { t } from '../lib/i18n';

/**
 * On the danger-sign card only. The field holds one quote, so a recap with several signs may
 * show only one: she gets the whole recap to compare. It changes no flag and no answer.
 */
export default function DangerSignNote({ recap }: { recap: string }) {
  return (
    <div className="mt-3 space-y-2 border-t border-border pt-3">
      <p className="font-semibold">{t('review.dangerNote')}</p>
      {/* Focusable, so a long recap can also be scrolled with a keyboard. */}
      <div
        data-testid="full-recap"
        tabIndex={0}
        className="max-h-48 overflow-y-auto whitespace-pre-wrap break-words rounded-card border border-border bg-bg p-3 text-ink"
      >
        {recap}
      </div>
    </div>
  );
}
