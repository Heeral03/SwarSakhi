/* The recap being worked on. Kept in memory only: it is lost on reload. */
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import { EMPTY_REGISTRATION, type RegisterForm } from './register';
import { DANGER_SIGN_FIELD, type Fix, type Signs } from './review';
import type { ExtractionResult } from './types';

export interface Draft {
  householdId: number;
  /** Set with the result, so the review screen always names the right baby. */
  babyName: string;
  /** What the ASHA dictated. Fixes never change it. */
  recapText: string;
  /** Null until checked, and again as soon as the recap text changes. */
  result: ExtractionResult | null;
  /** What the ASHA did on the review screen, by field id. */
  fixes: Record<string, Fix>;
  /** Danger signs she added herself. Like fixes, they start empty after every new check. */
  signs?: Signs;
  /** The built-in sample is open: `result` is made up, and `typed` holds her own words. */
  sample?: boolean;
  typed?: string;
  /** She has looked at the danger-sign step on the check page and moved on. */
  dangerSeen?: boolean;
}

interface DraftStore {
  draft: Draft | null;
  setRecapText: (householdId: number, text: string) => void;
  setResult: (checked: Omit<Draft, 'fixes'>) => void;
  setFix: (fieldId: string, fix: Fix) => void;
  /** With `fix`, the danger-sign answer changes in the same step as the signs. */
  setSigns: (signs: Signs, fix?: Fix) => void;
  clear: () => void;
  markDangerSeen: () => void;
  /** The half-filled new-baby form, kept so switching language does not empty it. */
  registration: RegisterForm;
  setRegistration: (form: RegisterForm) => void;
}

const DraftContext = createContext<DraftStore | null>(null);

export function DraftProvider({ children, initial = null }: { children: ReactNode; initial?: Draft | null }) {
  const [draft, setDraft] = useState<Draft | null>(initial);

  // A draft belongs to one baby. Writing for another baby replaces it entirely.
  const setRecapText = useCallback((householdId: number, recapText: string) => {
    setDraft({ householdId, babyName: '', recapText, result: null, fixes: {} });
  }, []);

  const setResult = useCallback((checked: Omit<Draft, 'fixes'>) => {
    setDraft({ ...checked, fixes: {} });
  }, []);

  const setFix = useCallback((fieldId: string, fix: Fix) => {
    setDraft((current) => current && { ...current, fixes: { ...current.fixes, [fieldId]: fix } });
  }, []);

  const setSigns = useCallback((signs: Signs, fix?: Fix) => {
    setDraft((current) => current && {
      ...current,
      signs,
      fixes: fix ? { ...current.fixes, [DANGER_SIGN_FIELD]: fix } : current.fixes,
    });
  }, []);

  const clear = useCallback(() => setDraft(null), []);
  const markDangerSeen = useCallback(() => setDraft((current) => current && { ...current, dangerSeen: true }), []);
  const [registration, setRegistration] = useState<RegisterForm>(EMPTY_REGISTRATION);

  const store = useMemo(
    () => ({ draft, setRecapText, setResult, setFix, setSigns, clear, markDangerSeen, registration, setRegistration }),
    [draft, setRecapText, setResult, setFix, setSigns, clear, markDangerSeen, registration],
  );
  return <DraftContext.Provider value={store}>{children}</DraftContext.Provider>;
}

export function useDraft(): DraftStore {
  const store = useContext(DraftContext);
  if (!store) throw new Error('useDraft needs a DraftProvider');
  return store;
}
