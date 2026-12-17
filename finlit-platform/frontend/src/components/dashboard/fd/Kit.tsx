// Task #748 (dashboard developer pack of 16 Dec 2026, 01 §0 and 03 "Components"): the three pieces every section uses.
//   FdInfo     the (i) dot: 17 px, surface fill, 1 px gold ring, italic serif "i"; hover (desktop) or tap (phone) opens a light popover with an
//              optional title in small gold capitals. The same behaviour as the portfolio pages' i (components/sectors/pack/Common Tip).
//   SeeAll     the full-width "See all N →" button (36 px, strong border, gold arrow). Lists never grow the page: See all opens the side panel.
//   FdDrawer   the side panel (#drawer): right side, 430 px on a desktop, full width on a phone, a title and "Close ✕"; Escape and the scrim close
//              it and focus goes back to what opened it. useFdDrawer() opens it from anywhere on the dashboard.
//   DrawerList the panel's list: a search box when it holds more than 8 items, rows in groups (by day, by holding size, Rising / Falling...).
// Classes fd-; colours only from the dashboard's tokens (fd.css). Words describe; never advice.
import { createContext, useCallback, useContext, useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { placeFloating } from "../../../lib/floating";

// ------------------------------------------------------------------------------------------------ (i)
export function FdInfo({ text, title, about }: { text: ReactNode; title?: string; /** what it explains, for the screen-reader label */ about: string }) {
  const [open, setOpen] = useState(false), [pos, setPos] = useState<{ left: number; top: number; maxH: number } | null>(null);
  const leave = useRef(0), at = useRef(0), back = useRef(false), btn = useRef<HTMLButtonElement>(null), pop = useRef<HTMLDivElement>(null);
  const id = "fd-tip-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const place = useCallback(() => { if (btn.current && pop.current) { const p = placeFloating(btn.current, pop.current); setPos({ left: p.left, top: p.top, maxH: p.maxH }); } }, []);
  useEffect(() => {
    if (!open) return;
    requestAnimationFrame(place);
    // Escape: focus goes back to the dot without opening it again
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); back.current = true; btn.current?.focus(); } };
    const away = (e: PointerEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !pop.current?.contains(t)) setOpen(false); };
    const off = (e: Event) => { const t = e.target as Node; if (e.type === "resize" || t === document || (t instanceof Node && !pop.current?.contains(t) && t.contains(btn.current))) setOpen(false); };   // only a scroll that moves the dot (not the section bar sliding its pills)
    addEventListener("keydown", key); addEventListener("pointerdown", away); addEventListener("scroll", off, true); addEventListener("resize", off);
    return () => { removeEventListener("keydown", key); removeEventListener("pointerdown", away); removeEventListener("scroll", off, true); removeEventListener("resize", off); };
  }, [open, place]);
  useEffect(() => () => window.clearTimeout(leave.current), []);
  const hold = () => { window.clearTimeout(leave.current); setOpen((v) => { if (!v) at.current = Date.now(); return true; }); };
  const release = () => { window.clearTimeout(leave.current); leave.current = window.setTimeout(() => setOpen(false), 160); };
  // a click right after the hover or focus that opened it keeps it open (a mouse click would otherwise close what the hover just opened)
  const hover = (e: React.PointerEvent) => { if (e.pointerType === "mouse") hold(); };
  return (
    <>
      <button ref={btn} type="button" className="fd-i" aria-label={`About “${about}”`} aria-expanded={open} aria-describedby={open ? id : undefined}
        onClick={(e) => { e.stopPropagation(); if (Date.now() - at.current > 400) setOpen((v) => !v); }}
        onPointerEnter={hover} onPointerLeave={(e) => { if (e.pointerType === "mouse") release(); }} onFocus={() => { if (back.current) back.current = false; else hold(); }} onBlur={release}>
        <span aria-hidden="true">i</span></button>
      {open && createPortal(<div ref={pop} id={id} role="tooltip" className="fd-tok fd-pop" onPointerEnter={hold} onPointerLeave={release}
        style={pos ? { left: pos.left, top: pos.top, maxHeight: pos.maxH } : { visibility: "hidden" }}>{title && <span className="fd-pop-t">{title}</span>}{text}</div>, document.body)}
    </>
  );
}

// ------------------------------------------------------------------------------------------------ See all
export function SeeAll({ n, noun, label, onClick, controls }: { n?: number; noun?: string; /** the whole label instead of "See all N noun" */ label?: string; onClick: () => void; controls?: string }) {
  return <button type="button" className="fd-seeall" onClick={onClick} aria-haspopup="dialog" aria-controls={controls}>{label ?? `See all ${n ?? ""} ${noun ?? ""}`.replace(/\s+/g, " ").trim()} <span aria-hidden="true">→</span></button>;
}

// ------------------------------------------------------------------------------------------------ the side panel
type Panel = { title: string; body: ReactNode; wide?: boolean };
const DrawerCtx = createContext<{ open: (p: Panel) => void; close: () => void; current: Panel | null } | null>(null);
/** Opens the side panel: useFdDrawer().open({ title, body }). Outside the dashboard (a test), it does nothing. */
export const useFdDrawer = () => useContext(DrawerCtx) ?? { open: () => undefined, close: () => undefined, current: null };

