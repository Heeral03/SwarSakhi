import { useRef, useState } from 'react';
import { ApiError } from '../lib/api';
import { t, type TranslationKey } from '../lib/i18n';
import { todayIso } from '../lib/register';
import Button from './Button';

const box = 'mt-1 block w-full min-w-0 rounded-card border border-border bg-surface p-3 text-base';
const asSpoken = { autoComplete: 'off', autoCorrect: 'off', spellCheck: false } as const;

const PROBLEMS: Record<string, TranslationKey> = {
  not_a_number: 'entry.badNumber', too_long: 'entry.longText', has_long_number: 'register.longNumber',
  in_future: 'entry.badDate', too_old: 'entry.badDate', before_birth: 'entry.badDate',
};

function why(error: unknown): string {
  const detail = error instanceof ApiError ? (error.detail as unknown) : null;
  if (Array.isArray(detail)) {
    const key = PROBLEMS[(detail[0] as { problem?: string } | undefined)?.problem ?? ''];
    if (key) return t(key);
  }
  if ((detail as { problem?: string } | null)?.problem === 'same_entry') return t('entry.same');
  return t('register.failed');
}

interface EntryFormProps {
  title: string;
  /** The label of the value box, for a weight or a vaccine. */
  valueLabel?: string;
  decimal?: boolean;
  onSave: (entry: { entry_date: string; value: string; note: string }) => Promise<unknown>;
  onDone: () => void;
  onCancel: () => void;
}

/**
 * One dated note, written on the profile itself (no modal). The date starts empty: nothing
 * is filled in that she did not say. The app keeps the words and works nothing out.
 */
export default function EntryForm({ title, valueLabel, decimal, onSave, onDone, onCancel }: EntryFormProps) {
  const [date, setDate] = useState('');
  const [value, setValue] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sending = useRef(false);
  const ready = date !== '' && (!valueLabel || value.trim() !== '');

  async function save() {
    if (!ready || sending.current) return;
    sending.current = true;
    setBusy(true);
    setError(null);
    try {
      await onSave({ entry_date: date, value, note });
      onDone();
    } catch (failure) {
      setError(why(failure)); // what she wrote stays
      sending.current = false;
      setBusy(false);
    }
  }

  return (
    <section aria-label={title} className="mt-3 space-y-3 rounded-card border-2 border-primary bg-surface p-3 shadow-card">
      <h2>{title}</h2>
      <p className="text-small text-muted">{t('entry.recordOnly')}</p>
      <div>
        <label htmlFor="entry-date" className="block font-semibold">{t('entry.date')}</label>
        <div className="flex gap-2">
          <input id="entry-date" type="date" max={todayIso()} value={date} onChange={(e) => setDate(e.target.value)} className={`${box} min-h-tap flex-1`} />
          <Button variant="secondary" className="mt-1 !w-auto shrink-0" onClick={() => setDate(todayIso())}>
            {t('entry.today')}
          </Button>
        </div>
      </div>
      {valueLabel && (
        <div>
          <label htmlFor="entry-value" className="block font-semibold">{valueLabel}</label>
          <input id="entry-value" type="text" inputMode={decimal ? 'decimal' : undefined} value={value} onChange={(e) => setValue(e.target.value)} className={box} {...asSpoken} />
        </div>
      )}
      <div>
        <label htmlFor="entry-note" className="block font-semibold">{t('entry.note')}</label>
        <p className="text-small text-muted">{t('register.speak')}</p>
        <textarea id="entry-note" rows={3} value={note} readOnly={busy} onChange={(e) => setNote(e.target.value)} className={box} {...asSpoken} />
      </div>
      {error && <p role="alert" className="rounded-card bg-attention-bg p-3 text-attention-text">{error}</p>}
      <div className="grid grid-cols-2 gap-2">
        <Button disabled={!ready || busy} onClick={save}>{t('register.save')}</Button>
        <Button variant="secondary" disabled={busy} onClick={onCancel}>{t('field.cancel')}</Button>
      </div>
    </section>
  );
}
