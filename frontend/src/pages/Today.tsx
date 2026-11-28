import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import Button from '../components/Button';
import PageHeader from '../components/PageHeader';
import PersonCard from '../components/PersonCard';
import StatusPill from '../components/StatusPill';
import { api } from '../lib/api';
import { formatDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyWord, motherTitle, todayIso } from '../lib/register';
import { useLoad } from '../lib/useLoad';

/** The houses to visit today, late ones first. Tapping one starts that visit. */
export default function Today() {
  const navigate = useNavigate();
  const { data, failed, reload } = useLoad(api.households);
  useEffect(() => window.scrollTo(0, 0), []);
  // The API already sends late ones first, then today's.
  const due = data?.filter((visit) => visit.due_state !== 'later') ?? [];

  return (
    <main>
      <PageHeader title={t('menu.today')} subtitle={formatDate(todayIso())} backTo="/" />
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {failed && (
        <div className="space-y-3">
          <p role="alert">{t('home.error')}</p>
          <Button onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data && due.length === 0 && <p className="rounded-card bg-soft p-4 text-primary">{t('home.nothingNow')}</p>}
      {due.length > 0 && <p className="mb-2 text-small text-muted">{t('today.tapHouse')}</p>}
      <ul aria-label={t('menu.today')} className="space-y-3">
        {due.map((visit) => (
          <li key={visit.id}>
            <PersonCard
              name={motherTitle(visit)}
              urgent={visit.due_state === 'overdue'}
              chip={<StatusPill status={visit.due_state} />}
              onClick={() => navigate(`/visit/${visit.id}`)}
            >
              <span className="block break-words text-small text-muted">
                {babyWord(visit)} · {t('register.age', { days: visit.age_days })}
              </span>
              <span className="block text-small font-semibold text-primary">
                {t('home.visitDay', { day: visit.next_visit_day })} · {formatDate(visit.next_visit_due)}
              </span>
            </PersonCard>
          </li>
        ))}
      </ul>
    </main>
  );
}
