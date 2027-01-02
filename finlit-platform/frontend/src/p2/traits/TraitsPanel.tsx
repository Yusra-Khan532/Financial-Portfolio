// Phase 2, pack 03 (8 Dec 2026): "Stocks with similar traits" on the Tracked investors cards of /superinvestors, behind the flag p2_traits.
// A link at the foot of every investor card opens one panel across the full width of the grid, directly under the row that holds the card (under the
// card on a phone, one card per row), and outlines the card. Everything here lives in <… class="p2-root" data-p2="traits">, classes p2t- only
// (styles: ./traits.css). Describes, never advises: similar figures, not their picks.
import { Fragment, useEffect, useId, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Link } from "react-router";
import { InfoButton } from "../../components/InfoButton";
import { useTraits, type TraitKey, type TraitRow, type Traits } from "./api";
import { COUNT_WORD, cr, day, pct, times } from "./format";
import "./traits.css";
import { NewTag as DatedTag } from "../../components/NewTag";

const INFO_HOLD = "The middle of the range across their named holdings that have this figure.";
const INFO_FILTER = "A little wider than their holdings, so similar companies are not missed. Change any of them in Stock screener.";
const TOP = 8;

/** The site's one info button (components/InfoButton): the explanation is its name and its tip. */
function Info({ text }: { text: string }) {
  return <InfoButton label={text} title={text} />;
}

export function NewTag() {
  return <DatedTag of="traits" className="p2t-new" />;
}

/** The grid's state: which investor's panel is open (one at a time) and how many cards sit in a row (read from the grid's own columns). */
export function useTraitsGrid(enabled: boolean) {
  const ref = useRef<HTMLUListElement>(null);
  const [cols, setCols] = useState(1);
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => {
    const el = ref.current;
    if (!enabled || !el) return;
    const read = () => setCols(Math.max(1, (getComputedStyle(el).gridTemplateColumns || "").split(" ").filter((x) => x && x !== "none").length));
    read();
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(read) : null;
    ro?.observe(el);
    return () => ro?.disconnect();     // the part's listener goes with it
  }, [enabled]);
  return { ref, cols, open, toggle: (k: string) => setOpen((o) => (o === k ? null : k)) };
}
export type TraitsGrid = ReturnType<typeof useTraitsGrid>;

/** The outline of the card whose panel is open: an inline style on the live card, so no class is added to it. */
export const openStyle = (on: boolean): CSSProperties | undefined => (on ? { borderColor: "var(--text)", boxShadow: "0 0 0 1px var(--text)" } : undefined);

/** The link at the foot of an investor card. */
export function TraitsLink({ k, name, grid }: { k: string; name: string; grid: TraitsGrid }) {
  const on = grid.open === k;
  return (
    <div className="p2-root p2t-foot" data-p2="traits">
      <button type="button" className="p2t-tr" aria-expanded={on} aria-controls={on ? `p2t-panel-${k}` : undefined} aria-label={`Stocks with similar traits to ${name}'s named holdings`}
        onClick={() => grid.toggle(k)}>Stocks with similar traits {on ? "▴" : "▾"}</button><NewTag />
    </div>
  );
}

/** After the card at `i`: the open panel when this card ends its row and the open card is in that row. */
export function panelAfter<T extends { key: string; name: string }>(cards: T[], i: number, grid: TraitsGrid): ReactNode {
  const { cols, open } = grid;
  if (!open || !((i + 1) % cols === 0 || i === cards.length - 1)) return null;
  const hit = cards.slice(i - (i % cols), i + 1).find((c) => c.key === open);
  return hit ? <TraitsPanel key={`p2t-${hit.key}`} slug={hit.key} name={hit.name} /> : null;
}

const SORTS: { k: string; label: string; key: keyof TraitRow; dir: 1 | -1 }[] = [
  { k: "largest", label: "Largest first", key: "mcap_cr", dir: -1 }, { k: "pe", label: "Lowest P/E", key: "pe", dir: 1 },
  { k: "roce", label: "Highest ROCE", key: "roce_pct", dir: -1 }, { k: "debt", label: "Least debt", key: "de", dir: 1 },
  { k: "sales", label: "Fastest sales growth", key: "sales_cagr3_pct", dir: -1 }];

