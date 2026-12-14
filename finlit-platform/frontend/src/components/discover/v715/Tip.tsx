// Task #715 (02, d20): the page's i buttons. The site's one info button (components/InfoButton), "About <name>" as its spoken name; its box holds the
// heading, × and the text (340 px). One opens at a time; Escape, × or a click outside closes it and gives focus back. On a phone it opens as a bottom
// sheet (01 §12). The box is drawn in a portal at a fixed place worked out from the button, so it never runs outside a card or the screen.
import { createContext, useContext, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { InfoButton } from "../../InfoButton";
import { tipText, TIP_CTX_DEFAULT, type TipCtx, type TipKey } from "./tips";
import { usePhone } from "./store";

export const TipCtxC = createContext<TipCtx>(TIP_CTX_DEFAULT);
let closeOpen: (() => void) | null = null;
/** Closes whatever i or hover box is open (a new one opening does the same). */
export const closeTips = () => { closeOpen?.(); closeOpen = null; };

export function Tip({ k, small }: { k: TipKey; small?: boolean }) {
  const ctx = useContext(TipCtxC), [head, body] = tipText(k, ctx);
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null), box = useRef<HTMLDivElement>(null), id = useId(), phone = usePhone();
  const closer = useRef<() => void>(() => setOpen(false));
  const close = (focus: boolean) => { setOpen(false); if (closeOpen === closer.current) closeOpen = null; if (focus) btn.current?.focus(); };
  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); close(true); } };
    const down = (e: PointerEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !box.current?.contains(t)) close(false); };
    document.addEventListener("keydown", key);
    document.addEventListener("pointerdown", down, true);
    return () => { document.removeEventListener("keydown", key); document.removeEventListener("pointerdown", down, true); };
  }, [open]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { if (closeOpen === closer.current) closeOpen = null; }, []);
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null);
  useLayoutEffect(() => {
    if (!open || phone) return;
    const place = () => {
      const b = btn.current?.getBoundingClientRect(), el = box.current;
      if (!b || !el) return;
      const vw = document.documentElement.clientWidth, vh = window.innerHeight, w = el.offsetWidth, h = el.offsetHeight;
      const left = Math.max(8, Math.min(b.left - 16, vw - w - 8));
      const below = b.bottom + 8, top = below + h > vh - 8 && b.top - h - 8 > 8 ? b.top - h - 8 : below;
      setPos({ left, top });
    };
    place();
    addEventListener("scroll", place, { passive: true }); addEventListener("resize", place);
    return () => { removeEventListener("scroll", place); removeEventListener("resize", place); };
  }, [open, phone]);
  const toggle = () => { if (open) { close(true); return; } closeOpen?.(); closeOpen = closer.current; setPos(null); setOpen(true); };
  const content = <>
    <div className="d7-tip-h"><b id={id + "-h"}>{head}</b><button type="button" className="d7-x" aria-label="Close" onClick={() => close(true)}>×</button></div>
    <p>{body}</p>
  </>;
  return <>
    <InfoButton ref={btn} className={"d7-i" + (small ? " d7-sm" : "")} label={`About ${head.toLowerCase()}`} aria-expanded={open} aria-controls={open ? id : undefined} data-tip={k}
      onClick={(e) => { e.preventDefault(); e.stopPropagation(); toggle(); }} />
    {open && typeof document !== "undefined" && createPortal(phone
      ? <div className="d715 d7-scrim" onClick={() => close(false)}><div ref={box} id={id} className="d7-sheet d7-tipsheet" role="dialog" aria-labelledby={id + "-h"} onClick={(e) => e.stopPropagation()}>
        <span className="d7-grab" aria-hidden="true" />{content}</div></div>
      : <div ref={box} id={id} role="dialog" aria-labelledby={id + "-h"} className="d715 d7-tip" style={pos ? { left: pos.left, top: pos.top } : { left: -9999, top: 0 }}>{content}</div>,
    document.body)}
  </>;
}

/** A bottom sheet (01 §12): max 84% tall, scrolls inside, × at the top right, the main button pinned at the bottom. Escape and the backdrop close it. */
export function Sheet({ title, sub, onClose, foot, children }: { title: ReactNode; sub?: ReactNode; onClose: () => void; foot?: ReactNode; children: ReactNode }) {
  const id = useId(), ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", key);
    const html = document.documentElement, was = html.style.overflow; html.style.overflow = "hidden";
    ref.current?.focus();
    return () => { document.removeEventListener("keydown", key); html.style.overflow = was; };
  }, [onClose]);
  if (typeof document === "undefined") return null;
  return createPortal(<div className="d715 d7-scrim" onClick={onClose}>
    <div ref={ref} tabIndex={-1} className="d7-sheet" role="dialog" aria-modal="true" aria-labelledby={id} onClick={(e) => e.stopPropagation()}>
      <span className="d7-grab" aria-hidden="true" />
      <div className="d7-sheet-h"><div><h3 id={id}>{title}</h3>{sub && <p>{sub}</p>}</div><button type="button" className="d7-x" aria-label="Close" onClick={onClose}>×</button></div>
      <div className="d7-sheet-b">{children}</div>
      {foot && <div className="d7-sheet-f">{foot}</div>}
    </div></div>, document.body);
}
