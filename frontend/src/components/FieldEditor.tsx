import { useState } from 'react';
import { api } from '../lib/api';
import { t } from '../lib/i18n';
import Button from './Button';
import NumberChoices from './NumberChoices';

interface FieldEditorProps {
  label: string;
  initial: string;
  kind: 'text' | 'number';
  /** The large "Boliye" box on a missing required field. It has no Cancel. */
  large?: boolean;
  /** `number` is set for number fields only, and is read by the backend. */
  onSave: (value: string | null, number: string | null) => void;
  onCancel?: () => void;
}

/** Inline box to type or dictate a value (Wispr types into it). No modal, no LLM call. */
export default function FieldEditor({ label, initial, kind, large, onSave, onCancel }: FieldEditorProps) {
  const [text, setText] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [choices, setChoices] = useState<string[]>([]);

  async function save() {
    const value = text.trim();
    setProblem(null);
    if (kind !== 'number') {
      onSave(value || null, null);
      return;
    }
    setBusy(true);
    try {
      const { numbers } = await api.parseNumber(value);
      if (numbers.length === 0) setProblem(t('field.numberNotFound'));
      else if (numbers.length === 1) onSave(value, numbers[0]);
      else setChoices(numbers); // never pick one for her
    } catch {
      setProblem(t('field.numberCheckFailed'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-3 space-y-2">
      <textarea
        autoFocus={!large}
        rows={large ? 4 : 3}
        aria-label={t('field.inputLabel', { label })}
        placeholder={large ? t('field.speak') : undefined}
        value={text}
        maxLength={500}
        readOnly={busy}
        onChange={(event) => {
          setText(event.target.value);
          setProblem(null);
          setChoices([]);
        }}
        className={`block w-full rounded-card border bg-bg p-3 ${large ? 'border-attention text-heading-md placeholder:text-muted' : 'border-border text-base'}`}
      />
      {problem && <p role="alert" className="text-attention-text">{problem}</p>}
      {choices.length > 0 && (
        <NumberChoices numbers={choices} onPick={(number) => onSave(text.trim(), number)} />
      )}
      <Button disabled={busy || (large && !text.trim())} onClick={save}>{t('field.save')}</Button>
      {onCancel && <Button variant="secondary" onClick={onCancel}>{t('field.cancel')}</Button>}
    </div>
  );
}
