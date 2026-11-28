import { t, type TranslationKey } from '../lib/i18n';

export type PillStatus = 'ok' | 'check' | 'notFound' | 'required' | 'edited' | 'accepted' | 'skipped' | 'empty' | 'due' | 'overdue' | 'later' | 'done' | 'pending' | 'allDone' | 'over42' | 'pregnant' | 'mother';

// Terracotta only for things that need attention. Green for fine or done. Plain for neutral.
const attention = 'bg-attention-bg text-attention-text border-attention/60';
const fine = 'bg-soft text-primary border-transparent';
const plain = 'bg-surface text-muted border-border';

const styles: Record<PillStatus, string> = {
  ok: fine,
  edited: fine,
  accepted: fine,
  skipped: plain,
  empty: plain,
  due: fine,
  done: fine,
  pending: fine,
  allDone: fine,
  over42: plain,
  pregnant: fine,
  mother: plain,
  check: attention,
  notFound: attention,
  required: attention,
  overdue: attention,
  later: plain,
};

/** Text-labelled status badge. Colour is never the only signal. */
export default function StatusPill({ status }: { status: PillStatus }) {
  const label: TranslationKey = `pill.${status}`;
  return (
    <span className={`inline-block whitespace-nowrap rounded-full border px-3 text-small font-semibold ${styles[status]}`}>
      {t(label)}
    </span>
  );
}
