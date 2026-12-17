// The overview panel and quick-sort pills above the scheme table: how the schemes shown did, in one glance, and a way to read the table in a chosen order.
import { SortMenu } from "../components/screener/PageParts";   // task #624 MF-09: the screeners' Sort menu
import "../styles/sortmenu.css";
import type { ReactNode } from "react";
import { SORT_PILLS, summarise } from "../lib/mfSummary";
import { aumText, pctText, terText, type FundRow, type ListQuery } from "../lib/mf";
import { Icon } from "../lib/icons";
import { Info } from "../components/Info";
import { displayName } from "../lib/displayName";   // task #542 (item 12): names from data in capitals, for display

/** The five figures above the table (task #130 C-7). Since task #468 one "Fund Market Overview" panel in the team's design: the title with its (i),
 *  the count and data date on the right, then equal cells split by thin lines, each with an icon tile, its number, a label and a short grey line.
 *  Task #530 (team, 6 Dec 2026: XIRR "shall only be visibile in mf portfolio"): the "Median 3-year SIP" cell (an XIRR) is gone, so five cells, not six. */
/*  Task #747 (Chinmay Jain, 16 Dec 2026: "give this a drop box and take it above quick screens and intially it shall be closed"): with `onToggle` the
 *  panel is a drop-down like "How to read this table": the header line (title, (i), count and NAV date, Show / Hide) always shows and opens or closes
 *  the five cells; `open` is kept by the page, so a new filter or page of the table does not close it again. Without `onToggle` it is always open. */
export function SummaryCards({ items, total, plan = "Direct", scope = "in the chosen categories", meta, about, open = true, onToggle }: {
  items: FundRow[]; total: number; plan?: string; scope?: string; meta?: ReactNode; about?: string; open?: boolean; onToggle?: () => void }) {
  const s = summarise(items);
  if (!s.n) return null;
  const plans = plan === "Direct" ? "Direct plans" : plan === "Regular" ? "Regular plans" : "all plans";
  const what = "Schemes counts every scheme that matches the filters; the other four figures describe the schemes on this page of the table, so they follow the filters and the order chosen."
    + (about ? " " + about : "");
  // task #624 (the Mutual funds QA audit, MF-08): each grey line says what it counts; only Schemes counts every match, the others this page of the table
  const cells: { icon: string; value: ReactNode; label: string; sub: ReactNode; title?: string }[] = [
    { icon: "layers", value: total.toLocaleString("en-IN"), label: "Schemes", sub: scope },
    { icon: "growth", value: <span className="pos">{s.up1y}<em> of {s.withR1y}</em></span>, label: "Rose over 1 year", sub: "on this page gained in a year" },
    { icon: "coins", value: s.median1y == null ? "—" : pctText(s.median1y, 1), label: "Median return",
      sub: <>a year on this page{s.median3y != null && <> · 3Y {pctText(s.median3y, 1)}</>}{s.median5y != null && <> · 5Y {pctText(s.median5y, 1)}</>}</> },
    { icon: "pie", value: s.medianTer == null ? "—" : terText(s.medianTer), label: "Median expense", sub: s.withTer ? `a year, ${plans} on this page` : "still being worked out" },
    { icon: "medal", value: s.largestAum ? aumText(s.largestAum.aum) : "—", label: "Largest fund", sub: s.largestAum ? <>{displayName(s.largestAum.name)} · On this page</> : "still being worked out", title: s.largestAum?.name },
  ];
  const drop = !!onToggle;
  const shut = drop && !open;
  return (
    <section className={"mf-ov468" + (drop ? " mf-ov747" + (open ? " is-open" : "") : "")} aria-labelledby="mf-ov468-h">
      <header className="mf-ov468-head" onClick={drop ? onToggle : undefined}>
        <h2 id="mf-ov468-h">Mutual fund market overview{drop && " "}<Info g={{ key: "mf-ov468", label: "Mutual fund market overview", what }} /></h2>
        {meta && <p className="mf-ov468-meta">{meta}</p>}
        {drop && <button type="button" className="mf-howto-show mf-ov747-show" aria-expanded={open} aria-controls="mf-ov468-row" onClick={(e) => { e.stopPropagation(); onToggle!(); }}>
          {open ? "Hide" : "Show"}<span className="mf-ov747-sr"> the overview figures</span><i className="mf-howto-chev" aria-hidden="true" /></button>}
      </header>
      <div className="mf-ov468-row" id="mf-ov468-row" role="group" aria-label="Summary of the schemes on this page" hidden={shut}>
        {cells.map((c) => (
          <div className="mf-ov468-cell" key={c.label}>
            <span className="mf-ov468-ic" aria-hidden="true"><Icon name={c.icon} /></span>
            <b className="mf-ov468-v">{c.value}</b>
            <span className="mf-ov468-l">{c.label}</span>
            <small className="mf-ov468-s" title={c.title}>{c.sub}</small>
          </div>))}
      </div>
    </section>
  );
}

/** Task #341 (prompt section 13): one list holding every order (it was eight pills in a row that wrapped). Task #624 MF-09: the list is the
 *  screeners' own Sort menu (SortMenu), not a native select, and the three quick buttons that repeated its first three orders are gone (the audit:
 *  "keep either the dropdown or the chips, not both"). The same eight orders and the same sorting; a column heading's own sort shows as "the column
 *  picked in the table". */
export function SortPills({ q, onSort }: { q: ListQuery; onSort: (key: ListQuery["sort"], dir: "asc" | "desc") => void }) {
  const cur = SORT_PILLS.findIndex((p) => q.sort === p.key && q.dir === p.dir);
  return (
    <div className="mf-pills" role="group" aria-label="Read the table in this order">
      <SortMenu value={cur < 0 ? "" : String(cur)} options={SORT_PILLS.map((p, i) => ({ v: String(i), label: p.label }))} onPick={(v) => { const p = SORT_PILLS[+v]; if (p) onSort(p.key, p.dir); }} />
    </div>
  );
}

/** Shown while fund size, expense ratio and the checklist are still being worked out after an update (they fill in on their own). */
export function LoadingNotice() {
  return <p className="mf-note" role="status"><span><b>Fund size, expense ratio and the checklist are being worked out.</b> They fill in by themselves a little while after each update (the first run reads about five years of month-end NAVs). Returns and NAVs are shown now.</span></p>;
}
