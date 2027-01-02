// Task #499 (developer file 43): the pieces every new menu shares: the stroke icons, a page row (a real link, its NEW and count badges, the Gold dot and
// its i button with the one-line tooltip), a menu's head, the menu-position choice with its toast and Undo, and the "open search" call.
// Styles: styles/nav43.css (class prefix nv-, checked unused elsewhere). Behaviour locked in by components/nav/nav43.test.tsx.
import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { prefs, usePrefs, type NavPosition } from "../../lib/prefs";
import { useAuthMaybe } from "../../lib/auth";
import { Icon } from "../../lib/icons";
import { InfoButton as SiteInfoButton } from "../InfoButton";   // task #542 (M28): the one info button, under the menu's own wrapper below

/* ---- open the search box (Ctrl K: All; Ctrl / and "Find a page": Pages). Layout listens; every open menu closes. ---- */
export const OPEN_SEARCH = "finlit:open-search";
export type SearchTab = "all" | "pages";
export const openSearch = (tab: SearchTab = "all") => dispatchEvent(new CustomEvent(OPEN_SEARCH, { detail: { tab } }));
/** Close this menu when search opens (pack Part D: "opening search closes it"). */
export function useCloseOnSearch(close: () => void) {
  const ref = useRef(close); ref.current = close;
  useEffect(() => { const f = () => ref.current(); addEventListener(OPEN_SEARCH, f); return () => removeEventListener(OPEN_SEARCH, f); }, []);
}

/* ---- the i tooltip: one at a time, on hover of the i, keyboard focus, or a click / tap (toggles); hides 160 ms after the pointer leaves so it can be
   entered; Esc hides it. In a flyout it opens to the right, 16px outside the flyout; in All pages and the top bar, under the i, right-aligned. ---- */
type Tip = { key: string; text: string; id: string; el: HTMLElement; side: "right" | "below"; /** opened (or kept) by a click: only then does the next click close it */ held?: boolean; note?: React.ReactNode } | null;
let tip: Tip = null;
const tipSubs = new Set<() => void>();
let hideTimer = 0;
const setTip = (t: Tip) => { window.clearTimeout(hideTimer); tip = t; tipSubs.forEach((f) => f()); };
const hideSoon = () => { window.clearTimeout(hideTimer); hideTimer = window.setTimeout(() => setTip(null), 160); };
const useTip = () => useSyncExternalStore((f) => { tipSubs.add(f); return () => { tipSubs.delete(f); }; }, () => tip, () => null);
export const closeTip = () => { if (tip) setTip(null); };
export const tipOpen = () => !!tip;

export function InfoButton({ k, label, text, side, note }: { k: string; label: string; text: string; side: "right" | "below"; /** what the row's marks mean, under the words */ note?: React.ReactNode }) {
  const t = useTip();
  const shows = t?.key === k;
  const id = "nv-tip-" + k.replace(/[^a-z0-9]+/gi, "-");
  const show = (el: HTMLElement, held = false) => setTip({ key: k, text, id, el, side, held, note });
  return <SiteInfoButton className="nv-i" label={`About ${label}`} aria-expanded={shows} aria-describedby={shows ? id : undefined}
    onPointerEnter={(e) => { if (e.pointerType === "mouse" && !shows) show(e.currentTarget); }} onPointerLeave={(e) => { if (e.pointerType === "mouse") hideSoon(); }}
    onFocus={(e) => { if (!shows) show(e.currentTarget); }} onBlur={() => hideSoon()}
    onClick={(e) => { e.preventDefault(); e.stopPropagation(); if (shows && t?.held) setTip(null); else show(e.currentTarget, true); }}
    onKeyDown={(e) => { if (e.key === "Escape" && shows) { e.stopPropagation(); setTip(null); } }} />;
}

/** The tooltip itself, drawn once (fixed to the window, so no scrolling panel clips it). */
export function TipLayer() {
  const t = useTip();
  const box = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null), [left, setLeft] = useState(false);
  useLayoutEffect(() => {
    if (!t || !box.current) { setPos(null); return; }
    const r = t.el.getBoundingClientRect(), b = box.current.getBoundingClientRect();
    if (t.side === "right") {
      const fly = t.el.closest<HTMLElement>(".nv-panel, .nv-fly")?.getBoundingClientRect();
      const row = t.el.closest<HTMLElement>(".nv-item")?.getBoundingClientRect() ?? r;
      const at = (fly?.right ?? r.right) + 12, flip = at + b.width > innerWidth - 8;
      setLeft(flip);
      setPos({ left: flip ? r.left - b.width - 12 : at, top: Math.max(8, Math.min(row.top + row.height / 2 - b.height / 2, innerHeight - b.height - 8)) });
    } else setPos({ left: Math.max(8, Math.min(r.right - b.width + 6, innerWidth - b.width - 8)), top: r.bottom + 8 });
  }, [t]);
  useEffect(() => {
    if (!t) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); setTip(null); } };   // Esc hides the tooltip first; the menu stays
    const away = () => setTip(null);
    addEventListener("keydown", k, true); addEventListener("scroll", away, true);
    return () => { removeEventListener("keydown", k, true); removeEventListener("scroll", away, true); };
  }, [t]);
  if (!t || typeof document === "undefined") return null;
  return createPortal(<div ref={box} id={t.id} role="tooltip" className={"nv-tip is-" + (t.side === "right" && left ? "left" : t.side)} style={pos ? { left: pos.left, top: pos.top } : { visibility: "hidden" }}
    onPointerEnter={() => window.clearTimeout(hideTimer)} onPointerLeave={hideSoon}>{t.text}{t.note && <span className="nv-tip-n">{t.note}</span>}</div>, document.body);
}

