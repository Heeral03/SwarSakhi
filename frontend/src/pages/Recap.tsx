import { ArrowRight } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import Avatar from '../components/Avatar';
import Button from '../components/Button';
import DemoNotice from '../components/DemoNotice';
import PageHeader from '../components/PageHeader';
import SayList from '../components/SayList';
import StepBar from '../components/StepBar';
import { api, ApiError } from '../lib/api';
import { useDraft } from '../lib/draft';
import { SAMPLE_RECAP, sampleResult } from '../lib/mock';
import { babyName, motherName } from '../lib/register';
import { t } from '../lib/i18n';
import { useLoad } from '../lib/useLoad';

const MAX_RECAP_CHARS = 5000; // same limit as the API

/** The two refusals that leave only the sample: today's limit is used up, or no AI key is set. */
const SAMPLE_ONLY = { daily_cap: 'recap.dailyCap', key_not_set: 'recap.keyNotSet' } as const;

function sampleOnlyReason(error: unknown) {
  const code = error instanceof ApiError ? (error.detail as { code?: string } | null)?.code : undefined;
  return code === 'daily_cap' || code === 'key_not_set' ? SAMPLE_ONLY[code] : null;
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status === 429 && error.waitSeconds !== null) {
    return t('recap.errorRateLimit', { seconds: error.waitSeconds });
  }
  return t('recap.errorFailed');
}

export default function Recap() {
  const householdId = Number(useParams().householdId);
  const navigate = useNavigate();
  const households = useLoad(api.households);
  const { draft, setRecapText, setResult } = useDraft();
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sampleOnly, setSampleOnly] = useState<ReturnType<typeof sampleOnlyReason>>(null);
  const request = useRef<AbortController | null>(null);

  // Coming back from the sample: her own words return, and the made-up result is dropped.
  useEffect(() => {
    if (draft?.householdId === householdId && draft.sample) setRecapText(householdId, draft.typed ?? '');
    // Only when the page opens, not when she opens the sample from it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Leaving the screen cancels the request, so a late reply cannot land anywhere.
  useEffect(() => () => request.current?.abort(), []);

  // Only ever show the text that was written for this baby.
  const text = draft?.householdId === householdId ? draft.recapText : '';
  const household = households.data?.find((h) => h.id === householdId);

  async function check(visitDay: number, name: string) {
    const controller = new AbortController();
    request.current = controller;
    setWaiting(true);
    setError(null);
    setSampleOnly(null);
    try {
      const result = await api.extract(text, visitDay, controller.signal);
      if (controller.signal.aborted) return;
      setResult({ householdId, babyName: name, recapText: text, result });
      navigate(`/visit/${householdId}/review`);
    } catch (failure) {
      if (controller.signal.aborted) return;
      const reason = sampleOnlyReason(failure);
      if (reason) setSampleOnly(reason);
      else setError(errorMessage(failure));
    } finally {
      if (request.current === controller) setWaiting(false);
    }
  }

  // The built-in sample with its canned result: it costs nothing and is marked as made up.
  function openSample(visitDay: number, name: string) {
    setResult({
      householdId, babyName: name, recapText: SAMPLE_RECAP, result: sampleResult(visitDay),
      sample: true, typed: text,
    });
    navigate(`/visit/${householdId}/review`);
  }

  function cancel() {
    request.current?.abort();
    setWaiting(false);
  }

  if (!household) {
    return (
      <main>
        <PageHeader title={t('recap.title')} backTo="/today" />
        {households.failed && (
          <div className="space-y-3">
            <p role="alert">{t('home.error')}</p>
            <Button onClick={households.reload}>{t('retry')}</Button>
          </div>
        )}
        {!households.failed && (
          <p className="text-muted">{households.data ? t('recap.notFound') : t('loading')}</p>
        )}
      </main>
    );
  }

  return (
    <main className="lg:max-w-none">
      <StepBar at={1} />
      <PageHeader title={t('recap.title')} backTo="/today" />
      <div className="lg:grid lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] lg:items-start lg:gap-6">
      <div>
      {/* Whose house this is, kept in sight: a recap must not go to the wrong baby. */}
      <div className="mb-3 flex items-center gap-3 rounded-card bg-soft p-3">
        <Avatar name={motherName(household)} />
        <div className="min-w-0 flex-1">
          <p className="break-words font-bold">{babyName(household)}</p>
          <p className="text-small text-primary">
            {t('register.age', { days: household.age_days })} · {t('home.visitDay', { day: household.next_visit_day })}
          </p>
        </div>
        <Link to={`/baby/${household.id}`} state={{ backTo: `/visit/${household.id}` }} className="inline-flex min-h-tap shrink-0 items-center px-1 text-small font-bold underline">
          {t('recap.about')}
        </Link>
      </div>
      <DemoNotice />
      <SayList visitDay={household.next_visit_day} />
      </div>
      <div>
      <textarea
        autoFocus
        aria-label={t('recap.label')}
        placeholder={t('recap.placeholder')}
        value={text}
        maxLength={MAX_RECAP_CHARS}
        readOnly={waiting}
        onChange={(event) => setRecapText(householdId, event.target.value)}
        className="block min-h-[42vh] w-full resize-y rounded-card border border-border bg-surface p-4 text-base shadow-card placeholder:text-muted read-only:bg-bg"
      />
      <div className="mt-4 space-y-3">
        {error && (
          <p role="alert" className="rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
            {error}
          </p>
        )}
        {sampleOnly && (
          <div role="alert" className="space-y-3 rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
            <p>{t(sampleOnly)}</p>
            <Button variant="secondary" onClick={() => openSample(household.next_visit_day, babyName(household))}>
              {t('recap.openSample')}
            </Button>
          </div>
        )}
        <Button className="min-h-[56px]" disabled={waiting || !text.trim()} onClick={() => check(household.next_visit_day, babyName(household))}>
          {t('recap.check')}
          <ArrowRight aria-hidden="true" size={22} />
        </Button>
        {waiting ? (
          <>
            <p role="status" className="text-center">{t('recap.waiting')}</p>
            <Button variant="secondary" onClick={cancel}>{t('recap.cancel')}</Button>
          </>
        ) : (
          // Only while the box is empty, so a tap can never overwrite a real recap.
          text === '' && (
            <button
              type="button"
              onClick={() => setRecapText(householdId, SAMPLE_RECAP)}
              className="mx-auto block min-h-tap px-3 text-small text-muted underline"
            >
              {t('recap.sampleButton')}
            </button>
          )
        )}
      </div>
      </div>
      </div>
    </main>
  );
}
