import { useState } from 'react';
import { t } from '../lib/i18n';
import Button from './Button';

interface FieldEditorProps {
  label: string;
  initial: string;
  onSave: (value: string) => void;
  onCancel: () => void;
}

/** Inline box to type or dictate a value. No modal. */
export default function FieldEditor({ label, initial, onSave, onCancel }: FieldEditorProps) {
  const [value, setValue] = useState(initial);
  return (
    <div className="mt-3 space-y-2">
      <textarea
        autoFocus
        rows={3}
        aria-label={t('field.inputLabel', { label })}
        value={value}
        onChange={(event) => setValue(event.target.value)}
        className="block w-full rounded-card border border-border bg-bg p-3 text-base"
      />
      <Button onClick={() => onSave(value.trim())}>{t('field.save')}</Button>
      <Button variant="secondary" onClick={onCancel}>{t('field.cancel')}</Button>
    </div>
  );
}
