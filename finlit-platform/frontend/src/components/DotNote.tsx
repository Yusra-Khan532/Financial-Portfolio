// Task #725 (company report pack of 14 Dec 2026, changes 24 and 29): a long grey note or an "In simple words" box no longer takes lines of its own.
// It is a small dot at the end of the line that introduces that part (a section's title or description, a card's heading); pointing at the dot,
// moving the keyboard focus to it or tapping it opens the full text in a small box that fades in place beside it (it never slides in from a side).
// One base (DotPop) and two faces:
//   NoteDot   a grey dot for a long note (2+ lines), titled "Notes" unless another title is given;
//   SimpleDot a coloured dot (gold, green or amber, as the box was) titled "In simple words".
// The styles are shared in styles/dotnote.css. A tap keeps the box open until a tap outside it, Escape or a scroll; hover and focus open it as long
// as the pointer or the focus is on the dot or the box.
import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { placeFloating } from "../lib/floating";
import "../styles/dotnote.css";

export type DotTone = "note" | "info" | "good" | "warn";

type DotPopProps = {
  /** The box's small upper-case title (also the dot's spoken name unless `label` is given). */
  title: string;
  tone: DotTone;
  /** The spoken name of the dot; defaults to the title. */
  label?: string;
  className?: string;
  children: ReactNode;
};

export function DotPop({ title, tone, label, className, children }: DotPopProps) {
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null), pop = useRef<HTMLDivElement>(null);
  const leave = useRef(0), touched = useRef(false), touchPress = useRef(false), over = useRef(false);
  const id = useId();
  const show = useCallback(() => { window.clearTimeout(leave.current); setOpen(true); }, []);
  const hide = useCallback((now?: boolean) => {
    window.clearTimeout(leave.current);
    if (now) { touched.current = false; setOpen(false); return; }
    if (touched.current) return;
    leave.current = window.setTimeout(() => { if (!over.current) setOpen(false); }, 160);
  }, []);
  useEffect(() => () => window.clearTimeout(leave.current), []);
  useLayoutEffect(() => {
    const b = btn.current, p = pop.current; if (!open || !b || !p) return;
    p.style.maxHeight = "";
    const pl = placeFloating(b, p, { whole: true });
    p.style.left = pl.left + "px"; p.style.top = pl.top + "px"; p.style.maxHeight = pl.maxH + "px";
  }, [open]);
  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") hide(true); };
    const outside = (e: PointerEvent) => { const t = e.target as Node | null; if (t && !pop.current?.contains(t) && !btn.current?.contains(t)) hide(true); };
    const scroll = () => hide(true);
    addEventListener("keydown", key); addEventListener("pointerdown", outside, true); addEventListener("scroll", scroll, { passive: true });
    return () => { removeEventListener("keydown", key); removeEventListener("pointerdown", outside, true); removeEventListener("scroll", scroll); };
  }, [open, hide]);
  return (
    <>
      <button ref={btn} type="button" className={"dn-dot dn-" + tone + (className ? " " + className : "")} aria-label={label ?? title} aria-expanded={open}
        aria-describedby={open ? id : undefined}
        onPointerDown={(e) => { touchPress.current = e.pointerType === "touch"; }}
        onMouseEnter={show} onMouseLeave={() => hide()} onFocus={show} onBlur={() => hide()}
        onClick={(e) => { e.preventDefault(); e.stopPropagation(); if (touchPress.current) { touched.current = !(open && touched.current); setOpen(touched.current); return; } touched.current = true; setOpen(true); }}>
        <i aria-hidden="true" />
      </button>
      {open && typeof document !== "undefined" && createPortal(
        <div ref={pop} id={id} role="tooltip" className={"dn-pop dn-" + tone} onMouseEnter={() => { over.current = true; window.clearTimeout(leave.current); }} onMouseLeave={() => { over.current = false; hide(); }}>
          <b className="dn-t">{title}</b>
          <div className="dn-b">{children}</div>
        </div>, document.body)}
    </>
  );
}

/** A long grey note behind a small grey dot (change 29). */
export function NoteDot({ title = "Notes", label, children }: { title?: string; label?: string; children: ReactNode }) {
  return <DotPop title={title} tone="note" label={label ?? title}>{children}</DotPop>;
}

/** "In simple words" behind a small coloured dot next to the heading (change 24); the tone keeps the box's colour. */
export function SimpleDot({ tone = "info", children }: { tone?: "info" | "good" | "warn"; children: ReactNode }) {
  return <DotPop title="In simple words" tone={tone}>{children}</DotPop>;
}
