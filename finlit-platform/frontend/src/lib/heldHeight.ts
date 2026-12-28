// Task #660 (M9): on a phone the dashboard's sections stand one under another and grew as they loaded (Market today from 619 to 1,228 px), so what the
// member read moved. Each section now starts with the height it had the last time in this browser (a measured height on a first visit), and gives it up
// once its content has settled. Side by side on a wide screen the sections share a row's height and barely move, so nothing is held there.
import { useLayoutEffect, type RefObject } from "react";

const KEY = "finlit.dash.heights";
/** First visit on a phone: the loaded height of each section, measured at 390 px. */
export const FIRST: Record<string, number> = { money: 760, alerts: 620, week: 420, news: 600, brief: 500, market: 1200, global: 430 };
const HOLD_MS = 6000;

export function readHeights(): Record<string, number> {
  try { const v = JSON.parse(localStorage.getItem(KEY) || "{}"); return v && typeof v === "object" ? v : {}; } catch { return {}; }
}
/** The height to start with: the last one when it is a sane figure, else the measured one; 0 holds nothing. */
export const startHeight = (id: string, last: Record<string, number>): number => { const h = last[id]; return Number.isFinite(h) && h > 80 && h < 4000 ? h : FIRST[id] ?? 0; };

/** Holds the section's room while it loads. `on` is false for a folded section: it has only its heading. */
export function useHeldHeight(ref: RefObject<HTMLElement | null>, id: string, on: boolean): void {
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el || !on || typeof matchMedia !== "function" || !matchMedia("(max-width: 760px)").matches) return;
    const h = startHeight(id, readHeights());
    if (h) el.style.minHeight = `${h}px`;
    const t = setTimeout(() => {
      const top = el.getBoundingClientRect().top, before = el.offsetHeight;
      el.style.minHeight = "";
      const now = el.offsetHeight;
      if (now < before && top + before < 0) scrollBy(0, now - before);   // it stood above the screen: what is being read stays where it is
      try { localStorage.setItem(KEY, JSON.stringify({ ...readHeights(), [id]: now })); } catch { /* storage blocked: the measured heights next time */ }
    }, HOLD_MS);
    return () => { clearTimeout(t); el.style.minHeight = ""; };
  // the first show only: a section folded and opened again has its content
  }, [ref, id, on]);
}
