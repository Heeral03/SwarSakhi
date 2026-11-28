/* Review screen rules. The backend repeats these checks at confirm time; it has the final say. */
import type { PillStatus } from '../components/StatusPill';
import {
  WARNING_CODES, type ExtractedField, type Gap, type Polarity, type SignEvent, type WarningCode,
} from './types';

export const DANGER_SIGN_FIELD = 'baby_danger_signs';
export const MAX_SIGN_CHARS = 120; // same limit as the API

/** Danger signs she added in her own words. On the danger-sign card only. */
export interface Signs {
  list: string[];
  /** Every add and remove, in order, for the audit log. */
  events: SignEvent[];
  /** In the box and not added yet. */
  text: string;
}

export const NO_SIGNS: Signs = { list: [], events: [], text: '' };

/** One line, no outer spaces. The server does the same. */
export const cleanSign = (text: string) => text.trim().replace(/\s+/g, ' ');

export type FixSource = 'accepted_flagged' | 'typed_edit' | 'dictated_fix' | 'skipped';

/** A field's answer: what would be saved. */
export interface Answer {
  value: string | null;
  /** Number fields only. */
  number: string | null;
  /** Yes/no fields only. */
  polarity: Polarity | null;
}

/** What the ASHA did to a field. */
export interface Fix extends Answer {
  source: FixSource;
  /** Unit or range warnings raised by the number in this fix. */
  warnings?: string[];
  /** She pressed "Sahi hai" on those warnings. */
  acknowledged?: boolean;
}

export interface CardInput {
  field: ExtractedField;
  gap?: Gap;
  required: boolean;
  kind: 'text' | 'number';
  yesNo: boolean;
  fix?: Fix;
  signs?: Signs;
}

const hasAddedSigns = ({ signs }: CardInput) => Boolean(signs?.list.length);

/** Words left in the box would be lost on save, so they hold Confirm back. */
export function hasPendingSign({ signs }: CardInput): boolean {
  return Boolean(signs && cleanSign(signs.text));
}

/** She added a sign and answered "no". Both cannot be saved. */
export function signConflict(input: CardInput): boolean {
  return hasAddedSigns(input) && input.fix?.polarity === 'absent';
}

/** Adding or removing a sign takes the yes/no answer back, so she has to tap it again. */
export function unanswered(input: CardInput): Fix {
  const { value } = input.fix ?? aiAnswer(input);
  return { source: sourceFor(input), value, number: null, polarity: null };
}

export function aiAnswer({ field, kind, yesNo }: CardInput): Answer {
  return {
    value: field.value,
    number: kind === 'number' ? field.value : null,
    polarity: yesNo ? field.polarity : null,
  };
}

export function hasAnswer({ kind, yesNo }: CardInput, answer: Answer): boolean {
  if (kind === 'number') return answer.number !== null;
  const hasText = Boolean(answer.value?.trim());
  return yesNo ? hasText || answer.polarity !== null : hasText;
}

/** The backend will not save a flagged field without a fix. */
export function isFlagged({ field, gap }: CardInput): boolean {
  return gap !== undefined || field.status === 'cleared' || field.warnings.length > 0;
}

export function isComplete(input: CardInput, fix: Fix): boolean {
  // With an added sign only "yes" can be saved: not "no", not "not taken", not unanswered.
  if (hasAddedSigns(input) && fix.polarity !== 'present') return false;
  if (fix.source === 'skipped') return true;
  if (fix.warnings?.length && !fix.acknowledged) return false;
  if (input.required && !hasAnswer(input, fix)) return false;
  // Changing the words of a yes/no field resets the answer, so it must be tapped again.
  return fix.source === 'accepted_flagged' || !input.yesNo || fix.polarity !== null;
}

/** True while this card stops Confirm. */
export function isBlocking(input: CardInput): boolean {
  if (hasPendingSign(input)) return true;
  return input.fix ? !isComplete(input, input.fix) : isFlagged(input);
}

