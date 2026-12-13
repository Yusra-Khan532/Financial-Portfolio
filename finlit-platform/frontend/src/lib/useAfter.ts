import { useEffect, useState } from "react";

/** Task #660 (A1b): true once `busy` has turned false, or after `ms` at the latest, and true from then on. A page uses it to ask for something it can
 *  show later (the Equity portfolio's Discover themes) only after its own boxes have their answers, so the two do not compete when the page opens. */
export function useAfter(busy: boolean, ms: number): boolean {
  const [on, setOn] = useState(false);
  useEffect(() => {
    if (on) return;
    if (!busy) { setOn(true); return; }
    const t = setTimeout(() => setOn(true), ms);
    return () => clearTimeout(t);
  }, [busy, ms, on]);
  return on;
}
