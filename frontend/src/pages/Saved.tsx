import { Copy, Home as HomeIcon } from 'lucide-react';
import { useCallback, useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import Button from '../components/Button';
import DemoNotice from '../components/DemoNotice';
import PageHeader from '../components/PageHeader';
import StatusPill, { type PillStatus } from '../components/StatusPill';
import { api } from '../lib/api';
import { useDraft } from '../lib/draft';
import { formatDate } from '../lib/format';
import { t } from '../lib/i18n';
import type { SavedVisit } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const NEXT_PILL: Record<NonNullable<SavedVisit['next_visit_state']>, PillStatus> = {
  overdue: 'overdue',
  due_today: 'due',
  upcoming: 'later',
  done: 'later',
};

export default function Saved() {
  const visitId = Number(useParams().visitId);
  const navigate = useNavigate();
  const { clear } = useDraft();
  const load = useCallback(() => api.visit(visitId), [visitId]);
  const { data, failed, reload } = useLoad(load);

  // The visit is stored. Dropping the draft here (not on Review) avoids a redirect to Recap.
  useEffect(() => {
    clear();
    window.scrollTo(0, 0);
  }, [clear]);

  return (
    <main>
      <PageHeader title={t('saved.title')} />
      <DemoNotice />
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {failed && (
        <div className="mb-3 space-y-3">
          <p role="alert">{t('saved.loadError')}</p>
          <Button onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data && (
        <section className="space-y-2 rounded-card border border-border bg-surface p-4">
          <h2 className="break-words">{data.baby_name}</h2>
          <p>{t('home.visitDay', { day: data.visit_day })}</p>
          {data.next_visit_date && data.next_visit_day !== null ? (
            <>
              <p className="font-semibold">{t('saved.nextVisit')}</p>
              <p className="text-heading-md">{formatDate(data.next_visit_date)}</p>
              <p>{t('home.visitDay', { day: data.next_visit_day })}</p>
              {data.next_visit_state && <StatusPill status={NEXT_PILL[data.next_visit_state]} />}
            </>
          ) : (
            <p>{t('saved.noLaterVisit')}</p>
          )}
        </section>
      )}
      <div className="mt-4 space-y-3">
        <Button onClick={() => navigate(`/visit/${visitId}/output`)}>
          <Copy aria-hidden="true" size={18} />
          {t('saved.copyBlocks')}
        </Button>
        <Button variant="secondary" onClick={() => navigate('/')}>
          <HomeIcon aria-hidden="true" size={18} />
          {t('saved.home')}
        </Button>
      </div>
    </main>
  );
}
