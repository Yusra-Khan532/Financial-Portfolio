// 25 Dec 2026 (founder: "in section 5 we have to show P&L, balance sheet and cash flow one by one below each other"): the three filed statements as three
// tables, one under the other, in the order readers know. No tab hides a statement. Under them one box holds every chart of the three (they stood between
// the tables, so the tables were never next to each other). Costs are never coloured: a cost that rises is neither good nor bad by itself.
import type { ReactNode } from "react";
import type { Financials, Glossary, Table } from "../lib/api";
import { InfoTerm } from "../components/Info";
import { HScroll } from "../components/HScroll";
import { TabGroup, type TabView } from "../components/TabGroup";
import { ChartZoom } from "../components/ChartZoom";
import { Icon } from "../lib/icons";
import { FinChart, type FinKind } from "../charts/FinChart";
import { Spark } from "../charts/Small";
import { signed } from "../lib/format";
import { cashWords, lossWords, LOSS_ROWS } from "../lib/changeWords";
import { PeriodCut } from "./PeriodCut";
import { BS_INFO, CF_INFO, COST_ROWS, PL_INFO, PL_LABEL, plCell } from "./plDefinitions";
import { cfChartViews, plChartViews } from "./MoreCharts";
import { revenueForRatios, totalOnly } from "./sanityNotes789";
import { yearEnds } from "../lib/yearEnd";

type N = number | null;
type RowDef = [key: string, label: string, total?: boolean];
export type StKind = "pl" | "q" | "bs" | "cf";

const PL_ROWS: RowDef[] = [["revenue", "Revenue"], ["total_income", "Total income"], ["expenses", PL_LABEL.expenses], ["operating_profit", PL_LABEL.operating_profit, true], ["other_income", "Other income"], ["finance_costs", "Interest"], ["depreciation", "Depreciation"], ["exceptional_items", "Exceptional items"], ["profit_before_tax", "Profit before tax", true], ["tax", "Tax"], ["net_profit", "Net profit", true], ["eps", "EPS (₹)"]];
const OWED: RowDef[] = [["equity_capital", "Equity capital"], ["reserves", "Reserves"], ["total_equity", "Shareholders' money", true], ["minority_interest", "Minority interest"], ["borrowings", "Borrowings"], ["other_liabilities", "Other liabilities"], ["total_liabilities", "Total owed to others", true]];
const OWNED: RowDef[] = [["fixed_assets", "Fixed assets"], ["cwip", "Work in progress on new assets"], ["investments", "Investments"], ["inventories", "Inventories"], ["receivables", "Receivables"], ["cash", "Cash"], ["other_assets", "Other assets"], ["total_assets", "Total assets", true]];
const CF_ROWS: RowDef[] = [["operating", "Cash from operations"], ["investing", "Cash from investing"], ["financing", "Cash from financing"], ["net_cash_flow", "Net cash flow", true], ["capex", "Capital expenditure"], ["free_cash_flow", "Free cash flow", true], ["dividends_paid", "Dividends paid"]];

/** "Other assets", so the lines add up to the total: total assets less every asset line that is shown. Null for a year without a total or fixed assets. */
export function otherAssets(t: Table): N[] | null {
  const tot = t.rows.total_assets, fixed = t.rows.fixed_assets;
  if (!tot || !fixed) return null;
  const parts = ["fixed_assets", "cwip", "investments", "inventories", "receivables", "cash"].map((k) => t.rows[k]).filter(Boolean) as N[][];
  const out = tot.map((x, i) => { if (x == null || fixed[i] == null) return null; const v = x - parts.reduce((a, p) => a + (p[i] ?? 0), 0); return Math.abs(v) < 0.5 ? 0 : v; });
  return out.some((x) => x != null && x > 0) && !out.some((x) => x != null && x < 0) ? out : null;
}
/** A line is left out when it has no figure in any year, and exceptional items and minority interest when they are nil throughout. */
const keep = (t: Table) => ([k]: RowDef): boolean => { const v = t.rows[k] as N[] | undefined; if (!v || !v.some((x) => x != null)) return false; if (k === "total_income") return totalOnly(t).size > 0;   /* task #944: the figure under its own name, only where revenue is not known */ return k === "exceptional_items" || k === "minority_interest" ? v.some((x) => x != null && Math.abs(x) >= 0.5) : true; };