/* ---- the menu position (pack Part G): a member can move it between the top bar and the side and back. Saved with the account (lib/prefs mirrors it to
   the server) and in this browser, read before the first paint. Task #660 (SW-8, the 13 Dec v2 pack: "top-menu-only was agreed"): the top bar is the
   default, for visitors too (the side menu was the default, and visitors always had it); the choice stays. ---- */
export function useNavPosition(): { pos: NavPosition; member: boolean; move: (to: NavPosition) => void } {
  const p = usePrefs();
  const member = !!useAuthMaybe()?.user;
  return { pos: p.navPosition, member, move: moveMenu };
}
export function moveMenu(to: NavPosition) {
  const back = prefs.get().navPosition;
  if (back === to) return;
  prefs.set({ navPosition: to });
  showToast(to === "top" ? "The menu is at the top" : "The menu is at the side", () => prefs.set({ navPosition: back }));   // task #553: the Page menu's words
}

/* ---- the toast: bottom centre, 340px, a gold tick, Undo, 5 seconds (task #542, item 71: a caller may ask for longer, and for "text · Undo") ---- */
type Toast = { text: string; undo?: () => void; n: number; dot?: boolean } | null;
let toast: Toast = null, toastTimer = 0, toastN = 0;
const toastSubs = new Set<() => void>();
const setToast = (t: Toast) => { toast = t; toastSubs.forEach((f) => f()); };
export function showToast(text: string, undo?: () => void, opt: { ms?: number; dot?: boolean } = {}) {
  window.clearTimeout(toastTimer);
  setToast({ text, undo, n: ++toastN, dot: opt.dot });
  toastTimer = window.setTimeout(() => setToast(null), opt.ms ?? 5000);
}
export function NavToast() {
  const t = useSyncExternalStore((f) => { toastSubs.add(f); return () => { toastSubs.delete(f); }; }, () => toast, () => null);
  if (!t) return null;
  const undo = <button type="button" onClick={() => { window.clearTimeout(toastTimer); const u = t.undo; setToast(null); u?.(); }}>Undo</button>;
  return <div className="nv-toast" role="status" key={t.n}>
    <Icon name="check" size={16} className="nv-toast-tick" />
    {t.undo && t.dot ? <span>{t.text} · {undo}</span> : <><span>{t.text}</span>{t.undo && undo}</>}
  </div>;
}

/** Task #553 (HEADER-SPEC "Where you are", screenshot 11b): the account menu's Page menu: two 52 x 32 picture buttons with their labels, At the side and
 *  Top bar only, the chosen one pressed (--goldbg, --goldedge border). The new header lists every page in its menus, so "Top bar only" only hides the side
 *  menu (the page takes the full width); the choice is saved as before (lib/prefs navPosition). */
export function PositionCards({ onPick }: { onPick?: () => void }) {
  const { pos } = useNavPosition();
  const card = (v: NavPosition, label: string, pic: ReactNode) => (
    <button type="button" className="flh-b flh-pos-c" aria-pressed={pos === v} onClick={() => { onPick?.(); moveMenu(v); }}>
      <span className="flh-pos-pic" aria-hidden="true">{pic}</span>{label}
    </button>);
  return <div className="flh-pos" role="group" aria-labelledby="flh-pos-t">
    <p className="flh-ak" id="flh-pos-t">Where the menu sits</p>
    <div className="flh-pos-row">
      {card("top", "Top menu", <><i className="is-top" /><i className="is-body is-wide" /></>)}
      {card("side", "Side menu", <><i className="is-side" /><i className="is-line" /><i className="is-body" /></>)}
    </div>
  </div>;
}

/** Is the reader asking the system for less motion? (smooth scrolling becomes instant) */
export const reducedMotion = () => typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/** A panel that scrolls inside shows a 30px fade at its bottom edge only while there is more to scroll to (pack Part D, E). */
export function useMoreBelow(ref: React.RefObject<HTMLElement | null>, deps: unknown[] = []): boolean {
  const [more, setMore] = useState(false);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const f = () => setMore(el.scrollTop + el.clientHeight < el.scrollHeight - 1);
    f();
    el.addEventListener("scroll", f, { passive: true });
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(f) : null;
    ro?.observe(el); if (el.firstElementChild) ro?.observe(el.firstElementChild);
    return () => { el.removeEventListener("scroll", f); ro?.disconnect(); };
  }, deps);   // eslint-disable-line react-hooks/exhaustive-deps
  return more;
}
