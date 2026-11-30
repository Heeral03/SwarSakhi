import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import Avatar from '../components/Avatar';
import Button from '../components/Button';
import Collapsible from '../components/Collapsible';
import PageHeader from '../components/PageHeader';
import { api } from '../lib/api';
import { formatShortDate, formatWeekdayDate } from '../lib/format';
import { daysText, t, type TranslationKey } from '../lib/i18n';
import { babyWord, motherName, motherTitle } from '../lib/register';
import type { TodayCard, TodayView } from '../lib/types';
import { useLoad } from '../lib/useLoad';

type Bucket = 'overdue' | 'due_today' | 'done_today' | 'coming';

interface Kind {
  title: TranslationKey;
  button: TranslationKey;
  primary: boolean;
  chip: string;
  status: (card: TodayCard) => string;
  path: (card: TodayCard) => string;
}

// In the order of the page. A visit can only be started when it is due or late.
const KINDS: Record<Bucket, Kind> = {
  overdue: {
    title: 'today.overdue', button: 'today.start', primary: true,
    chip: 'bg-attention-bg text-attention-text border-attention/60',
    status: (card) => daysText('late', card.days_late), path: (card) => `/visit/${card.household_id}`,
  },
  due_today: {
    title: 'today.due', button: 'today.start', primary: true, chip: 'bg-soft text-primary border-transparent',
    status: () => t('schedule.today'), path: (card) => `/visit/${card.household_id}`,
  },
  done_today: {
    title: 'today.done', button: 'today.open', primary: false, chip: 'bg-soft text-primary border-transparent',
    status: () => t('pill.done'), path: (card) => `/visit/${card.visit_id}/records`,
  },
  coming: {
    title: 'today.coming', button: 'today.about', primary: false, chip: 'bg-surface text-muted border-border',
    status: () => t('today.comingWord'), path: (card) => `/baby/${card.household_id}`,
  },
};
const ORDER = Object.keys(KINDS) as Bucket[];

function Card({ card, kind }: { card: TodayCard; kind: Kind }) {
  const navigate = useNavigate();
  const name = motherTitle(card);
  return (
    <li className="space-y-2 rounded-card border border-border bg-surface p-3 shadow-card lg:flex lg:flex-col lg:justify-between">
      <div className="flex items-start gap-3">
        <Avatar name={motherName(card)} />
        <div className="min-w-0 flex-1">
          <p className="break-words font-bold">{name}</p>
          <p className="break-words text-small text-muted">{babyWord(card)}</p>
          <p className="text-small font-semibold text-primary">
            {t('today.cardLine', { day: card.visit_day, date: formatShortDate(card.due_date) })}
          </p>
          <span className={`mt-1 inline-block rounded-full border px-3 text-small font-semibold ${kind.chip}`}>
            {kind.status(card)}
          </span>
        </div>
      </div>
      <Button
        variant={kind.primary ? 'primary' : 'secondary'}
        aria-label={`${t(kind.button)}: ${name}`}
        onClick={() => navigate(kind.path(card))}
      >
        {t(kind.button)}
      </Button>
    </li>
  );
}

function Cards({ view, bucket }: { view: TodayView; bucket: Bucket }) {
  return (
    <ul aria-label={t(KINDS[bucket].title)} className="mt-2 space-y-3 lg:grid lg:grid-cols-3 lg:gap-4 lg:space-y-0">
      {view[bucket].map((card) => <Card key={card.household_id} card={card} kind={KINDS[bucket]} />)}
    </ul>
  );
}

/** Today at a glance: the date, how many of each, then the houses, late ones first. */
export default function Today() {
  const { data, failed, reload } = useLoad(api.today);
  useEffect(() => window.scrollTo(0, 0), []);

  return (
    <main className="lg:max-w-none">
      <PageHeader title={data ? formatWeekdayDate(data.date) : t('menu.today')} backTo="/" />
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {failed && (
        <div className="space-y-3">
          <p role="alert">{t('home.error')}</p>
          <Button onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data && !failed && (
        <>
          <ul aria-label={t('today.counts')} className="grid grid-cols-2 gap-2 lg:grid-cols-4 lg:gap-4">
            {ORDER.map((bucket) => (
              <li
                key={bucket}
                data-testid={`count-${bucket}`}
                className={`flex items-center gap-2 rounded-card border px-3 py-1 ${
                  bucket === 'overdue' && data.overdue.length > 0
                    ? 'border-attention/60 bg-attention-bg text-attention-text'
                    : 'border-border bg-surface text-primary'
                }`}
              >
                <span className="text-heading-md font-bold">{data[bucket].length}</span>
                <span className="min-w-0 break-words text-small">{t(KINDS[bucket].title)}</span>
              </li>
            ))}
          </ul>
          {data.overdue.length + data.due_today.length === 0 && (
            <p className="mt-3 rounded-card bg-soft p-4 text-primary">{t('home.nothingNow')}</p>
          )}
          {ORDER.filter((bucket) => bucket !== 'coming' && data[bucket].length > 0).map((bucket) => (
            <section key={bucket} className="mt-5">
              <h2>{t(KINDS[bucket].title)}</h2>
              <Cards view={data} bucket={bucket} />
            </section>
          ))}
          {data.coming.length > 0 && (
            <div className="mt-5">
              <Collapsible title={`${t('today.coming')} (${data.coming.length})`}>
                <Cards view={data} bucket="coming" />
              </Collapsible>
            </div>
          )}
        </>
      )}
    </main>
  );
}
