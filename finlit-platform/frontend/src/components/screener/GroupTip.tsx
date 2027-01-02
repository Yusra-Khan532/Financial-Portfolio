// Task #555 (advanced-screener v6, A3): the (i) on a table's group heading (Price, FinLit Prism, Sector reading, On this list, This screen; the main
// table's FinLit Prism). A dark note about 300 px wide under the (i); one at a time; it closes on the (i) again, Esc, a click elsewhere or a scroll. On a
// phone it opens as a sheet from the bottom. The note is drawn on the page (a portal, position: fixed), so the table's scroll box and its sticky copy of
// the header never clip or cover it. The main table's header copy (HeadStrip) passes a click to the real (i): the note then sits under whichever of the
// two the reader can see.
import { useEffect, useId, useRef, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import { InfoButton } from "../InfoButton";
import "../../styles/screener555.css";

/** The open note's id: one at a time across the page. */
let openId: string | null = null;
const subs = new Set<() => void>();
const setOpen = (id: string | null) => { openId = id; subs.forEach((f) => f()); };
const useOpenId = () => useSyncExternalStore((f) => { subs.add(f); return () => { subs.delete(f); }; }, () => openId, () => null);

export const PHONE_SHEET = 640;
/** A3: the (i) of FinLit Prism, in every list's table and in the main table. */
export const PRISM_TIP = "FinLit Prism reads a company two ways. Prism Fundamental rates its financial health from its filings, 0 to 100 (Strong, Healthy, Average, Weak, Poor). It is built from the 4 pillars beside it: Growth, Valuation, Quality and Safety index; a higher Safety index means lower risk. Short term and Long term show which way the price has been moving.";
/** Where the note goes: under the (i) the reader can see (the button itself, or its twin in the sticky header copy), kept on screen. */
function anchor(btn: HTMLElement, label: string): DOMRect {
  const inView = (r: DOMRect) => r.width > 0 && r.bottom > 0 && r.top < window.innerHeight;
  const twins = [...document.querySelectorAll<HTMLElement>(`.sxp-head [aria-label="${label.replace(/["\\]/g, "\\$&")}"]`)];
  const own = btn.getBoundingClientRect();
  const stuck = twins.map((t) => t.getBoundingClientRect()).find((r) => inView(r) && (!inView(own) || r.top > own.top + 1));
  return stuck ?? own;
}

export function GroupTip({ name, text }: { name: string; text: string }) {
  const id = useId(), open = useOpenId() === id, btn = useRef<HTMLButtonElement>(null), note = useRef<HTMLDivElement>(null);
  const label = `About ${name}`;
  useEffect(() => {
    if (!open) return;
    const place = () => {
      const b = btn.current, n = note.current;
      if (!b || !n) return;
      if (window.innerWidth <= PHONE_SHEET) { n.classList.add("is-sheet"); n.style.cssText = ""; return; }
      const r = anchor(b, label), w = Math.min(300, window.innerWidth - 24);
      n.style.cssText = `left:${Math.round(Math.min(Math.max(12, r.left - 14), window.innerWidth - w - 12))}px;top:${Math.round(r.bottom + 8)}px;width:${w}px`;
      // task #659 (09-ph1): near the bottom of the window it opens above the (i), or as low as still fits, never past the edge
      const h = n.getBoundingClientRect().height, vh = window.innerHeight;
      if (r.bottom + 8 + h > vh - 8) n.style.top = `${Math.round(r.top - 8 - h >= 8 ? r.top - 8 - h : Math.max(8, vh - 8 - h))}px`;
    };
    place();
    // the browser may scroll the (i) into view as it takes the focus, and the sticky header copy follows the table's sideways scroll: neither is the
    // reader scrolling, so the note moves with them instead of closing
    const opened = performance.now();
    const away = (e: Event) => { const t = e.target as Node; if (note.current?.contains(t) || btn.current?.contains(t)) return; if ((t as HTMLElement).closest?.(".sxp-head")) return; setOpen(null); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); setOpen(null); btn.current?.focus(); } };
    const scroll = (e: Event) => {
      const t = e.target;
      if (note.current && t instanceof Node && note.current.contains(t)) return;
      if (performance.now() - opened < 400 || (t instanceof Element && t.classList.contains("sxp-head"))) { place(); return; }
      setOpen(null);
    };
    document.addEventListener("mousedown", away, true); document.addEventListener("touchstart", away, true); document.addEventListener("keydown", key, true);
    window.addEventListener("scroll", scroll, true); window.addEventListener("resize", scroll);
    return () => {
      document.removeEventListener("mousedown", away, true); document.removeEventListener("touchstart", away, true); document.removeEventListener("keydown", key, true);
      window.removeEventListener("scroll", scroll, true); window.removeEventListener("resize", scroll);
    };
  }, [open, label]);
  useEffect(() => () => { if (openId === id) setOpen(null); }, [id]);
  return (
    <span className="psx-ib fl-gtip">
      <InfoButton ref={btn} className="psx-i" label={label} aria-expanded={open} aria-controls={open ? id + "n" : undefined}
        onClick={(e) => { e.stopPropagation(); setOpen(open ? null : id); }} />
      {open && typeof document !== "undefined" && createPortal(<div ref={note} id={id + "n"} className="fl-tip" role="note">{text}</div>, document.body)}
    </span>);
}
