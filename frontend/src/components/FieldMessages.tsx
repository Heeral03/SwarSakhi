import { t } from '../lib/i18n';
import {
  cardStatus, hasAnswer, isKnownWarning, isOrange, needsAcknowledgement, type CardInput,
} from '../lib/review';

/** The plain sentences under a field that still needs the ASHA. */
export default function FieldMessages(input: CardInput) {
  const { field, gap, required, yesNo, fix } = input;
  const status = cardStatus(input);
  if (!isOrange(status)) return null;

  const sentences: string[] = [];
  const cleared = !fix && field.status === 'cleared';
  if (fix) {
    // The fix is not complete: say what is still needed.
    if (needsAcknowledgement(input)) {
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

  return (
    <div className="mt-2 text-attention-text">
      {sentences.map((sentence) => (
        <p key={sentence}>{sentence}</p>
      ))}
      {cleared && field.reason && (
        <p className="text-[14px] text-muted">{t('field.reasonCode', { code: field.reason })}</p>
      )}
    </div>
  );
}
