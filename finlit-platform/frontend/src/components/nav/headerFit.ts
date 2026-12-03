// Task #499 (developer file 43, Part C): the signed-in header never wraps and its right zone never squeezes or overlaps the search. Measured, not guessed:
// after each render the header is checked and, while it does not fit, steps one level on (layout effects run before paint, so the steps never show);
// a new window width, menu position or plan starts again from level 0.
//
// Side menu (the search centred in the window, `minmax(R, 1fr) minmax(300px, 560px) minmax(R, 1fr)`, R the right zone's real width):
//   0  a centred box 300 to 560px wide; a Free member's Upgrade button with its label
//   1  the same, the Upgrade button as an icon (Free members only; others skip it)
//   2  a 240 to 360px box (fewer than 300px were left for a centred one)
//   3  the 40px search icon (windows under 900px)
// Top bar (the search takes what the menu leaves, 120 to 240px):
//   0  all seven items; Upgrade with its label        1  Funds and Learn & apps fold into More
//   2  the Upgrade button as an icon (Free only)      3  the search becomes the icon
//   4  Ask AI shows its icon only                      5  the items show their section icons (their names stay their labels and tooltips)
// A Free member's Upgrade label needs 160px left for the search in the top bar; everyone else's box needs 120px.
// Levels 4 and 5 are ours: measured, the pack's bar does not fit under about 1200px even with More and the search icon (its own prototype squeezes the
// item names there), and the pack asks that nothing wraps or overlaps at any width from 900 to 1920px.
import { useLayoutEffect, useRef, useState } from "react";

export type FitLevel = 0 | 1 | 2 | 3 | 4 | 5;
export type HeaderFit = { level: FitLevel; sw: number; desktop: boolean };
const PAD = 20, GAP = 16, CENTRE_MIN = 300, CENTRE_MAX = 560;

/** The centred box's width for a header `inner` px wide whose right zone is `r` px: min(560, what is left between two R columns). */
export const centreWidth = (inner: number, r: number) => Math.min(CENTRE_MAX, Math.floor(inner - 2 * r - 2 * GAP));
/** The search box's placeholder for its width (pack Part C). */
export function searchWords(mode: "side" | "top", level: FitLevel, sw: number): string {
  if (mode === "top" || level >= 2) return "Search";
  return sw >= 470 ? "Search stocks, funds, ETFs, news and pages" : "Search stocks, funds and pages";
}
/** Does the Ctrl K chip fit (a box 200px or wider)? */
export const showsChip = (mode: "side" | "top", level: FitLevel, sw: number) => level < 3 && (mode === "side" ? true : sw >= 200);

export function useHeaderFit(wrap: React.RefObject<HTMLElement | null>, on: boolean, mode: "side" | "top", free: boolean): HeaderFit {
  const [level, setLevel] = useState<FitLevel>(0);
  const [sw, setSw] = useState(CENTRE_MAX);
  const [width, setWidth] = useState(0);
  const [desktop, setDesktop] = useState(() => typeof matchMedia === "undefined" || !matchMedia("(max-width: 860px)").matches);
  const last = useRef("");
  useLayoutEffect(() => {
    const el = wrap.current;
    if (!on || !el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => { setWidth(el.clientWidth); setDesktop(!matchMedia("(max-width: 860px)").matches); });
    ro.observe(el);
    document.fonts?.ready.then(() => setWidth(-1)).catch(() => undefined);   // the words' widths change once the web font is in
    return () => ro.disconnect();
  }, [wrap, on]);
  // eslint-disable-next-line react-hooks/exhaustive-deps -- measured after every render on purpose; it settles in at most three steps
  useLayoutEffect(() => {
    const key = `${width}|${mode}|${free}`;
    if (key !== last.current) { last.current = key; if (level !== 0) { setLevel(0); return; } }
    const el = wrap.current;
    if (!on || !el || !desktop) return;
    const step = () => { if (level < (mode === "top" ? 5 : 3)) setLevel((level + 1) as FitLevel); };
    const inner = el.clientWidth - PAD * 2;
    const search = el.querySelector<HTMLElement>(":scope > .search");
    if (mode === "side") {
      if (innerWidth < 900 && level < 3) { setLevel(3); return; }
      if (level <= 1) {
        // R: from the first button after the search to the header's right padding
        let first: Element | null = search?.nextElementSibling ?? null;
        while (first && (first as HTMLElement).classList.contains("grow")) first = first.nextElementSibling;
        const r = first ? el.getBoundingClientRect().right - PAD - first.getBoundingClientRect().left : 0;
        const w = centreWidth(inner, r);
        if (w < CENTRE_MIN) { if (level === 0 && !free) setLevel(2); else step(); return; }
        if (w !== sw) setSw(w);
        return;
      }
      if (el.scrollWidth > el.clientWidth + 1) step();
      return;
    }
    // top bar
    const box = search && level < 3 ? search.offsetWidth : 999;
    if (box !== sw && level < 3) setSw(box);
    const need = free && level < 2 ? 160 : 120;
    const tight = el.scrollWidth > el.clientWidth + 1 || box < need;
    if (tight) { if (level === 1 && !free) setLevel(3); else step(); }
  });
  return { level, sw, desktop };
}
