// Task #660 (part Q, rows 03-1, 03-d2, 03-ab3): each share's actions in one ⋯ menu at the end of its name cell, in place of the "Edit | Record a sale"
// links that made every row 103-109 px tall. Edit buys, Record a sale (greyed out with its reason on screen when there is nothing to sell) and Remove,
// which opens the remove step straight away (⋯, Remove, confirm: 3 presses, was 4). The menu is drawn on the page (fixed), so the table's sideways
// scroller cannot cut it; it closes on Esc (focus back on ⋯), a press outside, a scroll or a resize. Arrow keys move between its items. Classes: pfm-.
import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useOutside } from "../lib/outside";
import { RECORD_SALE } from "./shared/words";

export type RowActs = { onEdit: () => void; onSell: () => void; onRemove?: () => void; canSell: boolean };

export function RowMenu({ symbol, acts }: { symbol: string; acts: RowActs }) {
  const [open, setOpen] = useState(false), [pos, setPos] = useState<{ left: number; top: number } | null>(null);
  const btn = useRef<HTMLButtonElement>(null), menu = useRef<HTMLDivElement>(null), id = "pfm-" + useId().replace(/[^a-zA-Z0-9_-]/g, ""), why = id + "-why";
  const close = (focus = false) => { setOpen(false); if (focus) btn.current?.focus(); };
  useOutside(open, [btn, menu], () => close());
  useLayoutEffect(() => {
    if (!open || !btn.current || !menu.current) return;
    const b = btn.current.getBoundingClientRect(), m = menu.current.getBoundingClientRect(), vw = window.innerWidth, vh = window.innerHeight;
    const left = Math.max(8, Math.min(b.left, vw - m.width - 8)), below = b.bottom + 4, top = below + m.height > vh - 8 ? Math.max(8, b.top - m.height - 4) : below;
    setPos({ left, top });
  }, [open]);
  useEffect(() => {
    if (!open) return;
    menu.current?.querySelector<HTMLButtonElement>("button:not([disabled])")?.focus();
    const shut = () => close();
    addEventListener("scroll", shut, true); addEventListener("resize", shut);
    return () => { removeEventListener("scroll", shut, true); removeEventListener("resize", shut); };
  }, [open]);
  const pick = (f?: () => void) => () => { close(); f?.(); };
  const keys = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") { e.preventDefault(); close(true); return; }
    if (e.key === "Tab") { close(); return; }
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp" && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault();
    const items = [...(menu.current?.querySelectorAll<HTMLButtonElement>("button:not([disabled])") ?? [])], at = items.indexOf(document.activeElement as HTMLButtonElement);
    const next = e.key === "Home" ? 0 : e.key === "End" ? items.length - 1 : (at + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
    items[next]?.focus();
  };
  return <>
    <button ref={btn} type="button" className="pfm-b" aria-label={`Actions for ${symbol}`} aria-haspopup="menu" aria-expanded={open} aria-controls={open ? id : undefined}
      onClick={() => setOpen(!open)}><span aria-hidden="true">⋯</span></button>
    {open && createPortal(<div ref={menu} id={id} role="menu" aria-label={`Actions for ${symbol}`} className="pfm-m" onKeyDown={keys}
      style={pos ? { left: pos.left, top: pos.top } : { visibility: "hidden" }}>
      <button type="button" role="menuitem" onClick={pick(acts.onEdit)}>Edit buys</button>
      <button type="button" role="menuitem" disabled={!acts.canSell} aria-describedby={acts.canSell ? undefined : why} onClick={pick(acts.onSell)}>{RECORD_SALE}</button>
      {!acts.canSell && <small id={why} className="pfm-why">Add a buy first</small>}
      {acts.onRemove && <button type="button" role="menuitem" className="pfm-rm" onClick={pick(acts.onRemove)}>Remove</button>}
    </div>, document.body)}
  </>;
}
