// Task #710 part B: the i buttons of the Industries and Calendar views (pack 02: one open at a time; Esc, × or a click outside closes it; on a phone it
// opens as a bottom sheet). A view holds one TipScope; every i, the "4 things to know" panel and the phone sheets share its one "open" slot.
import { InfoButton } from "../../InfoButton";
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

/** True at phone width (the pack's phone board is 390 px; the desktop table needs more than 720 px). */
export const PHONE_MQ = "(max-width: 720px)";
export function useNarrow(): boolean {
  const mq = () => (typeof window !== "undefined" && typeof window.matchMedia === "function" ? window.matchMedia(PHONE_MQ) : null);
  const [on, setOn] = useState(() => mq()?.matches ?? false);
  useEffect(() => {
    const m = mq(); if (!m) return;
    const f = () => setOn(m.matches); f();
    m.addEventListener?.("change", f);
    return () => m.removeEventListener?.("change", f);
  }, []);
  return on;
}

type Ctx = { open: string | null; setOpen: (id: string | null) => void };
const TipCtx = createContext<Ctx>({ open: null, setOpen: () => {} });
export const useTipSlot = () => useContext(TipCtx);

/** One open thing at a time in this view; Esc closes it. */
export function TipScope({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(null); };
    document.addEventListener("keydown", k);
    return () => document.removeEventListener("keydown", k);
  }, [open]);
  return <TipCtx.Provider value={{ open, setOpen }}>{children}</TipCtx.Provider>;
}

/** Closes `id` on a press outside `inside` (and outside any element marked data-b7-pop, the floating box itself). */
export function useOutside(id: string, inside: React.RefObject<HTMLElement | null>) {
  const { open, setOpen } = useTipSlot();
  useEffect(() => {
    if (open !== id) return;
    const f = (e: Event) => {
      const t = e.target as HTMLElement | null;
      if (!t || inside.current?.contains(t) || t.closest?.("[data-b7-pop]")) return;
      setOpen(null);
    };
    document.addEventListener("mousedown", f); document.addEventListener("touchstart", f);
    return () => { document.removeEventListener("mousedown", f); document.removeEventListener("touchstart", f); };
  }, [open, id, inside, setOpen]);
}

export type TipBody = { t: string; b: string; rows?: [string, string][]; foot?: string };

/** A bottom sheet (phone): a dimmed page and a panel at the foot of the screen. */
export function Sheet({ title, onClose, head, children }: { title: string; onClose: () => void; head?: ReactNode; children: ReactNode }) {
  return createPortal(<div className="r7b" data-b7-pop="">
    <div className="b7-scrim" onClick={onClose} aria-hidden="true" />
    <div className="b7-sheet" role="dialog" aria-modal="true" aria-label={title}>
      <div className="b7-sh-h"><b>{title}</b>{head}<button type="button" className="b7-x" aria-label="Close" onClick={onClose}>×</button></div>
      <div className="b7-sh-b">{children}</div>
    </div>
  </div>, document.body);
}

function TipText({ tip }: { tip: TipBody }) {
  return <>
    <p>{tip.b}</p>
    {tip.rows?.length ? <div className="b7-tip-g">{tip.rows.map(([a, b]) => <div key={a} className="b7-tip-r"><span>{a}</span><b>{b}</b></div>)}</div> : null}
    {tip.foot ? <p className="b7-tip-f">{tip.foot}</p> : null}
  </>;
}

/** The i: an 18 px round button; its text opens under it (desktop, placed inside the screen) or as a bottom sheet (phone). */
export function I7({ id, tip, label, small, up }: { id: string; tip: TipBody; label?: string; small?: boolean; up?: boolean }) {
  const { open, setOpen } = useTipSlot();
  const narrow = useNarrow();
  const btn = useRef<HTMLButtonElement>(null);
  const on = open === id;
  useOutside(id, btn);
  const [pos, setPos] = useState<{ top: number; left: number; up: boolean } | null>(null);
  const place = useCallback(() => {
    const r = btn.current?.getBoundingClientRect(); if (!r) return;
    const w = Math.min(340, window.innerWidth - 16);
    const left = Math.max(8, Math.min(r.left - 14, window.innerWidth - w - 8));
    setPos({ top: up ? r.top - 8 : r.bottom + 8, left, up: !!up });   // viewport coordinates: the box is position: fixed, moved again on every scroll
  }, [up]);
  useLayoutEffect(() => {
    if (!on || narrow) return;
    place();
    window.addEventListener("resize", place); window.addEventListener("scroll", place, true);
    return () => { window.removeEventListener("resize", place); window.removeEventListener("scroll", place, true); };
  }, [on, narrow, place]);
  const close = () => setOpen(null);
  return <>
    <InfoButton ref={btn} className={"b7-ib" + (small ? " sm" : "") + (on ? " on" : "")} label={label ?? `About ${tip.t.toLowerCase()}`} aria-expanded={on}
      onClick={(e) => { e.stopPropagation(); setOpen(on ? null : id); }} />
    {on && (narrow ? <Sheet title={tip.t} onClose={close}><TipText tip={tip} /></Sheet>
      : pos && createPortal(<div className="r7b" data-b7-pop="">
        <div className={"b7-tip" + (pos.up ? " up" : "")} role="dialog" aria-label={tip.t} style={{ top: pos.top, left: pos.left }}>
          <div className="b7-tip-h"><b>{tip.t}</b><button type="button" className="b7-x" aria-label="Close" onClick={close}>×</button></div>
          <TipText tip={tip} />
        </div></div>, document.body))}
  </>;
}
