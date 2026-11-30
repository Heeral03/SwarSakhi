import { ChevronRight } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import AddNote, { type NoteKind } from '../components/AddNote';
import Avatar from '../components/Avatar';
import BackPill from '../components/BackPill';
import Button from '../components/Button';
import Choices from '../components/Choices';
import DetailList from '../components/DetailList';
import SavedBanner from '../components/SavedBanner';
import StatusPill from '../components/StatusPill';
import { api } from '../lib/api';
import { formatDate } from '../lib/format';
import { t } from '../lib/i18n';
import { babyName, babyWord, todayIso, womanName, womanVillage } from '../lib/register';
import type { CareEntry, DeliveryPlace, MotherDetail, MotherEntryKind } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const card = 'break-words rounded-card border border-border bg-surface p-3 shadow-card';
const entryTitle = (entry: CareEntry) => t(entry.kind === 'pnc' ? 'entry.pnc' : 'entry.anc');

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
    <section aria-label={t('mother.delivery')} className="space-y-3 rounded-card border-2 border-primary bg-surface p-3 shadow-card">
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

interface Moment {
  key: string;
  date: string;
  title: string;
  text?: string;
  /** A saved home visit: the whole row opens it. */
  visitId?: number;
}

/** Everything recorded about her, newest first. */
function history(mother: MotherDetail): Moment[] {
  const pregnancies = mother.pregnancies.flatMap((p) => [
    { key: `p${p.id}`, date: p.registered_on, title: t('mother.registered') },
    ...(p.delivery_date
      ? [{ key: `d${p.id}`, date: p.delivery_date, title: t('saved.delivery'), text: t(`place.${p.delivery_place!}`) }]
      : []),
  ]);
  return [
    ...mother.entries.map((e) => ({ key: `e${e.id}`, date: e.entry_date, title: entryTitle(e), text: e.note })),
    ...mother.visits.map((v) => ({
      key: `v${v.visit_id}`, date: v.saved_on, title: t('entry.hbnc', { day: v.visit_day }), visitId: v.visit_id,
      text: babyName({ ...v, mother_name: mother.name, mother_display_name: womanName(mother) }),
    })),
    ...pregnancies,
  ].sort((a, b) => b.date.localeCompare(a.date));
}

function Record({ mother, reload }: { mother: MotherDetail; reload: () => void }) {
  const navigate = useNavigate();
  const open = mother.pregnancies.find((p) => !p.delivery_date);
  const delivered = mother.pregnancies.find((p) => p.delivery_date);
  const latest = open ?? mother.pregnancies[0];
  const save = (kind: MotherEntryKind) => (entry: { entry_date: string; value: string; note: string }) =>
    api.addMotherEntry(mother.id, { kind, ...entry });

  const kinds: NoteKind[] = open
    ? [
        { id: 'anc', title: t('entry.anc'), save: save('anc') },
        {
          id: 'delivery', title: t('mother.delivery'),
          form: (done, cancel) => <DeliveryForm motherId={mother.id} onDone={done} onCancel={cancel} />,
        },
      ]
    : delivered || mother.babies.length > 0
      ? [{ id: 'pnc', title: t('entry.pnc'), save: save('pnc') }]
      : [];
  const moments = history(mother);

  return (
    <div className="lg:grid lg:grid-cols-2 lg:items-start lg:gap-6">
      <div>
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

      <DetailList
        title={t('saved.details')}
        rows={[
          [t('mother.name'), womanName(mother)],
          [t('register.village'), womanVillage(mother)],
          [t('register.note'), mother.note],
          [t('mother.eddLabel'), latest?.edd ? formatDate(latest.edd) : ''],
          ...(delivered?.delivery_date
            ? [[t('saved.delivery'), `${formatDate(delivered.delivery_date)} · ${t(`place.${delivered.delivery_place!}`)}`] as [string, string]]
            : []),
        ]}
      />

      {mother.babies.length > 0 && (
        <section className="mt-5">
          <h2>{t('mother.babies')}</h2>
          <ul aria-label={t('mother.babies')} className="mt-2 space-y-2">
            {mother.babies.map((baby) => (
              <li key={baby.id}>
                <button type="button" onClick={() => navigate(`/baby/${baby.id}`)} className={`flex min-h-[56px] w-full items-center gap-3 text-left hover:border-primary ${card}`}>
                  <span className="min-w-0 flex-1">
                    <span className="block break-words font-bold">
                      {babyWord(baby)}
                      {baby.twin_order ? ` · ${t(baby.twin_order === 1 ? 'twin.first' : 'twin.second')}` : ''}
                    </span>
                    {baby.birth_date && (
                      <span className="block text-small text-muted">{t('baby.born', { date: formatDate(baby.birth_date) })}</span>
                    )}
                  </span>
                  <ChevronRight aria-hidden="true" size={22} className="shrink-0 text-primary" />
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      </div>
      <div>
      <section className="mt-5 lg:mt-3">
        <h2>{t('mother.history')}</h2>
        <AddNote kinds={kinds} onSaved={reload} />
        {moments.length === 0 && <p className="mt-2 text-muted">{t('mother.noHistory')}</p>}
        {moments.length > 0 && (
          <ul aria-label={t('mother.history')} className="mt-2 space-y-2">
            {moments.map((moment) => {
              const body = (
                <>
                  <span className="block font-bold">{moment.title}</span>
                  <span className="block text-small text-muted">{formatDate(moment.date)}</span>
                  {moment.text && <span className="block whitespace-pre-wrap">{moment.text}</span>}
                </>
              );
              return (
                <li key={moment.key}>
                  {moment.visitId ? (
                    <button
                      type="button"
                      onClick={() => navigate(`/record/visit/${moment.visitId}`, { state: { backTo: `/mother/${mother.id}` } })}
                      className={`flex w-full items-center gap-3 text-left hover:border-primary ${card}`}
                    >
                      <span className="min-w-0 flex-1">{body}</span>
                      <ChevronRight aria-hidden="true" size={22} className="shrink-0 text-primary" />
                    </button>
                  ) : (
                    <div className={card}>{body}</div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>
      </div>
    </div>
  );
}

/** One woman's record, on one page. */
export default function Mother() {
  const motherId = Number(useParams().motherId);
  const navigate = useNavigate();
  const justSaved = Boolean((useLocation().state as { justSaved?: boolean } | null)?.justSaved);
  const load = useCallback(() => api.mother(motherId), [motherId]);
  const { data, failed, reload } = useLoad(load);
  useEffect(() => window.scrollTo(0, 0), []);

  return (
    <main className="lg:max-w-none">
      <BackPill onClick={() => navigate('/records?show=mothers')} />
      {justSaved && <SavedBanner place={t('cat.mothers')} />}
      {data && (
        <div className="flex items-center gap-3">
          <Avatar name={womanName(data)} large />
          <div className="min-w-0">
            <h1 className="break-words">{womanName(data)}</h1>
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
      {data && <Record mother={data} reload={reload} />}
    </main>
  );
}
