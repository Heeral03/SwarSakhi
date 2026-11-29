import { getLang } from './i18n';
import { mockExtract } from './mock';
import type {
  BabyDetail, CareEntry, DeliveryPlace, MotherDetail, MotherRow, NewEntry, RegisterPregnancy, ReportVisit, TodayView, FormAnswerSaved, ConfirmRequest, ConfirmResponse, DemoAccount, ExtractionResult, FormField,
  HouseholdSummary, Me, MonthlySummary, RecordRow, RegisterBaby, SavedVisit, SavedVisitRow, VisitOutput, VisitRecords,
} from './types';

const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

/** VITE_USE_MOCK=1: the recap check returns a canned result. Other calls still use the backend. */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === '1';

export class ApiError extends Error {
  readonly status: number;
  /** Seconds to wait, from a 429 reply. */
  readonly waitSeconds: number | null;

  /** The reply's `detail`, when it had one. */
  readonly detail: unknown;

  constructor(status: number, waitSeconds: number | null = null, detail: unknown = null) {
    super(`API error ${status}`);
    this.status = status;
    this.waitSeconds = waitSeconds;
    this.detail = detail;
  }
}

function waitSecondsFrom(res: Response, detail: unknown): number | null {
  const header = Number(res.headers.get('Retry-After'));
  if (header > 0) return Math.ceil(header);
  const match = /(\d+) seconds/.exec(String(detail ?? ''));
  return match ? Number(match[1]) : null;
}

const sessionLost = new Set<() => void>();

/** Called when a data request is refused because there is no session. Returns an unsubscribe. */
export function onSessionLost(handler: () => void): () => void {
  sessionLost.add(handler);
  return () => void sessionLost.delete(handler);
}

/** Names and villages come back in the chosen language. A path that already says one keeps it. */
function inLanguage(path: string): string {
  if (/[?&]lang=/.test(path)) return path;
  return `${path}${path.includes('?') ? '&' : '?'}lang=${getLang()}`;
}

/** Thin fetch wrapper. Throws ApiError on non-2xx responses. */
export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${inLanguage(path)}`, {
    ...init,
    credentials: 'include', // the session is an httpOnly cookie; this code never sees it
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    // A wrong PIN and the first "who am I" are not a lost session.
    if (res.status === 401 && !path.startsWith('/api/auth/')) sessionLost.forEach((handler) => handler());
    const body = await res.json().catch(() => null);
    const detail = body?.detail ?? null;
    throw new ApiError(res.status, res.status === 429 ? waitSecondsFrom(res, detail) : null, detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  me: () => apiFetch<Me>('/api/auth/me'),

  login: (ashaId: number, pin: string) =>
    apiFetch<Me>('/api/auth/login', { method: 'POST', body: JSON.stringify({ asha_id: ashaId, pin }) }),

  logout: () => apiFetch<void>('/api/auth/logout', { method: 'POST' }),

  demoAccounts: () => apiFetch<DemoAccount[]>('/api/auth/demo-accounts'),

  households: () => apiFetch<HouseholdSummary[]>('/api/households'),

  today: () => apiFetch<TodayView>('/api/today'),

  register: (baby: RegisterBaby) =>
    apiFetch<BabyDetail>('/api/households', { method: 'POST', body: JSON.stringify(baby) }),

  baby: (householdId: number) => apiFetch<BabyDetail>(`/api/households/${householdId}`),

  records: () => apiFetch<RecordRow[]>('/api/households/records'),

  mothers: () => apiFetch<MotherRow[]>('/api/mothers'),

  mother: (motherId: number) => apiFetch<MotherDetail>(`/api/mothers/${motherId}`),

  registerPregnancy: (body: RegisterPregnancy) =>
    apiFetch<MotherDetail>('/api/mothers', { method: 'POST', body: JSON.stringify(body) }),

  recordDelivery: (motherId: number, delivery_date: string, delivery_place: DeliveryPlace) =>
    apiFetch<MotherDetail>(`/api/mothers/${motherId}/delivery`, {
      method: 'POST', body: JSON.stringify({ delivery_date, delivery_place }),
    }),

  addMotherEntry: (motherId: number, entry: NewEntry) =>
    apiFetch<CareEntry>(`/api/mothers/${motherId}/entries`, { method: 'POST', body: JSON.stringify(entry) }),

  babyEntries: (householdId: number) => apiFetch<CareEntry[]>(`/api/households/${householdId}/entries`),

  addBabyEntry: (householdId: number, entry: NewEntry) =>
    apiFetch<CareEntry>(`/api/households/${householdId}/entries`, { method: 'POST', body: JSON.stringify(entry) }),

  babyVisits: (householdId: number) => apiFetch<SavedVisitRow[]>(`/api/households/${householdId}/visits`),

  reportVisits: (month: string) => apiFetch<ReportVisit[]>(`/api/reports/visits?month=${month}`),

  monthly: (month: string) => apiFetch<MonthlySummary>(`/api/reports/monthly?month=${month}`),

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

  visitRecords: (visitId: number, lang: 'en' | 'hi') =>
    apiFetch<VisitRecords>(`/api/visits/${visitId}/records?lang=${lang}`),

  /** One form question she answers herself. A null value means "not asked". */
  formAnswer: (visitId: number, key: string, value: string | null) =>
    apiFetch<FormAnswerSaved>(`/api/visits/${visitId}/form-answers`, {
      method: 'POST', body: JSON.stringify({ key, value }),
    }),

  /** The home visit form as a file. Not JSON, so it does not go through apiFetch. */
  formPdf: async (householdId: number, lang: 'en' | 'hi') => {
    const res = await fetch(`${BASE_URL}/api/households/${householdId}/form.pdf?lang=${lang}`, {
      credentials: 'include',
    });
    if (!res.ok) {
      if (res.status === 401) sessionLost.forEach((handler) => handler());
      throw new ApiError(res.status);
    }
    const named = /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') ?? '');
    return { blob: await res.blob(), name: named?.[1] ?? `HBNC_form_${householdId}.pdf` };
  },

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
