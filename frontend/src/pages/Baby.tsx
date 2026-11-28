import { useCallback, useEffect } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import BabyProfile from '../components/BabyProfile';
import Button from '../components/Button';
import PageHeader from '../components/PageHeader';
import SavedBanner from '../components/SavedBanner';
import StatusPill, { type PillStatus } from '../components/StatusPill';
import { api } from '../lib/api';
import { formatDate, formatShortDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyName } from '../lib/register';
import type { BabyDetail, VisitState } from '../lib/types';
import { useLoad } from '../lib/useLoad';

// An upcoming date needs no word: it is just the date.
const PILL: Record<VisitState, PillStatus | null> = {
  done: 'done', due_today: 'due', overdue: 'overdue', upcoming: null,
};

function About({ baby }: { baby: BabyDetail }) {
  return (
    <div className="break-words rounded-card border border-border bg-surface p-3">
      <p className="font-semibold">{babyName(baby)}</p>
      <p>{t('home.mother', { name: baby.mother_name })}</p>
      <p>{t('baby.born', { date: formatDate(baby.birth_date) })} · {t(`place.${baby.delivery_place}`)}</p>
      <p>{t(`sex.${baby.baby_sex}`)} · {baby.village}</p>
      {baby.family_note && <p className="mt-1 whitespace-pre-wrap text-small text-muted">{baby.family_note}</p>}
    </div>
  );
}

/**
 * Right after adding a baby: a confirmation with every visit date. Otherwise the baby's
 * profile (from Records, or from "already added").
 */
export default function Baby() {
  const householdId = Number(useParams().householdId);
  const navigate = useNavigate();
  const justSaved = Boolean((useLocation().state as { justSaved?: boolean } | null)?.justSaved);
  const load = useCallback(() => api.baby(householdId), [householdId]);
  const { data, failed, reload } = useLoad(load);
  useEffect(() => window.scrollTo(0, 0), []);

  const next = data?.visits.find((visit) => visit.state !== 'done');
  const canStart = next?.state === 'due_today' || next?.state === 'overdue';
  const anyDone = data?.visits.some((visit) => visit.state === 'done');

  if (!justSaved && data) {
    return (
      <main>
        <BabyProfile baby={data} />
      </main>
    );
  }

  return (
    <main>
      <PageHeader title={justSaved ? t('baby.added') : t(failed ? 'records.title' : 'loading')} />
      {failed && (
        <div className="mb-3 space-y-3">
          <p role="alert">{t('baby.loadError')}</p>
          <Button variant="secondary" onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data && (
        <>
          <SavedBanner place={t('cat.babies')}>
            <Button variant="secondary" onClick={() => navigate(`/baby/${householdId}`, { replace: true })}>
              {t('saved.seeDetails')}
            </Button>
          </SavedBanner>
          <About baby={data} />
          {data.hbnc_closed ? (
            <p className="mt-3 rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
              {t('register.over42')}
            </p>
          ) : (
            <>
              <h2 className="mt-4">{t('baby.visits')}</h2>
              <ul aria-label={t('baby.visits')} className="mt-1">
                {data.visits.map((visit) => {
                  const pill = PILL[visit.state];
                  return (
                    <li key={visit.visit_day} className="flex flex-wrap items-center gap-2 border-b border-border py-2">
                      <span>{t('baby.visitLine', { day: visit.visit_day, date: formatShortDate(visit.due_date) })}</span>
                      {pill && <StatusPill status={pill} />}
                    </li>
                  );
                })}
              </ul>
            </>
          )}
        </>
      )}
      <div className="mt-4 space-y-3">
        {canStart && (
          <Button onClick={() => navigate(`/visit/${householdId}`)}>
            {t(anyDone ? 'baby.visit' : 'baby.firstVisit')}
          </Button>
        )}
        <Button variant={canStart ? 'secondary' : 'primary'} onClick={() => navigate('/')}>
          {t('baby.backToday')}
        </Button>
      </div>
    </main>
  );
}
