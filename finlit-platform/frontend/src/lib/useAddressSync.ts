// Keep the address in step with a tool page's settings, so a copied link reopens the same plan, but only once the visitor has changed something.
// Task #683: the SIP, DCF and EPS calculators wrote their settings into the address a quarter of a second after they loaded, so a crawler that
// draws the page saw /sip-calculator move to /sip-calculator?... at once. Bing listed /sip-calculator as "a redirect" that "cannot be indexed"
// (the founder's prompt P2, 13 Dec 2026), and Google found hundreds of such copies of /dcf and /compare.
import { useEffect, useRef } from "react";

type SetParams = (next: URLSearchParams, opts: { replace: boolean }) => void;

/** Write `query` into the address (no history entry) after `delay` ms, once it differs from the query the page opened with. */
export function useAddressSync(query: string, setParams: SetParams, delay = 250): void {
  const opened = useRef(query);
  const moved = useRef(false);
  useEffect(() => {
    if (!moved.current) {
      if (query === opened.current) return;   // nothing changed yet: the address stays as it was opened, plain or shared
      moved.current = true;
    }
    const t = window.setTimeout(() => setParams(new URLSearchParams(query), { replace: true }), delay);
    return () => window.clearTimeout(t);
  }, [query]);   // eslint-disable-line react-hooks/exhaustive-deps
}
