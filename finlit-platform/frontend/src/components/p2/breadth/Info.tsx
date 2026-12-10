// Phase 2 (task #632): the ⓘ of the Phase 2 parts. Only p2 classes (COMMON-RULES "Do not disturb the rest of the site"), so the site's own Tip is not used inside
// a .p2-root (the site's .info class would be a non-p2 class inside it); it keeps InfoButton's look: 18 px, an italic serif i drawn by the stylesheet. Opens on
// hover, focus and tap; closes on leave, blur and Escape. The text is also the button's accessible name.
import { useEffect, useId, useRef, useState } from "react";

export function Info({ text, label }: { text: string; label?: string }) {
  const [open, setOpen] = useState(false);
  const id = useId(), ref = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", away); document.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <span className="p2-iw" ref={ref} onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button type="button" className="p2-i" aria-label={label ?? text} aria-describedby={open ? id : undefined} aria-expanded={open}
        onClick={(e) => { e.stopPropagation(); setOpen(true); }} onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} />
      {open && <span className="p2-pop" role="tooltip" id={id}>{text}</span>}
    </span>
  );
}
