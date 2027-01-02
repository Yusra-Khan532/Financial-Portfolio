import { useMedia } from "../components/header/shared";
import { HScroll } from "../components/HScroll";
import "../styles/task502dsec.css";   // task #502 (dev-44 Part D follow-up): the report's section fixes, each rule scoped to its component's own classes
import { ChartHelp } from "../components/ChartHelp";
import { useEffect, useState } from "react";
import { useReportBasis, useReportPeriod } from "../lib/reportView";
import { Icon } from "../lib/icons";
import { MiniBars, type BarSeries } from "../charts/MiniBars";
import { MINUS, cr, nf, num, dateFormat, rs } from "../lib/format";
import { LOSS_ROWS, lossWords } from "../lib/changeWords";
import { COST_ROWS } from "./plDefinitions";
import { useSection, type Events, type Financials, type Ratios, type Table } from "../lib/api";
import { useBasis, type Basis } from "../lib/basis";
import { SectionHead, blankedNotes, yearGaps } from "./Sections";
import { yearEndNote } from "../lib/yearEnd";   // #899: how a non-March company's years are named
import { PlfSlot } from "./PlFlagsLayer";
import { flaggedNotes, ratiosWhy, revenueForRatios, staleNote, totalOnly, withheldNotes } from "./sanityNotes789";
import { TabGroup } from "../components/TabGroup";
import { badgeOf, insightLine, lastIndex, shortPeriod, yoyChange, type Tone } from "../lib/trendInsight";
import { IndustryCard, industryKeyLine, useIndustryRead } from "./IndustryCard";

const crf = (v: number) => (v < 0 ? MINUS : "") + (Math.abs(v) >= 1000 ? cr(Math.abs(v)) : nf(v, Math.abs(v) < 10 && v !== 0 ? 1 : 0));
const pctf = (v: number) => num(v, 1) + "%";
const eps = (v: number) => (v < 0 ? MINUS : "") + "₹" + nf(v, 1);
const row = (t: Table | undefined, k: string) => (t?.rows[k] || []) as (number | null)[];
const chg = (a: number | null | undefined, b: number | null | undefined) => (a == null || b == null || !b ? null : ((a - b) / Math.abs(b)) * 100);
const ratio = (a: (number | null)[], b: (number | null)[]) => a.map((x, i) => (x != null && b[i] && (b[i] as number) > 0 ? (x / (b[i] as number)) * 100 : null));   // task #789: no margin over a negative revenue
// developer file 45 (founder, 27 Nov 2026: "too many colours? yes"): a chart of one line of this company is blue; a second line beside it is the palette's
// second colour. The quarter tiles and the trend cards had four colours (green, blue, orange, violet) for single lines with no meaning between them.
/** Task #660 (X9): on a wide screen the open chart moves to the first row, so the page follows it (and its small place again when it shrinks). On a phone
 *  the chart stays where it is and nothing scrolls. */
function keepInView(btn: HTMLElement) {
  if (typeof matchMedia !== "function" || matchMedia("(max-width: 760px)").matches) return;
  requestAnimationFrame(() => btn.closest(".tr-c")?.scrollIntoView?.({ block: "nearest" }));
}
/** The quarter table's lines as the statement's own keys, for the rules on costs and losses. */
const LINE_KEY: Record<string, string> = { Expenses: "expenses", Interest: "finance_costs", Depreciation: "depreciation", Tax: "tax", "Operating profit": "operating_profit", "Profit before tax": "profit_before_tax", "Net profit": "net_profit", "EPS (₹)": "eps" };
const ONE = "var(--c1)", TWO = "var(--c2)";

/** The change of a figure that is or was below zero, in words. */
function LossDelta({ now, before, label }: { now: number | null; before: number | null; label: string }) {
  const w = lossWords(now, before);
  return w ? <span className={"qd " + (w.tone === "down" ? "down" : "up")}>{w.tone === "down" ? "▼" : "▲"} {w.text} <small>{label}</small></span> : null;
}
function Delta({ v, label }: { v: number | null; label: string }) {
  if (v == null) return null;   // 25 Dec 2026: a quarter that is not there is said once, under the heading, never as "vs year ago —" on every tile
  return <span className={"qd " + (v >= 0 ? "up" : "down")}>{v >= 0 ? "▲ +" : "▼ −"}{nf(Math.abs(v), 1)}% <small>{label}</small></span>;
}

/** Task #907 (#810's rule): the latest column, the quarter just before it and the same quarter a year earlier, found by their dates: Timken's stored
 *  quarters run Mar 2025, Dec 2025, Mar 2026, Jun 2026, Sep 2026, so "four columns back" from Sep 2026 is Mar 2025, not a year ago. Without the dates
 *  (an older stored table) the columns are counted as before. -1 when that quarter is not in the table. */
export function quarterIdx(q: Pick<Table, "periods" | "periodEnds">): { last: number; prev: number; yoy: number } {
  const n = q.periods.length, last = n - 1;
  const mon = (e?: string | null) => { const m = e ? /^(\d{4})-(\d{2})/.exec(e) : null; return m ? Number(m[1]) * 12 + Number(m[2]) : NaN; };
  const ends = q.periodEnds || [], at = mon(ends[last]);
  if (!Number.isFinite(at)) return { last, prev: last - 1, yoy: n >= 5 ? n - 5 : -1 };
  return { last, prev: ends.findIndex((e) => mon(e) === at - 3), yoy: ends.findIndex((e) => mon(e) === at - 12) };
}

