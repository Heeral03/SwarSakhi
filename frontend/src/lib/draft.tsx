/* The recap being worked on. Kept in memory only: it is lost on reload. */
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import type { ExtractionResult } from './types';

export interface Draft {
  householdId: number;
  recapText: string;
  /** Null until checked, and again as soon as the recap text changes. */
  result: ExtractionResult | null;
  /** Values the ASHA typed or picked, by field id. */
  edits: Record<string, string>;
}

interface DraftStore {
  draft: Draft | null;
  setRecapText: (householdId: number, text: string) => void;
  setResult: (householdId: number, recapText: string, result: ExtractionResult) => void;
  setEdit: (fieldId: string, value: string) => void;
}

const DraftContext = createContext<DraftStore | null>(null);

export function DraftProvider({ children, initial = null }: { children: ReactNode; initial?: Draft | null }) {
  const [draft, setDraft] = useState<Draft | null>(initial);

  // A draft belongs to one baby. Writing for another baby replaces it entirely.
  const setRecapText = useCallback((householdId: number, recapText: string) => {
    setDraft({ householdId, recapText, result: null, edits: {} });
  }, []);

  const setResult = useCallback((householdId: number, recapText: string, result: ExtractionResult) => {
    setDraft({ householdId, recapText, result, edits: {} });
  }, []);

  const setEdit = useCallback((fieldId: string, value: string) => {
    setDraft((current) => current && { ...current, edits: { ...current.edits, [fieldId]: value } });
  }, []);

  const store = useMemo(
    () => ({ draft, setRecapText, setResult, setEdit }),
    [draft, setRecapText, setResult, setEdit],
  );
  return <DraftContext.Provider value={store}>{children}</DraftContext.Provider>;
}

export function useDraft(): DraftStore {
  const store = useContext(DraftContext);
  if (!store) throw new Error('useDraft needs a DraftProvider');
  return store;
}
