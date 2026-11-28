import { t } from '../lib/i18n';
import Button from './Button';

interface NumberChoicesProps {
  numbers: string[];
  picked?: string;
  onPick: (value: string) => void;
}

/** One big button per number the ASHA said. */
export default function NumberChoices({ numbers, picked, onPick }: NumberChoicesProps) {
  return (
    <div className="mt-3">
      <p>{t('field.chooseNumber')}</p>
      <div className="mt-2 flex gap-2">
        {numbers.map((number) => (
          <Button
            key={number}
            variant={picked === number ? 'primary' : 'secondary'}
            aria-pressed={picked === number}
            className="text-heading-md"
            onClick={() => onPick(number)}
          >
            {number}
          </Button>
        ))}
      </div>
    </div>
  );
}
