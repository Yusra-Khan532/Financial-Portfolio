// Phase 2: a page can add one group of questions to its "Questions about this page" box (components/PageFaqs.tsx shows it after the page's own
// questions). Pack 04 registers "Compare two figures" on /query-builder while the p2_compare switch is on; with nothing registered the box is today's.
import { useSyncExternalStore } from "react";

export type FaqGroup = { id: string; title: string; items: { q: string; a: string }[] };
const groups = new Map<string, FaqGroup>();
const subs = new Set<() => void>();
let snap: ReadonlyMap<string, FaqGroup> = new Map();
const emit = () => { snap = new Map(groups); subs.forEach((f) => f()); };

/** Adds a questions group to the page at `path`, or takes it away with null. */
export function setFaqGroup(path: string, g: FaqGroup | null): void {
  if (g) groups.set(path, g); else groups.delete(path);
  emit();
}
export function useFaqGroup(path: string): FaqGroup | undefined {
  const m = useSyncExternalStore((f) => { subs.add(f); return () => { subs.delete(f); }; }, () => snap, () => snap);
  return m.get(path);
}
