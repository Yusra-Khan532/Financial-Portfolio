// Saved screener filters. Kept in this browser and mirrored to the account when signed in (see lib/sync.tsx).
import { useSyncExternalStore } from "react";
import type { State } from "./screener";
import { migrateStoredScreens } from "./sizeMigration";

/** `notify`: "Tell me when a company joins" (task #64, file 04): true sends a message after each close naming the companies that joined or left; false keeps the screen
 *  quiet; a screen saved before the choice existed has none, and the server keeps emailing it as before. */
/** `sizesMoved` (task #262): set by the server on a screen whose size filter it moved from Small to Micro on 20 Nov 2026; kept as sent. */
/** `converted` (task #283 PR D): set by the server on a screen it converted to FinLit Prism; `text` says what changed (the scales differ). Kept as sent. */
export type SavedScreen = { name: string; state: State; notify?: boolean; sizesMoved?: string | null; converted?: { on: string; was: string[]; text: string } | null };
const KEY = "finlit-saved-screens";
function read(): SavedScreen[] { try { const v = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(v) ? v : []; } catch { return []; } }

// task #262: a screen saved before 20 Nov 2026 with size "Small" (below ₹10,000 Cr then) is moved to "Micro" once (sizeMigration.ts)
let list: SavedScreen[] = typeof localStorage === "undefined" ? [] : migrateStoredScreens(KEY, read());
const subs = new Set<() => void>();
let onSave: ((s: SavedScreen[]) => void) | null = null;
const commit = (next: SavedScreen[], remote = false) => {
  list = next;
  try { localStorage.setItem(KEY, JSON.stringify(list)); } catch { /* private mode */ }
  subs.forEach((f) => f());
  if (!remote) onSave?.(list);
};

export const screens = {
  get: () => list,
  subscribe: (f: () => void) => { subs.add(f); return () => subs.delete(f); },
  save: (name: string, state: State, max: number, notify?: boolean) => commit([{ name, state, ...(notify === undefined ? {} : { notify }) }, ...list.filter((s) => s.name !== name)].slice(0, max)),
  setNotify: (name: string, notify: boolean) => commit(list.map((s) => (s.name === name ? { ...s, notify } : s))),
  remove: (name: string) => commit(list.filter((s) => s.name !== name)),
  /** task #660 T (08-ab4): Undo after a delete: the screen comes back whole, at the place it had (unless one of that name was saved since) */
  restore: (s: SavedScreen, at: number) => { if (list.some((x) => x.name === s.name)) return; const next = [...list]; next.splice(Math.max(0, Math.min(at, next.length)), 0, s); commit(next); },
  replace: (next: SavedScreen[]) => commit(next, true),
  onSave: (f: ((s: SavedScreen[]) => void) | null) => { onSave = f; },
};
export const useSavedScreens = () => useSyncExternalStore(screens.subscribe, screens.get, screens.get);
