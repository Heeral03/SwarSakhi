import { ArrowLeft, Mic } from 'lucide-react';
import { useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../lib/api';
import { formatDate, formatShortDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyName } from '../lib/register';
import type { BabyDetail } from '../lib/types';
import { useLoad } from '../lib/useLoad';
import Button from './Button';
import StatusPill from './StatusPill';

/** The saved visits, each with the way to its copy blocks. */
function SavedVisits({ babyId }: { babyId: number }) {
  const navigate = useNavigate();
  const load = useCallback(() => api.babyVisits(babyId), [babyId]);
  const { data, failed, reload } = useLoad(load);
  return (
    <section className="mt-4">
      <h2>{t('profile.visits')}</h2>
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {/* Never "no visits" when it is not known. */}
      {failed && (
        <div className="mt-2 space-y-3">
          <p role="alert">{t('profile.visitsError')}</p>
          <Button variant="secondary" onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data?.length === 0 && <p className="mt-1 text-muted">{t('profile.noVisits')}</p>}
      {Boolean(data?.length) && (
        <ul aria-label={t('profile.visits')} className="mt-2 space-y-2">
          {data!.map((visit) => {
            const label = t('profile.visitRow', { day: visit.visit_day, date: formatShortDate(visit.saved_on) });
            return (
              <li key={visit.visit_id} className="rounded-card border border-border bg-surface p-3">
                <p className="font-semibold">{label}</p>
                <Button
                  variant="secondary"
                  className="mt-2"
                  aria-label={`${t('profile.view')}: ${label}`}
                  onClick={() => navigate(`/visit/${visit.visit_id}/output`, { state: { backTo: `/baby/${babyId}` } })}
                >
                  {t('profile.view')}
                </Button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

/** One baby: who, when the next visit is, and what has been saved. */
export default function BabyProfile({ baby }: { baby: BabyDetail }) {
  const navigate = useNavigate();
  const next = baby.visits.find((visit) => visit.state !== 'done');
  const due = next?.state === 'due_today' || next?.state === 'overdue';
  const lastDay = baby.visits.at(-1)?.visit_day;
  const past = baby.hbnc_closed || (next !== undefined && lastDay !== undefined && baby.age_days > lastDay);

  return (
    <>
      <h1 className="break-words">{babyName(baby)}</h1>
      <div className="mt-3 space-y-2">
        {due && (
          <Button onClick={() => navigate(`/visit/${baby.id}`)}>
            <Mic aria-hidden="true" size={20} />
            {t('profile.speak')}
          </Button>
        )}
        <Button variant="secondary" onClick={() => navigate('/records')}>
          <ArrowLeft aria-hidden="true" size={20} />
          {t('back')}
        </Button>
      </div>
      <div className="mt-3 break-words rounded-card border border-border bg-surface p-3">
        <p>{t('home.mother', { name: baby.mother_name })}</p>
        <p>{t('baby.born', { date: formatDate(baby.birth_date) })}</p>
        <p>{t(`sex.${baby.baby_sex}`)} · {t(`place.${baby.delivery_place}`)} · {baby.village}</p>
        {baby.family_note && <p className="mt-1 whitespace-pre-wrap text-small text-muted">{baby.family_note}</p>}
      </div>
      <div className="mt-3">
        {past && <p className="mb-1"><StatusPill status="over42" /></p>}
        {next ? (
          <>
            <p className="font-semibold">{t('saved.nextVisit')}</p>
            <p data-testid="next-date" className="text-[32px] font-bold leading-normal">{formatDate(next.due_date)}</p>
            <p className="flex flex-wrap items-center gap-2">
              {t('home.visitDay', { day: next.visit_day })}
              {next.state === 'overdue' && <StatusPill status="overdue" />}
              {next.state === 'due_today' && <StatusPill status="due" />}
            </p>
            {!due && <p className="text-muted">{t('profile.notYet')}</p>}
          </>
        ) : (
          !baby.hbnc_closed && <p><StatusPill status="allDone" /></p>
        )}
        {baby.hbnc_closed && <p className="text-muted">{t('register.over42')}</p>}
      </div>
      <SavedVisits babyId={baby.id} />
    </>
  );
}
