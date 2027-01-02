// Task #532 (dev pack 44c, L1 and L2): the company report's top area comes in two layouts the reader chooses between, "Full view" (the default) and
// "Side by side". The choice is kept per browser in localStorage ("finlit-report-layout": "full" or "side"), applies on every company page and follows
// in other open tabs (the storage event). If storage is blocked it lasts for the page. Below 1,180 px wide (where the two columns would only stand one under the other) the page always shows Full view and the
// control is hidden (styles/task532b.css does the same with a media query); the saved choice is kept and comes back on a wider screen.
// The state is written as two attributes on .co-report (the shell's class for /stocks/{symbol}), which scope the CSS:
//   data-layout="full" | "side"   what the page shows (the reader's choice from 1,180 px, "full" below)
//   data-prism-card="open"        side by side only: the full FinLit Prism card shown under the two columns ("Show the Prism card"; not remembered)
import { useCallback, useEffect, useState, type RefObject } from "react";

export type ReportLayout = "full" | "side";
export const LAYOUT_KEY = "finlit-report-layout";
/** The width from which the reader's choice applies; narrower, the page is always Full view. */
export const WIDE_QUERY = "(min-width: 1180px)";

/** The saved choice: "side" only when that is what is stored; anything else (nothing, blocked storage, an unknown value) is Full view. */
export function readLayout(): ReportLayout {
  try { return localStorage.getItem(LAYOUT_KEY) === "side" ? "side" : "full"; } catch { return "full"; }
}
export function saveLayout(v: ReportLayout): void {
  try { localStorage.setItem(LAYOUT_KEY, v); } catch { /* storage blocked: the choice lasts for the page */ }
}

/** True when the window is 1,180 px or wider (true where the browser cannot say, as on a server render). */
export function useWide(): boolean {
  const mq = () => (typeof window !== "undefined" && typeof window.matchMedia === "function" ? window.matchMedia(WIDE_QUERY) : null);
  const [wide, setWide] = useState(() => mq()?.matches ?? true);
  useEffect(() => {
    const m = mq(); if (!m) return;
    const on = () => setWide(m.matches);
    on();
    m.addEventListener?.("change", on);
    return () => m.removeEventListener?.("change", on);
  }, []);
  return wide;
}

export type LayoutState = {
  /** the reader's choice */
  layout: ReportLayout;
  /** what the page shows: the choice from 1,180 px, Full view below */
  shown: ReportLayout;
  wide: boolean;
  setLayout: (v: ReportLayout) => void;
  /** side by side: the full Prism card opened under the two columns */
  cardOpen: boolean;
  setCardOpen: (v: boolean) => void;
};

/** The reader's layout, kept in localStorage and written on the nearest .co-report above `at` (data-layout, data-prism-card). */
export function useReportLayout(at: RefObject<HTMLElement | null>): LayoutState {
  const [layout, setChoice] = useState<ReportLayout>(readLayout);
  const [cardOpen, setCardOpen] = useState(false);
  const wide = useWide();
  const setLayout = useCallback((v: ReportLayout) => { setChoice(v); setCardOpen(false); saveLayout(v); }, []);   // a change of layout closes the card
  // another tab changed the choice
  useEffect(() => {
    const on = (e: StorageEvent) => { if (e.key === LAYOUT_KEY || e.key === null) { setChoice(readLayout()); setCardOpen(false); } };
    addEventListener("storage", on);
    return () => removeEventListener("storage", on);
  }, []);
  useEffect(() => {
    const root = at.current?.closest<HTMLElement>(".co-report");
    if (!root) return;
    const shown = wide ? layout : "full";
    root.setAttribute("data-layout", shown);
    if (shown === "side" && cardOpen) root.setAttribute("data-prism-card", "open"); else root.removeAttribute("data-prism-card");
    return () => { root.removeAttribute("data-layout"); root.removeAttribute("data-prism-card"); };
  }, [at, layout, wide, cardOpen]);
  return { layout, shown: wide ? layout : "full", wide, setLayout, cardOpen: layout === "side" && cardOpen, setCardOpen };
}