/** Plain-words reading of the latest quarter, worked out from the reported numbers only (no estimates). */
function readQuarter(q: Table) {
  const { last, prev: qoq, yoy } = quarterIdx(q);
  const rev = row(q, "revenue"), op = row(q, "operating_profit"), np = row(q, "net_profit"), ep = row(q, "eps"), fin = row(q, "finance_costs");
  const opm = ratio(op, rev), npm = ratio(np, rev);
  const good: string[] = [], bad: string[] = [];
  const say = (what: string, v: number | null, ref: string, hi = 5) => { if (v == null) return; if (v >= hi) good.push(`${what} grew ${num(v, 1)}% ${ref}.`); else if (v <= -hi) bad.push(`${what} fell ${nf(Math.abs(v), 1)}% ${ref}.`); };
  const loss = (what: string, a: (number | null)[], i: number, ref: string): boolean => { const w = i >= 0 ? lossWords(a[last], a[i]) : null; if (!w) return false; const amt = (x: number | null) => what === "Net profit" ? `${rs(x)} Cr` : (x! < 0 ? MINUS : "") + "₹" + nf(Math.abs(x!), 2);
    (w.tone === "down" ? bad : good).push(`${what === "Net profit" ? "" : what + ": "}${w.text}${what === "Net profit" ? "" : ""}: ${amt(a[last])} against ${amt(a[i])} ${ref}.`.replace(/^(.)/, (c) => c.toUpperCase())); return true; };
  const y = (a: (number | null)[]) => (yoy >= 0 ? chg(a[last], a[yoy]) : null), qn = (a: (number | null)[]) => chg(a[last], a[qoq]);
  say("Sales", y(revenueForRatios(rev)), "from a year ago"); if (!loss("Net profit", np, yoy, "a year ago")) { say("Net profit", y(np), "from a year ago", 8); say("Earnings per share", y(ep), "from a year ago", 8); }
  say("Sales", qn(revenueForRatios(rev)), "on the previous quarter"); if (!loss("Net profit", np, qoq, "in the previous quarter")) say("Net profit", qn(np), "on the previous quarter", 10);
  if (yoy >= 0 && opm[last] != null && opm[yoy] != null) { const d = (opm[last] as number) - (opm[yoy] as number); if (d >= 1) good.push(`Operating margin widened by ${num(d, 1)} points to ${num(opm[last] as number, 1)}%.`); else if (d <= -1) bad.push(`Operating margin narrowed by ${nf(Math.abs(d), 1)} points to ${num(opm[last] as number, 1)}%.`); }
  if (yoy >= 0 && npm[last] != null && npm[yoy] != null) { const d = (npm[last] as number) - (npm[yoy] as number); if (d >= 1) good.push(`Net margin improved by ${num(d, 1)} points.`); else if (d <= -1) bad.push(`Net margin slipped by ${nf(Math.abs(d), 1)} points.`); }
  const fy = y(fin), was = yoy >= 0 ? fin[yoy] : null; if (fy != null && fy >= 15 && (was ?? 0) >= 5) bad.push(`Interest cost rose ${num(fy, 1)}% from a year ago.`);
  if (np[last] != null && (np[last] as number) < 0) bad.unshift("The company made a loss this quarter.");
  const up = [rev, np].filter((a) => a[last] != null && a[qoq] != null && (a[last] as number) > (a[qoq] as number)).length;
  return { good: good.slice(0, 4), bad: bad.slice(0, 4), up };
}

/* ============== Latest quarter results ============== */
/** 05's second row: the quarter's own movements to watch. Red flags are only those of section 03 (the profit and loss checks). */
export const KQ_RISK_TITLE = "Key risks to watch this quarter";
/** One closed row of 05's takeaways or risks (task #328, file 27 change 4): the count and the first line show; the list opens on a press. */
export function KqRow({ tone, icon, title, items, take, empty }: { tone: string; icon: string; title: string; items: string[]; take?: string | null; empty: string }) {
  return (
    <details style={{ "--ac": tone } as React.CSSProperties}>
      <summary><span className="ci"><Icon name={icon} /></span><span>{title}</span><span className="n">{items.length}</span><span className="lead">{items[0] ?? empty}</span><span className="cv" aria-hidden="true">▾</span></summary>
      {items.length ? <ul>{items.map((t) => <li key={t} className={t === take ? "aiq-take" : undefined}>{t}</li>)}</ul> : <ul><li className="muted">{empty}</li></ul>}
    </details>
  );
}

