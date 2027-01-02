// Task #961, fix 15: the site's one overlay rule (lib/oneOverlay.ts), mounted once in Layout.
import { useEffect } from "react";
import { OVERLAYS, closeOverlay, overlaysShowing, setOverlayOpen, toClose } from "../lib/oneOverlay";

export function OneOverlay() {
  useEffect(() => {
    if (typeof MutationObserver === "undefined") return;
    let raf = 0, settle = 0, before: HTMLElement[] = [], from: Element | null = null;
    const look = () => {
      raf = 0;
      if (!before.length && !document.querySelector(OVERLAYS)) { setOverlayOpen(false); return; }
      const now = overlaysShowing();
      toClose(before, now, from).forEach(closeOverlay);
      before = now;
      setOverlayOpen(now.length > 0);
    };
    const ask = () => { if (!raf) raf = requestAnimationFrame(look); clearTimeout(settle); settle = window.setTimeout(look, 260); };   // once more when a fade or a slide has ended
    const mo = new MutationObserver(ask);
    mo.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["open", "hidden", "aria-expanded", "aria-hidden"] });
    // where the visitor pressed: a shortcut (Ctrl K) is not "from inside" whatever had the focus
    const press = (e: Event) => { const k = e as KeyboardEvent; from = e.type === "keydown" && (k.ctrlKey || k.metaKey || k.key === "/") ? null : (e.target as Element | null); };
    document.addEventListener("pointerdown", press, true); document.addEventListener("keydown", press, true);
    ask();
    return () => { mo.disconnect(); cancelAnimationFrame(raf); clearTimeout(settle); setOverlayOpen(false);
      document.removeEventListener("pointerdown", press, true); document.removeEventListener("keydown", press, true); };
  }, []);
  return null;
}
