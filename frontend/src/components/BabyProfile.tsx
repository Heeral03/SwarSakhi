import { ChevronRight } from 'lucide-react';
import { useCallback } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { api } from '../lib/api';
import { formatDate, formatShortDate } from '../lib/format';
import { t, type TranslationKey } from '../lib/i18n';
import { babyGiven, babyName, motherName, villageName } from '../lib/register';
import type { BabyDetail, BabyEntryKind, CareEntry } from '../lib/types';
import { useLoad } from '../lib/useLoad';
import AddNote, { type NoteKind } from './AddNote';
import Avatar from './Avatar';
import BackPill from './BackPill';
import Button from './Button';
import DetailList from './DetailList';
import PdfButton from './PdfButton';
import StatusPill from './StatusPill';
import VisitSchedule from './VisitSchedule';

const card = 'break-words rounded-card border border-border bg-surface p-3 shadow-card';
const KIND_NAMES: Record<BabyEntryKind, TranslationKey> = {
  hbyc: 'note.hbyc', weight: 'note.weight', immunisation: 'note.vaccine',
};

/** The saved home visits. The whole row opens one. */
function SavedVisits({ babyId }: { babyId: number }) {
  const navigate = useNavigate();
  const load = useCallback(() => api.babyVisits(babyId), [babyId]);
  const { data, failed, reload } = useLoad(load);
  return (
    <section className="mt-5">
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
          {data!.map((visit) => (
            <li key={visit.visit_id}>
              <button
                type="button"
                onClick={() => navigate(`/record/visit/${visit.visit_id}`, { state: { backTo: `/baby/${babyId}` } })}
                className={`flex min-h-[56px] w-full items-center justify-between gap-2 text-left font-bold hover:border-primary ${card}`}
              >
                {t('profile.visitRow', { day: visit.visit_day, date: formatShortDate(visit.saved_on) })}
                <ChevronRight aria-hidden="true" size={22} className="shrink-0 text-primary" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

/** HBYC visits, weights and vaccines in one list, with one button to write another. */
function Notes({ babyId }: { babyId: number }) {
  const load = useCallback(() => api.babyEntries(babyId), [babyId]);
  const { data, failed, reload } = useLoad(load);
  const save = (kind: BabyEntryKind) => (entry: { entry_date: string; value: string; note: string }) =>
    api.addBabyEntry(babyId, { kind, ...entry });
  const kinds: NoteKind[] = [
    { id: 'hbyc', title: t('note.hbyc'), save: save('hbyc') },
    { id: 'weight', title: t('note.weight'), valueLabel: t('entry.weight'), decimal: true, save: save('weight') },
    { id: 'immunisation', title: t('note.vaccine'), valueLabel: t('entry.vaccine'), save: save('immunisation') },
  ];
  const shown = (entry: CareEntry) => (entry.value && entry.kind === 'weight' ? `${entry.value} kg` : entry.value);

  return (
    <section className="mt-5">
      <h2>{t('note.babyTitle')}</h2>
      <p className="text-small text-muted">{t('entry.recordOnly')}</p>
      {failed && (
        <div className="mt-2 space-y-3">
          <p role="alert">{t('entry.loadError')}</p>
          <Button variant="secondary" onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {data && !failed && (
        <>
          <AddNote kinds={kinds} onSaved={reload} />
          {data.length === 0 && <p className="mt-2 text-muted">{t('note.none')}</p>}
          {data.length > 0 && (
            <ul aria-label={t('note.babyTitle')} className="mt-2 space-y-2">
              {data.map((entry) => (
                <li key={entry.id} className={card}>
                  <p className="text-small text-muted">
                    {t(KIND_NAMES[entry.kind as BabyEntryKind])} · {formatDate(entry.entry_date)}
                  </p>
                  {shown(entry) && <p className="font-bold">{shown(entry)}</p>}
                  {entry.note && <p className="whitespace-pre-wrap">{entry.note}</p>}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
}

/** One baby, on one page: next visit, saved details, saved visits, and other notes. */
export default function BabyProfile({ baby }: { baby: BabyDetail }) {
  const navigate = useNavigate();
  // Opened from the recap screen, "back" returns to it.
  const from = (useLocation().state as { backTo?: string } | null)?.backTo;
  const next = baby.visits.find((visit) => visit.state !== 'done');
  const due = next?.state === 'due_today' || next?.state === 'overdue';
  const lastDay = baby.visits.at(-1)?.visit_day;
  const past = baby.hbnc_closed || (next !== undefined && lastDay !== undefined && baby.age_days > lastDay);

  return (
    <>
      <BackPill onClick={() => navigate(from ?? '/records?show=babies')} />
      <div className="flex items-center gap-3">
        <Avatar name={motherName(baby)} large />
        <h1 className="min-w-0 break-words">{babyName(baby)}</h1>
      </div>

      <div className="lg:grid lg:grid-cols-2 lg:items-start lg:gap-6">
      <div>
      <div className="mt-3 rounded-card bg-soft p-4">
        {past && <p className="mb-1"><StatusPill status="over42" /></p>}
        {next ? (
          <>
            <p className="font-semibold text-primary">{t('saved.nextVisit')}</p>
            <p data-testid="next-date" className="text-[32px] font-bold leading-normal text-primary">{formatDate(next.due_date)}</p>
            <p className="flex flex-wrap items-center gap-2">
              {t('home.visitDay', { day: next.visit_day })}
              {next.state === 'overdue' && <StatusPill status="overdue" />}
              {next.state === 'due_today' && <StatusPill status="due" />}
            </p>
            {/* Visits are spoken from one place only. */}
            <p className="text-small text-muted">{t(due ? 'profile.inToday' : 'profile.notYet')}</p>
          </>
        ) : (
          !baby.hbnc_closed && <p><StatusPill status="allDone" /></p>
        )}
        {baby.hbnc_closed && <p className="text-muted">{t('register.over42')}</p>}
      </div>

      {baby.visits.length > 0 && (
        <section className="mt-5">
          <h2>{t('baby.visits')}</h2>
          <VisitSchedule visits={baby.visits} />
        </section>
      )}

      </div>
      <div>
      <DetailList
        title={t('saved.details')}
        rows={[
          [t('saved.motherName'), motherName(baby)],
          [t('saved.babyName'), baby.baby_name && (baby.twin_order ? babyName(baby) : babyGiven(baby))],
          [t('saved.sex'), t(`sex.${baby.baby_sex}`)],
          [t('register.birthDate'), formatDate(baby.birth_date)],
          [t('register.place'), t(`place.${baby.delivery_place}`)],
          [t('register.village'), villageName(baby)],
          [t('register.note'), baby.family_note],
        ]}
      />
      {baby.mother_id && (
        <button
          type="button"
          onClick={() => navigate(`/mother/${baby.mother_id}`)}
          className={`mt-2 flex min-h-[56px] w-full items-center justify-between gap-2 text-left font-bold text-primary hover:border-primary ${card}`}
        >
          {t('baby.openMother')}
          <ChevronRight aria-hidden="true" size={22} className="shrink-0" />
        </button>
      )}

      <SavedVisits babyId={baby.id} />
      <div className="mt-3">
        <PdfButton householdId={baby.id} />
      </div>
      <Notes babyId={baby.id} />
      </div>
      </div>
    </>
  );
}
