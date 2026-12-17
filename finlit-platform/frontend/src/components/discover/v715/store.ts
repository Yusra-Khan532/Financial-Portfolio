// Task #715 (01 §5): "The view, open panel and toggles stay when switching tabs." The app remounts a page on every address (Layout's ErrorBoundary is
// keyed by the path), so the Discover choices live here, outside the page, for the visit. The Gold note's × is kept for the browser session (01 §4).
// Exported so the All companies view (v715b) can read "Only these" and the chosen list.
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { Lvl, LSort, Per, TSort } from "./figures";

export type UiState = {
  /** Themes */ tview: "cards" | "map"; tsort: TSort; per: Per; tmove: "" | "up" | "dn"; tq: string; topen: string; tlev: Lvl;
  /** What changed */ gopen: string;
  /** Sectors */ slev: "mac" | "sct" | "ind"; sview: "cards" | "map"; sopen: string; scopen: string; ssort: LSort; isort: LSort; iall: boolean; mapPct: boolean;
  /** Your names */ mset: "port" | "watch"; only: boolean; namesOpen: boolean;
};
export const UI_DEFAULT: UiState = {
  tview: "cards", tsort: "n", per: "m1y", tmove: "", tq: "", topen: "", tlev: "ind", gopen: "",
  slev: "mac", sview: "cards", sopen: "", scopen: "", ssort: "grp", isort: "n", iall: false, mapPct: false,
  mset: "port", only: false, namesOpen: false,
};
let state: UiState = { ...UI_DEFAULT };
const subs = new Set<() => void>();
export const getUi = () => state;
export function setUi(p: Partial<UiState>) { state = { ...state, ...p }; subs.forEach((f) => f()); }
export const resetUi = () => setUi({ ...UI_DEFAULT });
const subscribe = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };
export function useUiStore(): [UiState, (p: Partial<UiState>) => void] {
  const s = useSyncExternalStore(subscribe, getUi, getUi);
  return [s, setUi];
}

const NOTE_KEY = "finlit-d715-goldnote";
/** The Gold note's ×: hidden for this browser session (sessionStorage may be blocked: then for this visit). */
export function useGoldNote(): [boolean, () => void] {
  const [shut, setShut] = useState(() => { try { return sessionStorage.getItem(NOTE_KEY) === "1"; } catch { return false; } });
  const close = useCallback(() => { setShut(true); try { sessionStorage.setItem(NOTE_KEY, "1"); } catch { /* blocked: this visit */ } }, []);
  return [shut, close];
}

/** Phone layout (01 §12): bottom sheets, swipe tabs, 2 cards per row. */
export const PHONE_Q = "(max-width: 760px)";
export function usePhone(): boolean {
  const get = () => typeof matchMedia === "function" && matchMedia(PHONE_Q).matches;
  const [on, setOn] = useState(get);
  useEffect(() => {
    if (typeof matchMedia !== "function") return;
    const m = matchMedia(PHONE_Q), f = () => setOn(m.matches);
    f(); m.addEventListener?.("change", f);
    return () => m.removeEventListener?.("change", f);
  }, []);
  return on;
}

/** How many cards a row holds at this width: as many of `min` px as fit, between `lo` and `hi` (the panel opens under its row). */
export function useCols(min: number, lo: number, hi: number): [(el: HTMLElement | null) => void, number] {
  const [n, setN] = useState(hi);
  const ro = useRef<ResizeObserver | null>(null);
  const ref = useCallback((el: HTMLElement | null) => {
    ro.current?.disconnect(); ro.current = null;
    if (!el) return;
    const put = () => { const w = el.clientWidth; if (w > 0) setN(Math.max(lo, Math.min(hi, Math.floor((w + 10) / (min + 10))))); };
    put();
    if (typeof ResizeObserver !== "undefined") { ro.current = new ResizeObserver(put); ro.current.observe(el); }
  }, [min, lo, hi]);
  return [ref, n];
}
