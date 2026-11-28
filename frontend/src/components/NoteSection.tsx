import { Plus } from 'lucide-react';
import { useState } from 'react';
import type { CareEntry } from '../lib/types';
import Button from './Button';
import EntryForm from './EntryForm';
import EntryList from './EntryList';
import SavedBanner from './SavedBanner';

interface NoteSectionProps {
  title: string;
  empty: string;
  addLabel: string;
  entries: CareEntry[];
  valueLabel?: string;
  decimal?: boolean;
  unit?: string;
  onSave: (entry: { entry_date: string; value: string; note: string }) => Promise<unknown>;
  onSaved: () => void;
}

/** One kind of dated note: the list, and the button that opens a form below its title. */
export default function NoteSection(props: NoteSectionProps) {
  const [writing, setWriting] = useState(false);
  const [justWrote, setJustWrote] = useState(false);
  return (
    <section className="mt-4">
      <h2>{props.title}</h2>
      {writing ? (
        <EntryForm
          title={props.addLabel}
          valueLabel={props.valueLabel}
          decimal={props.decimal}
          onSave={props.onSave}
          onDone={() => {
            setWriting(false);
            setJustWrote(true);
            props.onSaved();
          }}
          onCancel={() => setWriting(false)}
        />
      ) : (
        <Button
          variant="secondary"
          className="mt-2"
          onClick={() => {
            setJustWrote(false);
            setWriting(true);
          }}
        >
          <Plus aria-hidden="true" size={20} />
          {props.addLabel}
        </Button>
      )}
      {justWrote && <SavedBanner />}
      <EntryList label={props.title} entries={props.entries} empty={props.empty} unit={props.unit} />
    </section>
  );
}
