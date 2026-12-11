// Tasks #593 / #627: a page's own disclaimer as the Mutual fund screener's drop-down (task #373, styles/task373.css): closed at first, one row with
// the "Disclaimer" tag, the lead line (always in view: the risk line a reader must see) and "Details"; open, the page's own text, word for word.
// Marked data-own-disc, so the layout's general box (PageDisclaimer) does not show beside it. Printing opens it (as the DCF page's does), so the
// whole disclaimer is on paper; the reader's open or closed choice is put back after.
import { useEffect, useRef, type ReactNode, type SyntheticEvent } from "react";
import "../styles/task373.css";
import "../styles/discdrop593.css";

/** `tag`: the "Disclaimer" word as a heading where the page had one (its outline keeps a Disclaimer heading); a span otherwise, as on the screener.
 *  `fold` (task #634): the open state kept by the page (the portfolio pages keep a fold the member opened open for the visit, portfolio/shared/VisitFold). */
export function DiscDrop({ lead, className = "", tag = "span", fold, children }: { lead: ReactNode; className?: string; tag?: "span" | "h2" | "h4"; fold?: { open: boolean; onOpen: (open: boolean) => void }; children: ReactNode }) {
  const Tag = tag;
  const box = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    let was: boolean | null = null;
    const before = () => { if (box.current) { was = box.current.open; box.current.open = true; } };
    const after = () => { if (box.current && was !== null) box.current.open = was; was = null; };
    window.addEventListener("beforeprint", before); window.addEventListener("afterprint", after);
    return () => { window.removeEventListener("beforeprint", before); window.removeEventListener("afterprint", after); };
  }, []);
  return (
    <details ref={box} className={"mfs-disc" + (className ? " " + className : "")} data-own-disc=""
      {...(fold ? { open: fold.open, onToggle: (e: SyntheticEvent<HTMLDetailsElement>) => { const o = e.currentTarget.open; if (o !== fold.open) fold.onOpen(o); } } : {})}>
      <summary><Tag className="mfs-disc-k">Disclaimer</Tag><b className="mfs-disc-l">{lead}</b>
        <span className="mfs-disc-more" aria-hidden="true">Details<i className="mfs-disc-chev" /></span></summary>
      {children}
    </details>
  );
}
