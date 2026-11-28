import { t } from '../lib/i18n';
import { cardStatus, isKnownWarning, type CardInput } from '../lib/review';

/** The plain sentences under a flagged field. */
export default function FieldMessages(input: CardInput) {
  const { field, gap, required, edit } = input;
  const status = cardStatus(input);
  if (status === 'ok' || status === 'edited') return null;

  const sentences: string[] = [];
  const untouched = edit === undefined;
  if (untouched && status === 'check') {
    for (const code of field.warnings) {
      sentences.push(t(isKnownWarning(code) ? `warning.${code}` : 'warning.unknown'));
    }
    if (field.warnings.length === 0) sentences.push(t('warning.unknown'));
  }
  const cleared = untouched && field.status === 'cleared';
  if (cleared) sentences.push(t(field.reason ? `cleared.${field.reason}` : 'warning.unknown'));
  if (status === 'notFound' && !cleared) sentences.push(t('field.notSaid'));
  // A required field with no value says so, whatever else is wrong with it.
  const stillMissing = untouched ? gap?.kind === 'missing' : required;
  if (stillMissing) sentences.push(t('field.requiredHelp'));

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