const SPENT = new Set(["investing", "financing", "capex", "dividends_paid"]);
/** The change of a cash flow line: a percentage between two amounts of the same sign, else a word; never coloured, more cash spent is not bad by itself. */
function CashChange({ k, now, before }: { k: string; now: N; before: N }) {
  if (now == null || before == null || Math.abs(before) < 0.5) return <span className="faint">—</span>;
  if (before > 0 && now > 0) { const p = (now / before - 1) * 100; return <span className="st-c">{p > 900 ? "▲ over 10×" : signed(p, 1)}</span>; }
  return <span className="st-c">{SPENT.has(k) && before < 0 && now < 0 ? (now > before ? "Less went out" : "More went out") : cashWords(now, before) ?? "—"}</span>;
}
/** One change: a percentage, a word where a loss is involved, "over 10×" past ten times; a cost in plain grey with its arrow. */
export function ChangeText({ k, now, before, plain = false }: { k: string; now: N; before: N; /** a balance sheet line: never coloured, except shareholders' money */ plain?: boolean }) {
  const w = LOSS_ROWS.has(k) ? lossWords(now, before) : null;
  if (w) return <span className={"st-w " + (w.tone === "up" ? "pos" : w.tone === "down" ? "neg" : "faint")}>{w.text}</span>;
  const p = now == null || before == null || before <= 0 || k === "exceptional_items" ? null : (now / before - 1) * 100;
  if (p == null) return <span className="faint">—</span>;
  const grey = plain || COST_ROWS.has(k) || Math.abs(p) < 0.05;
  return <span className={grey ? "st-c" : p > 0 ? "pos" : "neg"}>{p > 900 ? "▲ over 10×" : signed(p, 1)}</span>;
}

const NAME: Record<StKind, string> = { pl: "Profit & loss", q: "Profit & loss", bs: "Balance sheet", cf: "Cash flow" };
const INFO: Record<StKind, Record<string, Glossary>> = { pl: PL_INFO, q: PL_INFO, bs: BS_INFO, cf: CF_INFO };

export function StatementTable({ kind, t: t0, lender, tools, notes }: { kind: StKind; t: Table; lender?: boolean; tools?: ReactNode; notes?: ReactNode }) {
  const oa = kind === "bs" ? otherAssets(t0) : null;
  const t = oa ? { ...t0, rows: { ...t0.rows, other_assets: oa } } : t0;
  const last = t.periods.length - 1, ends = kind !== "q" ? yearEnds(t.periodEnds) : null;
  const nameOf = (k: string, label: string) => (k === "operating_profit" && lender ? "Operating profit" : k === "other_assets" && lender ? "Loans and other assets" : label);
  const tail = kind === "q" ? 3 : 2, cols = 1 + t.periods.length + tail;
  const body = (defs: RowDef[]) => defs.filter(keep(t)).map(([k, label, tot]) => {
    const v = k === "dividends_paid" ? (t.rows[k] as N[]).map((x) => (x != null && x > 0 ? null : x)) : (t.rows[k] as N[]);   // dividends are money out: a plus is a provider's slip, so the year shows a dash
    const g = k === "revenue" ? revenueForRatios(v) : v;   // task #940: no growth to or from a zero revenue
    return (
      <tr key={k} className={tot ? "tot" : ""} data-row-key={k}>
        <td className="fp-l"><InfoTerm g={INFO[kind][k]}>{nameOf(k, label)}</InfoTerm></td>
        {v.map((x, i) => <td key={i} className={i === last ? "latest" : ""}>{plCell(k, x)}</td>)}
        {kind === "q" ? <><td><ChangeText k={k} now={g[last]} before={g[last - 1] ?? null} /></td><td><ChangeText k={k} now={g[last]} before={yearAgo(t, g)} /></td></> : <td>{kind === "cf" ? <CashChange k={k} now={v[last]} before={v[last - 1] ?? null} /> : <ChangeText k={k} now={g[last]} before={g[last - 1] ?? null} plain={kind === "bs" && k !== "total_equity"} />}</td>}
        <td className="st-sp"><Spark values={v} color="var(--muted)" w={76} h={22} /></td>
      </tr>);
  });
  // years with only revenue and net profit (Lenskart, Groww before listing) are named once, so the dashes under them are explained
  const defs0 = (kind === "bs" ? [...OWED, ...OWNED] : kind === "cf" ? CF_ROWS : PL_ROWS).filter(keep(t));
  const thin = kind === "q" || defs0.length < 5 ? [] : t.periods.filter((_, i) => i !== last && defs0.filter(([k]) => (t.rows[k] as N[])?.[i] == null).length > defs0.length * 0.55);
  return (
    <div className="card acc st-card" id={"fin-" + (kind === "q" ? "pl" : kind)}>
      <div className="st-h">
        <h3>{NAME[kind]}</h3>
        <span className="st-r">₹ crore · {kind === "q" ? `${t.periods[0]} to ${t.periods[last]}` : `yearly, ${t.periods[0]} to ${t.periods[last]}`}</span>
        {tools ? <div className="st-tools">{tools}</div> : null}
      </div>
      {notes}
      {thin.length > 0 && <p className="faint st-note">{thin.length === 1 ? thin[0] : `${thin[0]} to ${thin[thin.length - 1]}`}: our data has only the main lines for {thin.length === 1 ? "this year" : "these years"}.</p>}
      {/* the number of columns decides how wide the name column may be, so a two-year company's table is not stretched across the page */}
      <PeriodCut periods={t.periods.length} tail={tail}><HScroll className={t.periods.length <= 3 ? "st-few" : ""} label={NAME[kind].toLowerCase() + " table"}><table className="st-t">
        <thead><tr><th className="fp-l">₹ Cr</th>{t.periods.map((p, i) => <th key={p} className={i === last ? "latest" : ""}>{p}</th>)}{kind === "q" ? <><th>vs last quarter</th><th>vs year ago</th></> : <th>vs last year</th>}<th className="st-sp">Trend</th></tr>
          {ends && <tr className="ye-row"><td className="fp-l faint">Year ends</td>{ends.map((x, i) => <td key={i} className={"faint" + (i === last ? " latest" : "")}>{x}</td>)}<td /><td /></tr>}</thead>
        {kind === "bs"
          ? <><tbody><tr className="st-g"><th scope="colgroup" colSpan={cols}>Where the money came from</th></tr>{body(OWED)}</tbody><tbody><tr className="st-g"><th scope="colgroup" colSpan={cols}>What the company owns</th></tr>{body(OWNED)}</tbody></>
          : <tbody>{body(kind === "cf" ? CF_ROWS : PL_ROWS)}</tbody>}
      </table></HScroll></PeriodCut>
    </div>
  );
}

