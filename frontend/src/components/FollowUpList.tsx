import { formatDate } from '../lib/format';
import { t } from '../lib/i18n';
import type { FollowUpItem } from '../lib/types';
import StatusPill from './StatusPill';

// The backend writes "-" for a field saved empty.
const EMPTY = '-';

function sentence(item: FollowUpItem): string {
  const label = item.label ?? '';
  if (item.kind === 'not_taken') return t('output.notTaken', { label });
  if (item.value === EMPTY) return t('output.acceptedEmpty', { label });
  return t('output.accepted', { label, value: item.value ?? '' });
}

/** What comes next, in plain words. Only facts from the saved visit; no advice. */
export default function FollowUpList({ items }: { items: FollowUpItem[] }) {
  const next = items.find((item) => item.kind === 'next_visit');
  const rest = items.filter((item) => item.kind !== 'next_visit');

  return (
    <section aria-label={t('output.todo')} className="mt-4">
      <h2>{t('output.todo')}</h2>
      <div className="mt-2 rounded-card border border-border bg-surface p-3">
        {next?.due_date ? (
          <>
            <p className="font-semibold">{t('saved.nextVisit')}</p>
            <p className="text-[32px] font-bold leading-normal">{formatDate(next.due_date)}</p>
            <p className="flex flex-wrap items-center gap-2">
              {t('home.visitDay', { day: next.visit_day ?? '' })}
              {next.state === 'overdue' && <StatusPill status="overdue" />}
              {next.state === 'due_today' && <StatusPill status="due" />}
            </p>
          </>
        ) : (
          <p>{t('saved.noLaterVisit')}</p>
        )}
      </div>
      {rest.length > 0 && (
        <ul className="mt-2 space-y-2 text-small">
          {rest.map((item) => (
            <li key={`${item.kind}-${item.field_id}`} className="break-words rounded-card border border-border px-3 py-2">
              {sentence(item)}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
