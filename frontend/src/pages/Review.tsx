import { useCallback, useEffect } from 'react';
import { Navigate, useParams } from 'react-router-dom';
import Button from '../components/Button';
import DemoNotice from '../components/DemoNotice';
import FieldCard from '../components/FieldCard';
import PageHeader from '../components/PageHeader';
import { api } from '../lib/api';
import { useDraft, type Draft } from '../lib/draft';
import { fieldLabel, t } from '../lib/i18n';
import { needsAttention, type CardInput } from '../lib/review';
import type { ExtractedField, ExtractionResult, FormField } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const blank = (id: string): ExtractedField => ({
  id, value: null, quote: null, display_text: null, sentence_text: null, polarity: null,
  status: 'empty', reason: null, warnings: [],
});

/** Cards in form order. A result field the form does not list is kept at the end, never dropped. */
function cards(form: FormField[], result: ExtractionResult, edits: Record<string, string>) {
  const byId = new Map(result.fields.map((field) => [field.id, field]));
  const listed = new Set(form.map((f) => f.id));
  const rows = [
    ...form,
    ...result.fields.filter((f) => !listed.has(f.id)).map((f) => ({ id: f.id, label: f.id, required: false })),
  ];
  return rows.map((row) => {
    const input: CardInput = {
      field: byId.get(row.id) ?? blank(row.id),
      gap: result.gaps.find((gap) => gap.field_key === row.id),
      required: row.required,
      edit: edits[row.id],
    };
    return { id: row.id, label: fieldLabel(row.id, row.label), input };
  });
}

function ReviewContent({ draft, result }: { draft: Draft; result: ExtractionResult }) {
  const { setEdit } = useDraft();
  const loadForm = useCallback(() => api.form(result.visit_day), [result.visit_day]);
  const form = useLoad(loadForm);
  useEffect(() => window.scrollTo(0, 0), []);

  const list = form.data ? cards(form.data, result, draft.edits) : null;
  const count = list?.filter((card) => needsAttention(card.input)).length ?? 0;

  return (
    <main>
      <PageHeader
        title={draft.babyName}
        subtitle={t('home.visitDay', { day: result.visit_day })}
        backTo={`/visit/${draft.householdId}`}
      />
      <DemoNotice />
      {!list && !form.failed && <p className="text-muted">{t('loading')}</p>}
      {form.failed && (
        <div className="space-y-3">
          <p role="alert">{t('review.formError')}</p>
          <Button onClick={form.reload}>{t('retry')}</Button>
        </div>
      )}
      {list && (
        <>
          {count > 0 && (
            <p role="status" className="mb-4 rounded-card border border-attention bg-attention-bg p-3 font-semibold text-attention-text">
              {t('review.summary', { count })}
            </p>
          )}
          <div className="space-y-3">
            {list.map((card) => (
              <FieldCard
                key={card.id}
                label={card.label}
                {...card.input}
                onEdit={(value) => setEdit(card.id, value)}
              />
            ))}
          </div>
          <Button disabled className="mt-4">{t('review.confirmLater')}</Button>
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
