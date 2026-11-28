import { Pencil } from 'lucide-react';
import type { Card } from '../lib/cards';
import { t } from '../lib/i18n';
import { aiAnswer, evidence, hasAnswer, type CardInput } from '../lib/review';

/** What would be saved for one card, in a line or two. */
function summary({ input, unit }: Card) {
  const { kind, yesNo, fix } = input;
  const answer = fix ?? aiAnswer(input);
  if (fix?.source === 'skipped') return { main: t('field.notTaken'), words: null as string | null };
  const shown = kind === 'number' ? answer.number : answer.value;
  let main = kind === 'number' && shown ? `${shown} ${unit}`.trim() : shown;
  if (yesNo) main = t(answer.polarity ? `yesno.${answer.polarity}` : 'yesno.unknown');
  // Every value stays next to her words, so a cut word like "zyada" can be seen.
  const lines = evidence(input, shown);
  return { main, words: lines.sentence ?? lines.quote };
}

/** Is there anything on this card to show: an answer of the AI's or one of hers? */
export const hasSomething = (input: CardInput) =>
  input.fix !== undefined || hasAnswer(input, aiAnswer(input)) || Boolean(input.signs?.list.length);

/** The final list before saving. The whole row is the way to change it. */
export default function ReviewList({ label, cards, onOpen }: { label: string; cards: Card[]; onOpen: (id: string) => void }) {
  return (
    <ul aria-label={label} className="divide-y divide-border overflow-hidden rounded-card border border-border bg-surface shadow-card">
      {cards.map((card) => {
        const { main, words } = hasSomething(card.input) ? summary(card) : { main: null, words: null };
        return (
          <li key={card.id}>
            <button
              type="button"
              aria-label={`${t('field.change')}: ${card.label}`}
              onClick={() => onOpen(card.id)}
              className="flex min-h-[56px] w-full items-center gap-3 px-3 py-2 text-left hover:bg-soft/50"
            >
              <span className="min-w-0 flex-1">
                <span className="block break-words text-small text-muted">{card.label}</span>
                {main && <span className="block break-words font-bold">{main}</span>}
                {words && <span className="block break-words text-small text-muted">{t('field.youSaid')} “{words}”</span>}
                {card.input.signs?.list.map((sign) => (
                  <span key={sign} className="block break-words">
                    {sign} <span className="text-small text-muted">({t('sign.addedByYou')})</span>
                  </span>
                ))}
              </span>
              <span className="flex shrink-0 items-center gap-1 text-small font-semibold text-primary">
                <Pencil aria-hidden="true" size={16} />
                {t('field.change')}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
