import { t } from '../lib/i18n';
import Button from './Button';

interface NumberChoicesProps {
  numbers: string[];
  onPick: (value: string) => void;
  /** Add the "tap the right number" line, when nothing else on screen says it. */
  withLabel?: boolean;
}

/** One big button per number the ASHA said. */
export default function NumberChoices({ numbers, onPick, withLabel }: NumberChoicesProps) {
  return (
    <div className="mt-3">
      {withLabel && <p>{t('field.chooseNumber')}</p>}
      <div className="mt-2 flex flex-wrap gap-2">
        {numbers.map((number) => (
          <Button
            key={number}
            variant="secondary"
            className="!w-auto min-w-24 flex-1 text-heading-md"
            onClick={() => onPick(number)}
          >
            {number}
          </Button>
        ))}
      </div>
    </div>
  );
}
