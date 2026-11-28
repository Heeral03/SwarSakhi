import { t, type TranslationKey } from '../lib/i18n';

export type PillStatus = 'ok' | 'check' | 'notFound' | 'required' | 'edited' | 'accepted' | 'skipped' | 'empty' | 'due' | 'overdue' | 'later' | 'done' | 'pending' | 'allDone' | 'over42';

// Orange only for things that need attention. Blue for fine or done. Grey for neutral.
const attention = 'bg-attention-bg text-attention-text border-attention';
const fine = 'bg-bg text-primary border-primary';

const styles: Record<PillStatus, string> = {
  ok: fine,
  edited: fine,
  accepted: fine,
  skipped: 'bg-bg text-muted border-border',
  empty: 'bg-bg text-muted border-border',
  due: fine,
  done: fine,
  pending: fine,
  allDone: fine,
  over42: 'bg-bg text-muted border-border',
  check: attention,
  notFound: attention,
  required: attention,
  overdue: attention,
  later: 'bg-bg text-muted border-border',
};

/** Text-labelled status badge. Colour is never the only signal. */
export default function StatusPill({ status }: { status: PillStatus }) {
  const label: TranslationKey = `pill.${status}`;
  return (
    <span className={`inline-block rounded-full border px-3 py-1 text-small font-medium ${styles[status]}`}>
      {t(label)}
    </span>
  );
}
