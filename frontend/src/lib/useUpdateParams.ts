import { useSearchParams } from 'react-router';

/**
 * URL-backed filter state. `update` sets/clears keys and resets `page` unless it is
 * itself being changed.
 */
export function useUpdateParams() {
  const [params, setParams] = useSearchParams();
  function update(changes: Record<string, string | undefined>) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    if (!('page' in changes)) next.delete('page');
    setParams(next, { replace: true });
  }
  return [params, update] as const;
}
