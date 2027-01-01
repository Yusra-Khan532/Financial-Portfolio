// Task #716: Compare, the pack's src/components/Compare.jsx: the bottom tray (1–3 picks) and the side-by-side window (a real <table>; Esc closes,
// focus returns to the tray). Both are drawn into <body> inside a layer that carries the page's .ipd class, so they sit above the site's header.
import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { STATUS } from "./content";
import { crore, fmtDate, gmpText, inr, lots, nextEvent, price, type Issue } from "./model";
import { I, Icon } from "./parts";
import { ReadDrhp } from "../components/ipo/ReadDrhp";

export const Layer = ({ children }: { children: ReactNode }) => (typeof document === "undefined" ? null : createPortal(<div className="ipd ipd-layer">{children}</div>, document.body));

export function CompareTray({ items, onRemove, onOpen, onClear }: { items: Issue[]; onRemove: (id: string) => void; onOpen: () => void; onClear: () => void }) {
  if (!items.length) return null;
  return (
    <Layer>
      <div className="ipd-tray" role="region" aria-label="Compare tray">
        <span className="ipd-tray__t">Compare</span>
        {items.map((i) => (
          <span key={i.id} className="ipd-tok">{i.name}<button type="button" className="ipd-lnk ipd-tok__x" aria-label={`Remove ${i.name} from compare`} onClick={() => onRemove(i.id)}>×</button></span>
        ))}
        <span className="ipd-tray__h">{items.length < 2 ? "Pick one more" : `${items.length} of 3`}</span>
        <button type="button" className="ipd-btn ipd-btn--p ipd-btn--sm" onClick={onOpen} disabled={items.length < 2}>Compare side by side</button>
        <button type="button" className="ipd-btn ipd-btn--sm" onClick={onClear}>Clear</button>
      </div>
    </Layer>
  );
}

export function CompareModal({ items, today, onClose }: { items: Issue[]; today: string; onClose: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    box.current?.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", k);
    return () => { window.removeEventListener("keydown", k); opener?.focus?.(); };
  }, [onClose]);
  const mins = items.map((i) => i.minInvestment).filter((v): v is number => v != null);
  const subs = items.map((i) => i.subscribedX).filter((v): v is number => v != null);
  const minAmt = mins.length ? Math.min(...mins) : null, maxSubs = subs.length ? Math.max(...subs) : null;
  const rows: [string, (i: Issue) => string, ((i: Issue) => boolean)?][] = [
    ["Status", (i) => `${STATUS[i.status].label} · ${nextEvent(today, i)}`],
    ["Board · exchange", (i) => `${i.board === "sme" ? "SME" : "Mainboard"} · ${i.exchanges.join(" / ") || "exchange not stated"}`],
    ["Price band", price],
    ["Minimum amount", (i) => (i.minInvestment ? inr(i.minInvestment) : "Not announced"), (i) => i.minInvestment != null && i.minInvestment === minAmt],
    ["Lot size", (i) => (i.lotSize ? `${lots(i.lotSize)} shares` : "Not announced")],
    ["Issue size", (i) => crore(i.issueSizeCr)],
    ["Dates", (i) => `${fmtDate(i.opensOn)} – ${fmtDate(i.closesOn)} · lists ${i.listsOn ? fmtDate(i.listsOn) : "TBA"}`],
    ["Subscribed", (i) => (i.subscribedX == null ? (i.status === "upcoming" ? "Not open yet" : "Not recorded yet") : i.subscribedX.toFixed(2) + "x"), (i) => i.subscribedX != null && i.subscribedX === maxSubs],
    ["GMP (unofficial)", (i) => (i.gmp ? gmpText(i.gmp) : "Not recorded")],
    ["Sector", (i) => i.sector || "Not stated"],
  ];
  const cols = [0, 1, 2];
  return (
    <Layer>
      <button type="button" className="ipd-ov" aria-label="Close compare" tabIndex={-1} onClick={onClose} />
      <div className="ipd-cmodal" role="dialog" aria-modal="true" aria-label="Compare IPO" ref={box}>
        <div className="ipd-cmodal__bar"><span className="ipd-cmodal__t">Compare IPO</span><span className="ipd-cmodal__h">Green marks the lowest minimum amount and the highest subscription</span>
          <button type="button" className="ipd-ic ipd-ic--sm" aria-label="Close" onClick={onClose} data-autofocus><Icon d={I.close} size={14} /></button></div>
        <div className="ipd-cmodal__body">
          <table className="ipd-ct">
            <thead><tr><th scope="col" className="ipd-ct__k"><span className="ipd-sr">Field</span></th>{cols.map((c) => <th key={c} scope="col" className="ipd-ct__c">{items[c] ? items[c].name : "Add a third from the cards"}</th>)}</tr></thead>
            <tbody>
              {rows.map(([k, f, best]) => (
                <tr key={k}><th scope="row">{k}</th>{cols.map((c) => <td key={c} className={`ipd-num ${items[c] && best && best(items[c]) ? "is-best" : ""}`}>{items[c] ? f(items[c]) : "—"}</td>)}</tr>
              ))}
              <tr><th scope="row">Offer document</th>{cols.map((c) => <td key={c}>{items[c] ? <ReadDrhp id={items[c].recordId} name={items[c].name} className="ipd-btn ipd-btn--sm" /> : "—"}</td>)}</tr>
            </tbody>
          </table>
          <div className="ipd-cmodal__note">GMP is unofficial. Information only, not investment advice.</div>
        </div>
      </div>
    </Layer>
  );
}
