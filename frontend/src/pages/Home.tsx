import { Baby, HeartHandshake, UserPlus, type LucideIcon } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import Button from '../components/Button';
import CategoryCard from '../components/CategoryCard';
import Collapsible from '../components/Collapsible';
import PersonCard from '../components/PersonCard';
import StatusPill from '../components/StatusPill';
import { api } from '../lib/api';
import { formatDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyWord, motherTitle, todayIso } from '../lib/register';
import type { HouseholdSummary } from '../lib/types';
import { useLoad } from '../lib/useLoad';

function AddButton({ icon: Icon, label, onClick }: { icon: LucideIcon; label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex min-h-[56px] min-w-0 items-center justify-center gap-2 rounded-card border border-primary/30 bg-surface px-2 py-1 text-center text-[16px] font-bold leading-normal text-primary shadow-card hover:border-primary"
    >
      <Icon aria-hidden="true" size={22} className="shrink-0 max-[359px]:hidden" />
      {label}
    </button>
  );
}

export default function Home() {
  const navigate = useNavigate();
  // The API already sends overdue first, then due today, then later.
  const { data, failed, reload } = useLoad(api.households);
  const mothers = useLoad(api.mothers);
  const records = useLoad(api.records);
  const now = data?.filter((visit) => visit.due_state !== 'later') ?? [];
  const later = data?.filter((visit) => visit.due_state === 'later') ?? [];

  const list = (label: string, visits: HouseholdSummary[]) => (
    <ul aria-label={label} className="space-y-2">
      {visits.map((visit) => (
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
  );

  return (
    <main>
      <p className="text-small text-muted">{formatDate(todayIso())}</p>
      <h1 className="break-words">{t('home.title')}</h1>

      <div className="mt-3 grid grid-cols-2 gap-2">
        <CategoryCard
          icon={HeartHandshake}
          title={t('cat.mothers')}
          hint={t('cat.mothersHint')}
          count={mothers.data?.length ?? null}
          onClick={() => navigate('/records?show=mothers')}
        />
        <CategoryCard
          icon={Baby}
          title={t('cat.babies')}
          hint={t('cat.babiesHint')}
          count={records.data?.length ?? null}
          onClick={() => navigate('/records?show=babies')}
        />
      </div>
      <div className="mt-2 grid grid-cols-2 gap-2">
        <AddButton icon={UserPlus} label={t('home.addPregnant')} onClick={() => navigate('/mother/new')} />
        <AddButton icon={Baby} label={t('home.addBaby')} onClick={() => navigate('/register')} />
      </div>

      <section className="mt-5">
        <h2 className="mb-2">{t('home.dueNow')}</h2>
        {!data && !failed && <p className="text-muted">{t('loading')}</p>}
        {failed && (
          <div className="space-y-3">
            <p role="alert">{t('home.error')}</p>
            <Button onClick={reload}>{t('retry')}</Button>
          </div>
        )}
        {data?.length === 0 && <p className="text-muted">{t('home.empty')}</p>}
        {Boolean(data?.length) && now.length === 0 && <p className="text-muted">{t('home.nothingNow')}</p>}
        {now.length > 0 && list(t('home.dueNow'), now)}
        {later.length > 0 && (
          <div className="mt-3">
            <Collapsible title={t('home.dueLater', { count: later.length })}>
              {list(t('home.dueLater', { count: later.length }), later)}
            </Collapsible>
          </div>
        )}
      </section>
    </main>
  );
}
