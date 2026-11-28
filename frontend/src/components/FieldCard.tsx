import { Check, Mic, Pencil } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { api } from '../lib/api';
import { t } from '../lib/i18n';
import {
  aiAnswer, canAccept, cardStatus, hasAnswer, isOrange, needsAcknowledgement, needsFilling,
  numbersIn, sourceFor, type CardInput, type Fix,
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
  /** Always shown, above the card's buttons. It does not change what is left to do. */
  note?: ReactNode;
}

/**
 * One form field with at most two buttons: yes/no answers, two numbers, or two actions.
 * (A missing required yes/no also has "not taken", or it could never be left empty.)
 */
export default function FieldCard({ label, unit = '', onFix, note, ...input }: FieldCardProps) {
  const { field, kind, yesNo, fix } = input;
  const [editing, setEditing] = useState(false);
  const [pickFailed, setPickFailed] = useState(false);
  const status = cardStatus(input);
  const answer = fix ?? aiAnswer(input);
  const filling = needsFilling(input);
  const numbers = field.warnings.includes('multiple_numbers') && field.quote ? numbersIn(field.quote) : [];
  const chooseNumber = !fix && numbers.length === 2;

  function save(value: string | null, number: string | null, warnings?: string[]) {
    onFix({ source: sourceFor(input), value, number, polarity: null, warnings });
    setEditing(false);
  }

  // A picked number gets the same unit and range checks as a dictated one.
  async function pickNumber(number: string) {
    setPickFailed(false);
    try {
      const { checks } = await api.parseNumber(number, field.id);
      onFix({ source: sourceFor(input), value: number, number, polarity: null, warnings: checks[number] });
    } catch {
      setPickFailed(true);
    }
  }

  function pickPolarity(polarity: Polarity) {
    onFix({ source: sourceFor(input), value: answer.value, number: null, polarity });
  }

  const skip = (
    <Button
      variant="secondary"
      onClick={() => onFix({ source: 'skipped', value: null, number: null, polarity: null })}
    >
      {t('field.notTaken')}
    </Button>
  );
  // With nothing on the card, "correct" would not say what she agrees to.
  const accept = (next: Fix) => (
    <Button variant="secondary" onClick={() => onFix(next)}>
      <Check aria-hidden="true" size={20} />
      {t(hasAnswer(input, next) ? 'field.accept' : 'field.keepEmpty')}
    </Button>
  );
  // "Change" when there is something to change, "Speak" when there is nothing yet.
  const open = (speak: boolean) => (
    <Button variant="secondary" onClick={() => setEditing(true)}>
      {speak ? <Mic aria-hidden="true" size={20} /> : <Pencil aria-hidden="true" size={20} />}
      {t(speak ? 'field.speak' : 'field.change')}
    </Button>
  );

  let actions;
  if (yesNo) {
    actions = (
      <>
        <YesNoButtons picked={answer.polarity} onPick={pickPolarity} />
        {filling && <div className="mt-2">{skip}</div>}
      </>
    );
  } else if (editing) {
    actions = (
      <FieldEditor
        label={label}
        initial={answer.value ?? ''}
        kind={kind}
        fieldId={field.id}
        onSave={save}
        onCancel={() => setEditing(false)}
      />
    );
  } else if (chooseNumber) {
    actions = <NumberChoices numbers={numbers} onPick={pickNumber} />;
  } else {
    actions = (
      <div className="mt-3 flex gap-2">
        {fix && needsAcknowledgement(input) ? (
          <>
            {accept({ ...fix, acknowledged: true })}
            {open(false)}
          </>
        ) : filling ? (
          <>
            {open(true)}
            {skip}
          </>
        ) : (
          <>
            {canAccept(input) && accept({ source: 'accepted_flagged', ...aiAnswer(input) })}
            {open(!hasAnswer(input, answer))}
          </>
        )}
      </div>
    );
  }

  return (
    <section
      aria-label={label}
      className={`rounded-card border p-3 ${isOrange(status) ? 'border-attention bg-bg' : 'border-border bg-surface'}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="min-w-0 break-words text-base font-semibold">{label}</h3>
        <StatusPill status={status} />
      </div>
      <FieldValue input={input} answer={answer} unit={unit} />
      <FieldMessages {...input} />
      {note}
      {actions}
      {pickFailed && <p role="alert" className="mt-2 text-attention-text">{t('field.numberCheckFailed')}</p>}
    </section>
  );
}
