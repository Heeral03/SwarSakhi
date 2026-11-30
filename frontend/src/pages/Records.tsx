import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import Button from '../components/Button';
import Choices from '../components/Choices';
import PageHeader from '../components/PageHeader';
import PersonCard from '../components/PersonCard';
import StatusPill, { type PillStatus } from '../components/StatusPill';
import { api } from '../lib/api';
import { formatDate, formatShortDate } from '../lib/format';
import { t, type TranslationKey } from '../lib/i18n';
import { babyGiven, babyName, babyWord, motherTitle, womanName, womanVillage } from '../lib/register';
import type { MotherRow, RecordRow, RecordStatus } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const PILL: Record<RecordStatus, PillStatus> = { pending: 'pending', over_42: 'over42', all_done: 'allDone' };

/** For comparing only. Dictation may add a full stop. */
const plain = (text: string) =>
  text.normalize('NFC').toLowerCase().replace(/\s+/g, ' ').trim().replace(/[\s.।!,?]+$/u, '');

const contains = (names: string[], query: string) => !query || names.some((name) => plain(name).includes(query));

const visitText = (day: number | null | undefined, date: string | null | undefined, none: TranslationKey) =>
  // A no-break space, so a line never ends between the day number and its month.
  day && date ? t('records.dayDate', { day, date: formatShortDate(date).replace(' ', '\u00a0') }) : t(none);

/** Everyone she has saved: mothers or babies. Tap a name to see the record. */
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
  const shownMothers = mothers.data?.filter((m) => contains([womanName(m), m.name], wanted)).sort(newest) ?? [];
  // The shown name (with a twin number), the given name and the mother's name.
  const shownBabies =
    babies.data?.filter((b) => contains([motherTitle(b), babyName(b), babyGiven(b), b.baby_name, b.mother_name], wanted)).sort(newest) ?? [];
  const nothingFound = (showing === 'mothers' ? shownMothers : shownBabies).length === 0;
  const counted = (label: string, count?: number) => (count === undefined ? label : `${label} (${count})`);

  const motherCard = (mother: MotherRow) => (
    <li key={mother.id}>
      <PersonCard name={womanName(mother)} chip={<StatusPill status={mother.status} />} onClick={() => navigate(`/mother/${mother.id}`)}>
        <span className="block break-words text-small text-muted">{womanVillage(mother)}</span>
        {mother.edd && (
          <span className="block text-small font-semibold text-primary">{t('records.edd', { date: formatDate(mother.edd) })}</span>
        )}
      </PersonCard>
    </li>
  );

  const babyCard = (baby: RecordRow) => (
    <li key={baby.id}>
      <PersonCard name={motherTitle(baby)} chip={<StatusPill status={PILL[baby.status]} />} onClick={() => navigate(`/baby/${baby.id}`)}>
        <span className="block break-words text-small text-muted">{babyWord(baby)}</span>
        <span className="block text-small font-semibold text-primary">
          {t('records.lastNext', {
            last: visitText(baby.last_visit_day, baby.last_visit_on, 'records.noLast'),
            next: visitText(baby.next_visit_day, baby.next_visit_due, 'records.noNext'),
          })}
        </span>
        {baby.birth_date && (
          <span className="block text-small text-muted">
            {t('records.addedBirth', { date: formatShortDate(baby.birth_date), days: baby.age_days })}
          </span>
        )}
      </PersonCard>
    </li>
  );

  return (
    <main className="lg:max-w-none">
      <PageHeader title={t('menu.records')} backTo="/" />
      <div className="lg:max-w-[560px]">
      <Choices
        options={[
          { value: 'mothers', label: counted(t('cat.mothers'), mothers.data?.length) },
          { value: 'babies', label: counted(t('cat.babies'), babies.data?.length) },
        ]}
        picked={showing}
        onPick={(show) => setParams({ show }, { replace: true })}
      />
      <input
        type="search"
        aria-label={t('records.search')}
        placeholder={t('records.search')}
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        className="mt-3 block min-h-tap w-full min-w-0 rounded-card border border-border bg-surface p-3 text-base placeholder:text-muted"
      />
      </div>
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
      <ul aria-label={t(showing === 'mothers' ? 'cat.mothers' : 'cat.babies')} className="mt-3 space-y-3 lg:grid lg:grid-cols-3 lg:gap-4 lg:space-y-0">
        {showing === 'mothers' ? shownMothers.map(motherCard) : shownBabies.map(babyCard)}
      </ul>
    </main>
  );
}
