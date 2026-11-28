import { useCallback, useEffect, useRef, useState } from 'react';

interface LoadState<T> {
  data: T | null;
  failed: boolean;
  reload: () => void;
}

/** Run `load` on mount and whenever it changes. Late replies from an old run are ignored. */
export function useLoad<T>(load: () => Promise<T>): LoadState<T> {
  const [data, setData] = useState<T | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  const loaded = useRef(load);

  useEffect(() => {
    let current = true;
    // Something else to load: never show the old one. Reloading the same thing keeps it.
    if (loaded.current !== load) setData(null);
    loaded.current = load;
    setFailed(false);
    load().then(
      (result) => current && setData(result),
      () => current && setFailed(true),
    );
    return () => {
      current = false;
    };
  }, [load, attempt]);

  const reload = useCallback(() => setAttempt((n) => n + 1), []);
  return { data, failed, reload };
}
