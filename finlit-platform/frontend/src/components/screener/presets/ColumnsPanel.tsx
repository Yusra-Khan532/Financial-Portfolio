// Task #555 (advanced-screener v6, A8): a list's Columns button opens a panel, about 340 px wide and right-aligned under the button, with one check box per
// column and a one-line description: what the table itself shows (Rank score, the trend readings, the 4 pillars, the 2 trends), then the columns the
// reader can add, by the group they join (FinLit Prism, Sector reading, On this list, Price and returns). A tick shows the column at once; the table
// updates behind the panel. A list's own column is ticked and greyed ("This list's own column"). It closes on ×, Esc or a click outside, and the focus
// goes back to the Columns button. On a phone it opens as a sheet from the bottom, up to 82% of the screen high. The panel is drawn on the page (a
// portal, position: fixed), so the toolbar and the table box never clip it.
import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { PHONE_SHEET } from "../GroupTip";
import { useOutside } from "../../../lib/outside";
import "../../../styles/screener555.css";

export type ColItem = { id: string; label: string; say: string; checked: boolean; /** the list's own column: ticked and greyed */ own?: boolean; set: (on: boolean) => void };
export type ColSection = { title: string; items: ColItem[] };

export const PANEL_FOOT = "Your choice stays with this screen, and for your next visit.";   // task #659 (C18): columns are kept per screen
export const RESET_WORDS = "Reset to this screen’s columns";
export const OWN_SAY = "This list’s own column";

export function ColumnsButton({ sections, added, onReset, changed = false, extra }: { sections: ColSection[]; /** how many columns the reader has added ("2 added") */ added: number;
  /** task #659 (C18): back to the screen's own columns, and whether the reader changed them */ onReset?: () => void; changed?: boolean;
  /** task #660 (09-s11): a part after the sections (the Advanced screener's "Any figure") */ extra?: ReactNode }) {
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null), panel = useRef<HTMLDivElement>(null), id = useId();
  const close = (focus = true) => { setOpen(false); if (focus) btn.current?.focus(); };
  const place = () => {
    const b = btn.current, p = panel.current;
    if (!b || !p) return;
    if (window.innerWidth <= PHONE_SHEET) { p.classList.add("is-sheet"); p.style.cssText = ""; return; }
    p.classList.remove("is-sheet");
    const r = b.getBoundingClientRect(), w = Math.min(340, window.innerWidth - 24);
    let top = r.bottom + 8;
    if (window.innerHeight - top < 320) top = Math.max(12, window.innerHeight - 520);
    p.style.cssText = `left:${Math.round(Math.min(Math.max(12, r.right - w), window.innerWidth - w - 12))}px;top:${Math.round(top)}px;width:${w}px;max-height:${Math.round(window.innerHeight - top - 16)}px`;
  };
  useLayoutEffect(() => { if (open) place(); });
  useEffect(() => {
    if (!open) return;
    panel.current?.querySelector<HTMLInputElement>("input:not(:disabled)")?.focus();
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); close(); } };
    const move = (e: Event) => { if (e.target instanceof Node && panel.current?.contains(e.target)) return; place(); };
    document.addEventListener("keydown", key, true);
    window.addEventListener("scroll", move, true); window.addEventListener("resize", move);
    return () => {
      document.removeEventListener("keydown", key, true);
      window.removeEventListener("scroll", move, true); window.removeEventListener("resize", move);
    };
  }, [open]);   // eslint-disable-line react-hooks/exhaustive-deps
  useOutside(open, [panel, btn], () => close(false));      // task #659 (B8)
  return (
    <span className="psx3-dd fl-cpw">
      <button ref={btn} type="button" className={"psx3-ddb" + (added ? " is-on" : "")} aria-expanded={open} aria-haspopup="dialog" aria-controls={open ? id : undefined}
        onClick={() => (open ? close() : setOpen(true))}>Columns <span aria-hidden="true">▾</span></button>
      {open && typeof document !== "undefined" && createPortal(
        <div ref={panel} id={id} className="fl-cp" role="dialog" aria-label="Columns">
          <div className="fl-cp-h"><b>Columns</b><span className="fl-cp-n" aria-live="polite">{added ? `${added} added` : ""}</span>
            <button type="button" className="fl-cp-x" aria-label="Close" onClick={() => close()}>×</button></div>
          <div className="fl-cp-body">
            {sections.filter((s) => s.items.length).map((s) => (
              <div key={s.title} className="fl-cp-sec" role="group" aria-label={s.title}><p className="fl-cp-k" aria-hidden="true">{s.title}</p>
                {s.items.map((it) => (
                  <label key={it.id} className={"fl-cp-i" + (it.own ? " is-has" : "")}>
                    <input type="checkbox" checked={it.own ? true : it.checked} disabled={!!it.own} onChange={(e) => it.set(e.target.checked)} />
                    <span><b>{it.label}</b><small>{it.own ? OWN_SAY : it.say}</small></span></label>))}
              </div>))}
            {extra}
          </div>
          <p className="fl-cp-foot">{PANEL_FOOT}{onReset && <button type="button" className="fl-cp-reset" disabled={!changed} onClick={onReset}>{RESET_WORDS}</button>}
            {onReset && !changed && <small className="fl-cp-why">These are this screen’s own columns.</small>}</p>
        </div>, document.body)}
    </span>);
}
