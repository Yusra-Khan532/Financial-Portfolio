/** Task #660 (P5): a list under a button closes on a tap or a focus anywhere outside it, and on Escape, so two lists never lie on each other. */
import { useEffect, type RefObject } from "react";

export function useCloseOutside(open: boolean, box: RefObject<HTMLElement | null>, close: () => void) {
  useEffect(() => {
    if (!open) return;
    const out = (e: Event) => { if (!box.current?.contains(e.target as Node)) close(); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    document.addEventListener("pointerdown", out, true); document.addEventListener("focusin", out); document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("pointerdown", out, true); document.removeEventListener("focusin", out); document.removeEventListener("keydown", esc); };
  }, [open]);   // eslint-disable-line react-hooks/exhaustive-deps
}
