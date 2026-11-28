import { useCallback, useEffect } from 'react';
import { Navigate, useParams } from 'react-router-dom';
import Button from '../components/Button';
import DemoNotice from '../components/DemoNotice';
import FieldCard from '../components/FieldCard';
import PageHeader from '../components/PageHeader';
import { api } from '../lib/api';
import { buildCards } from '../lib/cards';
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
          <div className="space-y-3">
            {cards.map((card) => (
              <FieldCard
                key={card.id}
                label={card.label}
                unit={card.unit}
                {...card.input}
                onFix={(fix) => setFix(card.id, fix)}
              />
            ))}
          </div>
          <div className="mt-4 space-y-2">
            {left > 0 && (
              <p role="status" className="text-center text-attention-text">
                {t('review.remaining', { count: left })}
              </p>
            )}
            <Button disabled={left > 0}>{t('review.confirm')}</Button>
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
