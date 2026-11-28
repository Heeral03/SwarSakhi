import { ChevronRight, Plus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import Button from '../components/Button';
import PageHeader from '../components/PageHeader';
import StatusPill from '../components/StatusPill';
import { api } from '../lib/api';
import { babyName } from '../lib/register';
import { formatDate } from '../lib/format';
import { t } from '../lib/i18n';
import { useLoad } from '../lib/useLoad';

export default function Home() {
  const navigate = useNavigate();
  // The API already sends overdue first, then due today, then later.
  const { data, failed, reload } = useLoad(api.households);

  return (
    <main>
      <PageHeader title={t('home.title')} />
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {failed && (
        <div className="space-y-3">
          <p role="alert">{t('home.error')}</p>
          <Button onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data?.length === 0 && <p className="text-muted">{t('home.empty')}</p>}
      <ul className="space-y-2">
        {data?.map((home) => (
          <li key={home.id}>
            {/* The whole card is the one tap target for this baby. Spans only inside a button. */}
            <button
              type="button"
              onClick={() => navigate(`/visit/${home.id}`)}
              className={`flex w-full items-center gap-3 rounded-card border bg-surface px-4 py-3 text-left ${
                home.due_state === 'overdue' ? 'border-attention' : 'border-border hover:border-primary'
              }`}
            >
              <span className="min-w-0 flex-1">
                <span className="flex flex-wrap items-center justify-between gap-x-2">
                  <span className="break-words font-semibold">{babyName(home)}</span>
                  <StatusPill status={home.due_state} />
                </span>
                {/* The mother's name helps her pick the right house. */}
                <span className="block break-words text-small text-muted">
                  {t('home.mother', { name: home.mother_name })}
                </span>
                <span className="block text-small">
                  {t('home.visitDay', { day: home.next_visit_day })} · {formatDate(home.next_visit_due)}
                </span>
              </span>
              <ChevronRight aria-hidden="true" size={24} className="shrink-0 text-primary" />
            </button>
          </li>
        ))}
      </ul>
      {/* Stays at the bottom of the screen, so it is always in reach. */}
      <div className="sticky bottom-[var(--tabbar,0px)] -mx-4 mt-4 border-t border-border bg-bg px-4 py-3">
        <Button onClick={() => navigate('/register')}>
          <Plus aria-hidden="true" size={22} />
          {t('home.addBaby')}
        </Button>
      </div>
    </main>
  );
}
