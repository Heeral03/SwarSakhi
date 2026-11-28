// Canned reply for VITE_USE_MOCK=1. Invented data that matches the sample recap.
// It has 4 good fields, 1 with two numbers, 1 cleared, 1 missing required field; the rest are empty.
// The backend rebuilds the result at confirm time, so every quote, value and gap here must be
// what the real rules give for the sample recap.
import type { ExtractedField, ExtractionResult } from './types';

export const MOCK_DELAY_MS = 1500;

function empty(id: string): ExtractedField {
  return {
    id, value: null, quote: null, display_text: null, sentence_text: null, polarity: null,
    status: 'empty', reason: null, warnings: [],
  };
}

function good(id: string, quote: string, sentence: string, value = sentence): ExtractedField {
  return { ...empty(id), value, quote, display_text: sentence, sentence_text: sentence, status: 'verified_exact' };
}

const fields: ExtractedField[] = [
  {
    ...good('baby_weight', 'vajan 2.8 nahi 3.2 kilo', 'Bachche ka vajan 2.8 nahi 3.2 kilo hai.', '3.2'),
    warnings: ['multiple_numbers'],
  },
  good('baby_temperature', 'Temperature 98.6 hai', 'Temperature 98.6 hai.', '98.6'),
  good('feeding', 'Bachcha doodh achhe se pee raha hai', 'Bachcha doodh achhe se pee raha hai.'),
  good('cord', 'Naal sookhi hai', 'Naal sookhi hai.'),
  { ...empty('eyes'), status: 'cleared', reason: 'quote_not_found' },
  empty('activity'),
  empty('baby_danger_signs'),
  { ...good('mother_bleeding', 'Maa ko zyada bleeding nahi hai', 'Maa ko zyada bleeding nahi hai.'), polarity: 'absent' },
  empty('mother_temperature'),
  empty('mother_general'),
  empty('advice_given'),
  empty('referral_noted'),
];

/** Resolves after a short delay, like the real call. Rejects if `signal` aborts. */
export function mockExtract(visitDay: number, signal?: AbortSignal): Promise<ExtractionResult> {
  return new Promise((resolve, reject) => {
    const aborted = () => new DOMException('Aborted', 'AbortError');
    if (signal?.aborted) {
      reject(aborted());
      return;
    }
    const timer = setTimeout(() => {
      resolve(
        structuredClone({
          visit_day: visitDay,
          fields,
          gaps: [
            { field_key: 'baby_danger_signs', kind: 'missing', message_key: 'gap.missing' },
            { field_key: 'baby_weight', kind: 'needs_check', message_key: 'gap.needs_check' },
          ],
        }),
      );
    }, MOCK_DELAY_MS);
    signal?.addEventListener('abort', () => {
      clearTimeout(timer);
      reject(aborted());
    });
  });
}
