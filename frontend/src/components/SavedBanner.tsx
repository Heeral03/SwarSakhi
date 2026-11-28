import { CircleCheck } from 'lucide-react';
import type { ReactNode } from 'react';
import { t } from '../lib/i18n';

/** "Saved", in words with a tick, and where to find it again. */
export default function SavedBanner({ place, children }: { place?: string; children?: ReactNode }) {
  return (
    <div role="status" data-testid="saved-banner" className="my-3 space-y-2 rounded-card border-2 border-primary bg-soft p-3 text-primary">
      <p className="flex items-center gap-2 font-bold">
        <CircleCheck aria-hidden="true" size={24} className="shrink-0" />
        {t('saved.banner')}
      </p>
      {place && <p className="text-small">{t('saved.findIt', { place })}</p>}
      {children}
    </div>
  );
}
