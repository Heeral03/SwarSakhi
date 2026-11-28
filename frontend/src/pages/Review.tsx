import { useCallback, useEffect, useState } from 'react';
import { Navigate, useNavigate, useParams } from 'react-router-dom';
import Button from '../components/Button';
import DemoNotice from '../components/DemoNotice';
import FieldCard from '../components/FieldCard';
import PageHeader from '../components/PageHeader';
import { api, ApiError, USE_MOCK } from '../lib/api';
import { buildCards, type Card } from '../lib/cards';
import { buildConfirmRequest } from '../lib/confirm';
import { useDraft, type Draft } from '../lib/draft';
import { t } from '../lib/i18n';
import { isBlocking } from '../lib/review';
import type { ExtractionResult } from '../lib/types';
import { useLoad } from '../lib/useLoad';

function ReviewContent({ draft, result }: { draft: Draft; result: ExtractionResult }) {
  const { setFix } = useDraft();
  const loadForm = useCallback(() => api.form(result.visit_day), [result.visit_day]);
  const form = useLoad(loadForm);
  useEffect(() => window.scrollTo(0, 0), []);

  const cards = form.data ? buildCards(form.data, result, draft.fixes) : null;
  const left = cards?.filter((card) => isBlocking(card.input)).length ?? 0;
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function confirm(shown: Card[]) {
    setSaving(true);
    setError(null);
    try {
      const request = buildConfirmRequest(draft, result, shown, USE_MOCK ? 'mock' : 'llm');
      const saved = await api.confirm(request);
      navigate(`/saved/${saved.visit_id}`, { replace: true });
    } catch (failure) {
      // The draft is kept, so nothing she did is lost.
      const already = failure instanceof ApiError && failure.status === 409;
      setError(t(already ? 'review.alreadySaved' : 'review.saveError'));
      setSaving(false);
    }
  }

  return (
    <main>
      <PageHeader
        title={draft.babyName}
        subtitle={t('home.visitDay', { day: result.visit_day })}
        backTo={`/visit/${draft.householdId}`}
      />
      <DemoNotice />
      {!cards && !form.failed && <p className="text-muted">{t('loading')}</p>}
      {form.failed && (
        <div className="space-y-3">
          <p role="alert">{t('review.formError')}</p>
          <Button onClick={form.reload}>{t('retry')}</Button>
        </div>
      )}
      {cards && (
        <>
          {left > 0 && (
            <p className="mb-4 rounded-card border border-attention bg-attention-bg p-3 font-semibold text-attention-text">
              {t('review.summary', { count: left })}
            </p>
          )}
          {/* Nothing can be changed while the save is on its way. */}
          <fieldset disabled={saving} className="min-w-0 space-y-3">
            {cards.map((card) => (
              <FieldCard
                key={card.id}
                label={card.label}
                unit={card.unit}
                {...card.input}
                onFix={(fix) => setFix(card.id, fix)}
              />
            ))}
          </fieldset>
          <div className="mt-4 space-y-2">
            {left > 0 && (
              <p role="status" className="text-center text-attention-text">
                {t('review.remaining', { count: left })}
              </p>
            )}
            {error && (
              <p role="alert" className="rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
                {error}
              </p>
            )}
            <Button disabled={left > 0 || saving} onClick={() => confirm(cards)}>
              {saving ? t('review.saving') : t('review.confirm')}
            </Button>
          </div>
        </>
      )}
    </main>
  );
}

export default function Review() {
  const householdId = Number(useParams().householdId);
  const { draft } = useDraft();
  // No checked recap for this baby (for example after a reload): go back to the recap screen.
  if (!draft?.result || draft.householdId !== householdId) {
    return <Navigate to={`/visit/${householdId}`} replace />;
  }
  return <ReviewContent draft={draft} result={draft.result} />;
}
