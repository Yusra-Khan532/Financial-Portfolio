// Task #660 (09-s11): the Columns panel's "Any figure" part. The figures of the Query builder's "Add a rule" list (GET /api/screener/catalog, the
// reader's plan only: a locked or hidden figure is not offered) can be added to an open screen as columns, up to FIG_MAX, kept with the screen.
// The server puts the latest value of each on the rows (presets/api.py with_figures); this part only picks them.
import { useId, useMemo, useState } from "react";
import { useCatalog, type MetricInfo } from "../../../lib/proscreen";
import { FIG_MAX } from "../../../lib/screenCols";

export const FIG_TITLE = "Any figure";
export const FIG_SAY = "Figures from the Query builder’s list, such as P/E, ROE, ROCE or debt to equity. Each shows its latest value, whatever day the list shows.";
const SHOWN = 8;

/** Lower-case words of a figure, for the search. */
const words = (m: MetricInfo) => `${m.label} ${m.key.replace(/_/g, " ")}`.toLowerCase();

export function FigurePicker({ chosen, set }: { chosen: string[]; set: (key: string, on: boolean) => void }) {
  const cat = useCatalog(), [q, setQ] = useState(""), id = useId();
  const all = useMemo(() => (cat.data?.groups ?? []).flatMap((g) => g.metrics.map((m) => ({ ...m, group: g.label }))).filter((m) => !m.locked && !(m as { hidden?: boolean }).hidden), [cat.data]);
  const byKey = useMemo(() => new Map(all.map((m) => [m.key, m] as const)), [all]);
  const t = q.trim().toLowerCase();
  const found = t ? all.filter((m) => !chosen.includes(m.key) && t.split(/\s+/).every((w) => words(m).includes(w))).slice(0, SHOWN) : [];
  const full = chosen.length >= FIG_MAX;
  const row = (key: string, label: string, say: string, on: boolean) => (
    <label key={key} className="fl-cp-i">
      <input type="checkbox" checked={on} disabled={!on && full} onChange={(e) => set(key, e.target.checked)} />
      <span><b>{label}</b><small>{say}</small></span></label>);
  return (
    <div className="fl-cp-sec fl-figs" role="group" aria-label={FIG_TITLE}>
      <p className="fl-cp-k" aria-hidden="true">{FIG_TITLE}</p>
      <p className="fl-figs-say" id={id + "s"}>{FIG_SAY}</p>
      {chosen.map((k) => { const m = byKey.get(k); return row(k, m?.label ?? k, m ? m.group : "Added to this screen", true); })}
      <input type="search" className="fl-figs-q" value={q} maxLength={40} onChange={(e) => setQ(e.target.value)} aria-describedby={id + "s"}
        placeholder={full ? `${FIG_MAX} added: remove one to add another` : "Find a figure: P/E, ROE, debt…"} aria-label="Find a figure to add" disabled={full} />
      {cat.isLoading && t && <p className="fl-figs-say" role="status">Loading the figures…</p>}
      {cat.isError && <p className="fl-figs-say" role="status">The list of figures could not be loaded. Please try again in a moment.</p>}
      {!!t && !cat.isLoading && !cat.isError && !found.length && <p className="fl-figs-say" role="status">No figure matches “{q.trim()}”.</p>}
      {found.map((m) => row(m.key, m.label, m.group, false))}
    </div>);
}
