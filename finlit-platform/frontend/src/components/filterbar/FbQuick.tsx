// Task #656 ("New layout, top to bottom", 2. Quick screens row): "one horizontal row of chips, plus "What are these?". One active chip at a time, shown
// filled green." The shared row for the pages whose quick screens are not /funds' category cards (that page keeps its own FrequentFunds row): the MF Score
// screener's preset screens and the ETF list's types. "What are these?" opens a short line on each chip, in place. Under 768 px the row scrolls sideways
// (filterbar656.css .fb-phone .fb-quick).
import { useId, useState } from "react";

export type FbQuickItem = { id: string; label: string; say?: string; count?: number | null };

export function FbQuick({ label = "Quick screens", items, on, onPick, about }: {
  label?: string; items: FbQuickItem[]; /** the chip that is on ("" for none) */ on: string; onPick: (id: string) => void;
  /** a line above the chips' explanations, when "What are these?" is open; left out, the row has no "What are these?" */ about?: string;
}) {
  const [info, setInfo] = useState(false);
  const lid = useId(), iid = useId();
  return (
    <div className="fb-qwrap">
      <div className="fb-qrow" role="group" aria-labelledby={lid}>
        <span className="fb-sl fb-qk" id={lid}>{label}</span>
        {items.map((c) => (
          <button key={c.id} type="button" className="fb-qc" aria-pressed={on === c.id} title={c.say} onClick={() => onPick(c.id)}>
            {c.label}{c.count != null && <small>{c.count.toLocaleString("en-IN")}</small>}
          </button>))}
        {about && <button type="button" className="fb-qabout" aria-expanded={info} aria-controls={iid} onClick={() => setInfo((o) => !o)}>
          <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M8 7.2V11M8 5v.01" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" /></svg>
          What are these?</button>}
      </div>
      {about && info && (
        <div className="fb-qinfo" id={iid}>
          <p>{about}</p>
          <ul>{items.filter((c) => c.say).map((c) => <li key={c.id}><b>{c.label}:</b> {c.say}</li>)}</ul>
        </div>)}
    </div>);
}
