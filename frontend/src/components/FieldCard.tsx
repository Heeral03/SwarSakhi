import { Pencil } from 'lucide-react';
import { useState } from 'react';
import { t } from '../lib/i18n';
import { cardStatus, evidence, numbersIn, type CardInput } from '../lib/review';
import FieldEditor from './FieldEditor';
import FieldMessages from './FieldMessages';
import NumberChoices from './NumberChoices';
import StatusPill from './StatusPill';

interface FieldCardProps extends CardInput {
  label: string;
  onEdit: (value: string) => void;
}

/** One form field: value, the recap words behind it, status, and an inline way to fix it. */
export default function FieldCard({ label, onEdit, ...input }: FieldCardProps) {
  const { field, edit } = input;
  const [editing, setEditing] = useState(false);
  const status = cardStatus(input);
  const flagged = status === 'check' || status === 'notFound' || status === 'required';
  const value = edit ?? field.value;
  const words = evidence(field);
  const numbers = field.warnings.includes('multiple_numbers') && field.quote ? numbersIn(field.quote) : [];

  return (
    <section
      aria-label={label}
      className={`rounded-card border bg-surface p-4 ${flagged ? 'border-attention' : 'border-border'}`}
    >
      {/* The whole summary is the tap target. Spans only: a button cannot hold headings. */}
      <button type="button" aria-expanded={editing} onClick={() => setEditing(true)} className="block w-full text-left">
        <span className="flex flex-wrap items-start justify-between gap-2">
          <span className="min-w-0 font-semibold">{label}</span>
          <StatusPill status={status} />
        </span>
        <span className="mt-2 block break-words text-heading-md">{value || t('field.noValue')}</span>
        {words && (
          <span className="mt-2 block break-words text-[16px] text-muted">
            {t('field.youSaid')} “{words}”
          </span>
        )}
        <span className="mt-2 flex min-h-tap items-center gap-2 font-semibold text-primary">
          <Pencil aria-hidden="true" size={18} />
          {t('field.change')}
        </span>
      </button>

      <FieldMessages {...input} />
      {numbers.length > 0 && <NumberChoices numbers={numbers} picked={edit} onPick={onEdit} />}
      {editing && (
        <FieldEditor
          label={label}
          initial={value ?? ''}
          onSave={(next) => {
            onEdit(next);
            setEditing(false);
          }}
          onCancel={() => setEditing(false)}
        />
      )}
    </section>
  );
}
