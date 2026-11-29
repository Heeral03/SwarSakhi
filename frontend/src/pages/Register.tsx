import { CircleAlert } from 'lucide-react';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import Button from '../components/Button';
import Choices from '../components/Choices';
import Collapsible from '../components/Collapsible';
import MotherChooser, { askedAbout } from '../components/MotherChooser';
import PageHeader from '../components/PageHeader';
import { api, ApiError } from '../lib/api';
import { useAuth } from '../lib/auth';
import { useDraft } from '../lib/draft';
import { t, type TranslationKey } from '../lib/i18n';
import {
  addDays, ageInDays, ashaVillage, EMPTY_REGISTRATION, formProblems, HBNC_LAST_DAY, MAX_AGE_DAYS, todayIso,
  type FormField, type Problem, type RegisterForm,
} from '../lib/register';
import type { MotherBrief } from '../lib/types';

const inputClass = 'mt-1 block w-full min-w-0 rounded-card border border-border bg-surface p-3 text-base';

/** For a text box: Wispr types into it, and the phone must not "correct" a name. */
const asSpoken = { autoComplete: 'off', autoCorrect: 'off', spellCheck: false } as const;

// The server's refusals, shown at the same fields as the screen's own checks.
const SERVER_FIELDS: Record<string, FormField> = {
  mother_name: 'motherName', baby_name: 'babyName', mother_name_other: 'motherNameOther',
  baby_name_other: 'babyNameOther', birth_date: 'birthDate', village: 'village', family_note: 'note',
  twin_order: 'twinOrder',
};
const SERVER_PROBLEMS: Record<string, TranslationKey> = {
  in_future: 'register.future', too_old: 'register.tooOld', has_long_number: 'register.longNumber',
  required: 'register.needMother', taken: 'register.twinTaken', twin_same_name: 'register.twinSameName',
};

function Reason({ id, problem }: { id: string; problem?: Problem }) {
  if (!problem) return null;
  return (
    <p id={id} className="mt-1 text-small text-attention-text">
      {t(problem.key, problem.max ? { max: problem.max } : {})}
    </p>
  );
}

