import { Baby, HeartHandshake, Plus } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import Button from '../components/Button';
import CategoryCard from '../components/CategoryCard';
import PageHeader from '../components/PageHeader';
import PersonCard from '../components/PersonCard';
import StatusPill, { type PillStatus } from '../components/StatusPill';
import { api } from '../lib/api';
import { formatDate, formatShortDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyName, babyWord, motherTitle } from '../lib/register';
import type { MotherRow, RecordRow, RecordStatus } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const PILL: Record<RecordStatus, PillStatus> = { pending: 'pending', over_42: 'over42', all_done: 'allDone' };

/** For comparing only. Dictation may add a full stop. */
const plain = (text: string) =>
  text.normalize('NFC').toLowerCase().replace(/\s+/g, ' ').trim().replace(/[\s.।!,?]+$/u, '');

const contains = (names: string[], query: string) => !query || names.some((name) => plain(name).includes(query));

export default function Records() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const showing = params.get('show') === 'babies' ? 'babies' : 'mothers';
  const mothers = useLoad(api.mothers);
  const babies = useLoad(api.records);
  const [query, setQuery] = useState('');
  useEffect(() => window.scrollTo(0, 0), []);

  const wanted = plain(query);
  const source = showing === 'mothers' ? mothers : babies;
  // Newest saved first (ids only grow), so what she just added is at the top.
  const newest = (a: { id: number }, b: { id: number }) => b.id - a.id;
  const shownMothers = mothers.data?.filter((m) => contains([m.name], wanted)).sort(newest) ?? [];
  // The shown name (with a twin number), the given name and the mother's name.
  const shownBabies =
    babies.data?.filter((b) => contains([motherTitle(b), babyName(b), b.baby_name, b.mother_name], wanted)).sort(newest) ?? [];
  const nothingFound = (showing === 'mothers' ? shownMothers : shownBabies).length === 0;

  const motherCard = (mother: MotherRow) => (
    <li key={mother.id}>
      <PersonCard
        name={mother.name}
        chip={<StatusPill status={mother.status} />}
        onClick={() => navigate(`/mother/${mother.id}`)}
      >
        <span className="block break-words text-small text-muted">{mother.village}</span>
        {mother.edd && (
          <span className="block text-small font-semibold text-primary">
            {t('records.edd', { date: formatDate(mother.edd) })}
          </span>
        )}
        {mother.baby_count > 0 && (
          <span className="block text-small">{t('records.babyCount', { count: mother.baby_count })}</span>
        )}
      </PersonCard>
    </li>
  );

  const babyCard = (baby: RecordRow) => (
    <li key={baby.id}>
      <PersonCard
        name={motherTitle(baby)}
        chip={<StatusPill status={PILL[baby.status]} />}
        onClick={() => navigate(`/baby/${baby.id}`)}
      >
        <span className="block break-words text-small text-muted">{babyWord(baby)}</span>
        {baby.birth_date && (
          <span className="block text-small text-muted">
            {t('records.addedBirth', { date: formatShortDate(baby.birth_date), days: baby.age_days })}
          </span>
        )}
        {baby.next_visit_day !== null && baby.next_visit_due && (
          <span className="block text-small font-semibold text-primary">
            {t('records.next', { day: baby.next_visit_day, date: formatDate(baby.next_visit_due) })}
          </span>
        )}
      </PersonCard>
    </li>
  );

  return (
    <main>
      <PageHeader title={t('home.savedTitle')} subtitle={t('records.newestFirst')} />
      <div className="grid grid-cols-2 gap-2">
        <CategoryCard
          icon={HeartHandshake}
          title={t('cat.mothers')}
          hint={t('cat.mothersHint')}
          count={mothers.data?.length ?? null}
          picked={showing === 'mothers'}
          onClick={() => setParams({ show: 'mothers' }, { replace: true })}
        />
        <CategoryCard
          icon={Baby}
          title={t('cat.babies')}
          hint={t('cat.babiesHint')}
          count={babies.data?.length ?? null}
          picked={showing === 'babies'}
          onClick={() => setParams({ show: 'babies' }, { replace: true })}
        />
      </div>
      <Button
        className="mt-3 min-h-[56px]"
        onClick={() => navigate(showing === 'mothers' ? '/mother/new' : '/register', { state: { backTo: `/records?show=${showing}` } })}
      >
        <Plus aria-hidden="true" size={22} />
        {t(showing === 'mothers' ? 'home.addPregnant' : 'home.addBaby')}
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
      {!source.data && !source.failed && <p className="mt-3 text-muted">{t('loading')}</p>}
      {source.failed && (
        <div className="mt-3 space-y-3">
          <p role="alert">{t('records.loadError')}</p>
          <Button variant="secondary" onClick={source.reload}>{t('retry')}</Button>
        </div>
      )}
      {source.data?.length === 0 && (
        <p className="mt-3 text-muted">{t(showing === 'mothers' ? 'records.noMothers' : 'records.none')}</p>
      )}
      {Boolean(source.data?.length) && nothingFound && (
        <p className="mt-3 text-muted">{t(showing === 'mothers' ? 'records.noMotherMatch' : 'records.noMatch')}</p>
      )}
      <ul aria-label={t(showing === 'mothers' ? 'cat.mothers' : 'cat.babies')} className="mt-3 space-y-2">
        {showing === 'mothers' ? shownMothers.map(motherCard) : shownBabies.map(babyCard)}
      </ul>
    </main>
  );
}
