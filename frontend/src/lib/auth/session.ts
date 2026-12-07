/**
 * Access-token session (D-012): kept in memory and mirrored to sessionStorage so a reload in
 * the same tab stays signed in, while closing the tab discards it. Never localStorage.
 */

const STORAGE_KEY = 'medirelay.session';

interface StoredSession {
  token: string;
  expiresAt: string;
}

let current: StoredSession | null = null;
let hydrated = false;
const listeners = new Set<() => void>();

function storage(): Storage | null {
  try {
    return typeof window === 'undefined' ? null : window.sessionStorage;
  } catch {
    return null;
  }
}

function isValid(session: StoredSession | null): session is StoredSession {
  if (!session || typeof session.token !== 'string' || typeof session.expiresAt !== 'string') {
    return false;
  }
  const expires = Date.parse(session.expiresAt);
  return Number.isFinite(expires) && expires > Date.now();
}

function hydrate(): void {
  if (hydrated) return;
  hydrated = true;
  const raw = storage()?.getItem(STORAGE_KEY);
  if (!raw) return;
  try {
    const parsed = JSON.parse(raw) as StoredSession;
    if (isValid(parsed)) current = parsed;
    else storage()?.removeItem(STORAGE_KEY);
  } catch {
    storage()?.removeItem(STORAGE_KEY);
  }
}

/** The bearer token, or null when absent or past its expiry. */
export function getAccessToken(): string | null {
  hydrate();
  if (!isValid(current)) {
    if (current) clearSession();
    return null;
  }
  return current.token;
}

export function setSession(token: string, expiresAt: string): void {
  hydrated = true;
  current = { token, expiresAt };
  storage()?.setItem(STORAGE_KEY, JSON.stringify(current));
}

/** Clears the token and tells subscribers (the auth provider) the session ended. */
export function clearSession(): void {
  hydrated = true;
  const had = current !== null;
  current = null;
  storage()?.removeItem(STORAGE_KEY);
  if (had) listeners.forEach((listener) => listener());
}

export function onSessionCleared(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Test helper: forget in-memory state so the next read re-hydrates from storage. */
export function resetSessionForTests(): void {
  current = null;
  hydrated = false;
  listeners.clear();
}