/** Sorts all N companies (a missing figure last), then the top 8 are shown. */
export function sortRows(rows: TraitRow[], k: string): TraitRow[] {
  const s = SORTS.find((x) => x.k === k) ?? SORTS[0];
  return [...rows].sort((a, b) => {
    const x = a[s.key] as number | null, y = b[s.key] as number | null;
    if (x == null && y == null) return 0;
    if (x == null) return 1;
    if (y == null) return -1;
    return s.dir * (x - y) || (b.mcap_cr ?? 0) - (a.mcap_cr ?? 0);
  });
}

const FIGS: { k: TraitKey; label: string; hold: (v: number) => string; filter: (f: { min?: number; max?: number }) => string }[] = [
  { k: "mcap_cr", label: "Market cap", hold: cr, filter: (f) => `${cr(f.min)} to ${cr(f.max)}` },
  { k: "pe", label: "P/E", hold: (v) => times(v), filter: (f) => `${times(f.min)} to ${times(f.max)}` },
  { k: "roce_pct", label: "ROCE", hold: pct, filter: (f) => `at least ${pct(f.min)}` },
  { k: "de", label: "Debt to equity", hold: (v) => times(v, 2), filter: (f) => `at most ${times(f.max, 2)}` },
  { k: "sales_cagr3_pct", label: "Sales growth, 3 years", hold: pct, filter: (f) => `at least ${pct(f.min)} a year` }];

export function TraitsPanel({ slug, name }: { slug: string; name: string }) {
  const q = useTraits(slug);
  return (
    <li className="p2-root p2t-panel" data-p2="traits" id={`p2t-panel-${slug}`} aria-label={`Stocks with similar traits to ${name}'s named holdings`}>
      {q.isPending ? <p className="p2t-mut" role="status">Working out the traits of {name}'s named holdings…</p>
        : q.isError ? <p className="p2t-mut" role="alert">{q.error.status === 403 ? "The traits come with the Gold plan, as the holdings do." : "The traits could not be loaded. Please try again in a moment."}</p>
        : <Body d={q.data} name={name} />}
      <div className="p2t-guard"><b>Similar figures, not their picks.</b> These companies are not owned by {name} as far as the filings show, and FinLit does not suggest them. They only share the {COUNT_WORD[q.data ? Object.values(q.data.traits).filter(Boolean).length : 5] ?? "five"} figures above. Holdings come from quarterly filings and can be months old.</div>
    </li>
  );
}

