import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import Button from '../components/Button';
import { api, ApiError } from '../lib/api';
import { getLang, t, type TranslationKey } from '../lib/i18n';
import type { FormQuestion, VisitRecords } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const MAX_TEXT = 200;
const NOT_ASKED = 'not_asked';
const EXTRA_NOTE = 'extra_note';
const box = 'mt-3 block w-full min-w-0 rounded-card border-2 border-border bg-surface p-4 text-base placeholder:text-muted';

const PROBLEMS: Record<string, TranslationKey> = {
  not_a_number: 'q.notNumber', too_long: 'q.tooLong', has_long_number: 'register.longNumber',
};

const CHOICES: Partial<Record<FormQuestion['type'], [string, TranslationKey][]>> = {
  yes_no: [['yes', 'q.yes'], ['no', 'q.no']],
  yes_no_na: [['yes', 'q.yes'], ['no', 'q.no'], ['na', 'q.na']],
};

interface StepProps {
  visitId: number;
  /** Null is the last step: the box for anything else. */
  question: FormQuestion | null;
  note: string;
  onNext: () => void;
  onStop: () => void;
}

/**
 * One question. Nothing is picked or filled in for her: an earlier answer is only written
 * above. What she picks is saved when she moves on, by either button.
 */
function Step({ visitId, question, note, onNext, onStop }: StepProps) {
  const [picked, setPicked] = useState<string | null>(null);
  // The note box starts with her note, so adding to it does not wipe it.
  const [typed, setTyped] = useState(question ? '' : note);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<TranslationKey | null>(null);
  const [oddNumber, setOddNumber] = useState(false);
  const sending = useRef(false);

  /** What to send, or undefined when there is nothing new to save. */
  function change(): string | null | undefined {
    if (!question) return typed.trim() === note ? undefined : typed.trim() || null;
    if (picked === NOT_ASKED) return question.answer === null ? undefined : null;
    const value = picked ?? typed.trim();
    return value && value !== question.answer ? value : undefined;
  }

  /** True when she may move on. */
  async function save(): Promise<'saved' | 'check' | 'failed'> {
    const value = change();
    if (value === undefined) return 'saved';
    try {
      const reply = await api.formAnswer(visitId, question?.key ?? EXTRA_NOTE, value);
      return reply.warnings.length ? 'check' : 'saved';
    } catch (failure) {
      const detail = failure instanceof ApiError && Array.isArray(failure.detail) ? failure.detail[0] : null;
      setError(PROBLEMS[(detail as { problem?: string } | null)?.problem ?? ''] ?? 'q.failed');
      return 'failed';
    }
  }

  async function go(leave: boolean) {
    if (sending.current) return;
    // After a failure, "enough for now" still lets her out.
    if (leave && error) return onStop();
    // The number was saved and flagged; pressing again keeps it.
    if (oddNumber) return leave ? onStop() : onNext();
    sending.current = true;
    setBusy(true);
    setError(null);
    const result = await save();
    sending.current = false;
    setBusy(false);
    if (result === 'failed') return;
    if (result === 'check') return setOddNumber(true);
    if (leave) onStop();
    else onNext();
  }

  const edit = (next: string) => {
    setTyped(next);
    setPicked(null);
    setOddNumber(false);
    setError(null);
  };
  const choice = (value: string, label: TranslationKey) => (
    <button
      key={value}
      type="button"
      aria-pressed={picked === value}
      onClick={() => { setPicked(picked === value ? null : value); setTyped(''); setError(null); }}
      className={`min-h-[64px] w-full rounded-card border-2 px-3 text-heading-md font-bold ${
        picked === value ? 'border-primary bg-primary text-white' : 'border-primary/30 bg-surface text-primary'
      }`}
    >
      {t(label)}
    </button>
  );

  return (
    <>
      {question ? (
        <>
          <p className="text-small text-muted">{question.group}</p>
          <h1 id="question" className="break-words">{question.label}</h1>
          {question.answer_words !== null && (
            <p className="mt-2 break-words rounded-card bg-soft px-3 py-2 text-primary">
              {t('q.before', { answer: question.answer_words })}
            </p>
          )}
        </>
      ) : (
        <h1 id="question">{t('q.extra')}</h1>
      )}
      <fieldset disabled={busy} className="mt-3 min-w-0 space-y-3">
        {question && CHOICES[question.type]?.map(([value, label]) => choice(value, label))}
        {question?.type === 'number' && (
          <div className="flex items-center gap-3">
            <input
              type="text" inputMode="decimal" autoComplete="off" maxLength={6} value={typed}
              aria-labelledby="question" placeholder={t('q.number')} onChange={(e) => edit(e.target.value)}
              className={`${box} !mt-0 text-heading-lg`}
            />
            <span className="shrink-0 text-heading-md">{question.unit}</span>
          </div>
        )}
        {(!question || question.type === 'text') && (
          <textarea
            rows={5} maxLength={MAX_TEXT} value={typed} aria-labelledby="question" placeholder={t('recap.placeholder')}
            autoComplete="off" autoCorrect="off" spellCheck={false} onChange={(e) => edit(e.target.value)}
            className={`${box} !mt-0`}
          />
        )}
        {question && choice(NOT_ASKED, 'q.notAsked')}
      </fieldset>
      {error && <p role="alert" className="mt-3 rounded-card bg-attention-bg p-3 text-attention-text">{t(error)}</p>}
      {oddNumber && <p role="alert" className="mt-3 rounded-card bg-attention-bg p-3 text-attention-text">{t('q.checkNumber')}</p>}
      <div className="mt-5 space-y-3">
        <Button className="min-h-[56px]" disabled={busy} onClick={() => go(false)}>{t('q.next')}</Button>
        <Button variant="secondary" disabled={busy} onClick={() => go(true)}>{t('q.stop')}</Button>
      </div>
    </>
  );
}

function Flow({ visitId, records, all }: { visitId: number; records: VisitRecords; all: boolean }) {
  const navigate = useNavigate();
  // The list is fixed when she starts, so "2 / 5" does not move as she answers.
  const list = useMemo(
    () => records.questions.filter((question) => all || records.ask_now.includes(question.key)),
    [records, all],
  );
  const [at, setAt] = useState(0);
  const question = list[at] ?? null;
  const back = () => navigate(`/visit/${visitId}/records`, { replace: true });
  useEffect(() => window.scrollTo(0, 0), [at]);

  return (
    <>
      {question && <p data-testid="progress" className="mb-2 font-semibold text-primary">{`${at + 1} / ${list.length}`}</p>}
      <Step
        key={question?.key ?? EXTRA_NOTE}
        visitId={visitId}
        question={question}
        note={records.extra_note ?? ''}
        onNext={() => (question ? setAt(at + 1) : back())}
        onStop={back}
      />
    </>
  );
}

/** The form questions, one at a time. Her answers are saved apart from what she dictated. */
export default function Questions() {
  const visitId = Number(useParams().visitId);
  const all = useSearchParams()[0].get('all') === '1';
  const navigate = useNavigate();
  const load = useCallback(() => api.visitRecords(visitId, getLang()), [visitId]);
  const { data, failed, reload } = useLoad(load);

  return (
    <main>
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {failed && (
        <div className="space-y-3">
          <p role="alert">{t('q.loadError')}</p>
          <Button onClick={reload}>{t('retry')}</Button>
          <Button variant="secondary" onClick={() => navigate(`/visit/${visitId}/records`, { replace: true })}>
            {t('back')}
          </Button>
        </div>
      )}
      {data && <Flow visitId={visitId} records={data} all={all} />}
    </main>
  );
}
