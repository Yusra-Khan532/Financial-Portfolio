// Task #660 (GS-7, the 13 Dec v2 pack: "On 20+ buttons the reason a button is disabled is either missing or only in a hover title (phones never show
// titles)" -> "keep it enabled and explain on tap"): on a touch screen, a tap on a switched-off button now shows its reason in the site's toast. The reason
// is the button's data-why, else its title, else the text its aria-describedby names. A mouse keeps the hover title (shown by the browser), so nothing
// doubles there. One listener for the whole site (Layout), so every page's switched-off buttons explain themselves, with no change to the pages.
import { useEffect } from "react";
import { showToast } from "./nav/parts";

const OFF = "button:disabled, [role='button'][aria-disabled='true'], button[aria-disabled='true'], input[type='submit']:disabled";

/** The reason a switched-off control gives, or "" when it gives none. */
export function whyOff(el: Element | null): string {
  if (!el) return "";
  const own = el.getAttribute("data-why") || el.getAttribute("title") || "";
  if (own.trim()) return own.trim();
  const ids = (el.getAttribute("aria-describedby") || "").split(/\s+/).filter(Boolean);
  return ids.map((id) => document.getElementById(id)?.textContent?.trim() ?? "").filter(Boolean).join(" ");
}

export function useDisabledWhy(): void {
  useEffect(() => {
    let last = 0;
    const tap = (x: number, y: number) => {
      if (typeof document.elementsFromPoint !== "function") return;
      const el = document.elementsFromPoint(x, y).map((e) => e.closest(OFF)).find(Boolean) ?? null;
      const why = whyOff(el);
      if (!why || Date.now() - last < 400) return;
      last = Date.now();
      showToast(why, undefined, { ms: 6000 });
    };
    const up = (e: PointerEvent) => { if (e.pointerType !== "mouse") tap(e.clientX, e.clientY); };
    const end = (e: TouchEvent) => { const t = e.changedTouches[0]; if (t) tap(t.clientX, t.clientY); };
    document.addEventListener("pointerup", up, true); document.addEventListener("touchend", end, true);
    return () => { document.removeEventListener("pointerup", up, true); document.removeEventListener("touchend", end, true); };
  }, []);
}
