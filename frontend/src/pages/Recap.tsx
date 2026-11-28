import { useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import Button from '../components/Button';
import DemoNotice from '../components/DemoNotice';
import PageHeader from '../components/PageHeader';
import SayList from '../components/SayList';
import { api, ApiError } from '../lib/api';
import { useDraft } from '../lib/draft';
import { SAMPLE_RECAP } from '../lib/mock';
import { babyName } from '../lib/register';
import { t } from '../lib/i18n';
import { useLoad } from '../lib/useLoad';

const MAX_RECAP_CHARS = 5000; // same limit as the API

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
  const request = useRef<AbortController | null>(null);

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
    try {
      const result = await api.extract(text, visitDay, controller.signal);
      if (controller.signal.aborted) return;
      setResult({ householdId, babyName: name, recapText: text, result });
      navigate(`/visit/${householdId}/review`);
    } catch (failure) {
      if (!controller.signal.aborted) setError(errorMessage(failure));
    } finally {
      if (request.current === controller) setWaiting(false);
    }
  }

  function cancel() {
    request.current?.abort();
    setWaiting(false);
  }

  if (!household) {
    return (
      <main>
        <PageHeader title={t('recap.title')} backTo="/" />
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
    <main>
      <PageHeader
        title={t('recap.title')}
        // The baby's name stays on screen: a recap must not go to the wrong baby.
        subtitle={`${babyName(household)} · ${t('home.visitDay', { day: household.next_visit_day })}`}
        backTo="/"
      />
      <DemoNotice />
      <SayList visitDay={household.next_visit_day} />
      <textarea
        autoFocus
        aria-label={t('recap.label')}
        placeholder={t('recap.placeholder')}
        value={text}
        maxLength={MAX_RECAP_CHARS}
        readOnly={waiting}
        onChange={(event) => setRecapText(householdId, event.target.value)}
        className="block min-h-[42vh] w-full resize-y rounded-card border border-border bg-bg p-4 text-base placeholder:text-muted read-only:bg-surface"
      />
      <div className="mt-4 space-y-3">
        {error && (
          <p role="alert" className="rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
            {error}
          </p>
        )}
        <Button disabled={waiting || !text.trim()} onClick={() => check(household.next_visit_day, babyName(household))}>
          {t('recap.check')}
        </Button>
        {waiting ? (
          <>
            <p role="status" className="text-center">{t('recap.waiting')}</p>
            <Button variant="secondary" onClick={cancel}>{t('recap.cancel')}</Button>
          </>
        ) : (
          // Disabled once there is text, so a tap can never overwrite a real recap.
          <Button
            variant="secondary"
            disabled={text !== ''}
            onClick={() => setRecapText(householdId, SAMPLE_RECAP)}
          >
            {t('recap.sampleButton')}
          </Button>
        )}
      </div>
    </main>
  );
}
