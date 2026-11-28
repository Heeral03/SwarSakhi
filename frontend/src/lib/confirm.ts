/* Builds the confirm request from what is on the review screen. */
import type { Card } from './cards';
import type { Draft } from './draft';
import { aiAnswer } from './review';
import type { ConfirmRequest, ExtractionResult } from './types';

export function buildConfirmRequest(
  draft: Draft,
  result: ExtractionResult,
  cards: Card[],
  aiSource: ConfirmRequest['ai_source'],
): ConfirmRequest {
  const fields = cards.map(({ id, input }) => {
    const answer = input.fix ?? aiAnswer(input);
    const { value, quote, polarity, status, reason, warnings } = input.field;
    return {
      id,
      value: answer.value,
      number: answer.number,
      polarity: answer.polarity,
      source: input.fix?.source ?? ('ai_verified' as const),
      acknowledged: input.fix?.acknowledged ?? false,
      ai: { value, quote, polarity, status, reason, warnings },
      // Only the danger-sign card has signs, and only once she has added one.
      ...(input.signs?.events.length
        ? { added_signs: input.signs.list, sign_events: input.signs.events }
        : {}),
    };
  });
  return {
    household_id: draft.householdId,
    visit_day: result.visit_day,
    recap_text: draft.recapText,
    fields,
    skipped: fields.filter((f) => f.source === 'skipped').map((f) => f.id),
    ai_source: aiSource,
  };
}