function Body({ d, name }: { d: Traits; name: string }) {
  const [sort, setSort] = useState("largest");
  const sid = useId();
  const rows = useMemo(() => sortRows(d.rows, sort).slice(0, TOP), [d.rows, sort]);
  const held = new Set(d.sectors_held);
  const nFig = FIGS.filter((f) => d.traits[f.k]).length;
  const word = COUNT_WORD[nFig] ?? String(nFig);
  return (
    <div className="p2t-two">
      <div>
        <h3 className="p2t-h3">Traits of these holdings</h3>
        <p className="p2t-lead">What their holdings have in common, in five figures. FinLit turns them into Stock screener filters you can change.</p>
        <div className="p2t-tw" tabIndex={0} role="region" aria-label={`Traits of ${name}'s named holdings`}>
          <table className="p2t-t p2t-tr5">
            <thead><tr><th scope="col">Figure</th><th scope="col">Their holdings<Info text={INFO_HOLD} /></th><th scope="col">Filter set to<Info text={INFO_FILTER} /></th></tr></thead>
            <tbody>{FIGS.map((f) => { const t = d.traits[f.k]; return (
              <tr key={f.k}><th scope="row">{f.label}</th>
                <td>{!t ? "—" : t.low === t.high ? f.hold(t.low) : `${f.hold(t.low)} to ${f.hold(t.high)}`}</td>
                <td>{t ? <span className="p2t-chip">{f.filter(t.filter)}</span> : <span className="p2t-mut" title="None of their holdings has this figure, so it is not a filter">—</span>}</td></tr>); })}</tbody>
          </table>
        </div>
        {d.sectors_held.length > 0 && <p className="p2t-note">Sectors they hold: {d.sectors_held.join(", ")}. Kept as a column, not a filter, so other sectors with the same figures still show.</p>}
        <p className="p2t-note">{d.holdings_used} named {d.holdings_used === 1 ? "holding" : "holdings"}{d.as_of_filings ? ` in the ${day(d.as_of_filings)} filings` : ""}; figures of {d.as_of_prices ? `the ${day(d.as_of_prices)} close` : "the latest close"} and the latest full-year statements. They describe the past, not a forecast.</p>
      </div>
      <div>
        <div className="p2t-row">
          <h3 className="p2t-h3">{d.count.toLocaleString("en-IN")} {d.count === 1 ? "company shares" : "companies share"} these traits</h3>
          <span className="p2t-sp" />
          <label className="p2t-sort" htmlFor={sid}>Sort</label>
          <select id={sid} className="p2t-sel" value={sort} onChange={(e) => setSort(e.target.value)}>{SORTS.map((s) => <option key={s.k} value={s.k}>{s.label}</option>)}</select>
        </div>
        <p className="p2t-lead">Top {TOP} shown. Their own named holdings are left out.</p>
        {d.count === 0 ? <p className="p2t-empty">No other listed company meets all {word} figures. Open in Stock screener to loosen one.</p>
          : <div className="p2t-tw" tabIndex={0} role="region" aria-label="Companies that share these traits, scrolls sideways">
            <table className="p2t-t p2t-sim">
              <thead><tr><th scope="col">Company</th><th scope="col" className="p2t-r">Market cap</th><th scope="col" className="p2t-r">P/E</th><th scope="col" className="p2t-r">ROCE</th><th scope="col" className="p2t-r">Debt/eq.</th><th scope="col" className="p2t-r">Sales growth</th></tr></thead>
              <tbody>{rows.map((r) => (
                <tr key={r.symbol}>
                  <th scope="row"><Link className="p2t-co" to={`/stocks/${encodeURIComponent(r.symbol)}`}>{r.name}</Link>
                    <span className="p2t-sec">{r.sector ?? "Sector not classified"}{r.sector && held.has(r.sector) && <Fragment> · <span className="p2t-held">a sector they hold</span></Fragment>}</span></th>
                  <td className="p2t-r">{cr(r.mcap_cr)}</td><td className="p2t-r">{times(r.pe)}</td><td className="p2t-r">{pct(r.roce_pct)}</td>
                  <td className="p2t-r">{times(r.de, 2)}</td><td className="p2t-r">{pct(r.sales_cagr3_pct)}</td>
                </tr>))}</tbody>
            </table>
          </div>}
        <div className="p2t-row p2t-go">
          <Link className="p2t-pri" to={d.screener_link}>{d.count === 0 ? "Open in Stock screener →" : `Open all ${d.count.toLocaleString("en-IN")} in Stock screener →`}</Link>
          <span className="p2t-note">The filters arrive set; change or remove any of them there.</span>
        </div>
      </div>
    </div>
  );
}

const FAQ: [string, string][] = [
  ["What are similar traits?", "Five figures that an investor’s named holdings have in common: size, P/E, ROCE, debt and sales growth. FinLit turns them into Stock screener filters."],
  ["Are these their holdings?", "No. Their own named holdings are left out. The list only shares the five figures."],
  ["Why do filings lag?", "Shareholding is filed each quarter, after the quarter ends, and only holders of 1% or more are named. An investor may have bought or sold since."],
  ["Can I change the filters?", "Yes. They open in the Stock screener, where you can change or remove any of them."]];

/** "Questions about this page": the Similar traits group (4 questions), folded, as the pack's page questions. */
export function TraitsFaq() {
  const [open, setOpen] = useState(false);
  return (
    <div className="p2-root" data-p2="traits">
      <details className="p2t-faq" onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}>
        <summary><span className="p2t-fqh"><b className="p2t-fq">Questions about this page</b><small>Similar traits · {FAQ.length} questions</small></span><span className="p2t-sh">{open ? "Hide ▴" : "Show ▾"}</span></summary>
        <div className="p2t-fb">{FAQ.map(([q, a]) => <details key={q} className="p2t-q"><summary>{q}</summary><p>{a}</p></details>)}</div>
      </details>
    </div>
  );
}
