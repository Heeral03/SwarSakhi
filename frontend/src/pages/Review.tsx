import { useCallback, useEffect, useState } from 'react';
import { Navigate, useNavigate, useParams } from 'react-router-dom';
import AddedSigns from '../components/AddedSigns';
import Button from '../components/Button';
import Collapsible from '../components/Collapsible';
import DangerSignNote from '../components/DangerSignNote';
import DemoNotice from '../components/DemoNotice';
import FieldCard from '../components/FieldCard';
import PageHeader from '../components/PageHeader';
import { api, ApiError, USE_MOCK } from '../lib/api';
import { buildCards, type Card } from '../lib/cards';
import { buildConfirmRequest } from '../lib/confirm';
import { useDraft, type Draft } from '../lib/draft';
import { t } from '../lib/i18n';
import { DANGER_SIGN_FIELD, groupOf, isBlocking, type CardGroup } from '../lib/review';
import type { ExtractionResult } from '../lib/types';
import { useLoad } from '../lib/useLoad';

/** The danger-sign card is never folded away: she must see its note and the recap. */
const placeOf = (card: Card): CardGroup => (card.id === DANGER_SIGN_FIELD ? 'attention' : groupOf(card.input));

function ReviewContent({ draft, result }: { draft: Draft; result: ExtractionResult }) {
  const { setFix, setSigns } = useDraft();
  const loadForm = useCallback(() => api.form(result.visit_day), [result.visit_day]);
  const form = useLoad(loadForm);
  useEffect(() => window.scrollTo(0, 0), []);

  const cards = form.data ? buildCards(form.data, result, draft.fixes, draft.signs) : null;
  const left = cards?.filter((card) => isBlocking(card.input)).length ?? 0;
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function confirm(shown: Card[]) {
    setSaving(true);
    setError(null);
    try {
      const request = buildConfirmRequest(draft, result, shown, USE_MOCK || draft.sample ? 'mock' : 'llm');
      const saved = await api.confirm(request);
      navigate(`/saved/${saved.visit_id}`, { replace: true });
    } catch (failure) {
      // The draft is kept, so nothing she did is lost.
      const already = failure instanceof ApiError && failure.status === 409;
      setError(t(already ? 'review.alreadySaved' : 'review.saveError'));
      setSaving(false);
    }
  }

  const inGroup = (group: CardGroup) => cards?.filter((card) => placeOf(card) === group) ?? [];
  const attention = inGroup('attention');
  const fine = inGroup('fine');
  const unsaid = inGroup('unsaid');
  const blocked = (list: Card[]) => list.some((card) => isBlocking(card.input));
  const show = (list: Card[]) => (
    <div className="space-y-2">
      {list.map((card) => (
        <FieldCard
          key={card.id}
          label={card.label}
          unit={card.unit}
          {...card.input}
          onFix={(fix) => setFix(card.id, fix)}
          note={
            card.id === DANGER_SIGN_FIELD ? (
              <>
                <DangerSignNote recap={draft.recapText} />
                <AddedSigns input={card.input} onChange={setSigns} />
              </>
            ) : undefined
          }
        />
      ))}
    </div>
  );

  return (
    <main>
      <PageHeader
        title={t('review.title')}
        subtitle={`${draft.babyName} · ${t('home.visitDay', { day: result.visit_day })}`}
        backTo={`/visit/${draft.householdId}`}
      />
      <DemoNotice sample={draft.sample} />
      {!cards && !form.failed && <p className="text-muted">{t('loading')}</p>}
      {form.failed && (
        <div className="space-y-3">
          <p role="alert">{t('review.formError')}</p>
          <Button onClick={form.reload}>{t('retry')}</Button>
        </div>
      )}
      {cards && (
        <>
          <p
            data-testid="top-line"
            className={`mb-3 rounded-card border px-3 py-2 font-semibold ${
              left > 0 ? 'border-attention bg-attention-bg text-attention-text' : 'border-primary text-primary'
            }`}
          >
            {left === 0 ? t('review.allGood') : t(left === 1 ? 'review.summaryOne' : 'review.summary', { count: left })}
          </p>
          {/* Nothing can be changed while the save is on its way. */}
          <fieldset disabled={saving} className="min-w-0 space-y-3">
            {attention.length > 0 && (
              <section aria-label={t('review.groupLook')}>
                <h2 className="mb-2">{t('review.groupLook')}</h2>
                {show(attention)}
              </section>
            )}
            {fine.length > 0 && (
              <Collapsible title={t('review.groupFine', { count: fine.length })} forceOpen={blocked(fine)}>
                {show(fine)}
              </Collapsible>
            )}
            {unsaid.length > 0 && (
              <Collapsible
                title={t('review.groupUnsaid', { count: unsaid.length })}
                forceOpen={blocked(unsaid)}
                className="bg-surface text-muted"
              >
                {show(unsaid)}
              </Collapsible>
            )}
          </fieldset>
          {/* Sticky, and part of the page flow, so at the end it sits below the last card. */}
          <div className="sticky bottom-0 -mx-4 mt-4 space-y-2 border-t border-border bg-bg px-4 py-3">
            {error && (
              <p role="alert" className="rounded-card border border-attention bg-attention-bg p-2 text-attention-text">
                {error}
              </p>
            )}
            <Button disabled={left > 0 || saving} onClick={() => confirm(cards)}>
              {saving ? t('review.saving') : left > 0 ? t('review.remaining', { count: left }) : t('review.confirm')}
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
