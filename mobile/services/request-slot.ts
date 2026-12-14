// A single active request owns the result. An older task cannot publish after cancel or retry.
export function requestSlot() {
  let current: AbortController | null = null;
  return {
    begin() {
      if (current) return null;
      current = new AbortController();
      return current;
    },
    finish(owner: AbortController) {
      if (current !== owner) return false;
      current = null;
      return true;
    },
    cancel() {
      const old = current;
      current = null;
      old?.abort();
    },
  };
}
