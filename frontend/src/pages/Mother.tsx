import { Baby, ChevronRight, Plus } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import Avatar from '../components/Avatar';
import BackPill from '../components/BackPill';
import DetailList from '../components/DetailList';
import SavedBanner from '../components/SavedBanner';
import Button from '../components/Button';
import Choices from '../components/Choices';
import EntryForm from '../components/EntryForm';
import SectionTabs from '../components/SectionTabs';
import StatusPill from '../components/StatusPill';
import { api } from '../lib/api';
import { formatDate, formatShortDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyName, babyWord, todayIso } from '../lib/register';
import type { CareEntry, DeliveryPlace, MotherDetail, MotherEntryKind, MotherVisit, Pregnancy } from '../lib/types';
import { useLoad } from '../lib/useLoad';

type Part = 'overview' | 'history' | 'timeline';
type Writing = MotherEntryKind | 'delivery' | null;

const entryTitle = (entry: CareEntry) => t(entry.kind === 'pnc' ? 'entry.pnc' : 'entry.anc');
const card = 'rounded-card border border-border bg-surface p-3 shadow-card';
const oldestFirst = (a: CareEntry, b: CareEntry) => a.entry_date.localeCompare(b.entry_date) || a.id - b.id;

function DeliveryForm({ motherId, onDone, onCancel }: { motherId: number; onDone: () => void; onCancel: () => void }) {
  const [date, setDate] = useState('');
  const [place, setPlace] = useState<DeliveryPlace | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const sending = useRef(false);

  async function save() {
    if (!date || !place || sending.current) return;
    sending.current = true;
    setBusy(true);
    setFailed(false);
    try {
      await api.recordDelivery(motherId, date, place);
      onDone();
    } catch {
      setFailed(true);
      sending.current = false;
      setBusy(false);
    }
  }

  return (
    <section aria-label={t('mother.delivery')} className="mt-3 space-y-3 rounded-card border-2 border-primary bg-surface p-3 shadow-card">
      <h2>{t('mother.delivery')}</h2>
      <div>
        <label htmlFor="delivery-date" className="block font-semibold">{t('mother.deliveryDate')}</label>
        <input
          id="delivery-date" type="date" max={todayIso()} value={date}
          onChange={(e) => setDate(e.target.value)}
          className="mt-1 block min-h-tap w-full min-w-0 rounded-card border border-border bg-surface p-3 text-base"
        />
      </div>
      <Choices
        options={(['home', 'institution'] as const).map((v) => ({ value: v, label: t(`place.${v}`) }))}
        picked={place}
        onPick={setPlace}
      />
      {failed && <p role="alert" className="rounded-card bg-attention-bg p-3 text-attention-text">{t('register.failed')}</p>}
      <div className="grid grid-cols-2 gap-2">
        <Button disabled={!date || !place || busy} onClick={save}>{t('register.save')}</Button>
        <Button variant="secondary" disabled={busy} onClick={onCancel}>{t('field.cancel')}</Button>
      </div>
    </section>
  );
}

