import { Check, Pencil } from 'lucide-react';
import { useState } from 'react';
import { t } from '../lib/i18n';
import {
  aiAnswer, canAccept, cardStatus, isOrange, needsFilling, numbersIn, sourceFor,
  type CardInput, type Fix,
} from '../lib/review';
import type { Polarity } from '../lib/types';
import Button from './Button';
import FieldEditor from './FieldEditor';
import FieldMessages from './FieldMessages';
import FieldValue from './FieldValue';
import NumberChoices from './NumberChoices';
import StatusPill from './StatusPill';
import YesNoButtons from './YesNoButtons';

interface FieldCardProps extends CardInput {
  label: string;
  unit?: string;
  onFix: (fix: Fix) => void;
}

/** One form field: what would be saved, the recap words behind it, and ways to resolve it. */
export default function FieldCard({ label, unit = '', onFix, ...input }: FieldCardProps) {
  const { field, kind, yesNo, required, fix } = input;
  const [editing, setEditing] = useState(false);
  const status = cardStatus(input);
  const answer = fix ?? aiAnswer(input);
  const filling = needsFilling(input);
  const numbers = field.warnings.includes('multiple_numbers') && field.quote ? numbersIn(field.quote) : [];

  function save(value: string | null, number: string | null) {
    // New words on a yes/no field: the old answer may no longer fit, so it is cleared.
    onFix({ source: sourceFor(input), value, number, polarity: null });
    setEditing(false);
  }

  function pickPolarity(polarity: Polarity) {
    onFix({ source: sourceFor(input), value: answer.value, number: null, polarity });
  }

  return (
    <section
      aria-label={label}
      className={`rounded-card border bg-surface p-4 ${isOrange(status) ? 'border-attention' : 'border-border'}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="min-w-0 break-words text-base font-semibold">{label}</h2>
        <StatusPill status={status} />
      </div>
      <FieldValue input={input} answer={answer} unit={unit} />
      <FieldMessages {...input} />

      {numbers.length > 0 && (
        <NumberChoices
          numbers={numbers}
          picked={fix?.number}
          onPick={(number) => onFix({ source: sourceFor(input), value: number, number, polarity: null })}
        />
      )}
      {yesNo && <YesNoButtons picked={answer.polarity} onPick={pickPolarity} />}
      {filling && !yesNo && !editing && (
        <FieldEditor label={label} initial="" kind={kind} large onSave={save} />
      )}

      {editing ? (
        <FieldEditor
          label={label}
          initial={answer.value ?? ''}
          kind={kind}
          onSave={save}
          onCancel={() => setEditing(false)}
        />
      ) : (
        <div className="mt-3 flex flex-col gap-2">
          {canAccept(input) && (
            <Button
              variant="secondary"
              onClick={() => onFix({ source: 'accepted_flagged', ...aiAnswer(input) })}
            >
              <Check aria-hidden="true" size={18} />
              {t('field.accept')}
            </Button>
          )}
          {!filling && (
            <Button variant="secondary" onClick={() => setEditing(true)}>
              <Pencil aria-hidden="true" size={18} />
              {t('field.change')}
            </Button>
          )}
          {required && filling && (
            <Button
              variant="secondary"
              onClick={() => onFix({ source: 'skipped', value: null, number: null, polarity: null })}
            >
              {t('field.notTaken')}
            </Button>
          )}
        </div>
      )}
    </section>
  );
}
