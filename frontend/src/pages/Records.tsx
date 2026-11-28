import { ChevronRight, Plus } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Button from '../components/Button';
import PageHeader from '../components/PageHeader';
import StatusPill, { type PillStatus } from '../components/StatusPill';
import { api } from '../lib/api';
import { formatDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyName } from '../lib/register';
import type { RecordRow, RecordStatus } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const PILL: Record<RecordStatus, PillStatus> = { pending: 'pending', over_42: 'over42', all_done: 'allDone' };

/** For comparing only. Dictation may add a full stop. */
const plain = (text: string) =>
  text.normalize('NFC').toLowerCase().replace(/\s+/g, ' ').trim().replace(/[\s.।!,?]+$/u, '');

function matches(baby: RecordRow, query: string): boolean {
  // The shown name (with a twin number), the given name and the mother's name.
  return [babyName(baby), baby.baby_name, baby.mother_name].some((name) => plain(name).includes(query));
}

export default function Records() {
  const navigate = useNavigate();
  const { data, failed, reload } = useLoad(api.records);
  const [query, setQuery] = useState('');
  useEffect(() => window.scrollTo(0, 0), []);

  const wanted = plain(query);
  const shown = data?.filter((baby) => !wanted || matches(baby, wanted)) ?? [];

  return (
    <main>
      <PageHeader title={t('records.title')} />
      <Button className="min-h-[56px]" onClick={() => navigate('/register', { state: { backTo: '/records' } })}>
        <Plus aria-hidden="true" size={22} />
        {t('home.addBaby')}
      </Button>
      <label htmlFor="search" className="mt-3 block font-semibold">{t('records.search')}</label>
      <input
        id="search"
        type="search"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder={t('recap.placeholder')}
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        className="mt-1 block min-h-tap w-full min-w-0 rounded-card border border-border bg-surface p-3 text-base placeholder:text-muted"
      />
      {!data && !failed && <p className="mt-3 text-muted">{t('loading')}</p>}
      {failed && (
        <div className="mt-3 space-y-3">
          <p role="alert">{t('records.loadError')}</p>
          <Button variant="secondary" onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data?.length === 0 && <p className="mt-3 text-muted">{t('records.none')}</p>}
      {Boolean(data?.length) && shown.length === 0 && <p className="mt-3 text-muted">{t('records.noMatch')}</p>}
      <ul className="mt-3 space-y-2">
        {shown.map((baby) => (
          <li key={baby.id}>
            {/* The whole card is the one tap target. Spans only inside a button. */}
            <button
              type="button"
              onClick={() => navigate(`/baby/${baby.id}`)}
              className="flex w-full items-center gap-3 rounded-card border border-border bg-surface px-4 py-3 text-left hover:border-primary"
            >
              <span className="min-w-0 flex-1">
                <span className="flex flex-wrap items-center justify-between gap-x-2">
                  <span className="break-words font-semibold">{babyName(baby)}</span>
                  <StatusPill status={PILL[baby.status]} />
                </span>
                <span className="block break-words text-small text-muted">
                  {t('home.mother', { name: baby.mother_name })} · {t('register.age', { days: baby.age_days })}
                </span>
                {baby.next_visit_day !== null && baby.next_visit_due && (
                  <span className="block text-small">
                    {t('records.next', { day: baby.next_visit_day, date: formatDate(baby.next_visit_due) })}
                  </span>
                )}
              </span>
              <ChevronRight aria-hidden="true" size={24} className="shrink-0 text-primary" />
            </button>
          </li>
        ))}
      </ul>
    </main>
  );
}