export function cardStatus(input: CardInput): PillStatus {
  const { field, gap, fix } = input;
  if (hasPendingSign(input)) return 'check';
  if (fix) {
    if (!isComplete(input, fix)) return input.required && !hasAnswer(input, fix) ? 'required' : 'check';
    if (fix.source === 'accepted_flagged') return 'accepted';
    return fix.source === 'skipped' ? 'skipped' : 'edited';
  }
  if (field.warnings.length > 0 || gap?.kind === 'needs_check') return 'check';
  if (field.status === 'cleared') return 'notFound';
  if (gap?.kind === 'missing') return 'required';
  // Not flagged and nothing there: an optional field she did not talk about. Grey, not orange.
  return hasAnswer(input, aiAnswer(input)) ? 'ok' : 'empty';
}

export type CardGroup = 'attention' | 'fine' | 'unsaid';

/** Decided from the AI result only, so a card never jumps to another group while she works. */
export function groupOf(input: CardInput): CardGroup {
  if (isFlagged(input)) return 'attention';
  return hasAnswer(input, aiAnswer(input)) ? 'fine' : 'unsaid';
}

export const isOrange = (status: PillStatus) =>
  status === 'check' || status === 'notFound' || status === 'required';

/** A required field the recap gave nothing for: it is filled right on the card. */
export function needsFilling(input: CardInput): boolean {
  if (hasAddedSigns(input)) return false; // "not taken" would contradict an added sign
  if (!input.required || hasAnswer(input, aiAnswer(input))) return false;
  const { fix } = input;
  if (!fix) return true;
  // A filled value that still needs "Sahi hai" keeps its card, not an empty box again.
  return fix.source !== 'skipped' && !hasAnswer(input, fix);
}

/** Her new number raised a unit or range warning that she has not looked at yet. */
export function needsAcknowledgement({ fix }: CardInput): boolean {
  return Boolean(fix?.warnings?.length) && !fix?.acknowledged;
}

// A yes/no answer with any of these may be backwards. Same list as the backend (confirm.py).
const TAP_ONLY_WARNINGS = [
  'polarity_absent_without_negation',
  'polarity_present_with_negation',
  'polarity_missing',
  'negation_next_to_quote',
  'negation_in_other_clause',
  'negation_in_next_sentence',
];

/** A flagged yes/no field that only a tap on the answer can resolve. */
export function needsTap({ field, yesNo }: CardInput): boolean {
  return yesNo && field.warnings.some((warning) => TAP_ONLY_WARNINGS.includes(warning));
}

/** "Sahi hai" cannot be used on a doubtful yes/no, or to leave a required field empty. */
export function canAccept(input: CardInput): boolean {
  if (input.fix || needsTap(input) || !isOrange(cardStatus(input))) return false;
  return !input.required || hasAnswer(input, aiAnswer(input));
}

/** Filling in something the AI did not have is a dictated fix; changing its answer is an edit. */
export function sourceFor(input: CardInput): FixSource {
  return hasAnswer(input, aiAnswer(input)) ? 'typed_edit' : 'dictated_fix';
}

export function isKnownWarning(code: string): code is WarningCode {
  return (WARNING_CODES as readonly string[]).includes(code);
}

const forCompare = (text: string) => text.replace(/[\s.।!,]+$/u, '').trim().toLowerCase();

/** Same words, ignoring case and closing punctuation. A "?" counts as a difference. */
export function sameText(a: string | null, b: string | null): boolean {
  return a !== null && b !== null && forCompare(a) === forCompare(b);
}

/** Which recap lines to show under the value, so no text appears three times. */
export function evidence({ field, yesNo }: CardInput, shown: string | null) {
  const { quote, sentence_text: sentence } = field;
  if (yesNo) {
    // The big word is shown instead of the value, so the quote always sits under it.
    return { quote, sentence: sameText(sentence, quote) ? null : sentence };
  }
  const showSentence = sentence !== null && !sameText(sentence, shown) ? sentence : null;
  const showQuote =
    quote !== null && !sameText(quote, shown) && !sameText(quote, showSentence) ? quote : null;
  return { quote: showQuote, sentence: showSentence };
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
