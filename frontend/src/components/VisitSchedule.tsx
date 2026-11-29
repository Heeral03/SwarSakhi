import { formatShortDate } from '../lib/format';
import { daysText, t } from '../lib/i18n';
import type { BabyDetail } from '../lib/types';

type Planned = BabyDetail['visits'][number];

/** What has happened to one visit, in words. */
function stateWords(visit: Planned): string {
  if (visit.state === 'done') {
    return visit.done_on ? t('schedule.done', { date: formatShortDate(visit.done_on) }) : t('pill.done');
  }
  if (visit.state === 'due_today') return t('schedule.today');
  if (visit.state === 'overdue') return daysText('late', visit.days_late ?? 0);
  return t('schedule.coming', { date: formatShortDate(visit.due_date) });
}

const TONE: Record<Planned['state'], string> = {
  done: 'bg-soft text-primary border-transparent',
  due_today: 'bg-primary text-white border-transparent',
  overdue: 'bg-attention-bg text-attention-text border-attention/60',
  upcoming: 'bg-surface text-muted border-border',
};

/** Every home visit of one baby, top to bottom: the day, its date and where it stands. */
export default function VisitSchedule({ visits }: { visits: Planned[] }) {
  return (
    <ol aria-label={t('baby.visits')} className="mt-2 divide-y divide-border rounded-card border border-border bg-surface px-3 shadow-card">
      {visits.map((visit) => (
        <li key={visit.visit_day} className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 py-2">
          <span className="font-semibold">
            {t('today.cardLine', { day: visit.visit_day, date: formatShortDate(visit.due_date) })}
          </span>
          <span className={`rounded-full border px-3 text-small font-semibold ${TONE[visit.state]}`}>{stateWords(visit)}</span>
        </li>
      ))}
    </ol>
  );
}