export function QuarterSection({ f }: { f?: Financials }) {
  const small = useMedia("(max-width: 640px)");   // two boxes to a row on a phone: the bars are drawn at that size, not squeezed
  const ind = useIndustryRead(f?.meta.symbol);   // task #222: the company against its industry this quarter (Latest results -> Industries)
  const q = f?.quarterly.pl;
  if (!f || !q || q.periods.length < 2) return null;
  const { last, prev, yoy } = quarterIdx(q);
  const rev = row(q, "revenue"), op = row(q, "operating_profit"), np = row(q, "net_profit"), ep = row(q, "eps");
  const opm = ratio(op, rev), npm = ratio(np, rev);
  const end = q.periodEnds?.[last] ? dateFormat({ day: "numeric", month: "long", year: "numeric" }).format(new Date(q.periodEnds[last])) : q.periods[last];
  const stale = staleNote(q), held = [...withheldNotes(q), ...flaggedNotes(q)];   // task #789: a stale newest quarter is named with its date, never as the current one
  const only = totalOnly(q).has(q.periods[last]);   // task #944: the latest quarter's total income under its own name
  const tiles = [
    { k: only ? "Total income" : "Revenue", v: only ? row(q, "total_income") : rev, g: only ? undefined : revenueForRatios(rev), fmt: (x: number) => (x < 0 ? MINUS : "") + "₹" + cr(Math.abs(x)) + " Cr", bar: crf, ic: "rupee", c: ONE },
    { k: "Operating profit", v: op, fmt: (x: number) => (x < 0 ? MINUS : "") + "₹" + cr(Math.abs(x)) + " Cr", bar: crf, ic: "growth", c: ONE, sub: opm[last] != null ? `${num(opm[last] as number, 1)}% margin` : "" },
    { k: "Net profit", v: np, fmt: (x: number) => (x < 0 ? MINUS : "") + "₹" + cr(Math.abs(x)) + " Cr", bar: crf, ic: "profit", c: ONE, sub: npm[last] != null ? `${num(npm[last] as number, 1)}% margin` : "" },
    { k: "Earnings per share", v: ep, fmt: (x: number) => (x < 0 ? MINUS : "") + "₹" + nf(x, 2), bar: eps, ic: "coins", c: ONE },
  ];
  const npY = chg(np[last], yoy >= 0 ? np[yoy] : null), rvY = chg(revenueForRatios(rev)[last], yoy >= 0 ? revenueForRatios(rev)[yoy] : null);
  const lines: [string, (number | null)[], boolean?][] = [["Revenue", rev], ...(totalOnly(q).size ? [["Total income", row(q, "total_income")] as [string, (number | null)[]]] : []), ["Expenses", row(q, "expenses")], ["Operating profit", op, true], ["Other income", row(q, "other_income")], ["Interest", row(q, "finance_costs")], ["Depreciation", row(q, "depreciation")], ["Profit before tax", row(q, "profit_before_tax"), true], ["Tax", row(q, "tax")], ["Net profit", np, true], ["EPS (₹)", ep]];
  const cols = [last, prev, yoy].filter((i) => i >= 0);
  return (
    <section className="block">
      <SectionHead id="quarter" no="Latest quarter" icon="notes" tier="basic" sub={yoy >= 0 ? `Quarter ended ${end}. Compared with the previous quarter and the same quarter a year earlier.` : `Quarter ended ${end}, compared with the previous quarter. Our data has no figures for the same quarter a year earlier.`} aside={<PlfSlot />} simple={rvY != null && npY != null ? { tone: npY >= 0 ? "good" : "warn", text: <>In the latest quarter, sales {rvY >= 0 ? "grew" : "fell"} {nf(Math.abs(rvY), 1)}% and profit {npY >= 0 ? "rose" : "fell"} {nf(Math.abs(npY), 1)}% compared with the same quarter last year.{opm[last] != null && opm[yoy] != null ? ` The operating margin ${(opm[last] as number) >= (opm[yoy] as number) ? "widened" : "narrowed"} from ${num(opm[yoy] as number, 1)}% to ${num(opm[last] as number, 1)}%.` : ""}</> } : null} />
      {blankedNotes(q).map((t) => <p key={t} className="faint" style={{ fontSize: "var(--fs-13)", margin: "0 2px 12px" }}>{t}</p>)}
      {f.perShareNote && <p className="faint" role="note" style={{ fontSize: "var(--fs-13)", margin: "0 2px 12px" }}>{f.perShareNote}</p>}
      <div className={"qk" + (tiles.some((t) => t.v.every((x) => x == null)) ? " qk-few" : "")}>{tiles.filter((t) => t.v.some((x) => x != null)).map((t) => (
        <div className={"qt" + (t.k === "Revenue" || t.k === "Total income" || t.k === "Net profit" ? " hl" : "")} key={t.k} style={{ "--qc": t.c } as React.CSSProperties}>
          <div className="qt-h"><span className="qt-i"><Icon name={t.ic} /></span><span className="label">{t.k}</span></div>
          <div className="qt-r"><div className="qt-f"><div className="qt-v">{t.v[last] == null ? "—" : t.fmt(t.v[last] as number)}</div>
          {t.sub && <div className="qt-s">{t.sub}</div>}</div>
          <div className="qt-d">{([[yoy, "vs year ago"], [prev, "vs last quarter"]] as const).map(([i, label]) => { const a = t.v[last], b = i >= 0 ? t.v[i] : null; return t.k !== "Revenue" && lossWords(a, b) ? <LossDelta key={label} now={a} before={b} label={label} /> : <Delta key={label} v={chg((t.g ?? t.v)[last], i >= 0 ? (t.g ?? t.v)[i] : null)} label={label} />; })}</div></div>
          <MiniBars labels={q.periods.slice(-8)} series={[{ key: t.k, label: t.k, values: t.v.slice(-8), color: t.c }]} fmt={t.bar} round w={small ? 150 : 300} height={small ? 92 : 116} highlight={7 - (t.v.slice(-8).length < 8 ? 8 - t.v.slice(-8).length : 0)} />
        </div>))}</div>
      {[stale, ...held].filter(Boolean).map((t) => <p key={t} className="faint" style={{ fontSize: "var(--fs-13)", margin: "0 2px 12px" }}>{t}</p>)}
      <IndustryCard read={ind} hasQuarter={rev[last] != null} lossWord={yoy >= 0 ? lossWords(np[last], np[yoy])?.text ?? null : null} />
      <div className="card acc acc-key qtab">
        <div className="card-h"><h3><span className="ci"><Icon name="table" /></span>Profit and loss for the quarter<ChartHelp id="quarter-table" /></h3><span className="s">₹ crore</span></div>
        {/* task #725 (change 32): the two change columns are gone; both changes sit in small type under each latest figure, so the table is narrower and
            reads across (they were two narrow columns after the latest figure, task #502 dev-44 R12) */}
        <HScroll className="" label="latest quarter against the last one and a year ago"><table className={"qtt qtt-sub qtt-x" + (yoy < 0 ? " no-y" : "")}><thead><tr><th className="fp-l">Line</th>{cols.map((i, j) => j === 0
            ? <th key={i} className="latest"><span className="qx"><span>{q.periods[i]}</span><small className="qtt-subh"><span>vs last quarter</span>{yoy >= 0 && <span>vs year ago</span>}</small></span></th>
            : <th key={i}>{q.periods[i]}{j === 1 ? " (last quarter)" : " (year ago)"}</th>)}</tr></thead>
          <tbody>{lines.filter(([, x]) => cols.some((i) => x[i] != null)).map(([k, v0, b]) => { const v = k === "Revenue" ? revenueForRatios(v0) : v0, nmQ = k === "Revenue" ? ratiosWhy(q, last, prev) : "", nmY = k === "Revenue" ? ratiosWhy(q, last, yoy) : "", qoq = prev >= 0 ? chg(v[last], v[prev]) : null, yoyC = yoy >= 0 ? chg(v[last], v[yoy]) : null;
            const key = LINE_KEY[k] ?? "", grey = COST_ROWS.has(key);
            const part = (c: number | null, label: string, why: string, before: number | null) => { const w = LOSS_ROWS.has(key) ? lossWords(v0[last], before) : null; if (!k.startsWith("EPS") && before != null && Math.abs(before) < 1) c = null; if (w) return <span className={"chg " + (w.tone === "down" ? "neg" : "pos")}>{w.text}</span>; if (c != null && c > 900) return <span className={"chg " + (grey ? "st-c" : "pos")} title={label}>over 10×</span>; return c == null ? <span className="faint" title={why} aria-label={`${label}: no figure, ${why}`}>—</span> : <span className={"chg " + (grey || Math.abs(c) < 0.05 ? "st-c" : c >= 0 ? "pos" : "neg")} title={label} aria-label={`${label} ${c >= 0 ? "+" : MINUS}${nf(Math.abs(c), 1)}%`}>{c >= 0 ? "+" : MINUS}{nf(Math.abs(c), 1)}%</span>; };
            return <tr key={k} className={(b ? "sub" : "") + (k === "Revenue" || k === "Net profit" ? " hl" : "")}><td className="fp-l">{k}</td>{cols.map((i, j) => { const x = v0[i];
              return j === 0 ? <td key={i} className="latest"><span className="qx"><span>{x == null ? "—" : num(x, k.startsWith("EPS") ? 2 : 0)}</span>
                <span className="qtt-chgs">{part(qoq, "vs last quarter", nmQ || "a quarter's figure is missing or negative", prev >= 0 ? v0[prev] : null)}{yoy >= 0 && part(yoyC, "vs year ago", nmY || "a quarter's figure is missing or negative", v0[yoy])}</span></span></td>
                : <td key={i}>{x == null ? "—" : num(x, k.startsWith("EPS") ? 2 : 0)}</td>; })}</tr>; })}</tbody></table></HScroll>
        <p className="faint" style={{ fontSize: "var(--fs-12)", margin: "10px 0 0" }}>Figures as reported in the exchange filing. The change in a cost is in grey: a cost that rises is neither good nor bad by itself.</p>
      </div>
      {/* task #328 (developer file 27, change 4): the takeaways and the risks are two closed rows under the quarter's table, each with its count and first line */}
      {(() => { const k = readQuarter(q), line = industryKeyLine(ind); return (k.good.length || k.bad.length || line) ? (
        <div className="kq2">
          <KqRow tone="var(--gain)" icon="check" title="Key takeaways" items={[...k.good, ...(line ? [line] : [])]} take={line} empty="Nothing stands out on the upside this quarter." />
          {/* QA of 23 Nov: these are the quarter's own movements, not the red flags of section 03's profit and loss checks, so they are named risks to watch
              (HDFC Bank showed "Red flag 0" in 03 beside "Key risks and red flags 1" here) */}
          <KqRow tone="var(--loss)" icon="alert" title={KQ_RISK_TITLE} items={k.bad} empty="None in this quarter's figures." />
        </div>) : null; })()}
    </section>
  );
}

