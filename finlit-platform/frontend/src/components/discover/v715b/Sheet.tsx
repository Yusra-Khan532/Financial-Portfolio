// Task #715 part B (01 §12): the phone's bottom sheet. At most 84% of the screen tall, it scrolls inside, × at the top right, the main button pinned at
// the bottom; Escape, the × or a tap on the dimmed page closes it, and focus goes back to what opened it.
import { useEffect, useId, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";

export function Sheet({ title, sub, onClose, foot, children, label }: { title: ReactNode; sub?: ReactNode; onClose: () => void; foot?: ReactNode; children: ReactNode; label?: string }) {
  const id = useId(), box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const back = document.activeElement as HTMLElement | null;
    box.current?.focus();
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); onClose(); } };
    document.addEventListener("keydown", key);
    const html = document.documentElement, was = html.style.overflow;
    html.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", key); html.style.overflow = was; back?.focus?.(); };
  }, [onClose]);
  const body = <div className="d7b d7b-sheetw">
    <div className="d7b-scrim" aria-hidden="true" onClick={onClose} />
    <div ref={box} className="d7b-sheet" role="dialog" aria-modal="true" aria-labelledby={id} aria-label={label} tabIndex={-1}>
      <div className="d7b-grab" aria-hidden="true" />
      <div className="d7b-sh-h"><div className="d7b-sh-t"><h3 id={id}>{title}</h3>{sub && <p>{sub}</p>}</div>
        <button type="button" className="d7b-x" aria-label="Close" onClick={onClose}>×</button></div>
      <div className="d7b-sh-b">{children}</div>
      {foot && <div className="d7b-sh-f">{foot}</div>}
    </div>
  </div>;
  return typeof document !== "undefined" ? createPortal(body, document.body) : body;
}
