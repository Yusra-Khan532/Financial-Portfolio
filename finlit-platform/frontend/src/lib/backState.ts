// Task #927 (point 13): Back from the offer-document reader opens the page the reader left exactly as it was: the same place, and the same choices that
// live only on the page (a quick filter, the rows opened with "Show more", an open details panel). Choices in the address come back on their own.
// Kept for that one way back: taken down when the reader goes Back, dropped when they go anywhere else. Nothing leaves the browser tab (sessionStorage).
import { useEffect, useState, type Dispatch, type SetStateAction } from "react";
import { useLocation } from "react-router";

type Left = { path: string; key: string; y: number; st: Record<string, unknown> };
const AT = "finlit-reader-back";
const now: Record<string, unknown> = {};
const read = (): Left | null => { try { return JSON.parse(sessionStorage.getItem(AT) || "null") as Left | null; } catch { return null; } };

/** The reader is about to open from this page (ReadDrhp's click). */
export function leaveForReader(path: string, key: string): void {
  try {
    sessionStorage.setItem(AT, JSON.stringify({ path, key, y: Math.round(window.scrollY), st: now } satisfies Left));
    window.history.scrollRestoration = "manual";       // this entry's: the browser's own restoring would move the page after ours
  } catch { /* storage off: Back opens the page at the top */ }
}
/** What was left on this page's history entry, or null. */
export const leftAt = (path: string, key: string): Left | null => { const l = read(); return l && l.path === path && l.key === key ? l : null; };
export function dropLeft(): void { try { sessionStorage.removeItem(AT); } catch { /* storage off */ } }

/** useState whose value comes back with Back from the reader. Values that JSON can hold only. */
export function useBackState<T>(name: string, initial: T | (() => T)): [T, Dispatch<SetStateAction<T>>] {
  const { pathname, key } = useLocation();
  const s = useState<T>(() => {
    const l = leftAt(pathname, key);
    return l && name in l.st ? (l.st[name] as T) : typeof initial === "function" ? (initial as () => T)() : initial;
  });
  const v = s[0];
  useEffect(() => { now[name] = v; return () => { delete now[name]; }; }, [name, v]);
  return s;
}
