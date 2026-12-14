// Task #710 (pack 02, top): the page's i buttons. One i is open at a time; Esc, the × or a click outside closes it. On a desktop it opens as a small card next to
// its button (drawn in a layer of its own, so no table, sticky heading or rounded card clips it); on a phone (760 px and narrower, the site's own phone width)
// every i opens as a bottom sheet. The same layer draws the page's other sheets (the phone's Filters sheet).
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type ComponentType, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { PHONE_Q, useMedia } from "../../header/shared";
import type { Tip } from "./tips";

type Ctx = { open: string | null; setOpen: (id: string | null) => void; phone: boolean };
const TipCtx = createContext<Ctx | null>(null);

export function TipProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState<string | null>(null);
  const phone = useMedia(PHONE_Q);
  const v = useMemo(() => ({ open, setOpen, phone }), [open, phone]);
  return <TipCtx.Provider value={v}>{children}</TipCtx.Provider>;
}
/** The open i (one for the whole page). Outside a provider (a part drawn on its own in a test) each i keeps its own state. */
export function useTips(): Ctx {
  const c = useContext(TipCtx);
  const [open, setOpen] = useState<string | null>(null);
  const phone = useMedia(PHONE_Q);
  return c ?? { open, setOpen, phone };
}

/** The text of one i: title, words, the small two-column table and the foot line. */
export function TipBody({ tip, onClose }: { tip: Tip; onClose: () => void }) {
  return <>
    <div className="r7-tip-h"><b>{tip.t}</b><button className="r7-x" type="button" aria-label="Close" onClick={onClose}>×</button></div>
    <p>{tip.b}</p>
    {tip.rows && tip.rows.length > 0 && <div className="r7-tip-g">{tip.rows.map(([a, b], i) => <div key={i} className="r7-tip-r"><span>{a}</span><b>{b}</b></div>)}</div>}
    {tip.foot && <p className="r7-tip-f">{tip.foot}</p>}
  </>;
}

const GAP = 8;
/** A card in the page's own layer, placed under (or over) the element `at`, kept inside the window, moved with the page as it scrolls. */
function Floating({ at, wide, up, label, onClose, children }: { at: HTMLElement; wide?: boolean; up?: boolean; label: string; onClose: () => void; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ left: number; top?: number; bottom?: number }>({ left: -9999, top: 0 });
  const place = useCallback(() => {
    const r = at.getBoundingClientRect(), vw = document.documentElement.clientWidth, vh = window.innerHeight;
    const w = box.current?.offsetWidth ?? (wide ? 540 : 340), h = box.current?.offsetHeight ?? 200;
    const left = Math.max(GAP, Math.min(r.left - 14, vw - w - GAP));
    const below = vh - r.bottom - GAP, above = r.top - GAP;
    const goUp = up ? above >= Math.min(h, 160) || above > below : below < h && above > below;
    setPos(goUp ? { left, bottom: vh - r.top + GAP } : { left, top: r.bottom + GAP });
  }, [at, wide, up]);
  useLayoutEffect(() => { place(); }, [place]);
  useEffect(() => {
    const f = () => place();
    window.addEventListener("scroll", f, true); window.addEventListener("resize", f);
    return () => { window.removeEventListener("scroll", f, true); window.removeEventListener("resize", f); };
  }, [place]);
  useOutside([box, { current: at }], onClose);
  return createPortal(
    <div className="r7 r7-layer"><div ref={box} className={"r7-tip" + (wide ? " wide" : "")} role="dialog" aria-label={label} style={{ left: pos.left, top: pos.top, bottom: pos.bottom }}>{children}</div></div>,
    document.body);
}

