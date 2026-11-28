/* Who is logged in. The session itself is an httpOnly cookie that this code cannot read. */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { api, ApiError, onSessionLost, USE_MOCK } from './api';
import { useDraft } from './draft';
import { EMPTY_REGISTRATION } from './register';
import type { Me } from './types';

export type AuthState =
  | { status: 'loading' }
  | { status: 'unreachable' }
  /** `lastAshaId` is set when a session ended by itself. */
  | { status: 'out'; reason: 'none' | 'expired' | 'logout'; lastAshaId: number | null }
  | { status: 'in'; asha: Me };

interface AuthStore {
  state: AuthState;
  login: (ashaId: number, pin: string) => Promise<void>;
  /** Rejects if the server could not end the session; she is then still logged in. */
  logout: () => Promise<void>;
  retry: () => void;
}

const AuthContext = createContext<AuthStore | null>(null);

const signedOut = (reason: 'none' | 'logout' = 'none'): AuthState => ({ status: 'out', reason, lastAshaId: null });

/** Mock mode only: log in as the first demo ASHA, so the demo needs no PIN. */
async function demoLogin(): Promise<Me> {
  const [first] = await api.demoAccounts();
  if (!first) throw new Error('no demo account');
  return api.login(first.asha_id, first.pin);
}

export function AuthProvider({ children, autoDemo = USE_MOCK }: { children: ReactNode; autoDemo?: boolean }) {
  const { clear, setRegistration } = useDraft();
  const [state, setState] = useState<AuthState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);
  /** Whose draft is in memory. */
  const owner = useRef<number | null>(null);

  /** Drops everything half-written. */
  const forget = useCallback(() => {
    clear();
    setRegistration(EMPTY_REGISTRATION);
  }, [clear, setRegistration]);

  const enter = useCallback((asha: Me) => {
    // Another ASHA must never see what the last one was writing.
    if (owner.current !== null && owner.current !== asha.asha_id) forget();
    owner.current = asha.asha_id;
    setState({ status: 'in', asha });
  }, [forget]);

  useEffect(() => {
    let current = true;
    setState({ status: 'loading' });
    api.me()
      .catch((error) => {
        if (autoDemo && error instanceof ApiError && error.status === 401) return demoLogin();
        throw error;
      })
      .then(
        (asha) => current && enter(asha),
        (error) => {
          if (!current) return;
          const refused = error instanceof ApiError && error.status === 401;
          setState(refused ? signedOut() : { status: 'unreachable' });
        },
      );
    return () => {
      current = false;
    };
  }, [attempt, autoDemo, enter]);

  // The draft is kept: if she logs in again, nothing she said is lost.
  useEffect(
    () => onSessionLost(() => setState((now) =>
      now.status === 'in' ? { status: 'out', reason: 'expired', lastAshaId: now.asha.asha_id } : now)),
    [],
  );

  const login = useCallback(async (ashaId: number, pin: string) => enter(await api.login(ashaId, pin)), [enter]);

  const logout = useCallback(async () => {
    await api.logout();
    forget();
    owner.current = null;
    setState(signedOut('logout'));
  }, [forget]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);

  const store = useMemo(() => ({ state, login, logout, retry }), [state, login, logout, retry]);
  return <AuthContext.Provider value={store}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthStore {
  const store = useContext(AuthContext);
  if (!store) throw new Error('useAuth needs an AuthProvider');
  return store;
}
