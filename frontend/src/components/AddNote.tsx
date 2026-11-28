import { Plus } from 'lucide-react';
import { useState } from 'react';
import { t } from '../lib/i18n';
import Button from './Button';
import EntryForm from './EntryForm';
import SavedBanner from './SavedBanner';

export interface NoteKind {
  id: string;
  /** What the choice and the form are called. */
  title: string;
  /** A box for a weight or a vaccine name. */
  valueLabel?: string;
  decimal?: boolean;
  /** Instead of the note form (recording a delivery). */
  form?: (done: () => void, cancel: () => void) => React.ReactNode;
  save?: (entry: { entry_date: string; value: string; note: string }) => Promise<unknown>;
}

/**
 * The one "write something" button on a profile. If there is more than one kind of note, it
 * asks which; otherwise it opens the form straight away.
 */
export default function AddNote({ kinds, onSaved }: { kinds: NoteKind[]; onSaved: () => void }) {
  const [step, setStep] = useState<'closed' | 'choosing' | string>('closed');
  const [justWrote, setJustWrote] = useState(false);
  const chosen = kinds.find((kind) => kind.id === step);
  const done = () => {
    setStep('closed');
    setJustWrote(true);
    onSaved();
  };
  const cancel = () => setStep('closed');
  if (!kinds.length) return null;

  return (
    <div className="mt-2">
      {justWrote && step === 'closed' && <SavedBanner />}
      {step === 'closed' && (
        <Button
          onClick={() => {
            setJustWrote(false);
            setStep(kinds.length === 1 ? kinds[0].id : 'choosing');
          }}
        >
          <Plus aria-hidden="true" size={20} />
          {t('note.add')}
        </Button>
      )}
      {step === 'choosing' && (
        <div role="group" aria-label={t('note.which')} className="space-y-2 rounded-card border-2 border-primary bg-surface p-3">
          <p className="font-bold text-primary">{t('note.which')}</p>
          {kinds.map((kind) => (
            <Button key={kind.id} variant="secondary" onClick={() => setStep(kind.id)}>{kind.title}</Button>
          ))}
          <button type="button" onClick={cancel} className="mx-auto block min-h-tap px-3 text-muted underline">
            {t('field.cancel')}
          </button>
        </div>
      )}
      {chosen?.form?.(done, cancel)}
      {chosen?.save && (
        <EntryForm
          key={chosen.id}
          title={chosen.title}
          valueLabel={chosen.valueLabel}
          decimal={chosen.decimal}
          onSave={chosen.save}
          onDone={done}
          onCancel={cancel}
        />
      )}
    </div>
  );
}