function Overview({ mother, reload }: { mother: MotherDetail; reload: () => void }) {
  const navigate = useNavigate();
  const [writing, setWriting] = useState<Writing>(null);
  const [justWrote, setJustWrote] = useState(false);
  const open = mother.pregnancies.find((p) => !p.delivery_date);
  const last = mother.pregnancies.find((p) => p.delivery_date);
  const canPnc = Boolean(last) || mother.babies.length > 0;
  const who = { id: mother.id, name: mother.name, village: mother.village };
  const done = () => {
    setWriting(null);
    setJustWrote(true);
    reload();
  };
  const start = (what: Writing) => {
    setJustWrote(false);
    setWriting(what);
  };

  return (
    <>
      {open && (
        <div className="mt-3 rounded-card bg-soft p-4">
          <p className="font-semibold text-primary">{t('mother.eddLabel')}</p>
          {open.edd ? (
            <p data-testid="edd" className="text-[32px] font-bold leading-normal text-primary">{formatDate(open.edd)}</p>
          ) : (
            <p className="text-muted">{t('mother.eddMissing')}</p>
          )}
        </div>
      )}
      {justWrote && <SavedBanner />}

      {writing === 'delivery' && <DeliveryForm motherId={mother.id} onDone={done} onCancel={() => setWriting(null)} />}
      {(writing === 'anc' || writing === 'pnc') && (
        <EntryForm
          key={writing}
          title={t(writing === 'anc' ? 'mother.addAnc' : 'mother.addPnc')}
          onSave={(entry) => api.addMotherEntry(mother.id, { kind: writing, ...entry })}
          onDone={done}
          onCancel={() => setWriting(null)}
        />
      )}
      {writing === null && (
        <div className="mt-3 space-y-2">
          {open ? (
            <>
              <Button className="min-h-[56px]" onClick={() => start('anc')}>
                <Plus aria-hidden="true" size={20} />
                {t('mother.addAnc')}
              </Button>
              <Button variant="secondary" onClick={() => start('delivery')}>{t('mother.delivery')}</Button>
            </>
          ) : (
            canPnc && (
              <Button className="min-h-[56px]" onClick={() => start('pnc')}>
                <Plus aria-hidden="true" size={20} />
                {t('mother.addPnc')}
              </Button>
            )
          )}
        </div>
      )}

      {/* Everything saved about her, on the first screen of her profile. */}
      <DetailList
        title={t('saved.details')}
        rows={[
          [t('mother.name'), mother.name],
          [t('register.village'), mother.village],
          [t('register.note'), mother.note],
          [t('mother.eddLabel'), (open ?? mother.pregnancies[0])?.edd ? formatDate((open ?? mother.pregnancies[0]).edd!) : ''],
          ...(last?.delivery_date
            ? [[t('saved.delivery'), `${formatDate(last.delivery_date)} · ${t(`place.${last.delivery_place!}`)}`] as [string, string]]
            : []),
        ]}
      />

      <h2 className="mt-5">{t('mother.notes')}</h2>
      {mother.entries.length === 0 && <p className="mt-1 text-muted">{t('mother.noNotes')}</p>}
      {mother.entries.length > 0 && (
        <ul aria-label={t('mother.notes')} className="mt-2 space-y-2">
          {mother.entries.map((entry) => (
            <li key={entry.id} className={`break-words ${card}`}>
              <p className="font-bold">{entryTitle(entry)}</p>
              <p className="text-small text-muted">{formatDate(entry.entry_date)}</p>
              {entry.note && <p className="whitespace-pre-wrap">{entry.note}</p>}
            </li>
          ))}
        </ul>
      )}

      <h2 className="mt-5">{t('mother.babies')}</h2>
      {mother.babies.length === 0 && <p className="mt-1 text-muted">{t('mother.noBabies')}</p>}
      {mother.babies.length > 0 && (
        <ul aria-label={t('mother.babies')} className="mt-2 space-y-2">
          {mother.babies.map((baby) => (
            <li key={baby.id}>
              <button type="button" onClick={() => navigate(`/baby/${baby.id}`)} className={`flex w-full items-center gap-3 text-left hover:border-primary ${card}`}>
                <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-soft text-primary">
                  <Baby aria-hidden="true" size={24} />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block break-words font-bold">
                    {babyWord(baby)}
                    {baby.twin_order ? ` · ${t(baby.twin_order === 1 ? 'twin.first' : 'twin.second')}` : ''}
                  </span>
                  {baby.birth_date && (
                    <span className="block text-small text-muted">{t('baby.born', { date: formatDate(baby.birth_date) })}</span>
                  )}
                </span>
                <ChevronRight aria-hidden="true" size={22} className="shrink-0 text-primary/60" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3 space-y-2">
        <Button variant="secondary" onClick={() => navigate('/register', { state: { backTo: `/mother/${mother.id}`, mother: who } })}>
          {t('mother.addBaby')}
        </Button>
        {!open && (
          <Button variant="secondary" onClick={() => navigate('/mother/new', { state: { backTo: `/mother/${mother.id}`, mother: who } })}>
            {t('mother.newPregnancy')}
          </Button>
        )}
      </div>
    </>
  );
}

type Moment = { key: string; date: string; title: string; text?: string; visit?: MotherVisit };

/** ANC, PNC and her babies' home visits in one list, newest first. */
function History({ mother }: { mother: MotherDetail }) {
  const navigate = useNavigate();
  const moments: Moment[] = [
    ...mother.entries.map((e) => ({ key: `e${e.id}`, date: e.entry_date, title: entryTitle(e), text: e.note })),
    ...mother.visits.map((v) => ({
      key: `v${v.visit_id}`, date: v.saved_on, title: t('entry.hbnc', { day: v.visit_day }), visit: v,
      text: babyName({ ...v, mother_name: mother.name }),
    })),
  ].sort((a, b) => b.date.localeCompare(a.date));

  if (!moments.length) return <p className="mt-4 text-muted">{t('mother.noHistory')}</p>;
  return (
    <ul aria-label={t('mother.history')} className="mt-3 space-y-2">
      {moments.map((moment) => (
        <li key={moment.key} className={`break-words ${card}`}>
          <p className="font-bold">{moment.title}</p>
          <p className="text-small text-muted">{formatDate(moment.date)}</p>
          {moment.text && <p className="whitespace-pre-wrap">{moment.text}</p>}
          {moment.visit && (
            <Button
              variant="secondary"
              className="mt-2"
              aria-label={`${t('profile.view')}: ${moment.title} ${formatShortDate(moment.date)}`}
              onClick={() => navigate(`/record/visit/${moment.visit!.visit_id}`, { state: { backTo: `/mother/${mother.id}?tab=history` } })}
            >
              {t('profile.view')}
            </Button>
          )}
        </li>
      ))}
    </ul>
  );
}

function Steps({ label, steps }: { label: string; steps: { key: string; title: string; date?: string; text?: string }[] }) {
  return (
    <ol aria-label={label} className="mt-2 border-l-4 border-soft pl-4">
      {steps.map((step) => (
        <li key={step.key} className="relative break-words pb-4 last:pb-0">
          <span aria-hidden="true" className="absolute -left-[26px] top-2 h-4 w-4 rounded-full border-4 border-primary bg-surface" />
          <p className="font-bold">{step.title}</p>
          {step.date && <p className="text-small text-muted">{formatDate(step.date)}</p>}
          {step.text && <p className="whitespace-pre-wrap">{step.text}</p>}
        </li>
      ))}
    </ol>
  );
}

/** Each pregnancy in order: added, ANC notes, delivery, PNC notes. Only what was recorded. */
function Timeline({ mother }: { mother: MotherDetail }) {
  const stepsFor = (pregnancy: Pregnancy) => {
    const notes = (kind: MotherEntryKind) =>
      mother.entries.filter((e) => e.pregnancy_id === pregnancy.id && e.kind === kind).sort(oldestFirst)
        .map((e) => ({ key: `e${e.id}`, title: entryTitle(e), date: e.entry_date, text: e.note }));
    const outcome = pregnancy.delivery_date
      ? [{
          key: 'delivery',
          title: t('mother.delivered', {
            date: formatDate(pregnancy.delivery_date), place: t(`place.${pregnancy.delivery_place!}`),
          }),
        }]
      : pregnancy.edd
        ? [{ key: 'edd', title: t('mother.eddLabel'), date: pregnancy.edd }]
        : [];
    // By date: a woman may be added after visits she had already made. Same day keeps this order.
    const done = [
      { key: 'added', title: t('mother.registered'), date: pregnancy.registered_on, on: pregnancy.registered_on },
      ...notes('anc').map((step) => ({ ...step, on: step.date })),
      ...(pregnancy.delivery_date ? outcome.map((step) => ({ ...step, on: pregnancy.delivery_date! })) : []),
      ...notes('pnc').map((step) => ({ ...step, on: step.date })),
    ].sort((a, b) => a.on.localeCompare(b.on));
    // The expected date is not something that happened, so it stays at the end.
    return pregnancy.delivery_date ? done : [...done, ...outcome];
  };
  const loose = mother.entries.filter((e) => !e.pregnancy_id).sort(oldestFirst);

  return (
    <>
      {mother.pregnancies.length === 0 && <p className="mt-4 text-muted">{t('mother.noPregnancy')}</p>}
      {mother.pregnancies.map((pregnancy) => (
        <section key={pregnancy.id} className={`mt-3 ${card}`}>
          <StatusPill status={pregnancy.delivery_date ? 'mother' : 'pregnant'} />
          <Steps label={t('mother.timeline')} steps={stepsFor(pregnancy)} />
        </section>
      ))}
      {loose.length > 0 && (
        <section className={`mt-3 ${card}`}>
          <h2>{t('mother.afterDelivery')}</h2>
          <Steps
            label={t('mother.afterDelivery')}
            steps={loose.map((e) => ({ key: `e${e.id}`, title: entryTitle(e), date: e.entry_date, text: e.note }))}
          />
        </section>
      )}
    </>
  );
}

/** One woman's continuous record. */
export default function Mother() {
  const motherId = Number(useParams().motherId);
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const justSaved = Boolean((useLocation().state as { justSaved?: boolean } | null)?.justSaved);
  const asked = params.get('tab');
  const part: Part = asked === 'history' || asked === 'timeline' ? asked : 'overview';
  const load = useCallback(() => api.mother(motherId), [motherId]);
  const { data, failed, reload } = useLoad(load);
  useEffect(() => window.scrollTo(0, 0), []);

  return (
    <main>
      <BackPill onClick={() => navigate('/records?show=mothers')} />
      {justSaved && <SavedBanner place={t('cat.mothers')} />}
      {data && (
        <div className="flex items-center gap-3">
          <Avatar name={data.name} large />
          <div className="min-w-0">
            <h1 className="break-words">{data.name}</h1>
            <p className="break-words text-muted">{data.village}</p>
            <StatusPill status={data.status} />
          </div>
        </div>
      )}
      {!data && !failed && <p className="mt-3 text-muted">{t('loading')}</p>}
      {failed && (
        <div className="mt-3 space-y-3">
          <p role="alert">{t('mother.loadError')}</p>
          <Button variant="secondary" onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data && (
        <>
          <SectionTabs<Part>
            label={t('mother.sections')}
            sections={[
              { id: 'overview', title: t('mother.overview') },
              { id: 'history', title: t('mother.history') },
              { id: 'timeline', title: t('mother.timeline') },
            ]}
            current={part}
            onPick={(tab) => setParams({ tab }, { replace: true })}
          />
          {part === 'overview' && <Overview mother={data} reload={reload} />}
          {part === 'history' && <History mother={data} />}
          {part === 'timeline' && <Timeline mother={data} />}
        </>
      )}
    </main>
  );
}
