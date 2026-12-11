// Task #640 (spec 7a): the Full report's peer-table filters. They run in the browser over the rows this plan already received (a locked section
// never arrives, so there is nothing to reveal); one tap turns a chip on, a second turns it off; chips of one kind widen the list, kinds narrow it;
// the table keeps its filter when it is sorted (sorting moves rows, the filter hides them); "n of N", and an empty state with Clear.
import { useEffect, useState, type RefObject } from "react";

type Test = (cells: string[], col: (name: RegExp) => number) => boolean;
type Chip = { label: string; test: Test };
type Group = { name: string; chips: Chip[] };

const val = (s: string | undefined) => { const m = (s || "").replace(/,/g, "").replace(/[−–]/g, "-").match(/-?\d+(\.\d+)?/); return m ? Number(m[0]) : NaN; };
const at = (cells: string[], i: number) => (i >= 0 ? cells[i] : undefined);
const grew: Test = (c, col) => val(at(c, col(/profit yoy/i))) > 0;
const fell: Test = (c, col) => { const g = val(at(c, col(/profit yoy/i))), p = val(at(c, col(/^profit ₹/i))); return g <= 0 || p < 0; };

export const PEER_FILTERS: Record<"banks" | "order", Group[]> = {
  banks: [
    { name: "Bank type", chips: [{ label: "New private", test: (c) => /new private/i.test(c[0]) }, { label: "Old private", test: (c) => /old private/i.test(c[0]) },
      { label: "Other", test: (c) => !/(new|old) private/i.test(c[0]) }] },
    { name: "Profit", chips: [{ label: "Grew", test: grew }, { label: "Fell or loss", test: fell }] },
    { name: "Bad loans", chips: [{ label: "GNPA under 1.5%", test: (c, col) => val(at(c, col(/^gnpa/i))) < 1.5 }, { label: "GNPA 2% or more", test: (c, col) => val(at(c, col(/^gnpa/i))) >= 2 }] },
  ],
  order: [
    { name: "Profit", chips: [{ label: "Grew", test: grew }, { label: "Fell or loss", test: fell }] },
    { name: "Order book", chips: [{ label: "3+ years of work", test: (c, col) => val(at(c, col(/years of work/i))) >= 3 }] },
  ],
};

/** Which rows pass: within a kind any chip on passes, across kinds every kind with a chip on must pass. Pure: tested. */
export function passes(cells: string[], head: string[], groups: Group[], on: Set<string>): boolean {
  const col = (rx: RegExp) => head.findIndex((h) => rx.test(h));
  return groups.every((g) => { const live = g.chips.filter((c) => on.has(g.name + ":" + c.label)); return !live.length || live.some((c) => c.test(cells, col)); });
}

export function PeerFilters({ kind, box }: { kind: "banks" | "order"; box: RefObject<HTMLDivElement | null> }) {
  const groups = PEER_FILTERS[kind];
  const [on, setOn] = useState<Set<string>>(new Set());
  const [count, setCount] = useState<{ n: number; all: number } | null>(null);
  useEffect(() => {
    const table = box.current?.querySelector<HTMLTableElement>("table.kd-t");
    if (!table || !table.tBodies[0]) return;
    const head = Array.from(table.tHead?.rows[0]?.cells || []).map((c) => (c.textContent || "").trim());
    const rows = Array.from(table.tBodies[0].rows);
    let n = 0;
    for (const r of rows) {
      const ok = passes(Array.from(r.cells).map((c) => (c.textContent || "").replace(/\s+/g, " ").trim()), head, groups, on);
      r.hidden = !ok;
      n += ok ? 1 : 0;
    }
    setCount({ n, all: rows.length });
  }, [on, box, groups]);
  const flip = (k: string) => setOn((s) => { const x = new Set(s); if (x.has(k)) x.delete(k); else x.add(k); return x; });
  return (
    <div className="lk-filt" role="group" aria-label="Filter the peer table">
      {groups.map((g) => (
        <span key={g.name} className="lk-fg"><small>{g.name}</small>{g.chips.map((c) => {
          const k = g.name + ":" + c.label;
          return <button key={k} type="button" className="lk-chip" aria-pressed={on.has(k)} onClick={() => flip(k)}>{c.label}</button>;
        })}</span>))}
      {count && <span className="lk-count">{count.n} of {count.all}</span>}
      {on.size > 0 && <button type="button" className="lk-clear" onClick={() => setOn(new Set())}>Clear</button>}
      {count && count.n === 0 && <p className="lk-empty">No company matches these filters. <button type="button" className="lk-clear" onClick={() => setOn(new Set())}>Clear</button></p>}
    </div>
  );
}
