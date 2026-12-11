// Task #653 (the team, 11 Dec 2026: "i need pie chart for each sector and over diverwsification pie chart too in this and give a drop down for each sector";
// the screenshot marks "What your funds own: sector and size" on the MF portfolio's Mix & overlap tab). Two pies above the grid, from the same figures:
// the shares by sector (the list's diversification) and, for the sector picked in the drop-down, its shares by company size with its biggest companies.
// They follow the grid's Macro sector · 12 | Sector · 22 switch. Figures are the server's look-through (each fund house's latest monthly file); describes only.
import { useEffect, useId, useMemo, useState } from "react";
import "./sectorPies.css";

type Stock = { name: string; symbol: string | null; w: number };
export type PieRow = { name: string; total: number; n: number; cells: Record<string, { w: number; n: number; stocks: Stock[] }> };
type Slice = { key: string; label: string; v: number; tone: number; note?: string };

const SIZE_ORDER: [string, string][] = [["Large", "Large"], ["Mid", "Mid"], ["Small", "Small"], ["Micro", "Micro"], ["Unsized", "Not sized"]];
const TOP = 5;   // the five biggest sectors keep their own colour; the rest share one slice, named in the legend
const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

/** The overall pie's slices: the five biggest sectors, then one "Other N sectors" slice (exported for tests). */
export function sectorSlices(rows: PieRow[], shares: number, level: "macro" | "sector"): Slice[] {
  const base = shares > 0 ? shares : rows.reduce((a, r) => a + r.total, 0) || 1;
  const top = rows.slice(0, TOP).map((r, i) => ({ key: r.name, label: r.name, v: r.total / base, tone: i + 1 }));
  const rest = rows.slice(TOP);
  const restV = rest.reduce((a, r) => a + r.total, 0) / base;
  if (rest.length && restV > 0) top.push({ key: "__other", label: `Other ${rest.length} ${rest.length === 1 ? (level === "macro" ? "macro sector" : "sector") : level === "macro" ? "macro sectors" : "sectors"}`, v: restV, tone: 6, note: rest.map((r) => r.name).join(", ") } as Slice);
  return top;
}
/** One sector's pie: its shares by company size, as parts of the sector (exported for tests). */
export function sizeSlices(row: PieRow): Slice[] {
  const tot = row.total || 1;
  return SIZE_ORDER.filter(([k]) => (row.cells[k]?.w ?? 0) > 0).map(([k, label], i) => ({ key: k, label, v: row.cells[k].w / tot, tone: i + 1, note: `${row.cells[k].n} ${row.cells[k].n === 1 ? "company" : "companies"}` }));
}
/** A sector's biggest companies across its sizes (one line per company, weights added up). */
export function topCompanies(row: PieRow, n = 5): Stock[] {
  const m = new Map<string, Stock>();
  for (const c of Object.values(row.cells)) for (const s of c.stocks) { const k = s.symbol ?? s.name; const p = m.get(k); m.set(k, p ? { ...p, w: p.w + s.w } : { ...s }); }
  return [...m.values()].sort((a, b) => b.w - a.w).slice(0, n);
}

