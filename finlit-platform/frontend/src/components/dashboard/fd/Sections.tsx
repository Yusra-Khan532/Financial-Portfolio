// Task #748 (dashboard developer pack of 16 Dec 2026, 01 §2 and §5): the numbered section card every section sits in, and Customise.
//   FdSection    "01" in gold serif before the serif title, the one-line subtitle (hidden in Compact), the fold chevron (the folded state is
//                remembered with the account) and the header's own tools on the right. A folded section shows its one-line summary in the header.
//   FdCustomise  the side panel's content: each section on or off and "Starts open" / "Starts folded", Reset to default, Done.
// Every change is saved with the account (prefs.dashLayout). Classes fd-.
import { useRef, type ReactNode } from "react";
import { useHeldHeight } from "../../../lib/heldHeight";
import { useDx } from "../dx";
import { FD_BLOCKS, FD_BY, FD_DEFAULT, fdNo, type FdId, type FdLayout } from "../../../lib/fdLayout";

export function FdSection({ id, w, children, right, sub, sum, folded, onFold }: { id: FdId; w: "full" | "half"; children: ReactNode; right?: ReactNode;
  /** the line under the title when the section words it itself (else the pack's line) */ sub?: string;
  /** what the section says right now, shown in the header while it is folded */ sum?: string; folded: boolean; onFold: () => void }) {
  const b = FD_BY[id], box = useRef<HTMLElement>(null);
  useHeldHeight(box, id, !folded);   // task #660 (M9)
  return (
    <section ref={box} className={"fd-card " + w + (folded ? " fd-folded" : "")} id={"fd-" + id} aria-labelledby={"fd-h-" + id} data-fd={id}>
      <div className="fd-hd">
        <div className="fd-hdt" role="button" tabIndex={0} aria-expanded={!folded} aria-controls={"fd-b-" + id} onClick={onFold}
          onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onFold(); } }}>
          <div className="fd-hdt-t">
            <h2 id={"fd-h-" + id} className="fd-serif" tabIndex={-1}><span className="fd-no" aria-hidden="true">{fdNo(id)}</span>{b.title}</h2>
            <p className="fd-sub">{sub ?? b.sub}</p>
          </div>
          {folded && sum && <span className="fd-sum">{sum.split(" · ").map((x, i) => <span key={i}>{x}</span>)}</span>}
          <svg className="fd-chev" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
          <span className="fd-vh">{folded ? "Open" : "Fold"} {b.title}</span>
        </div>
        {right && <div className="fd-tl" onClick={(e) => e.stopPropagation()}>{right}</div>}
      </div>
      <div className="fd-body" id={"fd-b-" + id} hidden={folded}>{children}</div>
    </section>
  );
}

export function FdCustomise({ layout, onChange, onDone }: { layout: FdLayout; onChange: (l: FdLayout) => void; onDone: () => void }) {
  const own = (l: FdLayout) => onChange({ ...l, person: "own" });
  const toggle = (id: FdId) => own({ ...layout, hidden: layout.hidden.includes(id) ? layout.hidden.filter((x) => x !== id) : [...layout.hidden, id] });
  const fold = (id: FdId) => own({ ...layout, collapsed: layout.collapsed.includes(id) ? layout.collapsed.filter((x) => x !== id) : [...layout.collapsed, id] });
  return (
    <div className="fd-cust">
      <p className="fd-dl-i">Turn sections on or off and choose which start folded. Your choice is saved to your account and used on every device.</p>
      {FD_BLOCKS.map((b) => {
        const on = !layout.hidden.includes(b.id), folded = layout.collapsed.includes(b.id);
        return (
          <div key={b.id} className={"fd-tgl" + (on ? "" : " off")} data-id={b.id}>
            {/* task #660 (01-ab4): the section's name is the switch's label (its name keeps the section's words, "Show Alerts"), so a tap on the name turns the section on or off */}
            <label htmlFor={"fd-sw-" + b.id}><b>{fdNo(b.id)}</b> {b.title}</label>
            <span className="fd-tgl-c">
              <button type="button" className="fd-btn fd-sm fd-ghost" onClick={() => fold(b.id)} aria-pressed={folded} disabled={!on}>{folded ? "Starts folded" : "Starts open"}</button>
              <button type="button" role="switch" className="fd-sw" id={"fd-sw-" + b.id} aria-checked={on} aria-label={`Show ${b.title}`} onClick={() => toggle(b.id)} />
            </span>
          </div>);
      })}
      <div className="fd-cust-f">
        <button type="button" className="fd-btn" onClick={() => onChange({ ...FD_DEFAULT, tour: layout.tour, density: layout.density, tab: layout.tab, alertsOpen: layout.alertsOpen })}>Reset to default</button>
        <button type="button" className="fd-btn pri" onClick={onDone}>Done</button>
      </div>
    </div>
  );
}

/** "N cards hidden · Show": cards hidden from their ⋯ menu come back from here (inside the dashboard's card provider). */
export function HiddenRestore() {
  const dx = useDx(), n = dx?.hidden.size ?? 0;
  if (!n) return null;
  return <p className="fd-restore"><button type="button" className="fd-lk" onClick={() => dx!.restore()}>{n} {n === 1 ? "card" : "cards"} hidden · Show</button></p>;
}
