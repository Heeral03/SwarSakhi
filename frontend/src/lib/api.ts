import { mockExtract } from './mock';
import type {
  ConfirmRequest, ConfirmResponse, ExtractionResult, FormField, HouseholdSummary, SavedVisit,
  VisitOutput,
} from './types';

const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

/** VITE_USE_MOCK=1: the recap check returns a canned result. Other calls still use the backend. */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === '1';

export class ApiError extends Error {
  readonly status: number;
  /** Seconds to wait, from a 429 reply. */
  readonly waitSeconds: number | null;

  constructor(status: number, waitSeconds: number | null = null) {
    super(`API error ${status}`);
    this.status = status;
    this.waitSeconds = waitSeconds;
  }
}

async function waitSecondsFrom(res: Response): Promise<number | null> {
  const header = Number(res.headers.get('Retry-After'));
  if (header > 0) return Math.ceil(header);
  const body = await res.json().catch(() => null);
  const match = /(\d+) seconds/.exec(String(body?.detail ?? ''));
  return match ? Number(match[1]) : null;
}

/** Thin fetch wrapper. Throws ApiError on non-2xx responses. */
export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    throw new ApiError(res.status, res.status === 429 ? await waitSecondsFrom(res) : null);
  }
  return (await res.json()) as T;
}

export const api = {
  households: () => apiFetch<HouseholdSummary[]>('/api/households'),

  form: (visitDay: number) => apiFetch<FormField[]>(`/api/form?visit_day=${visitDay}`),

  /** The backend's own number reader, for values the ASHA dictates. No LLM. */
  parseNumber: (text: string, fieldId: string) =>
    apiFetch<{ numbers: string[]; checks: Record<string, string[]> }>('/api/numbers/parse', {
      method: 'POST',
      body: JSON.stringify({ text, field_id: fieldId }),
    }),

  confirm: (request: ConfirmRequest) =>
    apiFetch<ConfirmResponse>('/api/visits/confirm', { method: 'POST', body: JSON.stringify(request) }),

  visit: (visitId: number) => apiFetch<SavedVisit>(`/api/visits/${visitId}`),

  output: (visitId: number, lang: 'en' | 'hi') =>
    apiFetch<VisitOutput>(`/api/visits/${visitId}/output?lang=${lang}`),

  extract: (recapText: string, visitDay: number, signal?: AbortSignal) =>
    USE_MOCK
      ? mockExtract(visitDay, signal)
      : apiFetch<ExtractionResult>('/api/visits/extract', {
          method: 'POST',
          body: JSON.stringify({ recap_text: recapText, visit_day: visitDay }),
          signal,
        }),
};
