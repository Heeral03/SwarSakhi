import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import Button from '../components/Button';
import Collapsible from '../components/Collapsible';
import MotherChooser, { askedAbout } from '../components/MotherChooser';
import PageHeader from '../components/PageHeader';
import { api, ApiError } from '../lib/api';
import { useAuth } from '../lib/auth';
import { t, type TranslationKey } from '../lib/i18n';
import { addDays, ashaVillage, MAX_NAME, MAX_NOTE, textProblem, todayIso } from '../lib/register';
import type { MotherBrief } from '../lib/types';

const box = 'mt-1 block w-full min-w-0 rounded-card border border-border bg-surface p-3 text-base';
const asSpoken = { autoComplete: 'off', autoCorrect: 'off', spellCheck: false } as const;

/** Add a pregnant woman. Only her name is needed; the expected date is typed, never worked out. */
export default function MotherNew() {
  const navigate = useNavigate();
  const { state } = useAuth();
  const from = (useLocation().state as { backTo?: string } | null)?.backTo ?? '/add';
  const [name, setName] = useState('');
  const [nameOther, setNameOther] = useState('');
  const [village, setVillage] = useState<string | null>(null);
  const [edd, setEdd] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<TranslationKey | null>(null);
  const [asked, setAsked] = useState<MotherBrief[] | null>(null);
  const [openAlready, setOpenAlready] = useState<number | null>(null);
  const sending = useRef(false);
  useEffect(() => window.scrollTo(0, 0), []);

  const shownVillage = village ?? (state.status === 'in' ? state.asha.village_or_ward : '');
  // Untouched, the box shows her village in the chosen language; the stored spelling is sent.
  const villageBox = village ?? (state.status === 'in' ? ashaVillage(state.asha) : '');
  const nameProblem = name.trim() ? textProblem(name, MAX_NAME) : { key: 'register.needMother' as const };
  const noteProblem = textProblem(note, MAX_NOTE);
  const otherProblem = textProblem(nameOther, MAX_NAME);
  const ready = !nameProblem && !otherProblem && !noteProblem && !textProblem(shownVillage, MAX_NAME);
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
        name, village: shownVillage, note, edd: edd || null, ...(nameOther.trim() ? { name_other: nameOther } : {}), ...choice,
      });
      navigate(`/mother/${mother.id}`, { replace: true, state: { justSaved: true } });
    } catch (error) {
      const detail = error instanceof ApiError ? error.detail : null;
      const women = askedAbout(detail);
      if (women) setAsked(women);
      else if ((detail as { problem?: string } | null)?.problem === 'already_pregnant') {
        setOpenAlready((detail as { mother_id: number }).mother_id);
      }
      else if (Array.isArray(detail) && (detail[0] as { field?: string })?.field === 'edd') setProblem('mother.eddRange');
      else setProblem('register.failed');
      sending.current = false;
      setBusy(false);
    }
  }

  return (
    <main>
      <PageHeader title={t('mother.new')} backTo={from} />
      <fieldset disabled={busy} className="min-w-0 space-y-4">
        <div>
          <label htmlFor="name" className="block font-semibold">{t('mother.name')}</label>
          <p className="text-small text-muted">{t('register.speak')}</p>
          <input id="name" type="text" value={name} onChange={(e) => { setName(e.target.value); edited(); }} className={box} {...asSpoken} />
          {nameProblem && <p className="mt-1 text-small text-attention-text">{t(nameProblem.key, 'max' in nameProblem ? { max: nameProblem.max! } : {})}</p>}
        </div>
        <div>
          <label htmlFor="nameOther" className="block font-semibold">{t('register.otherScript')}</label>
          <input id="nameOther" type="text" value={nameOther} onChange={(e) => { setNameOther(e.target.value); edited(); }} className={box} {...asSpoken} />
          {otherProblem && <p className="mt-1 text-small text-attention-text">{t(otherProblem.key, otherProblem.max ? { max: otherProblem.max } : {})}</p>}
        </div>
        <div>
          <label htmlFor="edd" className="block font-semibold">{t('mother.edd')}</label>
          <input id="edd" type="date" min={addDays(today, -60)} max={addDays(today, 300)} value={edd} onChange={(e) => { setEdd(e.target.value); edited(); }} className={`${box} min-h-tap`} />
          <p className="mt-1 text-small text-muted">{t('mother.eddNote')}</p>
        </div>
        <Collapsible title={t('register.more')} forceOpen={Boolean(noteProblem || textProblem(shownVillage, MAX_NAME))}>
          <div className="space-y-4 px-2">
            <div>
              <label htmlFor="village" className="block font-semibold">{t('register.village')}</label>
              <p className="text-small text-muted">{t('register.speak')}</p>
              <input id="village" type="text" value={villageBox} onChange={(e) => { setVillage(e.target.value); edited(); }} className={box} {...asSpoken} />
            </div>
        <div>
          <label htmlFor="note" className="block font-semibold">{t('register.note')}</label>
          <p className="text-small text-muted">{t('register.speak')} {t('register.noNumbers')}</p>
          <textarea id="note" rows={3} value={note} onChange={(e) => { setNote(e.target.value); edited(); }} className={box} {...asSpoken} />
          {noteProblem && <p className="mt-1 text-small text-attention-text">{t(noteProblem.key, noteProblem.max ? { max: noteProblem.max } : {})}</p>}
        </div>
          </div>
        </Collapsible>
      </fieldset>
      {asked && (
        <MotherChooser mothers={asked} disabled={busy} onSame={(m) => save({ mother_id: m.id })} onOther={() => save({ new_mother: true })} />
      )}
      {openAlready !== null && (
        <div role="alert" className="mt-4 space-y-2 rounded-card bg-attention-bg p-3 text-attention-text">
          <p>{t('mother.alreadyPregnant')}</p>
          <Button variant="secondary" onClick={() => navigate(`/mother/${openAlready}`)}>{t('mother.openIt')}</Button>
        </div>
      )}
      {problem && <p role="alert" className="mt-4 rounded-card bg-attention-bg p-3 text-attention-text">{t(problem)}</p>}
      <Button className="mt-4 min-h-[56px]" disabled={!ready || busy} onClick={() => save()}>
        {busy ? t('register.saving') : t('register.save')}
      </Button>
    </main>
  );
}
