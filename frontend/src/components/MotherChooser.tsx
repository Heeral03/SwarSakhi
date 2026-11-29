import { t } from '../lib/i18n';
import { womanName, womanVillage } from '../lib/register';
import type { MotherBrief } from '../lib/types';
import Button from './Button';
import StatusPill from './StatusPill';

interface MotherChooserProps {
  mothers: MotherBrief[];
  disabled: boolean;
  onSame: (mother: MotherBrief) => void;
  onOther: () => void;
}

/** A name already on the list: she says which woman it is. The app never merges by itself. */
export default function MotherChooser({ mothers, disabled, onSame, onOther }: MotherChooserProps) {
  return (
    <div role="alert" className="mt-4 space-y-3 rounded-card border-2 border-attention bg-attention-bg p-3">
      <p className="font-bold text-attention-text">{t('mother.which')}</p>
      {mothers.map((mother) => (
        <div key={mother.id} className="space-y-2 rounded-card bg-surface p-3">
          <p className="font-bold">{womanName(mother)}</p>
          {mother.pregnant && <StatusPill status="pregnant" />}
          <Button variant="secondary" disabled={disabled} onClick={() => onSame(mother)}>
            {t('mother.same', { village: womanVillage(mother), count: mother.baby_count })}
          </Button>
        </div>
      ))}
      <Button variant="secondary" disabled={disabled} onClick={onOther}>{t('mother.other')}</Button>
    </div>
  );
}

/** The women a 409 reply asks about, or null for any other error. */
export function askedAbout(detail: unknown): MotherBrief[] | null {
  const found = detail as { problem?: string; mothers?: MotherBrief[] } | null;
  return found?.problem === 'mother_exists' && found.mothers ? found.mothers : null;
}
