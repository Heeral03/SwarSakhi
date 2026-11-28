import { formatDate } from '../lib/format';
import type { CareEntry } from '../lib/types';

interface EntryListProps {
  label: string;
  entries: CareEntry[];
  empty: string;
  unit?: string;
}

/** Dated notes exactly as written, newest first. */
export default function EntryList({ label, entries, empty, unit = '' }: EntryListProps) {
  if (!entries.length) return <p className="mt-1 text-muted">{empty}</p>;
  return (
    <ul aria-label={label} className="mt-2 space-y-2">
      {entries.map((entry) => (
        <li key={entry.id} className="break-words rounded-card border border-border bg-surface px-3 py-2 shadow-card">
          <p className="text-small text-muted">{formatDate(entry.entry_date)}</p>
          {entry.value && <p className="font-bold">{`${entry.value}${unit ? ` ${unit}` : ''}`}</p>}
          {entry.note && <p className="whitespace-pre-wrap">{entry.note}</p>}
        </li>
      ))}
    </ul>
  );
}