function arc(a0: number, a1: number, R: number, r: number) {
  const C = 60, p = (a: number, rad: number) => [C + rad * Math.sin(a), C - rad * Math.cos(a)].map((x) => x.toFixed(3)).join(" ");
  const big = a1 - a0 > Math.PI ? 1 : 0;
  return `M ${p(a0, R)} A ${R} ${R} 0 ${big} 1 ${p(a1, R)} L ${p(a1, r)} A ${r} ${r} 0 ${big} 0 ${p(a0, r)} Z`;
}
function Pie({ slices, center, sub, label }: { slices: Slice[]; center: string; sub: string; label: string }) {
  const sum = slices.reduce((a, s) => a + s.v, 0) || 1;
  let a = 0;
  // the figure in the middle is page text (the site's type scale), laid over the ring, not drawn inside the SVG
  return (
    <div className="mfpie-ring">
      <svg className="mfpie-svg" viewBox="0 0 120 120" role="img" aria-label={`${label}: ${slices.map((s) => `${s.label} ${pct(s.v)}`).join(", ")}`}>
        {slices.length === 1 ? <circle cx="60" cy="60" r="47" className={"mfpie-t" + slices[0].tone} fill="none" strokeWidth="26" />
          : slices.map((s) => { const a0 = a, a1 = a + (s.v / sum) * 2 * Math.PI; a = a1; return <path key={s.key} d={arc(a0, Math.max(a0, a1 - 0.012), 60, 34)} className={"mfpie-t" + s.tone}><title>{`${s.label}: ${pct(s.v)}`}</title></path>; })}
      </svg>
      <span className="mfpie-mid" aria-hidden="true"><b className="mfpie-c">{center}</b><small className="mfpie-cs">{sub}</small></span>
    </div>
  );
}
function Legend({ slices, of }: { slices: Slice[]; of: string }) {
  return <ul className="mfpie-lg">{slices.map((s) => <li key={s.key} title={s.note}><i className={"mfpie-sw mfpie-b" + s.tone} aria-hidden="true" /><span className="mfpie-ln">{s.label}{s.note && s.key !== "__other" && <small>{s.note}</small>}</span><b>{pct(s.v)}</b><span className="sr-only"> {of}</span></li>)}</ul>;
}

export function SectorPies({ rows, shares, level, asOf }: { rows: PieRow[]; shares: number; level: "macro" | "sector"; /** the fund files' latest month, e.g. "Nov 2026" */ asOf?: string | null }) {
  const id = useId();
  const [pick, setPick] = useState<string>(rows[0]?.name ?? "");
  useEffect(() => { if (!rows.some((r) => r.name === pick)) setPick(rows[0]?.name ?? ""); }, [rows, pick]);
  const all = useMemo(() => sectorSlices(rows, shares, level), [rows, shares, level]);
  const row = rows.find((r) => r.name === pick) ?? rows[0];
  if (!rows.length || !row) return null;
  const word = level === "macro" ? "macro sector" : "sector";
  const real = rows.filter((r) => r.name !== "Listed abroad" && r.name !== "Not classified").length;
  const sizes = sizeSlices(row), cos = topCompanies(row);
  const base = shares > 0 ? shares : 1;
  return (
    <div className="mfpie" data-testid="mf-sector-pies">
      <figure className="mfpie-card">
        <figcaption><b>Diversification across {word}s</b><small>Your shares by {word}: the five biggest, then the rest together.</small></figcaption>
        <div className="mfpie-body"><Pie slices={all} center={String(real)} sub={real === 1 ? word : `${word}s`} label={`Your shares by ${word}`} /><Legend slices={all} of="of your shares" /></div>
      </figure>
      <figure className="mfpie-card">
        <figcaption>
          <label htmlFor={id}><b>Inside one {word}</b></label>
          <select id={id} className="mfpie-sel" value={row.name} onChange={(e) => setPick(e.target.value)}>
            {rows.map((r) => <option key={r.name} value={r.name}>{r.name} · {pct(r.total / base)}</option>)}
          </select>
          <small>{row.name}: {pct(row.total / base)} of your shares, through {row.n} {row.n === 1 ? "company" : "companies"}, by company size.</small>
        </figcaption>
        <div className="mfpie-body"><Pie slices={sizes} center={pct(row.total / base)} sub="of your shares" label={`${row.name} by company size`} /><Legend slices={sizes} of={`of ${row.name}`} /></div>
        {cos.length > 0 && <p className="mfpie-top"><span>Biggest inside:</span> {cos.map((c, i) => <span key={c.symbol ?? c.name}>{i ? ", " : ""}{c.name} {pct(c.w / (row.total || 1))}</span>)}</p>}
      </figure>
      <p className="mfpie-src">Source: each fund house's latest monthly portfolio file{asOf ? `, to ${asOf}` : ""}, added up across your funds. Shares only; debt, cash and gold are left out. A description, not a recommendation.</p>
    </div>
  );
}
