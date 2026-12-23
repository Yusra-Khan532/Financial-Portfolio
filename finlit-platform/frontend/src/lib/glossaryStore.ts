// S6 (task #666): what the Glossary's pages read. The whole Glossary (1,273 terms, about 170 KB compressed) is lib/glossary, which hands itself in
// here when it loads. A term's own page needs one term and the page's counts, so it draws from the term's small part (lib/glossaryShard) and reads the
// whole only when someone is on the page (the search, the topics, a bookmark). A search engine's renderer fetches 5 KB for each of the 1,273 pages.
import { useSyncExternalStore } from "react";
import type { Term } from "./glossary";
import { withRetry } from "./resilience";
import { shardOf } from "./glossaryShard";

export type Whole = { TERMS: Term[]; search: (q: string, pool?: Term[]) => Term[] };
let whole: Whole | null = null;
const terms = new Map<string, Term>();
const listeners = new Set<() => void>();
const subscribe = (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; };
const now = () => whole;

/** Called once by lib/glossary when it has loaded. */
export function haveWhole(w: Whole): void { whole = w; listeners.forEach((f) => f()); }
/** The whole Glossary, or null until it is in; the page draws again when it is. */
export const useWhole = (): Whole | null => useSyncExternalStore(subscribe, now, now);
export const loadWhole: () => Promise<unknown> = withRetry(() => import("./glossary"));
/** A term whose part is in (or null). */
export const termInPart = (id: string): Term | undefined => terms.get(id);

/** What the page at this address needs before it can draw: a term's part on the term's own page; the whole Glossary anywhere else, or when no term has
 *  that id. */
export async function primeGlossary(path: string): Promise<void> {
  if (whole) return;
  const m = /\/glossary\/([^/]+)\/?$/.exec(path);
  if (m) {
    const { parts } = await import("virtual:glossary-shards");
    for (const t of (await parts[shardOf(m[1])]()).default) terms.set(t.id, t);
    if (terms.has(m[1])) return;
  }
  await loadWhole();
}
