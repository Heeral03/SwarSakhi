import { useCallback, useEffect } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import BabyProfile from '../components/BabyProfile';
import Button from '../components/Button';
import PageHeader from '../components/PageHeader';
import SavedBanner from '../components/SavedBanner';
import VisitSchedule from '../components/VisitSchedule';
import { api } from '../lib/api';
import { formatDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyName, motherName, villageName } from '../lib/register';
import type { BabyDetail } from '../lib/types';
import { useLoad } from '../lib/useLoad';

function About({ baby }: { baby: BabyDetail }) {
  return (
    <div className="break-words rounded-card border border-border bg-surface p-3">
      <p className="font-semibold">{babyName(baby)}</p>
      <p>{t('home.mother', { name: motherName(baby) })}</p>
      <p>{t('baby.born', { date: formatDate(baby.birth_date) })} · {t(`place.${baby.delivery_place}`)}</p>
      <p>{t(`sex.${baby.baby_sex}`)} · {villageName(baby)}</p>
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

  if (!justSaved && data) {
    return (
      <main className="lg:max-w-none">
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
          <SavedBanner place={t('cat.babies')} />
          <About baby={data} />
          {data.hbnc_closed ? (
            <p className="mt-3 rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
              {t('register.over42')}
            </p>
          ) : (
            <>
              <h2 className="mt-4">{t('baby.visits')}</h2>
              <VisitSchedule visits={data.visits} />
            </>
          )}
        </>
      )}
      <div className="mt-4 space-y-3">
        <Button className="min-h-[56px]" onClick={() => navigate('/')}>{t('baby.backToday')}</Button>
        {data && (
          <Button variant="secondary" onClick={() => navigate(`/baby/${householdId}`, { replace: true })}>
            {t('saved.seeDetails')}
          </Button>
        )}
      </div>
    </main>
  );
}
