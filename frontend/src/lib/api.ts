import type { HouseholdSummary } from './types';

const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

/** Thin fetch wrapper. Throws on non-2xx responses. */
export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    throw new Error(`API ${res.status} on ${path}`);
  }
  return (await res.json()) as T;
}

export const api = {
  households: () => apiFetch<HouseholdSummary[]>('/api/households'),
};
