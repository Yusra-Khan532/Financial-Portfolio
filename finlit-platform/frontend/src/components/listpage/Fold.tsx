// Task #660 (F3, approved on 29 Dec 2026): long pages open short on a phone. Nothing is removed: a folded row or section stays in the page (search
// engines read it, and a link to it opens it); styles/fold660.css hides it, only at the phone's width. A computer shows everything, as before.
//   useFold     a list shows 8 rows, then a button that says how many more there are
//   FoldSection a section is one line with its main figure; a tap opens it
import { useEffect, useId, useRef, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import "../../styles/fold660.css";

export const FOLD_ROWS = 8;

/** `cls` goes on the list itself (ul, ol or tbody: its children are the rows), `more` under it. `off` (a search is on, say) shows every row. */
export function useFold(total: number, what = "", off = false, held?: [boolean, Dispatch<SetStateAction<boolean>>]): { cls: string; more: ReactNode } {
  const own = useState(false), [open, setOpen] = held ?? own;   // held: the page keeps the state itself, for a reader who comes back
  if (off || total <= FOLD_ROWS) return { cls: "", more: null };
  return { cls: open ? "" : "fold660", more: (
    <button type="button" className="fold660-more" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
      {open ? `Show ${FOLD_ROWS} again` : `Show ${(total - FOLD_ROWS).toLocaleString("en-IN")} more${what ? " " + what : ""}`}</button>) };
}

/** The list with its own fold, for a list drawn inside a loop (each month of the IPO list). */
export function FoldList({ total, what, className = "", children }: { total: number; what?: string; className?: string; children: ReactNode }) {
  const f = useFold(total, what);
  return <><ul className={(className + " " + f.cls).trim()}>{children}</ul>{f.more}</>;
}

export function FoldSection({ title, line, children }: { title: string; line: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false), body = useRef<HTMLDivElement>(null), id = useId();
  // a link to something inside opens the section, now and when the address changes
  useEffect(() => {
    const look = () => { const h = decodeURIComponent(window.location.hash.slice(1)), el = h ? document.getElementById(h) : null; if (el && body.current?.contains(el)) { setOpen(true); window.requestAnimationFrame(() => el.scrollIntoView()); } };
    look(); window.addEventListener("hashchange", look); return () => window.removeEventListener("hashchange", look);
  }, []);
  // a chart drawn while it was hidden measures itself again
  useEffect(() => { if (open) window.dispatchEvent(new Event("resize")); }, [open]);
  return (
    <div className={"fsec660" + (open ? " is-open" : "")}>
      <button type="button" className="fsec660-h" aria-expanded={open} aria-controls={id} onClick={() => setOpen((v) => !v)}><span><b>{title}</b><small>{line}</small></span></button>
      <div className="fsec660-b" id={id} ref={body}>{children}</div>
    </div>);
}
