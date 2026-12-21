import { useCallback, useEffect, useRef, useState } from "react";

export interface Polled<T> { data: T | undefined; error: string | null; loading: boolean; reload: () => void }

/** Calls `fn` immediately and then every `ms`. Keeps the last good data on error. Pauses while the tab is hidden. */
export function usePoll<T>(fn: () => Promise<T>, ms: number): Polled<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const fnRef = useRef(fn);
  fnRef.current = fn;
  const alive = useRef(true);

  const run = useCallback(async () => {
    try {
      const d = await fnRef.current();
      if (!alive.current) return;
      setData(d);
      setError(null);
    } catch (e) {
      if (alive.current) setError(e instanceof Error ? e.message : String(e));
    } finally {
      if (alive.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    alive.current = true;
    void run();
    const t = setInterval(() => { if (!document.hidden) void run(); }, ms);
    return () => { alive.current = false; clearInterval(t); };
  }, [run, ms]);

  return { data, error, loading, reload: () => void run() };
}
