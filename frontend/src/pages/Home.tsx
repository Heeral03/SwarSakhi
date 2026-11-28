import { useNavigate } from 'react-router-dom';
import Button from '../components/Button';
import PageHeader from '../components/PageHeader';
import StatusPill from '../components/StatusPill';
import { api } from '../lib/api';
import { formatDate } from '../lib/format';
import { t } from '../lib/i18n';
import { useLoad } from '../lib/useLoad';

export default function Home() {
  const navigate = useNavigate();
  // The API already sends overdue first, then due today, then later.
  const { data, failed, reload } = useLoad(api.households);

  return (
    <main>
      <PageHeader title={t('app.name')} />
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {failed && (
        <div className="space-y-3">
          <p role="alert">{t('home.error')}</p>
          <Button onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data?.length === 0 && <p className="text-muted">{t('home.empty')}</p>}
      <ul className="space-y-3">
        {data?.map((home) => (
          <li key={home.id} className="rounded-card border border-border bg-surface p-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <h2 className="min-w-0 break-words text-base font-semibold">{home.baby_name}</h2>
              <StatusPill status={home.due_state} />
            </div>
            <p className="break-words text-muted">{t('home.mother', { name: home.mother_name })}</p>
            <p className="mt-1">{t('home.visitDay', { day: home.next_visit_day })}</p>
            <p className="text-muted">{t('home.dueDate', { date: formatDate(home.next_visit_due) })}</p>
            <Button className="mt-3" onClick={() => navigate(`/visit/${home.id}`)}>
              {t('home.start')}
            </Button>
          </li>
        ))}
      </ul>
    </main>
  );
}
