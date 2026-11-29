import { ArrowRight, Check } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Navigate, useNavigate, useParams } from 'react-router-dom';
import AddedSigns from '../components/AddedSigns';
import Button from '../components/Button';
import Collapsible from '../components/Collapsible';
import DangerSignNote from '../components/DangerSignNote';
import DemoNotice from '../components/DemoNotice';
import FieldCard from '../components/FieldCard';
import PageHeader from '../components/PageHeader';
import ReviewList, { hasSomething } from '../components/ReviewList';
import StepBar from '../components/StepBar';
import { api, ApiError, USE_MOCK } from '../lib/api';
import { buildCards, type Card } from '../lib/cards';
import { buildConfirmRequest } from '../lib/confirm';
import { useDraft, type Draft } from '../lib/draft';
import { t } from '../lib/i18n';
import { babyName } from '../lib/register';
import { DANGER_SIGN_FIELD, isBlocking } from '../lib/review';
import type { ExtractionResult } from '../lib/types';
import { useLoad } from '../lib/useLoad';

/**
 * Checking, one thing at a time. Each doubt gets its own screen with big answers; when none
 * is left, a short list of everything, and one Save button.
 *
 * The danger-sign card is always one of those screens, flagged or not, so she never saves
 * without seeing the reminder and her whole recap beside it.
 */
function ReviewContent({ draft, result }: { draft: Draft; result: ExtractionResult }) {
  const { setFix, setSigns, markDangerSeen } = useDraft();
  const loadForm = useCallback(() => api.form(result.visit_day), [result.visit_day]);
  const form = useLoad(loadForm);
  const home = useLoad(api.households).data?.find((house) => house.id === draft.householdId);

  const cards = form.data ? buildCards(form.data, result, draft.fixes, draft.signs) : null;
  const waiting = (card: Card) =>
    isBlocking(card.input) || (card.id === DANGER_SIGN_FIELD && !draft.dangerSeen);
  const queue = cards?.filter(waiting) ?? [];
  const [openId, setOpenId] = useState<string | null>(null);
  // A card she chose from the list, else the next one waiting for her.
  const shown = cards?.find((card) => card.id === openId) ?? queue[0] ?? null;
  useEffect(() => window.scrollTo(0, 0), [shown?.id]);

  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function confirm(all: Card[]) {
    setSaving(true);
    setError(null);
    try {
      const request = buildConfirmRequest(draft, result, all, USE_MOCK || draft.sample ? 'mock' : 'llm');
      const saved = await api.confirm(request);
      navigate(`/visit/${saved.visit_id}/records`, { replace: true });
    } catch (failure) {
      // The draft is kept, so nothing she did is lost.
      const already = failure instanceof ApiError && failure.status === 409;
      setError(t(already ? 'review.alreadySaved' : 'review.saveError'));
      setSaving(false);
    }
  }

  /** One card on the whole screen. */
  function focus(card: Card) {
    const isDanger = card.id === DANGER_SIGN_FIELD;
    const done = !isBlocking(card.input);
    const opened = card.id === openId;
    return (
      <>
        <FieldCard
          key={card.id}
          label={card.label}
          unit={card.unit}
          {...card.input}
          onFix={(fix) => setFix(card.id, fix)}
          note={
            isDanger ? (
              <>
                <DangerSignNote recap={draft.recapText} />
                <AddedSigns input={card.input} onChange={setSigns} />
              </>
            ) : undefined
          }
        />
        {(opened || isDanger) && (
          <Button
            className="mt-3 min-h-[56px]"
            disabled={!done}
            onClick={() => {
              if (isDanger) markDangerSeen();
              setOpenId(null);
            }}
          >
            {t(opened ? 'review.done' : 'review.next')}
            <ArrowRight aria-hidden="true" size={20} />
          </Button>
        )}
      </>
    );
  }

  const filled = cards?.filter((card) => hasSomething(card.input)) ?? [];
  const unsaid = cards?.filter((card) => !hasSomething(card.input)) ?? [];

  return (
    <main>
      <StepBar at={2} />
      <PageHeader
        title={t('review.title')}
        subtitle={`${home ? babyName(home) : draft.babyName} · ${t('home.visitDay', { day: result.visit_day })}`}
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
              queue.length > 0
                ? 'border-attention bg-attention-bg text-attention-text'
                : 'border-primary bg-soft text-primary'
            }`}
          >
            {queue.length === 0
              ? t('review.allGood')
              : t(queue.length === 1 ? 'review.summaryOne' : 'review.summary', { count: queue.length })}
          </p>
          {/* Nothing can be changed while the save is on its way. */}
          <fieldset disabled={saving} className="min-w-0">
            {shown ? (
              focus(shown)
            ) : (
              <>
                <h2 className="mb-2">{t('review.listTitle')}</h2>
                <ReviewList label={t('review.listTitle')} cards={filled} onOpen={setOpenId} />
                {unsaid.length > 0 && (
                  <div className="mt-3">
                    <Collapsible title={t('review.groupUnsaid', { count: unsaid.length })}>
                      <ReviewList label={t('review.groupUnsaid', { count: unsaid.length })} cards={unsaid} onOpen={setOpenId} />
                    </Collapsible>
                  </div>
                )}
              </>
            )}
          </fieldset>
          {!shown && (
            <div className="sticky bottom-0 -mx-4 mt-4 space-y-2 border-t border-border bg-bg px-4 py-3">
              {error && (
                <p role="alert" className="rounded-card border border-attention bg-attention-bg p-2 text-attention-text">
                  {error}
                </p>
              )}
              <Button className="min-h-[56px]" disabled={queue.length > 0 || saving} onClick={() => confirm(cards)}>
                <Check aria-hidden="true" size={22} />
                {t(saving ? 'review.saving' : 'review.confirm')}
              </Button>
            </div>
          )}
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
