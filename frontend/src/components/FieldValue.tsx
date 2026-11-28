import { t } from '../lib/i18n';
import { evidence, type Answer, type CardInput } from '../lib/review';

interface FieldValueProps {
  input: CardInput;
  answer: Answer;
  unit: string;
}

/** The sentence with the part that goes into the form in bold. */
function Sentence({ text, part }: { text: string; part: string | null }) {
  const at = part ? text.indexOf(part) : -1;
  if (!part || at < 0) return <>{text}</>;
  return (
    <>
      {text.slice(0, at)}
      <strong className="font-bold text-ink">{part}</strong>
      {text.slice(at + part.length)}
    </>
  );
}

/** What would be saved, and the recap words behind it. */
export default function FieldValue({ input, answer, unit }: FieldValueProps) {
  const { field, kind, yesNo } = input;
  const shown = kind === 'number' ? answer.number : answer.value;
  const word = t(answer.polarity ? `yesno.${answer.polarity}` : 'yesno.unknown');
  const lines = evidence(input, shown);

  return (
    <div className="mt-2 break-words">
      {yesNo ? (
        <p className="text-[32px] font-bold leading-normal" data-testid="yes-no-word">{word}</p>
      ) : (
        // With nothing to show there is no empty line: the status word says it.
        shown && (
          <p className="text-heading-md" data-testid="value">
            {`${shown}${unit ? ` ${unit}` : ''}`}
          </p>
        )
      )}
      {/* The full sentence holds the quote and any word cut from it, so one of the two is enough. */}
      {lines.quote && !lines.sentence && (
        <p className="mt-2 text-small text-muted">{t('field.youSaid')} “{lines.quote}”</p>
      )}
      {/* The ASHA's own new words, when the big line does not already show them. */}
      {input.fix?.value && (yesNo || kind === 'number') && input.fix.value !== field.value && (
        <p className="mt-1 text-small">{input.fix.value}</p>
      )}
      {lines.sentence && (
        <p className="mt-2 text-small text-muted">
          {t('field.fullSentence')} <Sentence text={lines.sentence} part={field.display_text} />
        </p>
      )}
    </div>
  );
}
