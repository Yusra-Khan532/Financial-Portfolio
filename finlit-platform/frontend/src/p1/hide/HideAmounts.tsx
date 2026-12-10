// Task #621, pack 04 (Hide amounts): the eye switch, the bar under the header and the hook a page uses. Behind the p1_hide switch (lib/features):
// with it off, nothing here draws and nothing is masked, so the five pages are exactly as before.
import { useEffect, useSyncExternalStore } from "react";
import { useFeature } from "../../lib/features";
import { holdMask, readHidden, setHidden, subscribe } from "./mask";
import "./hide.css";

const EYE = <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true" focusable="false"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" /><circle cx="12" cy="12" r="3" /></svg>;
const EYE_OFF = <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true" focusable="false"><path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-3.2 4.1M6.6 6.6C3.8 8.4 2 12 2 12s3.6 7 10 7a9.7 9.7 0 0 0 4.4-1" /><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" /></svg>;

/** Whether amounts are hidden on this device (false while the p1_hide switch is off for this reader), kept in step across the page's parts and tabs. */
export function useAmountsHidden(): boolean {
  const on = useFeature("p1_hide");
  const hidden = useSyncExternalStore(subscribe, readHidden, () => false);
  return on && hidden;
}

/** The page's mask: while amounts are hidden, every rupee amount inside its data-p1-hide parts reads "₹ ••••" (p1/hide/mask.ts). */
export function useAmountMask(): boolean {
  const hidden = useAmountsHidden();
  useEffect(() => (hidden ? holdMask() : undefined), [hidden]);
  return hidden;
}

// Alt+H on the five pages; ignored while typing in a box. One listener, however many switches a page draws.
let keyUsers = 0;
const onKey = (e: KeyboardEvent) => {
  const t = e.target as HTMLElement | null;
  if (t && (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable)) return;
  if (e.altKey && !e.ctrlKey && !e.metaKey && (e.code === "KeyH" || e.key === "h" || e.key === "H")) { e.preventDefault(); setHidden(!readHidden()); }
};

/** The eye switch, first in the header's buttons: "Hide amounts", and "Show amounts" (pressed) while they are hidden. Draws nothing while p1_hide is off. */
export function HideAmountsButton({ className = "" }: { className?: string }) {
  const on = useFeature("p1_hide");
  const hidden = useAmountMask();
  useEffect(() => {
    if (!on) return;
    if (keyUsers++ === 0) document.addEventListener("keydown", onKey);
    return () => { if (--keyUsers === 0) document.removeEventListener("keydown", onKey); };
  }, [on]);
  if (!on) return null;
  return (<span className="p1-root p1-inline" data-p1="hide">
    <button type="button" className={"p1-btn p1-eye " + className} aria-pressed={hidden} aria-keyshortcuts="Alt+H" title={`${hidden ? "Show" : "Hide"} amounts (Alt+H)`} onClick={() => setHidden(!hidden)}>
      {hidden ? EYE_OFF : EYE}<span>{hidden ? "Show amounts" : "Hide amounts"}</span><span className="p1-new" aria-hidden="true">New</span>
    </button></span>
  );
}

/** The bar under the header while amounts are hidden: where it applies, what stays, and Show amounts. */
export function HiddenAmountsBar() {
  const hidden = useAmountsHidden();
  if (!hidden) return null;
  return (
    <div className="p1-root" data-p1="hide">
      <div className="p1-hidebar" role="status">
        {EYE_OFF}
        <span><b>Amounts are hidden</b> on Dashboard, All my investments and the Equity, MF and ETF portfolios, on this device. Percentages, counts and scores stay.</span>
        <button type="button" className="p1-btn" onClick={() => setHidden(false)}>Show amounts</button>
      </div>
    </div>
  );
}