export function FdDrawerProvider({ children }: { children: ReactNode }) {
  const [p, setP] = useState<Panel | null>(null);
  const from = useRef<HTMLElement | null>(null);
  const open = useCallback((x: Panel) => { if (!from.current) from.current = document.activeElement as HTMLElement | null; setP(x); }, []);
  const close = useCallback(() => { setP(null); const f = from.current; from.current = null; requestAnimationFrame(() => f?.focus?.({ preventScroll: true })); }, []);
  const v = useMemo(() => ({ open, close, current: p }), [open, close, p]);
  return <DrawerCtx.Provider value={v}>{children}{p && <FdDrawer title={p.title} wide={p.wide} onClose={close}>{p.body}</FdDrawer>}</DrawerCtx.Provider>;
}

export function FdDrawer({ title, onClose, children, wide = false }: { title: string; onClose: () => void; children: ReactNode; /** the expanded view of a section (860 px) */ wide?: boolean }) {
  const box = useRef<HTMLDivElement>(null), hid = "fd-dr-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  useEffect(() => {
    const t = requestAnimationFrame(() => box.current?.querySelector<HTMLElement>("[data-fd-first], input, button")?.focus({ preventScroll: true }));
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.stopPropagation(); onClose(); return; }
      if (e.key !== "Tab" || !box.current) return;
      const f = [...box.current.querySelectorAll<HTMLElement>("a[href], button:not([disabled]), input, select, [tabindex]:not([tabindex='-1'])")];
      if (!f.length) return;
      if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    };
    document.addEventListener("keydown", key);
    return () => { cancelAnimationFrame(t); document.removeEventListener("keydown", key); };
  }, [onClose]);
  return createPortal(
    // task #748: "fd" too, so the section rules (.fd .fd-tbl, .fd .fd-tag, the fund checks...) style what a section shows in the panel
    <div className="fd fd-tok fd-drw-w" data-testid="fd-drawer">
      <div className="fd-drw-scrim" onClick={onClose} />
      <aside className={"fd-drw" + (wide ? " fd-drw-wide" : "")} id="drawer" role="dialog" aria-modal="true" aria-labelledby={hid} ref={box}>
        <div className="fd-drw-h"><h3 id={hid} className="fd-serif">{title}</h3><button type="button" className="fd-btn fd-sm" onClick={onClose}>Close <span aria-hidden="true">✕</span></button></div>
        <div className="fd-drw-b">{children}</div>
      </aside>
    </div>, document.body);
}

export type DrawerRow = { key: string; group?: string; search?: string; node: ReactNode };
/** The panel's list: a search box once it holds more than 8 rows (searching every row's `search` words), and the rows under their group headings in
 *  the order the groups first appear. "No match" says what was searched. */
/** The same rule for a panel drawn as a table or a list of its own: a search box once it holds more than 8 items (searching `text`), then each group
 *  under its heading (in the order the groups first appear), drawn by `render`. 01 §0 rule 1 and 06 E9. */
export function DrawerSearch<T>({ items, text, group, render, placeholder = "Search", noun = "rows", intro }: { items: readonly T[]; text: (x: T) => string; group?: (x: T) => string;
  render: (xs: T[]) => ReactNode; placeholder?: string; noun?: string; intro?: ReactNode }) {
  const [q, setQ] = useState("");
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const shown = words.length ? items.filter((x) => { const s = text(x).toLowerCase(); return words.every((w) => s.includes(w)); }) : [...items];
  const groups: { name: string; xs: T[] }[] = [];
  for (const x of shown) { const g = group ? group(x) : ""; let y = groups.find((z) => z.name === g); if (!y) { y = { name: g, xs: [] }; groups.push(y); } y.xs.push(x); }
  return (
    <div className="fd-dl">
      {intro && <p className="fd-dl-i">{intro}</p>}
      {items.length > 8 && <label className="fd-dl-q"><span className="fd-vh">{placeholder}</span>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder} data-fd-first="" autoComplete="off" /></label>}
      {words.length > 0 && <p className="fd-dl-n" role="status">{shown.length} of {items.length} {noun}</p>}
      {groups.map((g) => <div key={g.name || "_"} className="fd-dl-g">{g.name && <h4>{g.name} <small>{g.xs.length}</small></h4>}{render(g.xs)}</div>)}
      {!shown.length && <p className="fd-dl-e">Nothing matches “{q.trim()}”.</p>}
    </div>
  );
}

export function DrawerList({ rows, intro, placeholder = "Search", noun = "rows" }: { rows: readonly DrawerRow[]; intro?: ReactNode; placeholder?: string; noun?: string }) {
  const [q, setQ] = useState("");
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const shown = words.length ? rows.filter((r) => { const s = (r.search ?? "").toLowerCase(); return words.every((w) => s.includes(w)); }) : rows;
  const groups: { name: string; rows: DrawerRow[] }[] = [];
  for (const r of shown) { const g = r.group ?? ""; let x = groups.find((y) => y.name === g); if (!x) { x = { name: g, rows: [] }; groups.push(x); } x.rows.push(r); }
  return (
    <div className="fd-dl">
      {intro && <p className="fd-dl-i">{intro}</p>}
      {rows.length > 8 && <label className="fd-dl-q"><span className="fd-vh">{placeholder}</span>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder={placeholder} data-fd-first="" autoComplete="off" /></label>}
      {words.length > 0 && <p className="fd-dl-n" role="status">{shown.length} of {rows.length} {noun}</p>}
      {groups.map((g) => <div key={g.name || "_"} className="fd-dl-g">{g.name && <h4>{g.name} <small>{g.rows.length}</small></h4>}{g.rows.map((r) => <div key={r.key} className="fd-dl-r">{r.node}</div>)}</div>)}
      {!shown.length && <p className="fd-dl-e">Nothing matches “{q.trim()}”.</p>}
    </div>
  );
}