/* ============== Trends grid ============== */
/** unit: crore amounts (default), rupees per share, or per cent. kind: how the one-line reading is worded. */
type Card = { id: string; title: string; hint?: string; annualOnly?: boolean; unit?: "cr" | "rs" | "pct"; kind?: "flow" | "ratio" | "pair" | "mix"; since?: boolean; iname?: string; build: (m: "q" | "a") => { labels: string[]; series: BarSeries[]; mode?: "single" | "group" | "stack"; fmt: (v: number) => string } | null };

/** Amount with its unit, the way the big value and the sentences print it: ₹3.33 L Cr, ₹56,616 Cr, ₹20.0, 12.3%. */
export const trendMoney = (unit: "cr" | "rs" | "pct" = "cr") => (v: number) => (unit === "rs" ? eps(v) : unit === "pct" ? (v < 0 ? MINUS : "") + nf(v, 1) + "%" : (v < 0 ? MINUS : "") + "₹" + cr(Math.abs(v)) + " Cr");
const ARROW: Record<Tone, string> = { up: "↑", down: "↓", flat: "→", none: "" };

/** Left/Right/Home/End move focus (and, via click, the choice) between the buttons of a segmented control. */
const segKeys = (e: React.KeyboardEvent<HTMLElement>) => {
  if (!["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) return;
  const bs = [...e.currentTarget.querySelectorAll<HTMLButtonElement>("button")];
  const at = bs.indexOf(document.activeElement as HTMLButtonElement);
  if (at < 0) return;
  e.preventDefault();
  const to = e.key === "Home" ? 0 : e.key === "End" ? bs.length - 1 : (at + (e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1) + bs.length) % bs.length;
  bs[to].focus(); bs[to].click();
};

/** Task #725 (change 27): the column span of each card so the last row of an n-card grid with `cols` columns is full; the free columns go to the last cards, from the end. */
export function trSpans(n: number, cols: number): number[] {
  // 25 Dec 2026: out of 12 columns. A lone last card was drawn as wide as the page around four thin bars; now the last two rows share the cards (5 = 3 and 2)
  if (cols < 2) return Array.from({ length: n }, () => 12);
  const rows: number[] = []; let left = n;
  while (left > 0) { if (cols >= 4 && left === cols + 1) { rows.push(Math.ceil(left / 2), Math.floor(left / 2)); left = 0; } else { const r = Math.min(cols, left); rows.push(r); left -= r; } }
  if (cols === 2 && n > 1 && n % 2) { rows.length = 0; for (let i = 0; i < (n - 3) / 2; i++) rows.push(2); rows.push(...(n === 3 ? [2, 1] : [2, 1])); }
  return rows.flatMap((r) => Array.from({ length: r }, () => 12 / r));
}
/** The trends grid's column count at this width: 4 above 1200 px, 2 above 640 px, else 1 (tools.css). */
function useTrCols(): number {
  const q = () => (typeof window === "undefined" || !window.matchMedia ? 4 : window.matchMedia("(max-width: 640px)").matches ? 1 : window.matchMedia("(max-width: 1200px)").matches ? 2 : 4);
  const [c, setC] = useState(q);
  useEffect(() => { if (typeof window === "undefined" || !window.matchMedia) return; const on = () => setC(q()); window.addEventListener("resize", on); return () => window.removeEventListener("resize", on); }, []);
  return c;
}
export function TrendsSection({ f: pageF, e, r: pageR }: { f?: Financials; e?: Events; r?: Ratios }) {
  const [tab, setTab] = useState<"key" | "margin" | "div">("key");
  // Task #198 (same rules as section 06, task #190): the reader can switch THIS section between consolidated and standalone accounts; the rest of the
  // page keeps its basis. The other basis's financials and ratios are asked for only when its button is pressed, and its cards are drawn only once an
  // answer for exactly that basis is here (never the previous basis's figures under the new label). Dividend per share is per share: the same on either.
  const sym = pageF?.meta.symbol ?? "";
  const pageBasis = useBasis(sym);
  // task #502 (R9): the accounts picked here are the report's one setting, shared with 05 Financials (lib/reportView)
  const [chosen, setChosen] = useReportBasis(sym);
  const wantOther = !!pageF && chosen != null && chosen !== pageF.meta.statement;
  const finQ = useSection<Financials>(sym, "financials", wantOther, chosen ?? undefined);
  const ratQ = useSection<Ratios>(sym, "ratios", wantOther, chosen ?? undefined);
  const finReady = wantOther && finQ.data?.meta.symbol === sym && finQ.data.meta.statement === chosen ? finQ.data : undefined;
  const ratReady = wantOther && ratQ.data?.meta.symbol === sym && ratQ.data.meta.statement === chosen ? ratQ.data : undefined;
  const ratDone = !!ratReady || ratQ.isError;            // ratios that fail leave their two cards out (listed as not shown); the rest still draws
  const f = wantOther ? (finReady && ratDone ? finReady : undefined) : pageF;
  const r = wantOther ? ratReady : pageR;
  const emptyFin = (x?: Financials) => !!x && x.yearly.pl.periods.length === 0 && x.quarterly.pl.periods.length === 0;
  const [none, setNone] = useState<string[]>([]);       // a basis found to have no statements stays greyed out, with its reason, for this company
  useEffect(() => { if (finReady && emptyFin(finReady) && chosen && !none.includes(sym + ":" + chosen)) setNone((n) => [...n, sym + ":" + chosen]); }, [finReady, chosen, sym, none]);
  const isNone = (b: Basis) => none.includes(sym + ":" + b) || (b === chosen && !!finReady && emptyFin(finReady));
  const noneFor: Basis | null = chosen && isNone(chosen) ? chosen : null;
  const [mode, setMode] = useReportPeriod();   // task #502 (R9): Quarterly | Annual is the report's one setting, shared with 05
  const [big, setBig] = useState<string | null>(null);
  const trCols = useTrCols();
  useEffect(() => {
    if (!big) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setBig(null); };
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  }, [big]);
  if (!pageF) return null;
  const nameOf = (b: Basis) => (b === "consolidated" ? "Consolidated" : "Standalone");
  const active: Basis = chosen ?? pageF.meta.statement;
  const basisSeg = (
    <div className="seg" role="group" aria-label="Accounts: consolidated or standalone">
      {(["consolidated", "standalone"] as Basis[]).map((b) => {
        const off = isNone(b);
        return <button key={b} type="button" aria-pressed={active === b} disabled={off && active !== b}
          title={(b === "consolidated" ? "The group: the company and its subsidiaries together" : "The parent company alone, without its subsidiaries") + (off ? ". Not available for this company." : "")}
          onClick={() => setChosen(b === pageF.meta.statement ? null : b)}>{nameOf(b)}</button>;
      })}
    </div>);
  const head = (b: Basis) => `${nameOf(b)} accounts. Quarter by quarter or year by year. Point at or tap a column for its exact value.`;
  if (!f || noneFor) {
    const why = noneFor ? `${nameOf(noneFor)} statements are not available for this company in our data sources, so this section can only show ${pageF.meta.statement} accounts.`
      : finQ.isError ? `${nameOf(chosen as Basis)} accounts could not be loaded right now (${finQ.error?.status === 503 ? "the data provider did not answer" : "please try again in a moment"}). The ${pageF.meta.statement} accounts are still here: press ${nameOf(pageF.meta.statement)}.`
        : `Loading ${chosen as Basis} accounts…`;
    return (
      <section className="block">
        <SectionHead id="trends" no="Trends" icon="line" tier="basic" sub={head(chosen as Basis)} />
        <div className="tr-bar"><span className="faint" style={{ fontSize: "var(--fs-13)", alignSelf: "center" }}>Accounts</span>{basisSeg}</div>
        <p className={noneFor || finQ.isError ? "muted" : "faint"} role="status" style={{ fontSize: "var(--fs-14)", margin: "6px 2px 0" }}>{why}</p>
        {!noneFor && !finQ.isError && <div className="skeleton" style={{ height: 320, marginTop: 14 }} />}
      </section>);
  }
  const A = f.yearly, Q = f.quarterly.pl;
  const tbl = (m: "q" | "a") => (m === "q" ? Q : A.pl);
  const mk = (title: string, key: string, color: string, fmt = crf, x: Partial<Card> = {}): Card => ({ id: key, title, ...x, build: (m) => { const t = tbl(m); return { labels: t.periods, series: [{ key, label: title, values: row(t, key), color }], fmt }; } });
  const annual = (id: string, title: string, hint: string, build: Card["build"], x: Partial<Card> = {}): Card => ({ id, title, hint, annualOnly: true, ...x, build });
  const cards: Record<typeof tab, Card[]> = {
    key: [
      mk("Revenue", "revenue", ONE, crf, { iname: "Revenue" }),
      ...(totalOnly(tbl(mode)).size ? [mk("Total income", "total_income", ONE)] : []),   // task #944
      mk("Operating profit", "operating_profit", ONE, crf, { iname: "Operating profit" }),
      annual("fcf", "Free cash flow", "Yearly", () => ({ labels: A.cf.periods, series: [{ key: "fcf", label: "Free cash flow", values: row(A.cf, "free_cash_flow"), color: ONE }], fmt: crf }), { iname: "Free cash flow" }),
      mk("Net profit", "net_profit", ONE, crf, { iname: "Net profit" }),
      mk("Earnings per share", "eps", ONE, eps, { unit: "rs", iname: "EPS" }),
      annual("cashdebt", "Cash and borrowings", "Yearly", () => ({ labels: A.bs.periods, mode: "group" as const, fmt: crf, series: [{ key: "cash", label: "Cash", values: row(A.bs, "cash"), color: ONE }, { key: "debt", label: "Borrowings", values: row(A.bs, "borrowings"), color: TWO }] }), { kind: "pair" }),
      annual("cfo", "Cash from operations", "Yearly", () => ({ labels: A.cf.periods, series: [{ key: "cfo", label: "Cash from operations", values: row(A.cf, "operating"), color: ONE }], fmt: crf }), { iname: "Operating cash flow", since: true }),
    ],
    margin: [
      { id: "opm", title: "Operating margin", unit: "pct", kind: "ratio", iname: "Operating margin", build: (m) => { const t = tbl(m); return { labels: t.periods, series: [{ key: "opm", label: "Operating margin", values: ratio(row(t, "operating_profit"), row(t, "revenue")), color: ONE }], fmt: pctf }; } },
      { id: "npm", title: "Net margin", unit: "pct", kind: "ratio", iname: "Net margin", build: (m) => { const t = tbl(m); return { labels: t.periods, series: [{ key: "npm", label: "Net margin", values: ratio(row(t, "net_profit"), row(t, "revenue")), color: ONE }], fmt: pctf }; } },
      annual("capex", "Capital spending", "Yearly", () => ({ labels: A.cf.periods, series: [{ key: "capex", label: "Capital spending", values: row(A.cf, "capex").map((x) => (x == null ? null : Math.abs(x))), color: ONE }], fmt: crf }), { iname: "Capital spending" }),
      annual("roe", "Return on equity and capital", "Yearly", () => r && r.history.rows.roe ? { labels: r.history.periods, mode: "group" as const, fmt: pctf, series: [{ key: "roe", label: "ROE (reported)", values: r.history.rows.roe, color: ONE }, { key: "roce", label: "ROCE", values: r.history.rows.roce || [], color: TWO }] } : null, { kind: "pair", unit: "pct" }),
      annual("int", "Interest and depreciation", "Yearly", () => ({ labels: A.pl.periods, mode: "group" as const, fmt: crf, series: [{ key: "i", label: "Interest", values: row(A.pl, "finance_costs"), color: ONE }, { key: "d", label: "Depreciation", values: row(A.pl, "depreciation"), color: TWO }] }), { kind: "pair" }),
      annual("tax", "Tax paid on profit", "Yearly", () => ({ labels: A.pl.periods, series: [{ key: "t", label: "Tax", values: row(A.pl, "tax"), color: ONE }], fmt: crf }), { iname: "Tax" }),
    ],
    div: [
      annual("dps", "Dividend per share", "Yearly", () => e && e.dividendsByFY.periods.length ? { labels: e.dividendsByFY.periods, series: [{ key: "dps", label: "Dividend per share", values: e.dividendsByFY.dps, color: ONE }], fmt: eps } : null, { unit: "rs", iname: "Dividend per share" }),
      annual("paid", "Dividends paid out", "Yearly", () => ({ labels: A.cf.periods, series: [{ key: "p", label: "Dividends paid", values: row(A.cf, "dividends_paid").map((x) => (x == null ? null : Math.abs(x))), color: ONE }], fmt: crf }), { iname: "Dividends paid" }),
      annual("payout", "Share of profit paid out", "Yearly", () => r && r.history.rows.dividend_payout ? { labels: r.history.periods, series: [{ key: "po", label: "Payout ratio", values: r.history.rows.dividend_payout, color: ONE }], fmt: pctf } : null, { unit: "pct", kind: "ratio", iname: "Payout ratio" }),
    ],
  };
  const list = cards[tab];
  const built = list.map((c) => { const d0 = c.build(mode), has = d0?.series.filter((x) => x.values.some((v) => v != null)) ?? [];
    // the chart starts at the first year with a figure: empty years in front of it only left a blank half (an insurer's EPS)
    const from = Math.max(0, Math.min(...has.map((x) => x.values.findIndex((v) => v != null)))), kept = has.map((x) => ({ ...x, values: x.values.slice(from) }));
    // a pair of which only one is reported is drawn, named and tagged as the one it is ("Interest", not "Interest and depreciation" for a bank)
    const d = d0 && { ...d0, labels: has.length ? d0.labels.slice(from) : d0.labels, series: kept, mode: kept.length === 1 && d0.series.length > 1 ? undefined : d0.mode, one: kept.length === 1 && d0.series.length > 1 ? kept[0].label.replace(/ \(reported\)$/, "") : null }; return { c, d: d && d.series.some((x) => x.values.some((v) => v != null)) ? d : null }; });
  const shownCount = built.filter((b) => b.d).length;
  const tabName = tab === "key" ? "Key metrics" : tab === "margin" ? "Margins and investment" : "Dividends";
  const missing = built.filter((b) => !b.d).map((b) => b.c.title);
  // Task #725 (change 27): the last row has no empty slot: its cards take the free columns (the chart is drawn to the card's width).
  const spanIds = built.filter((x) => x.d && x.c.id !== big).map((x) => x.c.id);
  const spans = trSpans(spanIds.length, trCols);
  return (
    <section className="block">
      <SectionHead id="trends" no="Trends" icon="line" tier="basic" sub={head(f.meta.statement)}
        aside={<>{basisSeg}<div className="seg" role="group" aria-label="Period" onKeyDown={segKeys}><button type="button" aria-pressed={mode === "q"} tabIndex={mode === "q" ? 0 : -1} onClick={() => setMode("q")}>Quarterly</button><button type="button" aria-pressed={mode === "a"} tabIndex={mode === "a" ? 0 : -1} onClick={() => setMode("a")}>Yearly</button></div></>} />
      {/* task #216 (README 3.7): the trend groups are the report's tab group; Consolidated | Standalone sits in the heading row, left of Quarterly | Annual */}
      <TabGroup label="Trend groups" value={tab} onChange={(k) => setTab(k as typeof tab)} next={false} hint={`${tabName} shown here`}
        views={[{ key: "key", label: "Key metrics" }, { key: "margin", label: "Margins and investment" }, { key: "div", label: "Dividends" }]} />
      {chosen && f.meta.statement !== pageBasis && <p className="faint" style={{ fontSize: "var(--fs-13)", margin: "0 2px 12px" }}>This section now shows {f.meta.statement} accounts; the rest of this page uses {pageBasis} accounts.</p>}
      {[...new Set(mode === "a" ? [...blankedNotes(A.pl), ...blankedNotes(A.bs), ...blankedNotes(A.cf)] : blankedNotes(f.quarterly.pl))].map((t) => <p key={t} className="faint" style={{ fontSize: "var(--fs-13)", margin: "0 2px 12px" }}>{t}</p>)}
      {mode === "a" && yearEndNote(A.pl.periods, A.pl.periodEnds) && <p className="faint" style={{ fontSize: "var(--fs-13)", margin: "0 2px 12px" }}>{yearEndNote(A.pl.periods, A.pl.periodEnds)}</p>}
      {mode === "a" && yearGaps(A.pl.periods).map((g) => <p key={g} className="faint" style={{ fontSize: "var(--fs-13)", margin: "0 2px 12px" }}>No {f.meta.statement} figures for {g} in our data sources: neighbouring columns and the trend lines below skip those years.</p>)}
      {[...new Set(flaggedNotes(mode === "a" ? A.pl : f.quarterly.pl))].map((t) => <p key={t} className="faint" style={{ fontSize: "var(--fs-13)", margin: "0 2px 12px" }}>{t}</p>)}
      {chosen && wantOther && ratQ.isError && <p className="faint" style={{ fontSize: "var(--fs-13)", margin: "0 2px 12px" }}>The {chosen} ratios (return on equity and capital, payout) could not be loaded right now, so those charts are left out.</p>}
      <p className="sr-only" role="status" aria-live="polite">{`Showing ${mode === "q" ? "quarterly" : "annual"} figures, ${shownCount} of ${list.length} charts in ${tabName}.`}</p>
      <div className="tr-grid" id="trpanel" aria-label={tabName}>{built.map(({ c, d }) => {
        if (!d) return null;
        const spanAt = spanIds.indexOf(c.id), span = spanAt < 0 ? 12 : spans[spanAt];
        const open = big === c.id, unit = c.unit ?? "cr", money = trendMoney(unit), single = d.series.length === 1;
        const kind = c.kind ?? (single ? "flow" : "pair");
        const v0 = d.series[0].values, li = single ? lastIndex(v0) : -1;
        const hi = single ? (li < 0 ? d.labels.length - 1 : li) : d.labels.length - 1;
        // task #312 (developer file 20, change 4): an annual-only card's series is yearly whatever the switch says, so its YoY is one step back (FY26
        // against FY25). It was given the page's Quarterly mode and stepped back four years (FY26 against FY22: free cash flow "+558.5% YoY").
        const cm: "q" | "a" = c.annualOnly ? "a" : mode;
        const ch = single ? yoyChange(v0, cm, kind === "ratio") : null, bd0 = ch ? badgeOf(ch) : null, cost = /^(tax|int|capex)$/.test(c.id), bd = bd0 && cost ? { ...bd0, tone: "flat" as const } : bd0;   // 25 Dec 2026: a cost or an outlay that rises is neither good nor bad by itself, as 04 and 05 say, so it is not green
        const line = insightLine({ kind, name: c.iname ?? c.title, labels: d.labels, mode: cm, series: d.series.map((x) => ({ label: x.label, values: x.values })), money, since: c.since, points: unit === "pct" });
        const latest = (x: BarSeries) => { const i = lastIndex(x.values); return i < 0 ? null : money(x.values[i] as number); };
        const summary = `${c.title} by period. ` + (single && li >= 0 ? `Latest, ${shortPeriod(d.labels[li])}: ${money(v0[li] as number)}. ` : "") + line.text;
        return (
          <div className={"card tr-c" + (open ? " big" : "") + (span > 4 ? " tr-span" : "")} key={c.id} style={{ gridColumn: `span ${span}` }}>
            <div className="tr-h"><h3>{d.one ?? c.title} <ChartHelp id={"trend-" + c.id} /></h3>{c.annualOnly && mode === "q" && <span className="chip ghost">Yearly</span>}
              <button type="button" className="tr-x" aria-label={open ? `Shrink ${c.title}` : `Expand ${c.title}`} aria-expanded={open} title={open ? "Shrink chart (Esc)" : "Expand chart"} onClick={(e) => { setBig(open ? null : c.id); keepInView(e.currentTarget); }}><Icon name="arrow" /></button></div>
            {single && (li >= 0 ? <>
              <div className="tr-v">{money(v0[li] as number)}</div>
              <div className="tr-b">{bd && <span className={"tr-bd " + bd.tone} title={bd.title}>{bd0 && ARROW[bd0.tone] && <span aria-hidden="true">{ARROW[bd0.tone]} </span>}{bd.text}</span>}<span className="tr-per">{shortPeriod(d.labels[li])}</span></div></>
              : <div className="tr-v none">—</div>)}
            <MiniBars labels={d.labels} series={d.series} mode={d.mode} fmt={d.fmt} height={open ? 280 : 170} w={open ? 900 : 300} highlight={hi} fit tag={single} summary={summary} />
            {d.series.length > 1 && <div className={"tr-key" + (d.series.length > 3 ? " two" : "")}>{d.series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.label}{d.mode === "group" && latest(s) ? <b>{latest(s)}</b> : null}</span>)}</div>}
            <p className={"tr-in " + (cost ? "flat" : line.tone)}><Icon name={line.tone === "down" ? "decline" : line.tone === "up" ? "growth" : "line"} />{line.text}</p>
          </div>);
      })}</div>
      {shownCount === 0 && <p className="faint" style={{ fontSize: "var(--fs-13)", margin: "10px 2px" }}>{tab === "div" ? "No dividend figures: the company has paid none in the years we hold." : `No figures for ${tabName.toLowerCase()} in the ${mode === "q" ? "quarterly" : "yearly"} view for this company.`}</p>}
      {shownCount > 0 && missing.length > 0 && <p className="faint" style={{ fontSize: "var(--fs-12)", margin: "10px 2px 0" }}>– Not shown, no reported figures: {missing.join(", ")}.</p>}
      <p className="faint" style={{ fontSize: "var(--fs-12)", margin: "10px 2px 0" }}>₹ Crore unless stated. Cash flow and balance sheet items are reported once a year, so they stay yearly.</p>
    </section>
  );
}
