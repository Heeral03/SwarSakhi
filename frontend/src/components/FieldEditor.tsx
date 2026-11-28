import { useState } from 'react';
import { api } from '../lib/api';
import { t } from '../lib/i18n';
import Button from './Button';
import NumberChoices from './NumberChoices';

interface FieldEditorProps {
  label: string;
  initial: string;
  kind: 'text' | 'number';
  fieldId: string;
  /** `number` and `warnings` are set for number fields only, and come from the backend. */
  onSave: (value: string | null, number: string | null, warnings?: string[]) => void;
  onCancel: () => void;
}

/** Inline box to type or dictate a value (Wispr types into it). No modal, no LLM call. */
export default function FieldEditor({ label, initial, kind, fieldId, onSave, onCancel }: FieldEditorProps) {
  const [text, setText] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [choices, setChoices] = useState<string[]>([]);
  const [checks, setChecks] = useState<Record<string, string[]>>({});

  async function save() {
    const value = text.trim();
    setProblem(null);
    if (kind !== 'number') {
      onSave(value || null, null);
      return;
    }
    setBusy(true);
    try {
      const { numbers, checks: found } = await api.parseNumber(value, fieldId);
      if (numbers.length === 0) setProblem(t('field.numberNotFound'));
      else if (numbers.length === 1) onSave(value, numbers[0], found[numbers[0]]);
      else {
        setChecks(found);
        setChoices(numbers); // never pick one for her
      }
    } catch {
      setProblem(t('field.numberCheckFailed'));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-3 space-y-2">
      <textarea
        autoFocus // so Wispr can type straight away
        rows={3}
        aria-label={t('field.inputLabel', { label })}
        placeholder={t('recap.placeholder')}
        value={text}
        maxLength={500}
        readOnly={busy}
        onChange={(event) => {
          setText(event.target.value);
          setProblem(null);
          setChoices([]);
        }}
        className="block w-full rounded-card border border-primary bg-surface p-3 text-base placeholder:text-muted"
      />
      {problem && <p role="alert" className="text-attention-text">{problem}</p>}
      {choices.length > 0 && (
        <NumberChoices withLabel numbers={choices} onPick={(number) => onSave(text.trim(), number, checks[number])} />
      )}
      {/* Outlined, not solid: the one solid blue action on the screen is the bottom bar. */}
      <div className="grid grid-cols-2 gap-2">
        <Button variant="secondary" className="!border-2 !border-primary !text-primary" disabled={busy} onClick={save}>
          {t('field.save')}
        </Button>
        <Button variant="secondary" onClick={onCancel}>{t('field.cancel')}</Button>
      </div>
    </div>
  );
}
