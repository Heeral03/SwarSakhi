/* Review screen rules. They only decide what to show; the checks themselves run in the backend. */
import type { PillStatus } from '../components/StatusPill';
import { WARNING_CODES, type ExtractedField, type Gap, type WarningCode } from './types';

export interface CardInput {
  field: ExtractedField;
  gap?: Gap;
  required: boolean;
  /** What the ASHA typed or picked. Undefined when untouched. */
  edit?: string;
}

export function cardStatus({ field, gap, required, edit }: CardInput): PillStatus {
  if (edit !== undefined) return required && !edit.trim() ? 'required' : 'edited';
  if (field.warnings.length > 0 || gap?.kind === 'needs_check') return 'check';
  if (field.status === 'cleared') return 'notFound';
  if (gap?.kind === 'missing') return 'required';
  return field.value === null ? 'notFound' : 'ok';
}

/** Counted in the summary line. An empty optional field the recap never mentioned is not. */
export function needsAttention(input: CardInput): boolean {
  const status = cardStatus(input);
  if (status === 'check' || status === 'required') return true;
  return status === 'notFound' && (input.field.status === 'cleared' || input.gap !== undefined);
}

export function isKnownWarning(code: string): code is WarningCode {
  return (WARNING_CODES as readonly string[]).includes(code);
}

/** The recap words to show under the value. */
export function evidence(field: ExtractedField): string | null {
  // For a number the sentence says more than the picked words. For text the value already is
  // the sentence, so the picked words are shown.
  return field.display_text && field.display_text !== field.value ? field.display_text : field.quote;
}

/** The different numbers in the quote, in the order said. Devanagari digits become ASCII. */
export function numbersIn(quote: string): string[] {
  const ascii = quote.normalize('NFKC').replace(/[०-९]/g, (d) => String(d.charCodeAt(0) - 0x0966));
  const seen = new Map<number | string, string>();
  for (const found of ascii.match(/\d+(?:\.\d+)*/g) ?? []) {
    const key = Number.isNaN(Number(found)) ? found : Number(found); // 3.2 and 3.20 are one
    if (!seen.has(key)) seen.set(key, found);
  }
  return [...seen.values()];
}
