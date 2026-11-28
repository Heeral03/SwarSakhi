import { ArrowLeft, ChevronRight, Mic } from 'lucide-react';
import { useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../lib/api';
import { formatDate, formatShortDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyName } from '../lib/register';
import type { BabyDetail, BabyEntryKind, CareEntry } from '../lib/types';
import { useLoad } from '../lib/useLoad';
import Avatar from './Avatar';
import Button from './Button';
import NoteSection from './NoteSection';
import SectionTabs from './SectionTabs';
import StatusPill from './StatusPill';

type Part = 'overview' | 'visits' | 'growth';

/** The saved HBNC visits, each with the way to its copy blocks. */
function SavedVisits({ babyId }: { babyId: number }) {
  const navigate = useNavigate();
  const load = useCallback(() => api.babyVisits(babyId), [babyId]);
  const { data, failed, reload } = useLoad(load);
  return (
    <section className="mt-4">
      <h2>{t('baby.hbnc')}</h2>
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
              <li key={visit.visit_id} className="rounded-card border border-border bg-surface p-3 shadow-card">
                <p className="font-bold">{label}</p>
                <Button
                  variant="secondary"
                  className="mt-2"
                  aria-label={`${t('profile.view')}: ${label}`}
                  onClick={() => navigate(`/visit/${visit.visit_id}/output`, { state: { backTo: `/baby/${babyId}?tab=visits` } })}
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

/** HBYC notes, or weights and vaccines. Loaded once for the tab, and again after a save. */
function BabyNotes({ babyId, part }: { babyId: number; part: 'visits' | 'growth' }) {
  const load = useCallback(() => api.babyEntries(babyId), [babyId]);
  const { data, failed, reload } = useLoad(load);
  if (failed) {
    return (
      <div className="mt-4 space-y-3">
        <p role="alert">{t('entry.loadError')}</p>
        <Button variant="secondary" onClick={reload}>{t('retry')}</Button>
      </div>
    );
  }
  if (!data) return <p className="mt-4 text-muted">{t('loading')}</p>;

  const of = (kind: BabyEntryKind): CareEntry[] => data.filter((entry) => entry.kind === kind);
  const save = (kind: BabyEntryKind) => (entry: { entry_date: string; value: string; note: string }) =>
    api.addBabyEntry(babyId, { kind, ...entry });

  if (part === 'visits') {
    return (
      <NoteSection
        title={t('baby.hbyc')}
        empty={t('baby.noHbyc')}
        addLabel={t('baby.addHbyc')}
        entries={of('hbyc')}
        onSave={save('hbyc')}
        onSaved={reload}
      />
    );
  }
  return (
    <>
      <p className="mt-3 rounded-card bg-soft px-3 py-2 text-small text-primary">{t('entry.recordOnly')}</p>
      <NoteSection
        title={t('baby.weights')}
        empty={t('baby.noWeights')}
        addLabel={t('baby.addWeight')}
        entries={of('weight')}
        valueLabel={t('entry.weight')}
        decimal
        unit="kg"
        onSave={save('weight')}
        onSaved={reload}
      />
      <NoteSection
        title={t('baby.vaccines')}
        empty={t('baby.noVaccines')}
        addLabel={t('baby.addVaccine')}
        entries={of('immunisation')}
        valueLabel={t('entry.vaccine')}
        onSave={save('immunisation')}
        onSaved={reload}
      />
    </>
  );
}

function NextVisit({ baby }: { baby: BabyDetail }) {
  const next = baby.visits.find((visit) => visit.state !== 'done');
  const due = next?.state === 'due_today' || next?.state === 'overdue';
  const lastDay = baby.visits.at(-1)?.visit_day;
  const past = baby.hbnc_closed || (next !== undefined && lastDay !== undefined && baby.age_days > lastDay);
  return (
    <div className="mt-3 rounded-card bg-soft p-4">
      {past && <p className="mb-1"><StatusPill status="over42" /></p>}
      {next ? (
        <>
          <p className="font-semibold text-primary">{t('saved.nextVisit')}</p>
          <p data-testid="next-date" className="text-[32px] font-bold leading-normal text-primary">
            {formatDate(next.due_date)}
          </p>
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
  );
}

/** One baby, part of the mother's record: overview, HBNC and HBYC visits, weight and vaccines. */
export default function BabyProfile({ baby }: { baby: BabyDetail }) {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const asked = params.get('tab');
  const part: Part = asked === 'visits' || asked === 'growth' ? asked : 'overview';
  const next = baby.visits.find((visit) => visit.state !== 'done');
  const due = next?.state === 'due_today' || next?.state === 'overdue';

  return (
    <>
      <div className="flex items-center gap-3">
        <Avatar name={baby.mother_name} large />
        <h1 className="min-w-0 break-words">{babyName(baby)}</h1>
      </div>
      <div className="mt-3 space-y-2">
        {due && (
          <Button className="min-h-[56px]" onClick={() => navigate(`/visit/${baby.id}`)}>
            <Mic aria-hidden="true" size={20} />
            {t('profile.speak')}
          </Button>
        )}
        <Button variant="secondary" onClick={() => navigate('/records?show=babies')}>
          <ArrowLeft aria-hidden="true" size={20} />
          {t('back')}
        </Button>
      </div>
      <SectionTabs<Part>
        label={t('mother.sections')}
        sections={[
          { id: 'overview', title: t('baby.overview') },
          { id: 'visits', title: t('baby.visitsTab') },
          { id: 'growth', title: t('baby.growthTab') },
        ]}
        current={part}
        onPick={(tab) => setParams({ tab }, { replace: true })}
      />
      {part === 'overview' && (
        <>
          <NextVisit baby={baby} />
          <div className="mt-3 break-words rounded-card border border-border bg-surface p-3 shadow-card">
            <p>{t('home.mother', { name: baby.mother_name })}</p>
            <p>{t('baby.born', { date: formatDate(baby.birth_date) })}</p>
            <p>{t(`sex.${baby.baby_sex}`)} · {t(`place.${baby.delivery_place}`)} · {baby.village}</p>
            {baby.family_note && <p className="mt-1 whitespace-pre-wrap text-small text-muted">{baby.family_note}</p>}
          </div>
          {baby.mother_id && (
            <Button variant="secondary" className="mt-3" onClick={() => navigate(`/mother/${baby.mother_id}`)}>
              {t('baby.openMother')}
              <ChevronRight aria-hidden="true" size={20} />
            </Button>
          )}
        </>
      )}
      {part === 'visits' && (
        <>
          <SavedVisits babyId={baby.id} />
          <BabyNotes babyId={baby.id} part="visits" />
        </>
      )}
      {part === 'growth' && <BabyNotes babyId={baby.id} part="growth" />}
    </>
  );
}
