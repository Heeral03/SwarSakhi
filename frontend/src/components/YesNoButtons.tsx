import { t } from '../lib/i18n';
import type { Polarity } from '../lib/types';
import Button from './Button';

interface YesNoButtonsProps {
  picked: Polarity | null;
  onPick: (polarity: Polarity) => void;
}

export default function YesNoButtons({ picked, onPick }: YesNoButtonsProps) {
  return (
    <div className="mt-3 flex gap-2">
      {(['present', 'absent'] as const).map((polarity) => (
        <Button
          key={polarity}
          variant={picked === polarity ? 'primary' : 'secondary'}
          aria-pressed={picked === polarity}
          className="text-heading-md"
          onClick={() => onPick(polarity)}
        >
          {t(`yesno.${polarity}`)}
        </Button>
      ))}
    </div>
  );
}