/** Esc and a press outside `refs` close. */
function useOutside(refs: { current: HTMLElement | null }[], onClose: () => void) {
  const close = useRef(onClose); close.current = onClose;
  useEffect(() => {
    const down = (e: PointerEvent) => { const t = e.target as Node; if (!refs.some((r) => r.current?.contains(t))) close.current(); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") close.current(); };
    document.addEventListener("pointerdown", down, true); document.addEventListener("keydown", key);
    return () => { document.removeEventListener("pointerdown", down, true); document.removeEventListener("keydown", key); };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
}

/** A bottom sheet over a dimmed page (phone): the i's, the Filters sheet. The page behind does not scroll while it is open. */
export function Sheet({ label, onClose, children, foot, title, cls }: { label: string; onClose: () => void; children: ReactNode; foot?: ReactNode; title?: ReactNode; cls?: string }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", key);
    const html = document.documentElement, before = html.style.overflow;
    html.style.overflow = "hidden";
    box.current?.focus();
    return () => { document.removeEventListener("keydown", key); html.style.overflow = before; };
  }, [onClose]);
  return createPortal(
    <div className="r7 r7-layer">
      <div className="r7-scrim" onClick={onClose} aria-hidden="true" />
      <div ref={box} className={"r7-sheet" + (cls ? " " + cls : "")} role="dialog" aria-modal="true" aria-label={label} tabIndex={-1}>
        {title != null && <div className="r7-sh-h"><b>{title}</b><button className="r7-x" type="button" aria-label="Close" onClick={onClose}>×</button></div>}
        <div className="r7-sh-b">{children}</div>
        {foot && <div className="r7-sh-f">{foot}</div>}
      </div>
    </div>, document.body);
}

/** The i button. `tip`: the text; or `Body`: a part that works its text out when the i opens (so a figure it needs is read only then). */
export function I({ id, label, tip, Body, wide, up, sm, text, cls, children }: { id: string; label: string; tip?: Tip; Body?: ComponentType<{ onClose: () => void }>; wide?: boolean; up?: boolean; sm?: boolean; text?: ReactNode; cls?: string; children?: ReactNode }) {
  const { open, setOpen, phone } = useTips();
  const btn = useRef<HTMLButtonElement>(null);
  const on = open === id;
  const close = useCallback(() => setOpen(null), [setOpen]);
  const content = tip ? <TipBody tip={tip} onClose={close} /> : Body ? <Body onClose={close} /> : null;
  return <>
    <button ref={btn} className={children ? cls : (text ? "r7-ilink" : "r7-ib" + (sm ? " sm" : "")) + (cls ? " " + cls : "")} type="button" aria-label={children ? undefined : label} aria-expanded={on} aria-haspopup="dialog"
      onClick={(e) => { e.stopPropagation(); setOpen(on ? null : id); }}>{children ?? (text ? <>{text}<span className={"r7-ib" + (sm ? " sm" : "")} aria-hidden="true">i</span></> : "i")}</button>
    {on && (phone ? <Sheet label={tip?.t ?? label} onClose={close} cls="r7-tipsheet"><div className="r7-tip in-sheet">{content}</div></Sheet>
      : btn.current && <Floating at={btn.current} wide={wide || tip?.wide} up={up} label={tip?.t ?? label} onClose={close}>{content}</Floating>)}
  </>;
}

/** A small menu under a button (Add to calendar, Columns on a narrow screen): one open at a time with the i's; Esc and a press outside close it. */
export function Menu({ id, button, children, cls }: { id: string; button: (p: { open: boolean; toggle: () => void }) => ReactNode; children: (close: () => void) => ReactNode; cls?: string }) {
  const { open, setOpen } = useTips();
  const wrap = useRef<HTMLDivElement>(null);
  const on = open === id;
  const close = useCallback(() => setOpen(null), [setOpen]);
  return <div ref={wrap} className={"r7-menu-w" + (cls ? " " + cls : "")}>
    {button({ open: on, toggle: () => setOpen(on ? null : id) })}
    {on && <MenuBox wrap={wrap} onClose={close}>{children(close)}</MenuBox>}
  </div>;
}
function MenuBox({ wrap, onClose, children }: { wrap: { current: HTMLElement | null }; onClose: () => void; children: ReactNode }) {
  useOutside([wrap], onClose);
  return <div className="r7-menu" role="menu">{children}</div>;
}
