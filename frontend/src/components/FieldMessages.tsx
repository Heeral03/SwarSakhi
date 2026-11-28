import { t } from '../lib/i18n';
import {
  cardStatus, hasAnswer, hasPendingSign, isKnownWarning, isOrange, needsAcknowledgement,
  signConflict, type CardInput,
} from '../lib/review';

/** The plain sentences under a field that still needs the ASHA. */
export default function FieldMessages(input: CardInput) {
  const { field, gap, required, yesNo, fix, signs } = input;
  const pending = hasPendingSign(input);
  // The status without the text in the box, so typing does not hide why the card is flagged.
  const status = cardStatus(pending ? { ...input, signs: signs && { ...signs, text: '' } } : input);
  if (!isOrange(status) && !pending) return null;

  const sentences: string[] = [];
  const cleared = !fix && field.status === 'cleared';
  if (!isOrange(status)) {
    // Only the text in the box is left to deal with.
  } else if (fix) {
    // The fix is not complete: say what is still needed.
    if (signConflict(input)) sentences.push(t('sign.conflict'));
    else if (signs?.list.length && !fix.polarity) sentences.push(t('field.pickYesNo'));
    else if (needsAcknowledgement(input)) {
      for (const code of fix.warnings ?? []) {
        sentences.push(t(isKnownWarning(code) ? `warning.${code}` : 'warning.unknown'));
      }
    } else if (required && !hasAnswer(input, fix)) sentences.push(t('field.requiredHelp'));
    else if (yesNo) sentences.push(t('field.pickYesNo'));
  } else {
    if (status === 'check') {
      for (const code of field.warnings) {
        sentences.push(t(isKnownWarning(code) ? `warning.${code}` : 'warning.unknown'));
      }
      if (field.warnings.length === 0) sentences.push(t('warning.unknown'));
    }
    if (cleared) sentences.push(t(field.reason ? `cleared.${field.reason}` : 'warning.unknown'));
    if (status === 'notFound' && !cleared) sentences.push(t('field.notSaid'));
    // A required field with no value says so, whatever else is wrong with it.
    if (gap?.kind === 'missing') sentences.push(t('field.requiredHelp'));
  }

  if (pending) sentences.push(t('sign.pending'));

  return (
    <div className="mt-2 text-attention-text">
      {sentences.map((sentence) => (
        <p key={sentence}>{sentence}</p>
      ))}
    </div>
  );
}
