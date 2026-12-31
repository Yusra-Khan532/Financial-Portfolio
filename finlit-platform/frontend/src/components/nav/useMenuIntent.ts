// Task #499 (developer file 43, Part D, E and F): hover intent for the side menu, All pages and the header, after the pack's reference/hover-intent.js.
// One controller per menu family. Open ids carry where the menu belongs: "rail:find", "top:research", "exp:company" (an All pages preview).
// - Rest on a trigger: open after 110 ms (the header: 90 ms); a quick sweep opens nothing.
// - Another trigger while a menu is open: switch at once.
// - Leave the trigger or the menu: close after 300 ms (the header: 160 ms); coming back cancels it.
// - Click (or Enter / Space): open and pin; a second click, Esc, a click outside, choosing a page or opening search closes it.
// - All pages: a closed section previews after the pointer rests 150 ms moving under 5 px; never within 200 ms of a scroll.
// Task #553 (HEADER-SPEC "Menus", Header.dc.html): the header's menus ("top:" ids) toggle on a click, Enter or Space, and a click within 450 ms of a
// hover-open is ignored, so a fast click does not close what the hover just opened; they close 160 ms after the pointer leaves, clicked open or not.
import { useEffect, useMemo, useRef, useState } from "react";
import { TIMING } from "../../lib/navMenu";

export type MenuState = { open: string | null; pinned: boolean };
export type MenuIntent = MenuState & {
  /** `force` (task #630): close after the delay even when the menu was clicked open (the side menu's flyouts). */
  hoverIn: (id: string) => void; keep: () => void; hoverOut: (force?: boolean) => void; click: (id: string) => void;
  restIntent: (id: string, x: number, y: number) => void; leaveRow: () => void; scrolled: () => void;
  /** `quiet` (task #732): the menu closed by Esc or by a second click does not open again on hover until the pointer has left its trigger. */
  pinOpen: (id: string) => void; closeIf: (id: string) => void; closeAll: (quiet?: string) => void;
};

const isTop = (id: string | null) => !!id && id.startsWith("top:");

export function useMenuIntent(timing: { readonly [K in keyof typeof TIMING]: number } = TIMING): MenuIntent {
  const [state, setState] = useState<MenuState>({ open: null, pinned: false });
  const cur = useRef(state);
  const t = useRef({ open: 0, close: 0, scrollUntil: 0, hoverAt: 0, anchor: null as null | { id: string; x: number; y: number }, quiet: null as string | null });
  const set = (next: Partial<MenuState>) => { cur.current = { ...cur.current, ...next }; setState(cur.current); };
  const clear = () => { window.clearTimeout(t.current.open); window.clearTimeout(t.current.close); };
  useEffect(() => () => clear(), []);
  const api = useMemo(() => {
    const openNow = (id: string) => { clear(); set({ open: id }); };
    const hoverOut = (force = false) => {
      window.clearTimeout(t.current.open);
      t.current.quiet = null;   // the pointer left the trigger: hover may open it again
      const top = isTop(cur.current.open);
      if (cur.current.pinned && !top && !force) return;
      window.clearTimeout(t.current.close);
      t.current.close = window.setTimeout(() => set({ open: null, pinned: false }), top ? timing.closeTop : timing.close);
    };
    return {
      hoverIn(id: string) {
        if (t.current.quiet === id) return;   // task #732 (QA Q01): just closed by Esc or a click: a hover never opens it again straight away
        window.clearTimeout(t.current.close);
        if (isTop(id)) window.clearTimeout(t.current.open);
        if ((cur.current.pinned && !isTop(id)) || cur.current.open === id) return;
        if (cur.current.open && isTop(id)) { t.current.open = window.setTimeout(() => { t.current.hoverAt = Date.now(); openNow(id); }, 70); return; }   // the pointer may only be crossing this word on its way into the open panel
        if (cur.current.open) { t.current.hoverAt = Date.now(); openNow(id); return; }          // a menu is open: switch at once, no second wait
        window.clearTimeout(t.current.open);
        t.current.open = window.setTimeout(() => { t.current.hoverAt = Date.now(); openNow(id); }, isTop(id) ? timing.openTop : timing.openSide);
      },
      keep() { window.clearTimeout(t.current.close); },
      hoverOut,
      click(id: string) {
        clear();
        if (isTop(id)) {
          // the header: a click toggles, except within 450 ms of the hover that opened this menu (it stays open)
          if (cur.current.open === id) { if (Date.now() - t.current.hoverAt < timing.clickGuard) return; set({ open: null, pinned: false }); }
          else { t.current.hoverAt = 0; set({ open: id, pinned: true }); }
          return;
        }
        if (cur.current.open === id && cur.current.pinned) { t.current.quiet = id; set({ open: null, pinned: false }); }
        else { t.current.quiet = null; set({ open: id, pinned: true }); }
      },
      restIntent(id: string, x: number, y: number) {
        window.clearTimeout(t.current.close);
        if (cur.current.pinned) return;
        if (cur.current.open?.startsWith("exp:")) { if (cur.current.open !== id) openNow(id); return; }
        const a = t.current.anchor;
        if (a && a.id === id && Math.abs(x - a.x) < timing.restSlop && Math.abs(y - a.y) < timing.restSlop) return;
        t.current.anchor = { id, x, y };
        window.clearTimeout(t.current.open);
        t.current.open = window.setTimeout(() => { if (Date.now() < t.current.scrollUntil) return; openNow(id); }, timing.restPreview);
      },
      leaveRow() { t.current.anchor = null; hoverOut(); },
      scrolled() {
        t.current.scrollUntil = Date.now() + timing.scrollQuiet;
        window.clearTimeout(t.current.open);
        if (!cur.current.pinned && cur.current.open) set({ open: null });
      },
      pinOpen(id: string) { clear(); set({ open: id, pinned: true }); },
      closeIf(id: string) { if (cur.current.open === id) set({ open: null, pinned: false }); },
      closeAll(quiet?: string) { clear(); t.current.anchor = null; if (quiet) t.current.quiet = quiet; if (cur.current.open || cur.current.pinned) set({ open: null, pinned: false }); },
    };
  }, [timing]);   // eslint-disable-line react-hooks/exhaustive-deps
  return { ...state, ...api };
}
