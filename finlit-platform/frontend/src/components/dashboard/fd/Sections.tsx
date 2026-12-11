// Task #616 (pack 00): the numbered section card every dashboard section sits in, and Customise (Set up for, Compact / Detailed, "In plain words",
// and each section on or off, moved up or down, half or full width). Every change is saved with the account (prefs.dashLayout).
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Icon } from "../../../lib/icons";
import { useDx } from "../dx";
import { FD_BY, FD_EXPLAIN, FD_PEOPLE, FD_PERSON_IDS, fdPreset, fdWidth, type FdId, type FdLayout } from "../../../lib/fdLayout";

/** One numbered section: "01" in gold before a 26 px serif title, its line, the plain-words line when switched on, and the cards inside. */
export function FdSection({ id, n, w, explain, children, right, note }: { id: FdId; n: number; w: "full" | "half"; explain: boolean; children: ReactNode; right?: ReactNode;
  /** the line under the title when the section changes it (Your money: per tab) */ note?: string }) {
  const b = FD_BY[id];
  return (
    <section className={"fd-card " + w} id={"fd-" + id} aria-labelledby={"fd-h-" + id} data-fd={id}>
      <div className="fd-hd">
        <div className="fd-hdt">
          <h2 id={"fd-h-" + id} className="fd-serif" tabIndex={-1}><span className="fd-no" aria-hidden="true">{String(n).padStart(2, "0")}</span>{b.title}</h2>
          {(note ?? b.note) ? <p>{note ?? b.note}</p> : null}
        </div>
        {right}
      </div>
      {explain && <p className="fd-ex"><b>In plain words.</b> {FD_EXPLAIN[id]}</p>}
      <div className="fd-body">{children}</div>
    </section>
  );
}

export function FdCustomise({ layout, onChange, onDone, has }: { layout: FdLayout; onChange: (l: FdLayout) => void; onDone: () => void;
  /** whether a section has anything to show yet (a section whose part is still being built says so) */ has: (id: FdId) => boolean }) {
  const box = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<FdId | null>(null);
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    box.current?.querySelector<HTMLElement>("button")?.focus();
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") onDone(); };
    document.addEventListener("keydown", k);
    return () => { document.removeEventListener("keydown", k); prev?.focus?.(); };
  }, [onDone]);
  const own = (l: FdLayout) => onChange({ ...l, person: "own" });
  const toggle = (id: FdId) => own({ ...layout, hidden: layout.hidden.includes(id) ? layout.hidden.filter((x) => x !== id) : [...layout.hidden, id] });
  const width = (id: FdId) => own({ ...layout, wide: layout.wide.includes(id) ? layout.wide.filter((x) => x !== id) : [...layout.wide, id] });
  const drop = (on: FdId) => { if (!drag || drag === on) return; const o = layout.order.filter((x) => x !== drag); o.splice(o.indexOf(on), 0, drag); own({ ...layout, order: o }); setDrag(null); };
  return (
    <>
      <div className="fd-scrim" onClick={onDone} />
      <div className="fd-cust" ref={box} role="dialog" aria-modal="true" aria-labelledby="fd-cust-h">
        <div className="fd-cust-h"><h2 id="fd-cust-h" className="fd-serif">Customise your dashboard</h2><button type="button" className="fd-ib" aria-label="Close" onClick={onDone}><Icon name="close" size={16} /></button></div>
        <div className="fd-cust-b">
          <span className="fd-lab">Set up for</span>
          <div className="fd-chips">{FD_PERSON_IDS.map((k) => <button key={k} type="button" aria-pressed={layout.person === k} onClick={() => onChange(fdPreset(k, layout.tour))}>{FD_PEOPLE[k].name}</button>)}</div>
          <div className="fd-opts">
            <div className="fd-seg" role="group" aria-label="View">{(["compact", "detailed"] as const).map((d) => <button key={d} type="button" aria-pressed={layout.density === d} onClick={() => own({ ...layout, density: d })}>{d === "compact" ? "Compact" : "Detailed"}</button>)}</div>
            <label className="fd-swl"><button type="button" role="switch" className="fd-sw" aria-checked={layout.explain} onClick={() => onChange({ ...layout, explain: !layout.explain })} aria-label="In plain words" /><span>In plain words <small>one line on every section</small></span></label>
          </div>
          <span className="fd-lab">Sections</span>
          <ol className="fd-cl">
            {layout.order.map((id, i) => {
              const on = !layout.hidden.includes(id), b = FD_BY[id];
              return (
                <li key={id} draggable onDragStart={() => setDrag(id)} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); drop(id); }} className={on ? "" : "off"} data-id={id}>
                  <button type="button" role="switch" className="fd-sw" aria-checked={on} aria-label={`${b.title}: ${on ? "on" : "off"}`} onClick={() => toggle(id)} />
                  <span className="fd-clt"><b>{b.title}</b><small>{has(id) ? b.note : "Being built: shows here once it is ready"}</small></span>
                  {b.half && <button type="button" className="fd-btn fd-sm" onClick={() => width(id)} aria-label={`${b.title}: make ${fdWidth(layout, id) === "half" ? "full" : "half"} width`}>{fdWidth(layout, id) === "half" ? "Half" : "Full"}</button>}
                  <button type="button" className="fd-ib" aria-label={`Move ${b.title} up`} disabled={i === 0} onClick={() => own({ ...layout, order: swap(layout.order, i, i - 1) })}><Icon name="chevronUp" size={16} /></button>
                  <button type="button" className="fd-ib" aria-label={`Move ${b.title} down`} disabled={i === layout.order.length - 1} onClick={() => own({ ...layout, order: swap(layout.order, i, i + 1) })}><Icon name="chevronDown" size={16} /></button>
                </li>);
            })}
          </ol>
        </div>
        <div className="fd-cust-f">
          <button type="button" className="fd-btn" onClick={() => onChange(fdPreset(layout.person === "own" ? "long" : layout.person, layout.tour))}>Reset to {FD_PEOPLE[layout.person === "own" ? "long" : layout.person].name}</button>
          <span className="fd-fine">Saved to your account and used on every device.</span>
          <button type="button" className="fd-btn pri" onClick={onDone}>Done</button>
        </div>
      </div>
    </>
  );
}
const swap = <T,>(xs: T[], a: number, b: number) => { const o = [...xs]; [o[a], o[b]] = [o[b], o[a]]; return o; };

/** "N cards hidden · Show": cards hidden from their ⋯ menu come back from here (inside the dashboard's card provider). */
export function HiddenRestore() {
  const dx = useDx(), n = dx?.hidden.size ?? 0;
  if (!n) return null;
  return <p className="fd-restore"><button type="button" className="fd-lk" onClick={() => dx!.restore()}>{n} {n === 1 ? "card" : "cards"} hidden · Show</button></p>;
}
