import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import Button from '../components/Button';
import MotherChooser, { askedAbout } from '../components/MotherChooser';
import PageHeader from '../components/PageHeader';
import { api, ApiError } from '../lib/api';
import { useAuth } from '../lib/auth';
import { t, type TranslationKey } from '../lib/i18n';
import { addDays, MAX_NAME, MAX_NOTE, textProblem, todayIso } from '../lib/register';
import type { MotherBrief } from '../lib/types';

const box = 'mt-1 block w-full min-w-0 rounded-card border border-border bg-surface p-3 text-base';
const asSpoken = { autoComplete: 'off', autoCorrect: 'off', spellCheck: false } as const;

interface From {
  backTo?: string;
  /** Set for a new pregnancy of a woman who already has a profile. */
  mother?: { id: number; name: string; village: string };
}

/** Add a pregnant woman. Only her name is needed; the expected date is typed, never worked out. */
export default function MotherNew() {
  const navigate = useNavigate();
  const { state } = useAuth();
  const from = (useLocation().state as From | null) ?? {};
  const known = from.mother;
  const [name, setName] = useState(known?.name ?? '');
  const [village, setVillage] = useState<string | null>(known?.village ?? null);
  const [edd, setEdd] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<TranslationKey | null>(null);
  const [asked, setAsked] = useState<MotherBrief[] | null>(null);
  const [openAlready, setOpenAlready] = useState(false);
  const sending = useRef(false);
  useEffect(() => window.scrollTo(0, 0), []);

  const shownVillage = village ?? (state.status === 'in' ? state.asha.village_or_ward : '');
  const nameProblem = name.trim() ? textProblem(name, MAX_NAME) : { key: 'register.needMother' as const };
  const noteProblem = textProblem(note, MAX_NOTE);
  const ready = !nameProblem && !noteProblem && !textProblem(shownVillage, MAX_NAME);
  const today = todayIso();

  function edited() {
    setProblem(null);
    setAsked(null);
  }

  async function save(choice: { mother_id?: number; new_mother?: boolean } = {}) {
    if (!ready || sending.current) return;
    sending.current = true;
    setBusy(true);
    setProblem(null);
    setAsked(null);
    try {
      const mother = await api.registerPregnancy({
        name, village: shownVillage, note, edd: edd || null,
        ...(known ? { mother_id: known.id } : {}), ...choice,
      });
      navigate(`/mother/${mother.id}`, { replace: true, state: { justSaved: true } });
    } catch (error) {
      const detail = error instanceof ApiError ? error.detail : null;
      const women = askedAbout(detail);
      if (women) setAsked(women);
      else if ((detail as { problem?: string } | null)?.problem === 'already_pregnant') setOpenAlready(true);
      else if (Array.isArray(detail) && (detail[0] as { field?: string })?.field === 'edd') setProblem('mother.eddRange');
      else setProblem('register.failed');
      sending.current = false;
      setBusy(false);
    }
  }

  return (
    <main>
      <PageHeader title={t(known ? 'mother.newPregnancy' : 'mother.new')} backTo={from.backTo ?? '/'} />
      <fieldset disabled={busy} className="min-w-0 space-y-4">
        <div>
          <label htmlFor="name" className="block font-semibold">{t('mother.name')}</label>
          <p className="text-small text-muted">{t(known ? 'mother.fromProfile' : 'register.speak')}</p>
          <input id="name" type="text" value={name} readOnly={Boolean(known)} onChange={(e) => { setName(e.target.value); edited(); }} className={box} {...asSpoken} />
          {nameProblem && <p className="mt-1 text-small text-attention-text">{t(nameProblem.key, 'max' in nameProblem ? { max: nameProblem.max! } : {})}</p>}
        </div>
        {!known && (
          <div>
            <label htmlFor="village" className="block font-semibold">{t('register.village')}</label>
            <p className="text-small text-muted">{t('register.speak')}</p>
            <input id="village" type="text" value={shownVillage} onChange={(e) => { setVillage(e.target.value); edited(); }} className={box} {...asSpoken} />
          </div>
        )}
        <div>
          <label htmlFor="edd" className="block font-semibold">{t('mother.edd')}</label>
          <input id="edd" type="date" min={addDays(today, -60)} max={addDays(today, 300)} value={edd} onChange={(e) => { setEdd(e.target.value); edited(); }} className={`${box} min-h-tap`} />
          <p className="mt-1 text-small text-muted">{t('mother.eddNote')}</p>
        </div>
        <div>
          <label htmlFor="note" className="block font-semibold">{t('register.note')}</label>
          <p className="text-small text-muted">{t('register.speak')} {t('register.noNumbers')}</p>
          <textarea id="note" rows={3} value={note} onChange={(e) => { setNote(e.target.value); edited(); }} className={box} {...asSpoken} />
          {noteProblem && <p className="mt-1 text-small text-attention-text">{t(noteProblem.key, noteProblem.max ? { max: noteProblem.max } : {})}</p>}
        </div>
      </fieldset>
      {asked && (
        <MotherChooser mothers={asked} disabled={busy} onSame={(m) => save({ mother_id: m.id })} onOther={() => save({ new_mother: true })} />
      )}
      {openAlready && known && (
        <div role="alert" className="mt-4 space-y-2 rounded-card bg-attention-bg p-3 text-attention-text">
          <p>{t('mother.alreadyPregnant')}</p>
          <Button variant="secondary" onClick={() => navigate(`/mother/${known.id}`)}>{t('mother.openIt')}</Button>
        </div>
      )}
      {problem && <p role="alert" className="mt-4 rounded-card bg-attention-bg p-3 text-attention-text">{t(problem)}</p>}
      <Button className="mt-4 min-h-[56px]" disabled={!ready || busy} onClick={() => save()}>
        {busy ? t('register.saving') : t('register.save')}
      </Button>
    </main>
  );
}
