import { useEffect, useState } from 'react';
import { issueOf, type Issue } from '../services/domain';

type Load<T> =
  | { state: 'loading' }
  | { state: 'ready'; value: T }
  | { state: 'error'; issue: Issue };
type Loader<T> = (signal: AbortSignal) => Promise<T>;
export function useResource<T>(load: Loader<T>) {
  const [attempt, setAttempt] = useState(0);
  const [last, setLast] = useState<{
    load: Loader<T>;
    attempt: number;
    data: Load<T>;
  }>();
  useEffect(() => {
    const controller = new AbortController();
    const publish = (data: Load<T>) => {
      if (!controller.signal.aborted) setLast({ load, attempt, data });
    };
    load(controller.signal).then(
      (value) => publish({ state: 'ready', value }),
      (e) => publish({ state: 'error', issue: issueOf(e) }),
    );
    return () => controller.abort();
  }, [load, attempt]);
  const data: Load<T> =
    last?.load === load && last.attempt === attempt
      ? last.data
      : { state: 'loading' };
  return { data, retry: () => setAttempt((n) => n + 1) };
}
