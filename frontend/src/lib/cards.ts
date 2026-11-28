import { DANGER_SIGN_FIELD, NO_SIGNS, type Fix, type CardInput, type Signs } from './review';
import { fieldLabel } from './i18n';
import type { ExtractedField, ExtractionResult, FormField } from './types';

export interface Card {
  id: string;
  label: string;
  unit: string;
  input: CardInput;
}

const blank = (id: string): ExtractedField => ({
  id, value: null, quote: null, display_text: null, sentence_text: null, polarity: null,
  status: 'empty', reason: null, warnings: [],
});

/** Cards in form order. A result field the form does not list is kept at the end, never dropped. */
export function buildCards(
  form: FormField[], result: ExtractionResult, fixes: Record<string, Fix>, signs: Signs = NO_SIGNS,
): Card[] {
  const byId = new Map(result.fields.map((field) => [field.id, field]));
  const listed = new Set(form.map((f) => f.id));
  const extra: FormField[] = result.fields
    .filter((f) => !listed.has(f.id))
    .map((f) => ({ id: f.id, label: f.id, kind: 'text', required: false, unit: '', yes_no: false }));

  return [...form, ...extra].map((row) => {
    const name = fieldLabel(row);
    return {
      id: row.id,
      label: row.unit ? `${name} (${row.unit})` : name,
      unit: row.unit,
      input: {
        field: byId.get(row.id) ?? blank(row.id),
        gap: result.gaps.find((gap) => gap.field_key === row.id),
        required: row.required,
        kind: row.kind,
        yesNo: row.yes_no,
        fix: fixes[row.id],
        signs: row.id === DANGER_SIGN_FIELD ? signs : undefined,
      },
    };
  });
}
