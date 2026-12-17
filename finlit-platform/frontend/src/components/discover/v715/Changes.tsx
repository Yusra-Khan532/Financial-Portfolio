// Task #715 (01 §7, d06, p05): What changed. 8 cards, 4 per row; one panel under the clicked card's row (a bottom sheet on a phone) with the 3 latest
// filings, the note and "See all N companies" (All companies filtered by that filing type).
import type { CSSProperties } from "react";
import { Link } from "react-router";
import { chunk, coName, companiesLink, dShort, inGroup, plural, type EventFig } from "./figures";
import { useFigs } from "./data";
import { useCols, usePhone, useUiStore } from "./store";
import { Sheet, Tip } from "./Tip";
import { Fig, SlimRows } from "./Themes";

const NOTE = "A filing says something happened; it does not say how big it is. Open the filing for the order value, the capacity or the terms, and compare it with the company’s revenue.";
const NOTE_PHONE = "A filing says something happened, not how big it is. Open it for the value or the terms.";

function Panel({ g, onClose }: { g: EventFig; onClose: () => void }) {
  const phone = usePhone();
  const sub = `${inGroup(g.n)} companies filed at least one in the last 90 days · 3-month median `;
  const all = <Link className="d7-btn go" to={companiesLink({ ev: g.k })}>See all {plural(g.n, "company", "companies")} →</Link>;
  const fils = g.latest.length ? g.latest : [];
  if (phone) return <Sheet title={g.label} sub={<>{sub}<Fig v={g.m3} /></>} onClose={onClose} foot={all}>
    <h4>Latest filings</h4>
    {fils.length ? <ul className="d7-fl">{fils.map((f) => <li key={f.s + f.d + f.t}><span className="d7-fd">{dShort(f.d)}</span><span className="d7-fb"><b title={f.n}>{coName(f.n)}</b><span className="d7-ft">{f.t}</span></span></li>)}</ul>
      : <p className="d7-muted">No filing of this kind in the last 90 days.</p>}
    <p className="d7-muted">{NOTE_PHONE}</p>
  </Sheet>;
  return <section className="d7-panel" data-d7-panel="event" aria-label={g.label}>
    <div className="d7-ph"><div><h3>{g.label}</h3><p>{sub}<Fig v={g.m3} /></p></div><div className="d7-pha"><button type="button" className="d7-x" aria-label="Close" onClick={onClose}>×</button></div></div>
    <div className="d7-pin">
      <h4>Latest filings</h4>
      {fils.length ? <div className="d7-fcards">{fils.map((f) => <div key={f.s + f.d + f.t} className="d7-fcard"><small>{dShort(f.d)}</small><b title={f.n}>{coName(f.n)}</b><span>{f.t}</span></div>)}</div>
        : <p className="d7-muted">No filing of this kind in the last 90 days.</p>}
      <div className="d7-pfoot"><p className="d7-muted">{NOTE}</p>{all}</div>
    </div>
  </section>;
}

export function ChangesView() {
  const f = useFigs(), [ui, set] = useUiStore(), phone = usePhone();
  const [ref, cols] = useCols(phone ? 150 : 240, 2, 4);
  const max = Math.max(1, ...f.events.map((g) => g.n));
  const open = f.events.find((g) => g.k === ui.gopen);
  return <div className="d7-changes" ref={ref}>
    <p className="d7-line">Companies with at least one such exchange filing in the last 90 days. A company can be in more than one group. <Tip k="groups" /></p>
    {chunk(f.events, cols).map((row, i) => <div key={i}>
      <div className="d7-grid" style={{ "--d7-cols": cols } as CSSProperties}>{row.map((g) => {
        const on = ui.gopen === g.k;
        return <div key={g.k} className={"d7-gc" + (on ? " on" : "")}>
          <button type="button" className="d7-tc-hit" aria-expanded={on} aria-label={(on ? "Close " : "Open ") + g.label} onClick={() => set({ gopen: on ? "" : g.k })} />
          <h3>{g.label}</h3>
          <p className="d7-tc-n"><b>{inGroup(g.n)}</b><span>companies{phone ? "" : " · 90 days"}</span></p>
          <span className="d7-gbar"><i style={{ width: `${Math.round((g.n * 100) / max)}%` }} /></span>
          <p className="d7-gm">{phone ? "3M" : "3-month median"} <Fig v={g.m3} /></p>
          {!phone && <p className="d7-gl" title={g.full.join("; ")}>Latest: {g.names.join(", ") || "none in 90 days"}</p>}
        </div>;
      })}</div>
      {!phone && open && row.includes(open) && <Panel g={open} onClose={() => set({ gopen: "" })} />}
    </div>)}
    {phone && open && <Panel g={open} onClose={() => set({ gopen: "" })} />}
    <SlimRows />
  </div>;
}