/** The same quarter a year earlier, found by its name (Sep 2026 → Sep 2025), so a missing quarter in between never makes another quarter stand in for it. */
export function yearAgo(t: Pick<Table, "periods">, v: N[]): N {
  const m = /^(\w{3}) (\d{4})$/.exec(t.periods[t.periods.length - 1] ?? "");
  if (!m) return v[v.length - 5] ?? null;
  const i = t.periods.indexOf(`${m[1]} ${Number(m[2]) - 1}`);
  return i < 0 ? null : v[i] ?? null;
}
/** Quarters missing between the ones shown ("Sep 2025"). */
export function quarterGaps(periods: string[]): string[] {
  const M = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], at = (p: string) => { const m = /^(\w{3}) (\d{4})$/.exec(p); return m ? Number(m[2]) * 12 + M.indexOf(m[1]) : NaN; };
  const out: string[] = [];
  for (let i = 1; i < periods.length; i++) { const a = at(periods[i - 1]), b = at(periods[i]); if (Number.isFinite(a) && Number.isFinite(b)) for (let x = a + 3; x < b; x += 3) out.push(`${M[x % 12]} ${Math.floor(x / 12)}`); }
  return out;
}

const Key = ({ items }: { items: [string, string, boolean?][] }) => <div className="legend">{items.map(([c, t, ln]) => <span key={t}><i className={ln ? "ln" : undefined} style={{ background: c }} />{t}</span>)}</div>;
const ChartCard = ({ title, sub, icon, kind, f, keys }: { title: string; sub: string; icon: string; kind: FinKind; f: Financials; keys: [string, string, boolean?][] }) => (
  <div className="card acc clc full">
    <div className="card-h"><h3><span className="ci"><Icon name={icon} /></span>{title}</h3><span className="s">{sub}</span></div>
    <ChartZoom label={title} className="cz-card"><FinChart kind={kind} pl={f.yearly.pl} bs={f.yearly.bs} cf={f.yearly.cf} ql={f.quarterly.pl} /><Key items={keys} /></ChartZoom>
  </div>);

/** Every chart of the three statements in one box, one at a time. */
export function StatementCharts({ f, quarterly }: { f: Financials; quarterly: boolean }) {
  const views: TabView[] = [];
  const q = quarterly && f.quarterly.pl.periods.length > 1;
  if (q || f.yearly.pl.periods.length > 1) views.push({ key: "rev", label: "Revenue and profit", content: <ChartCard title="Revenue and net profit" sub={q ? "By quarter" : "By year"} icon="bars" kind={q ? "q" : "pl"} f={f}
    keys={[["color-mix(in srgb, var(--c1) 40%, transparent)", "Revenue and net profit"], ["var(--c1)", "Latest period"], ["var(--loss)", "Loss"], ["var(--c2)", "Net margin", true]]} /> });
  views.push(...plChartViews(f));
  if (f.yearly.bs.periods.length > 1) views.push({ key: "bs", label: "Balance sheet", content: <ChartCard title="Where the money came from" sub="By year" icon="layers" kind="bs" f={f}
    keys={[["var(--c1)", "Shareholders' money"], ["var(--c2)", "Borrowings"], ["var(--c4)", "Other liabilities"]]} /> });
  if (f.yearly.cf.periods.length > 1) views.push({ key: "cf", label: "Cash flow", content: <ChartCard title="Cash from operations, investing and financing" sub="By year" icon="wallet" kind="cf" f={f}
    keys={[["var(--c3)", "Operations"], ["var(--c2)", "Investing"], ["var(--c4)", "Financing"], ["var(--c1)", "Free cash flow", true]]} /> });
  views.push(...cfChartViews(f));
  if (!views.length) return null;
  return <div className="rp-more" id="fin-charts"><p className="label rp-more-h">The three statements in charts</p><div className="pl-tabs"><TabGroup label="The three statements in charts" views={views} next={false} /></div></div>;
}
