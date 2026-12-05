// Task #537 C (dev pack 47 v4.4: J6, H3, I1, T13, 4.3d): the pieces the sector charts share.
//  - useBoxWidth: a chart is drawn at its box's real width (viewBox = width × height in px), so its text stays 12 px; redrawn when the box changes size. Where there is
//    no layout (jsdom, a panel not shown yet) the width is a fallback, so the chart still draws and redraws once the box has a size.
//  - textW: the width of a 12 px label, to place map names so they never overlap a dot, another name or a zone label.
//  - LETTER: the six states' letters, which the stylesheet colours (.spx-s-P … .spx-s-N: fill and background).
//  - TwoMarks: "6 months ▲ ahead · Last month ▼ losing" (T13), the sentence kept as its accessible name.
//  - useTT: the one hover/focus card of the pack (.spx-tt), placed beside the part pointed at.
// Describes, never advises.
import { useLayoutEffect, useState, type ReactNode } from "react";
import type { StateKey } from "../../../lib/sectorHistory";

export type Letter = "P" | "C" | "R" | "F" | "W" | "N";
export const LETTER: Record<StateKey, Letter> = { crash: "P", bouncing: "C", rising: "R", losing: "F", sold_off: "W", no_signal: "N" };

/** The width of the element the returned ref is set on, followed with a ResizeObserver. `fallback` while it has none. */
export function useBoxWidth<T extends HTMLElement>(fallback: number): [(el: T | null) => void, number, T | null] {
  const [el, setEl] = useState<T | null>(null), [w, setW] = useState(fallback);
  useLayoutEffect(() => {
    if (!el) return;
    const read = () => { const v = Math.round(el.clientWidth); if (v > 0) setW((p) => (p === v ? p : v)); };
    read();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, [el]);
  return [setEl, w, el];
}

let CTX: CanvasRenderingContext2D | null | undefined;
/** The width of a 12 px label in the page's font (a canvas measure in a browser; an estimate where there is none). */
export function textW(s: string, weight = 500, family = "Inter, system-ui, sans-serif"): number {
  if (CTX === undefined) {
    CTX = null;
    const jsdom = typeof navigator !== "undefined" && /jsdom/i.test(navigator.userAgent);   // no canvas there: the estimate below
    try { if (!jsdom && typeof document !== "undefined") CTX = document.createElement("canvas").getContext("2d"); } catch { CTX = null; }
  }
  if (CTX) { CTX.font = `${weight} 12px ${family}`; return CTX.measureText(s).width; }
  return s.length * (weight >= 600 ? 7 : 6.6);
}

/** A rectangle that a label may not cover. */
export type Box2 = { x: number; y: number; w: number; h: number };
export const hits = (b: Box2, list: Box2[]) => list.some((o) => b.x < o.x + o.w && b.x + b.w > o.x && b.y < o.y + o.h && b.y + b.h > o.y);

/** Places a name beside each dot, in order: right, left, above, below, then the four corners. A name with no free place is left off (counted in `hidden`). */
export function placeNames<T extends { id: string; text: string; cx: number; cy: number; strong?: boolean }>(pts: T[], r: number, area: { left: number; right: number; top: number; bottom: number }, taken: Box2[], family?: string) {
  const boxes = [...taken], out: { id: string; text: string; x: number; y: number; anchor: "start" | "end" | "middle"; strong: boolean }[] = [];
  let hidden = 0;
  for (const q of pts) {
    const lw = textW(q.text, q.strong ? 600 : 500, family), lh = 14, g = r + 5;
    const cand: [number, number, "start" | "end" | "middle"][] = [[q.cx + g, q.cy - lh / 2, "start"], [q.cx - g - lw, q.cy - lh / 2, "end"], [q.cx - lw / 2, q.cy - g - lh, "middle"], [q.cx - lw / 2, q.cy + g, "middle"],
      [q.cx + g - 2, q.cy - g - lh + 3, "start"], [q.cx + g - 2, q.cy + g - 3, "start"], [q.cx - g - lw + 2, q.cy - g - lh + 3, "end"], [q.cx - g - lw + 2, q.cy + g - 3, "end"]];
    const c = cand.find(([x, y]) => { const b = { x: x - 1, y: y - 1, w: lw + 2, h: lh + 2 }; return !(b.x < area.left + 2 || b.x + b.w > area.right - 2 || b.y < area.top + 1 || b.y + b.h > area.bottom - 1 || hits(b, boxes)); });
    if (!c) { hidden++; continue; }
    boxes.push({ x: c[0] - 1, y: c[1] - 1, w: lw + 2, h: lh + 2 });
    out.push({ id: q.id, text: q.text, x: c[2] === "start" ? c[0] : c[2] === "end" ? c[0] + lw : c[0] + lw / 2, y: c[1] + 11, anchor: c[2], strong: !!q.strong });
  }
  return { labels: out, hidden };
}

/** "N names are left off where dots sit close together." under a map. */
export const leftOff = (n: number) => (n ? `${n} ${n === 1 ? "name is" : "names are"} left off where dots sit close together. Point at a dot to see it.` : "");

/** T13: two time spans as two marks; the sentence they replace is the group's accessible name and its title. */
export function TwoMarks({ say, marks }: { say: string; marks: { k?: string; up: boolean | null; word: string }[] }) {
  return (
    <span className="spx-2w" role="group" title={say} aria-label={say}>
      {marks.map((m, i) => <span key={i} className={m.up == null ? "spx-2w-mx" : m.up ? "spx-2w-up" : "spx-2w-dn"}>{m.k && <small>{m.k}</small>}{m.word}</span>)}
    </span>
  );
}

/** The pack's shared hover/focus card (.spx-tt, fixed): show(el, content) beside an element, hide() on leave or blur. */
export function useTT() {
  const [tt, setTT] = useState<{ x: number; y: number; body: ReactNode } | null>(null);
  const show = (el: Element, body: ReactNode) => {
    const r = el.getBoundingClientRect(), vw = typeof window !== "undefined" ? window.innerWidth : 1440, w = 300;
    const x = r.right + 10 + w > vw ? Math.max(8, r.left - 10 - w) : r.right + 10;
    setTT({ x, y: Math.max(8, r.top), body });
  };
  const node = tt ? <div className="spx-tt" role="tooltip" style={{ left: tt.x, top: tt.y }}>{tt.body}</div> : null;
  return { show, hide: () => setTT(null), node, open: !!tt };
}