export default function Register() {
  const navigate = useNavigate();
  const from = (useLocation().state as { backTo?: string } | null)?.backTo ?? '/add';
  const { state } = useAuth();
  const { registration: form, setRegistration } = useDraft();
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);
  const [duplicate, setDuplicate] = useState<number | null>(null);
  const [refused, setRefused] = useState<Partial<Record<FormField, Problem>>>({});
  const sending = useRef(false);
  const [asked, setAsked] = useState<MotherBrief[] | null>(null);
  useEffect(() => window.scrollTo(0, 0), []);

  const today = todayIso();
  const village = form.village ?? (state.status === 'in' ? state.asha.village_or_ward : '');
  // Untouched, the box shows her village in the chosen language; the stored spelling is sent.
  const villageBox = form.village ?? (state.status === 'in' ? ashaVillage(state.asha) : '');
  const problems = { ...refused, ...formProblems(form, today) };
  const ready = Object.keys(problems).length === 0;
  const age = ageInDays(form.birthDate, today);
  const needsMore =
    form.twin || duplicate !== null
    || (['babyName', 'babyNameOther', 'twinOrder', 'village', 'note'] as const).some((key) => problems[key]);

  function change(update: Partial<RegisterForm>) {
    setRegistration({ ...form, ...update });
    setFailed(false);
    setDuplicate(null);
    setRefused({});
    setAsked(null);
  }

  /** `choice` answers "is it the same woman?". */
  async function save(choice: { mother_id?: number; new_mother?: boolean } = {}) {
    if (!ready || sending.current) return;
    sending.current = true;
    setSaving(true);
    setFailed(false);
    setAsked(null);
    try {
      const baby = await api.register({
        mother_name: form.motherName, baby_name: form.babyName,
        // Sent only when typed.
        ...(!form.motherId && form.motherNameOther.trim() ? { mother_name_other: form.motherNameOther } : {}),
        ...(form.babyName.trim() && form.babyNameOther.trim() ? { baby_name_other: form.babyNameOther } : {}),
        baby_sex: form.sex ?? 'not_told',
        birth_date: form.birthDate, delivery_place: form.place!, village, family_note: form.note,
        twin: form.twin, twin_order: form.twin ? form.twinOrder : null,
        ...choice,
      });
      setRegistration(EMPTY_REGISTRATION);
      // Replaced, so "back" does not return to the form.
      navigate(`/baby/${baby.id}`, { replace: true, state: { justSaved: true } });
    } catch (error) {
      explain(error);
      sending.current = false;
      setSaving(false);
    }
  }

  function explain(error: unknown) {
    const detail = error instanceof ApiError ? error.detail : null;
    const women = askedAbout(detail);
    if (women) return setAsked(women);
    if (error instanceof ApiError && error.status === 409) {
      const { household_id } = (detail ?? {}) as { household_id?: number };
      if (household_id !== undefined) return setDuplicate(household_id);
    }
    const found: Partial<Record<FormField, Problem>> = {};
    if (error instanceof ApiError && error.status === 422 && Array.isArray(detail)) {
      for (const item of detail as { field?: string; problem?: string }[]) {
        const field = SERVER_FIELDS[item.field ?? ''];
        const key = SERVER_PROBLEMS[item.problem ?? ''];
        if (field && key) found[field] = { key };
      }
    }
    if (Object.keys(found).length) setRefused(found);
    else setFailed(true);
  }

  /** A labelled text box with the "speak" hint, and the reason under it if it blocks Save. */
  function textBox(
    field: 'motherName' | 'babyName' | 'motherNameOther' | 'babyNameOther' | 'village' | 'note', label: TranslationKey,
    value: string,
    onValue: (next: string) => void, extra?: ReactNode,
  ) {
    const problem = problems[field];
    const described = [`${field}-hint`, problem ? `${field}-reason` : ''].join(' ').trim();
    const shared = {
      id: field, value, readOnly: saving, className: inputClass, 'aria-describedby': described, ...asSpoken,
    };
    return (
      <div>
        <label htmlFor={field} className="block font-semibold">{t(label)}</label>
        <p id={`${field}-hint`} className="text-small text-muted">
          {t('register.speak')}
          {extra}
        </p>
        {field === 'note' ? (
          <textarea rows={3} {...shared} onChange={(e) => onValue(e.target.value)} />
        ) : (
          <input type="text" {...shared} onChange={(e) => onValue(e.target.value)} />
        )}
        <Reason id={`${field}-reason`} problem={problem} />
      </div>
    );
  }

  return (
    <main>
      <PageHeader title={t('register.title')} backTo={from} />
      <fieldset disabled={saving} className="min-w-0 space-y-4">
        {textBox('motherName', 'register.mother', form.motherName, (motherName) => change({ motherName }))}
        {/* A known woman already has her spellings. */}
        {!form.motherId && textBox('motherNameOther', 'register.otherScript', form.motherNameOther,
          (motherNameOther) => change({ motherNameOther }))}
        <div>
          <label htmlFor="birthDate" className="block font-semibold">{t('register.birthDate')}</label>
          <input
            id="birthDate"
            type="date"
            min={addDays(today, -MAX_AGE_DAYS)}
            max={today}
            value={form.birthDate}
            onChange={(e) => change({ birthDate: e.target.value })}
            className={`${inputClass} min-h-tap`}
          />
          {age !== null && age >= 0 && <p className="mt-1">{t('register.age', { days: age })}</p>}
          {age !== null && age > HBNC_LAST_DAY && age <= MAX_AGE_DAYS && (
            <p className="mt-1 rounded-card border border-attention bg-attention-bg p-2 text-attention-text">
              {t('register.over42')}
            </p>
          )}
          <Reason id="birthDate-reason" problem={problems.birthDate} />
        </div>
        <div role="group" aria-labelledby="place-label">
          <p id="place-label" className="font-semibold">{t('register.place')}</p>
          <Choices
            options={(['home', 'institution'] as const).map((v) => ({ value: v, label: t(`place.${v}`) }))}
            picked={form.place}
            onPick={(place) => change({ place })}
          />
          <Reason id="place-reason" problem={problems.place} />
        </div>
        {/* The rest is optional. It opens by itself when something in it needs her. */}
        <Collapsible title={t('register.more')} forceOpen={needsMore}>
          <div className="space-y-4 px-2">
        {textBox('babyName', 'register.babyName', form.babyName, (babyName) => change({ babyName }))}
        {form.babyName.trim() && textBox('babyNameOther', 'register.babyOtherScript', form.babyNameOther,
          (babyNameOther) => change({ babyNameOther }))}
        <div role="group" aria-labelledby="sex-label">
          <p id="sex-label" className="font-semibold">{t('register.sex')}</p>
          <Choices
            options={(['girl', 'boy', 'not_told'] as const).map((v) => ({ value: v, label: t(`sex.${v}`) }))}
            picked={form.sex}
            onPick={(sex) => change({ sex })}
          />
        </div>
        <div>
          {/* The whole row is the tap target. */}
          <label className="flex min-h-[56px] cursor-pointer items-center gap-3 rounded-card border border-border bg-surface px-4 font-semibold">
            <input
              type="checkbox"
              checked={form.twin}
              onChange={(e) => change({ twin: e.target.checked, twinOrder: null })}
              className="h-6 w-6 shrink-0 accent-primary"
            />
            {t('register.twin')}
          </label>
          {form.twin && (
            <div role="group" aria-labelledby="twin-label" className="mt-2">
              <p id="twin-label" className="font-semibold">{t('register.whichTwin')}</p>
              <Choices
                options={[{ value: '1', label: t('twin.first') }, { value: '2', label: t('twin.second') }]}
                picked={form.twinOrder ? (String(form.twinOrder) as '1' | '2') : null}
                onPick={(order) => change({ twinOrder: order === '1' ? 1 : 2 })}
              />
              <Reason id="twinOrder-reason" problem={problems.twinOrder} />
            </div>
          )}
        </div>
        {textBox('village', 'register.village', villageBox, (next) => change({ village: next }))}
        {textBox('note', 'register.note', form.note, (note) => change({ note }),
          <span className="block">{t('register.noNumbers')}</span>)}
          </div>
        </Collapsible>
      </fieldset>
      {duplicate !== null && (
        <div role="alert" className="mt-4 space-y-2 rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
          <p className="flex gap-2">
            <CircleAlert aria-hidden="true" size={24} className="mt-1 shrink-0" />
            <span>{t('register.duplicate')}</span>
          </p>
          {!form.twin && <p>{t('register.twinHint')}</p>}
          <Button variant="secondary" onClick={() => navigate(`/baby/${duplicate}`)}>{t('register.openIt')}</Button>
        </div>
      )}
      {asked && (
        <MotherChooser mothers={asked} disabled={saving} onSame={(m) => save({ mother_id: m.id })} onOther={() => save({ new_mother: true })} />
      )}
      {failed && (
        <p role="alert" className="mt-4 rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
          {t('register.failed')}
        </p>
      )}
      <Button className="mt-4 min-h-[56px]" disabled={!ready || saving} onClick={() => save()}>
        {saving ? t('register.saving') : t('register.save')}
      </Button>
    </main>
  );
}
