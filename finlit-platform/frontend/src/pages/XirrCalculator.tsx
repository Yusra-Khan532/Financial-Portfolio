// XIRR calculator (task #439, free): the yearly return on money put in and taken out on different dates, as Excel's XIRR works it out.
// Three ways in, like the reference the team sent: a monthly SIP, a lump sum, or any list of dated cash flows (top-ups, withdrawals, dividends paid
// out); then what it is worth today. The result card follows the reference's layout (a name, the XIRR with its direction, the value and the
// money-weighted average days) in FinLit's own design. All arithmetic is in lib/xirr.ts (pure and tested against the spreadsheet's XIRR).
// Describes the return on the dates and amounts entered; information only, not investment advice.
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { PageTabs } from "../components/PageTabs";
import { Button, Card, Tab, Tabs } from "../components/ui";
import { useOpenPref } from "../components/DcfIntro";
import { useAuthMaybe } from "../lib/auth";
import { useDocTitle } from "../lib/title";
import { useUI } from "../lib/ui";
import { csvText, dateIN, nf, num } from "../lib/format";
import { checkRows, dayNumber, monthlyDates, parsePasted, summarise, todayIso, xirr, type Flow } from "../lib/xirr";
import "../styles/sip.css";    // the disclaimer drop-down is the SIP calculator's (task #424), the same pattern on both fund calculators
import "../styles/xirr.css";
import { Icon } from "../lib/icons";
import { Info } from "../components/Info";

/** Task #660 T (19-4, 19-i2): one line on each field and on the result, through the site's shared (i), as the other calculators have. */
export const XIRR_HELP = {
  sipAmt: "The amount put in on each instalment date. Money you put in counts as negative in the XIRR sum.",
  sipFirst: "The date of the first instalment.",
  sipLast: "The date of the last instalment. One instalment is counted on the same day of every month in between.",
  lumpAmt: "The one amount you put in. It counts as negative in the XIRR sum.",
  lumpDate: "The day the money went in.",
  value: "What the investment is worth now. It counts as money taken out on the date beside it, so it is positive. 0 if everything was taken out.",
  valueDate: "The date the value now is read on. The XIRR runs from the first cash flow to this date.",
  sign: "Money you put in is negative, money you take out is positive. Choose which one each row is; the amount is always typed without a sign.",
  xirr: "XIRR: your yearly return counting each date, the one rate at which every cash flow brought back to the first date adds up to zero.",
  days: "The average number of days your money stayed invested, each rupee weighted by its amount.",
  abs: "The gain as a share of the money put in, over the whole period, not made yearly.",
} as const;
type HelpKey = keyof typeof XIRR_HELP;
const help = (k: HelpKey, label: string) => <Info g={{ key: "xir-" + k, label, what: XIRR_HELP[k] }} />;
/** Task #660 T (19-d6): the table of each cash flow shows this many rows, then "Show all". */
export const CHECK_ROWS = 12;

type Mode = "sip" | "lump" | "flows";
type Kind = "in" | "out";
type Row = { id: number; date: string; kind: Kind; amount: number | null };
type State = { mode: Mode; sipAmt: number; sipFirst: string; sipLast: string; lumpAmt: number; lumpDate: string; rows: Row[]; value: number; valueDate: string; name: string };

const MODES: [Mode, string][] = [["sip", "Monthly SIP"], ["lump", "Lump sum"], ["flows", "Any cash flows"]];
const MAX_ROWS = 600;
const MIN_DATE = "1950-01-01", MAX_DATE = "2100-12-31";
const MAX_AMOUNT = 1e12;

// ------------------------------------------------------------------------------------------------------------- state <-> address
const shift = (iso: string, years: number, months = 0, day?: number) => {
  const [y, m, d] = iso.split("-").map(Number);
  const k = y * 12 + (m - 1) + years * 12 + months, yy = Math.floor(k / 12), mm = (k % 12) + 1;
  const dim = new Date(Date.UTC(yy, mm, 0)).getUTCDate();
  return `${yy}-${String(mm).padStart(2, "0")}-${String(Math.min(day ?? d, dim)).padStart(2, "0")}`;
};
/** The example a first visit opens with: a SIP of ₹10,000 on the 5th of every month for the last three years, and a value to go with it. */
export function defaults(today = todayIso()): State {
  const lastFifth = shift(today, 0, Number(today.slice(8)) >= 5 ? 0 : -1, 5);
  let id = 0;
  const r = (date: string, kind: Kind, amount: number): Row => ({ id: ++id, date, kind, amount });
  return {
    mode: "sip", sipAmt: 10_000, sipFirst: shift(lastFifth, -3), sipLast: lastFifth, lumpAmt: 1_00_000, lumpDate: shift(today, -3), value: 4_60_000, valueDate: today, name: "",
    rows: [r(shift(today, -4, 0, 15), "in", 1_00_000), r(shift(today, -3, 2, 1), "in", 50_000), r(shift(today, -1, -3, 10), "out", 25_000)],
  };
}
const encRows = (rows: Row[]) => rows.filter((x) => x.amount).map((x) => `${x.date}${x.kind === "in" ? "i" : "o"}${x.amount}`).join(",");
const decRows = (s: string): Row[] => s.split(",").map((t) => /^(\d{4}-\d{2}-\d{2})([io])(\d+(?:\.\d+)?)$/.exec(t)).filter(Boolean)
  .slice(0, MAX_ROWS).map((m, i) => ({ id: i + 1, date: m![1], kind: m![2] === "i" ? "in" : "out", amount: Number(m![3]) }));
const posNum = (v: string | null, d: number) => { const n = Number(v); return v != null && v !== "" && Number.isFinite(n) && n >= 0 && n <= MAX_AMOUNT ? n : d; };
const dateOr = (v: string | null, d: string) => (v && dayNumber(v) != null ? v : d);
export function fromQuery(q: URLSearchParams, today = todayIso()): State {
  const d = defaults(today);
  const mode = (["sip", "lump", "flows"] as Mode[]).find((m) => m === q.get("m")) ?? d.mode;
  const rows = q.get("r") ? decRows(q.get("r")!) : [];
  return {
    mode, sipAmt: posNum(q.get("a"), d.sipAmt), sipFirst: dateOr(q.get("f"), d.sipFirst), sipLast: dateOr(q.get("l"), d.sipLast),
    lumpAmt: posNum(q.get("la"), d.lumpAmt), lumpDate: dateOr(q.get("ld"), d.lumpDate), rows: rows.length ? rows : d.rows,
    value: posNum(q.get("v"), d.value), valueDate: dateOr(q.get("vd"), d.valueDate), name: (q.get("n") ?? "").slice(0, 60),
  };
}
export function toQuery(s: State): Record<string, string> {
  const q: Record<string, string> = { m: s.mode, v: String(s.value), vd: s.valueDate };
  if (s.mode === "sip") Object.assign(q, { a: String(s.sipAmt), f: s.sipFirst, l: s.sipLast });
  if (s.mode === "lump") Object.assign(q, { la: String(s.lumpAmt), ld: s.lumpDate });
  if (s.mode === "flows") q.r = encRows(s.rows);
  if (s.name.trim()) q.n = s.name.trim();
  return q;
}

/** The cash flows of the chosen way in, signed as XIRR wants them (money put in negative), the value on its date last. */
export function flowsOf(s: State): { flows: Flow[]; problem: string | null } {
  const base: Flow[] = s.mode === "sip" ? monthlyDates(s.sipFirst, s.sipLast).map((date) => ({ date, amount: -s.sipAmt }))
    : s.mode === "lump" ? [{ date: s.lumpDate, amount: -s.lumpAmt }]
    : s.rows.filter((x) => x.amount && dayNumber(x.date) != null).map((x) => ({ date: x.date, amount: x.kind === "in" ? -(x.amount as number) : (x.amount as number) }));
  if (s.mode === "sip" && dayNumber(s.sipLast)! < dayNumber(s.sipFirst)!) return { flows: [], problem: "The last instalment is before the first. Put the dates the other way round." };
  if (s.mode === "sip" && !s.sipAmt) return { flows: [], problem: "Enter the monthly amount." };
  if (s.mode === "lump" && !s.lumpAmt) return { flows: [], problem: "Enter the amount put in." };
  if (s.mode === "flows" && s.rows.some((x) => x.amount && dayNumber(x.date) == null)) return { flows: [], problem: "One of the rows has no date. Give every cash flow its date." };
  const last = base.reduce((m, f) => Math.max(m, dayNumber(f.date) ?? 0), 0);
  if (s.value > 0 && base.length && (dayNumber(s.valueDate) ?? 0) < last) return { flows: [], problem: "The value's date is before the last cash flow. The value is what it is worth on or after the last date." };
  return { flows: s.value > 0 ? [...base, { date: s.valueDate, amount: s.value }] : base, problem: null };
}

// ------------------------------------------------------------------------------------------------------------- formatting
const rupees = (v: number, d = 0) => (v < 0 ? "−" : "") + "₹" + nf(v, d);
const pct = (r: number) => {
  const p = r * 100, a = Math.abs(p);
  return (p < 0 ? "−" : "") + (a >= 1e6 ? a.toExponential(2).replace("e+", " × 10^") : nf(a, 2)) + "%";
};
const day = (iso: string) => dateIN(iso, { day: "numeric", month: "short", year: "numeric" });
const initials = (s: string) => s.trim().split(/\s+/).filter((w) => /[A-Za-z0-9]/.test(w[0])).slice(0, 2).map((w) => w[0].toUpperCase()).join("");

// ------------------------------------------------------------------------------------------------------------- inputs
/** A typed rupee amount (no slider, like the SIP calculator since task #399): a value outside the range is not changed silently. */
function Amount({ label, value, onChange, hint, allowZero = false, compact, info, onBad }: { label: string; value: number; onChange: (v: number) => void; hint?: string; allowZero?: boolean; compact?: boolean;
  /** task #660 T (19-i2): the field's (i) */ info?: HelpKey;
  /** task #660 T (19-g3): told when the box holds an amount the calculation cannot use, so the result can say it still uses the last valid one */ onBad?: (bad: boolean) => void }) {
  const id = useId();
  const [text, setText] = useState(value ? nf(value, 0) : "");
  const [editing, setEditing] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (!editing && !err) setText(value ? value.toLocaleString("en-IN", { maximumFractionDigits: 2 }) : ""); }, [value, editing, err]);
  const commit = (raw: string) => {
    setEditing(false);
    const t = raw.replace(/[,\s₹]/g, "");
    if (!t && allowZero) { setErr(null); onBad?.(false); onChange(0); return; }
    const v = Number(t);
    if (!t || !Number.isFinite(v) || v < 0 || v > MAX_AMOUNT || (!allowZero && v === 0)) { setErr(`Enter an amount from ₹${allowZero ? 0 : 1} to ₹1,00,000 crore; ${value ? rupees(value) : "the last amount"} is used until then.`); onBad?.(true); return; }
    setErr(null); onBad?.(false);
    onChange(Math.round(v * 100) / 100);
  };
  const box = (
    <span className={"xir-box" + (err ? " bad" : "")}>
      <i aria-hidden="true">₹</i>
      <input id={id} inputMode="decimal" value={text} aria-label={compact ? label : undefined} aria-invalid={err ? true : undefined} aria-describedby={err ? id + "e" : hint ? id + "h" : undefined}
        onFocus={(e) => { setEditing(true); e.currentTarget.select(); }} onChange={(e) => setText(e.target.value)} onBlur={(e) => commit(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter") commit((e.target as HTMLInputElement).value); }} />
    </span>);
  if (compact) return <div className="xir-cell">{box}{err && <p className="xir-err" id={id + "e"} role="alert">{err}</p>}</div>;
  return (
    <div className="xir-f">
      <span className="xir-fl"><label htmlFor={id}>{label}</label>{info && help(info, label)}</span>
      {box}
      {err && <p className="xir-err" id={id + "e"} role="alert">{err}</p>}
      {hint && <p className="xir-hint" id={id + "h"}>{hint}</p>}
    </div>
  );
}

function DateField({ label, value, onChange, hint, compact, info }: { label: string; value: string; onChange: (v: string) => void; hint?: string; compact?: boolean; info?: HelpKey }) {
  const id = useId();
  const input = <input id={id} type="date" className="xir-date" min={MIN_DATE} max={MAX_DATE} value={value} aria-label={compact ? label : undefined} aria-describedby={hint ? id + "h" : undefined}
    onChange={(e) => { if (!e.target.value || dayNumber(e.target.value) != null) onChange(e.target.value); }} />;
  if (compact) return input;
  return <div className="xir-f"><span className="xir-fl"><label htmlFor={id}>{label}</label>{info && help(info, label)}</span>{input}{hint && <p className="xir-hint" id={id + "h"}>{hint}</p>}</div>;
}

// ------------------------------------------------------------------------------------------------------------- the list of cash flows
function FlowTable({ rows, set, onBad }: { rows: Row[]; set: (rows: Row[]) => void; onBad: (key: string, bad: boolean) => void }) {
  const [paste, setPaste] = useState(false);
  const [text, setText] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const nextId = () => rows.reduce((m, x) => Math.max(m, x.id), 0) + 1;
  const edit = (id: number, patch: Partial<Row>) => set(rows.map((x) => (x.id === id ? { ...x, ...patch } : x)));
  const sorted = [...rows].sort((a, b) => (a.date || "9999").localeCompare(b.date || "9999") || a.id - b.id);
  const add = (kind: Kind) => rows.length < MAX_ROWS && set([...rows, { id: nextId(), date: todayIso(), kind, amount: null }]);
  const applyPaste = () => {
    const { flows, bad } = parsePasted(text);
    if (!flows.length) { setNote(bad.length ? `No row could be read (line ${bad.slice(0, 5).join(", ")}). Use one date and one amount per line.` : "Nothing to add: paste one date and one amount per line."); return; }
    let id = nextId();
    const added = flows.slice(0, MAX_ROWS - rows.length).map((f) => ({ id: id++, date: f.date, kind: (f.amount < 0 ? "in" : "out") as Kind, amount: Math.abs(f.amount) }));
    set([...rows.filter((x) => x.amount), ...added]);
    setNote(`${added.length} ${added.length === 1 ? "row" : "rows"} added${bad.length ? `; line ${bad.slice(0, 5).join(", ")} could not be read` : ""}.`);
    setText(""); setPaste(false);
  };
  return (
    <div className="xir-flows">
      <div className="xir-tw">
        <table className="xir-ft">
          <thead><tr><th scope="col">Date</th><th scope="col">What happened</th><th scope="col">Amount</th><th scope="col"><span className="xir-sr">Remove</span></th></tr></thead>
          <tbody>
            {sorted.map((x, i) => (
              <tr key={x.id}>
                <td><DateField compact label={`Date of cash flow ${i + 1}`} value={x.date} onChange={(v) => edit(x.id, { date: v })} /></td>
                <td>
                  <select className="xir-kind" aria-label={`What happened on cash flow ${i + 1}`} value={x.kind} onChange={(e) => edit(x.id, { kind: e.target.value as Kind })}>
                    <option value="in">Money put in</option>
                    <option value="out">Money taken out</option>
                  </select>
                </td>
                <td><Amount compact label={`Amount of cash flow ${i + 1}`} value={x.amount ?? 0} onChange={(v) => edit(x.id, { amount: v || null })} onBad={(b) => onBad("row" + x.id, b)} /></td>
                <td><button type="button" className="xir-x" aria-label={`Remove cash flow ${i + 1}`} onClick={() => { onBad("row" + x.id, false); set(rows.filter((r) => r.id !== x.id)); }}>×</button></td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan={4} className="xir-empty">No cash flows yet. Add what you put in and what you took out, each on its date.</td></tr>}
          </tbody>
        </table>
      </div>
      <p className="xir-hint xir-sign">Money put in: a SIP instalment, a lump sum or a top-up. Money taken out: a redemption, a withdrawal or a payout. What it is worth now goes below.{help("sign", "Cash flow sign")}</p>
      <div className="xir-row-acts">
        <Button size="sm" onClick={() => add("in")} disabled={rows.length >= MAX_ROWS}>+ Money put in</Button>
        <Button size="sm" onClick={() => add("out")} disabled={rows.length >= MAX_ROWS}>+ Money taken out</Button>
        <Button size="sm" variant="quiet" aria-expanded={paste} onClick={() => setPaste((v) => !v)}>Paste from a spreadsheet</Button>
      </div>
      {paste && (
        <div className="xir-paste">
          <label htmlFor="xir-paste-t">One date and one amount per line. A minus sign means money put in, as in a spreadsheet's XIRR.</label>
          <textarea id="xir-paste-t" rows={5} value={text} onChange={(e) => setText(e.target.value)} placeholder={"05-01-2024\t-10000\n05-02-2024\t-10000\n28-11-2026\t2,45,000"} />
          <div className="xir-row-acts"><Button size="sm" variant="primary" onClick={applyPaste}>Add these rows</Button><Button size="sm" variant="quiet" onClick={() => { setPaste(false); setText(""); }}>Cancel</Button></div>
        </div>
      )}
      {note && <p className="xir-hint" role="status">{note}</p>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- the result card
function Arrow({ up }: { up: boolean }) {
  return <Icon name="arrowUpRight" size={24} className={"xir-arr" + (up ? "" : " dn")} />;   // down: the same arrow turned a quarter (xirr.css)
}

function ResultCard({ s, flows, problem, stale }: { s: State; flows: Flow[]; problem: string | null; /** task #660 T (19-g3) */ stale: string | null }) {
  const res = useMemo(() => (problem ? null : xirr(flows)), [flows, problem]);
  const sum = useMemo(() => summarise(flows.slice(0, s.value > 0 ? -1 : undefined), s.value, s.valueDate), [flows, s.value, s.valueDate]);
  const name = s.name.trim() || (s.mode === "sip" ? "Your SIP" : s.mode === "lump" ? "Your lump sum" : "Your investment");
  const ini = (s.name.trim() && initials(s.name)) || "₹";   // the initials of the name given, as on the reference card; ₹ until there is one
  const ok = res?.ok ? res : null;
  const why = problem ?? (res && !res.ok ? res.message : null);
  const days = ok?.days ?? 0;
  const noBack = s.value <= 0 && sum.withdrawn <= 0;   // nothing came back and no value is entered
  return (
    <section className={"xir-res" + (stale ? " xir-stale" : "")} aria-label="Result" aria-live="polite">
      {stale && <p className="xir-stale-note" role="status" data-testid="xir-stale">{stale}</p>}
      <div className="xir-res-h">
        <span className="xir-ini" aria-hidden="true">{ini}</span>
        <div><b className="xir-res-n">{name}</b><small>{sum.first && sum.last ? `${day(sum.first)} to ${day(sum.last)}` : "Add dated cash flows"}</small></div>
      </div>
      <dl className="xir-kvs">
        <div className="xir-kv main"><dt>XIRR{help("xirr", "XIRR")}</dt>
          <dd>{ok ? <span className={"xir-rate " + (ok.rate < 0 ? "neg" : "pos")}><Arrow up={ok.rate >= 0} />{pct(ok.rate)}<small>a year</small></span>
            : <span className="xir-rate none">—</span>}</dd></div>
        <div className="xir-kv"><dt>Value now</dt><dd className="pos">{s.value > 0 ? rupees(s.value, 2) : <span className="xir-why-inline">{sum.withdrawn > 0 ? "₹0: everything was taken out" : "Not entered"}</span>}</dd></div>
        <div className="xir-kv"><dt>Weighted average days{help("days", "Weighted average days")}</dt><dd>{sum.avgDays != null ? nf(sum.avgDays, 0) : "—"}</dd></div>
      </dl>
      {why && <p className="xir-why" role="status"><b>No XIRR to show.</b> {why}</p>}
      <dl className="xir-sum">
        <div><dt>Put in</dt><dd>{rupees(sum.invested)}</dd></div>
        {sum.withdrawn > 0 && <div><dt>Taken out</dt><dd>{rupees(sum.withdrawn)}</dd></div>}
        {/* with no value and nothing taken out there is nothing to set against the money put in: a blank with its reason, never a −100% */}
        <div><dt>{noBack ? "Gain" : sum.gain < 0 ? "Loss" : "Gain"}</dt><dd className={noBack ? "" : sum.gain < 0 ? "neg" : "pos"}>{noBack ? "—" : rupees(sum.gain)}</dd></div>
        <div><dt>Absolute return{help("abs", "Absolute return")}</dt><dd>{noBack || sum.absolutePct == null ? "—" : num(sum.absolutePct, 2) + "%"}</dd></div>
      </dl>
      {ok && days >= 365 && ok.rate >= 1 && <div className="xir-warn" data-testid="xir-unusual" role="note"><b>Worth a second look: allowed, but unusual.</b> {pct(ok.rate)} a year is far above what any stock market index has returned over long periods (most have returned about 10% to 15% a year). Check the amounts and dates above.</div>}
      {ok && days < 365 && <p className="xir-note">Under a year ({days} {days === 1 ? "day" : "days"}): XIRR scales the return up to a yearly rate, so a small move looks large. The absolute return is what actually happened over the period.</p>}
      {ok && ok.otherRates.length > 0 && <p className="xir-note">These cash flows change direction {ok.signChanges} times, so more than one rate balances them: {[ok.rate, ...ok.otherRates].map(pct).join(" and ")}. Shown is the one nearest 10%, the starting guess Excel and Google Sheets use.</p>}
      <p className="xir-foot">Money-weighted: it counts when each rupee went in and came out. Days are counted on the calendar and divided by 365, as in Excel's XIRR.</p>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------------------- tabs under the calculator
function CheckTable({ flows, problem }: { flows: Flow[]; problem: string | null }) {
  const [all, setAll] = useState(false);
  const res = problem ? null : xirr(flows);
  if (!res || !res.ok) return <p className="xir-note">{problem ?? (res && !res.ok ? res.message : "")} The table of each cash flow shows once there is an XIRR.</p>;
  const rows = checkRows(flows, res.rate);
  const total = rows.reduce((a, x) => a + x.pv, 0);
  return (
    <>
      <p className="xir-note">Each cash flow brought back to the first date at {pct(res.rate)} a year. They add up to zero, which is what makes {pct(res.rate)} the XIRR. Money put in shows as a minus.</p>
      <div className="xir-tw xir-tw-tall">
        <table data-pin-head className="xir-t">
          <thead><tr><th scope="col">Date</th><th scope="col">Cash flow</th><th scope="col">Days from the first</th><th scope="col">Years</th><th scope="col">Worth on the first date</th></tr></thead>
          <tbody>{(all ? rows : rows.slice(0, CHECK_ROWS)).map((x) => (
            <tr key={x.date}><td>{day(x.date)}</td><td className={x.amount < 0 ? "neg" : "pos"}>{rupees(x.amount, 2)}</td><td>{nf(x.days, 0)}</td><td>{nf(x.years, 4)}</td><td>{rupees(x.pv, 2)}</td></tr>
          ))}</tbody>
          <tfoot><tr><th scope="row" colSpan={4}>Sum{!all && rows.length > CHECK_ROWS ? ` of all ${nf(rows.length, 0)}` : ""}</th><td>{rupees(Math.abs(total) < 0.005 ? 0 : total, 2)}</td></tr></tfoot>
        </table>
      </div>
      {rows.length > CHECK_ROWS && <p className="xir-more-rows"><Button size="sm" aria-expanded={all} onClick={() => setAll((v) => !v)}>{all ? `Show the first ${CHECK_ROWS}` : `Show all ${nf(rows.length, 0)}`}</Button>
        {!all && <span className="xir-hint"> {nf(rows.length - CHECK_ROWS, 0)} more {rows.length - CHECK_ROWS === 1 ? "cash flow" : "cash flows"}; the sum counts every one.</span>}</p>}
    </>
  );
}

const EXCEL_EXAMPLE: [string, number][] = [["2008-01-01", -10000], ["2008-03-01", 2750], ["2008-10-30", 4250], ["2009-02-15", 3250], ["2009-04-01", 2750]];

function About({ onExample }: { onExample: () => void }) {
  return (
    <div className="xir-about">
      <div>
        <h3>What XIRR is</h3>
        <p>XIRR is the one yearly rate of return that explains money put in and taken out on different dates. It is the rate at which every cash flow, brought back to the first date, adds up to zero.</p>
        <p>With only two cash flows, one in and one out, XIRR is the same as CAGR. With more, it is a money-weighted return: when and how much you put in changes the answer, so two people in the same fund can have different XIRRs.</p>
        <h3>The formula</h3>
        <p className="xir-formula">Σ cash flow<sub>i</sub> ÷ (1 + r)<sup>(d<sub>i</sub> − d<sub>0</sub>) ÷ 365</sup> = 0</p>
        <p>d<sub>0</sub> is the first date. Money put in counts as negative and money received as positive. There is no direct formula for r, so it is found by trial: Newton's method from 10%, as in Excel, with a slower bisection search when Newton does not settle.</p>
      </div>
      <div>
        <h3>A worked example</h3>
        <p>Excel's own example: ₹10,000 put in on 1 Jan 2008, then ₹2,750, ₹4,250, ₹3,250 and ₹2,750 received on 1 Mar 2008, 30 Oct 2008, 15 Feb 2009 and 1 Apr 2009. Its XIRR is 37.34% a year.</p>
        <Button size="sm" className="xir-ex" onClick={onExample}>Try this example</Button>
        <h3>Things to know</h3>
        <ul>
          <li>A year is 365 days, as in Excel and most fund factsheets; a leap year counts as 366/365 of a year.</li>
          <li>Under a year, the rate is scaled up to a year and can look very large or very small.</li>
          <li>Money that goes in, comes out and goes in again can have more than one rate; the calculator then names each one.</li>
          <li>XIRR describes what happened on the dates entered. It is not a forecast. <Link to="/glossary/xirr">XIRR in the glossary</Link></li>
        </ul>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------------------- disclaimer
export const XIRR_DISCLAIMER_LEAD = "Information only, not investment advice.";
export const XIRR_DISCLAIMER_REST = "XIRR describes the return on the dates and amounts you enter; it is not a forecast, and past returns do not guarantee future returns. Mutual fund investments are subject to market risks; read all scheme-related documents carefully.";

/** The same drop-down as the SIP calculator's (task #424): the closed row keeps the "Disclaimer" title and its first sentence; open or closed is remembered per member. */
function Disclaimer() {
  const member = useAuthMaybe()?.user?.id ?? null;
  const { open, set } = useOpenPref("finlit.xirr.disc", member);
  return (
    <details className="sip-dsc" data-own-disc="" open={open} onToggle={(e) => { const v = (e.currentTarget as HTMLDetailsElement).open; if (v !== open) set(v); }}>
      <summary>
        <h2 className="sip-dsc-t">Disclaimer</h2>
        <span className="sip-dsc-l">{XIRR_DISCLAIMER_LEAD}</span>
        <span className="sip-dsc-tg" aria-hidden="true">{open ? "Hide" : "Show"}<span className={"sip-dsc-chev" + (open ? " up" : "")} /></span>
      </summary>
      <p className="sip-dsc-b">{XIRR_DISCLAIMER_REST}</p>
    </details>
  );
}

/** Task #660 T (19-g3): which amounts the result still uses while a box holds one it cannot (null: every box is valid). Only boxes on screen count. */
export function staleNote(s: Pick<State, "mode" | "sipAmt" | "lumpAmt" | "value">, bad: Record<string, true>): string | null {
  const using: string[] = [];
  if (bad.sipAmt && s.mode === "sip") using.push(`${rupees(s.sipAmt)} a month`);
  if (bad.lumpAmt && s.mode === "lump") using.push(`${rupees(s.lumpAmt)} put in`);
  if (s.mode === "flows" && Object.keys(bad).some((k) => k.startsWith("row"))) using.push("the last valid amount in each cash-flow row");
  if (bad.value) using.push(s.value > 0 ? `a value now of ${rupees(s.value)}` : "no value now");
  if (!using.length) return null;
  const list = using.length === 1 ? using[0] : `${using.slice(0, -1).join(", ")} and ${using[using.length - 1]}`;
  return `These results still use ${list}: ${using.length === 1 ? "a box above holds an amount" : "boxes above hold amounts"} outside the range. They update when the box${using.length === 1 ? " holds" : "es hold"} an amount in range.`;
}

// ------------------------------------------------------------------------------------------------------------- page
const TABS = [["check", "Each cash flow"], ["about", "About XIRR"]] as const;
type TabKey = (typeof TABS)[number][0];

export function XirrCalculator() {
  useDocTitle("XIRR calculator", "XIRR calculator: the yearly return on SIPs, lump sums, top-ups and withdrawals made on different dates, worked out the way Excel's XIRR does. Every cash flow shown.");
  const [sp, setSp] = useSearchParams();
  const [s, setS] = useState<State>(() => fromQuery(sp));
  const [tab, setTab] = useState<TabKey>("check");
  const { toast } = useUI();
  const set = <K extends keyof State>(k: K, v: State[K]) => setS((x) => ({ ...x, [k]: v }));
  const first = useRef(true);
  useEffect(() => {
    if (first.current && !sp.toString()) { first.current = false; return; }   // a plain visit keeps a plain address
    first.current = false;
    const t = window.setTimeout(() => setSp(new URLSearchParams(toQuery(s)), { replace: true }), 250);
    return () => window.clearTimeout(t);
  }, [s, setSp]);   // eslint-disable-line react-hooks/exhaustive-deps

  const { flows, problem } = useMemo(() => flowsOf(s), [s]);
  // task #660 T (19-g3): a box holding an amount the calculation cannot use keeps the last valid one; the result says so (as the SIP calculator does)
  const [bad, setBad] = useState<Record<string, true>>({});
  const flag = (k: string) => (b: boolean) => setBad((x) => { if (!!x[k] === b) return x; const n = { ...x }; if (b) n[k] = true; else delete n[k]; return n; });
  const stale = staleNote(s, bad);
  const count = s.mode === "sip" ? monthlyDates(s.sipFirst, s.sipLast).length : 0;

  const toFlows = () => {
    let id = 0;
    const rows: Row[] = flows.slice(0, s.value > 0 ? -1 : undefined).slice(0, MAX_ROWS).map((f) => ({ id: ++id, date: f.date, kind: f.amount < 0 ? "in" : "out", amount: Math.abs(f.amount) }));
    setS((x) => ({ ...x, mode: "flows", rows }));
    toast("The same cash flows, one per row: add a top-up or a withdrawal.");
  };
  const example = () => {
    setS((x) => ({ ...x, mode: "flows", name: "Excel's example", value: 0, valueDate: "2009-04-01", rows: EXCEL_EXAMPLE.map(([date, a], i) => ({ id: i + 1, date, kind: a < 0 ? "in" : "out", amount: Math.abs(a) })) }));
    try { window.scrollTo({ top: 0, behavior: "smooth" }); } catch { /* a test page has no scrolling */ }
  };
  const copyLink = async () => { try { await navigator.clipboard.writeText(location.origin + location.pathname + "?" + new URLSearchParams(toQuery(s)).toString()); toast("Link copied: it opens the calculator with these cash flows."); } catch { toast("Copy the address from the browser bar."); } };
  const csv = () => {
    const r = problem ? null : xirr(flows);
    const rows: (string | number)[][] = [["FinLit XIRR calculator", todayIso()], [], ["Date", "Cash flow (money put in is negative)"], ...[...flows].sort((a, b) => a.date.localeCompare(b.date)).map((f) => [f.date, f.amount]), [],
      ["XIRR (a year)", r && r.ok ? `${(r.rate * 100).toFixed(4)}%` : `none: ${problem ?? (r && !r.ok ? r.message : "")}`], ["Spreadsheet check", "=XIRR(B4:B" + (3 + flows.length) + ",A4:A" + (3 + flows.length) + ")"]];
    const blob = new Blob([rows.map((x) => x.map((c, i) => `"${(i === 1 && String(c).startsWith("=XIRR") ? String(c) : csvText(String(c))).replace(/"/g, '""')}"`).join(",")).join("\n")], { type: "text/csv" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "finlit-xirr.csv"; a.click(); URL.revokeObjectURL(a.href);
  };

  return (
    <div className="xir-page">
      <PageHeader wrap plan="free" title="XIRR calculator" art="calculator" links={["/sip-calculator", "/mf-portfolio", "/funds"]}
        description="The yearly return on money put in and taken out on different dates.">
        <PageTabs set="fundCalcs" className="fc-sibs" />
      </PageHeader>

      <div className="wrap xir-wrap">
        <Card as="section" className="xir-main" aria-label="Calculator">
          <div className="xir-in">
            <Tabs label="How the money went in" className="xir-modes">
              {MODES.map(([k, l]) => <Tab key={k} selected={s.mode === k} onClick={() => set("mode", k)}>{l}</Tab>)}
            </Tabs>
            <div role="tabpanel" className="xir-pane" aria-label={MODES.find(([k]) => k === s.mode)![1]}>
              {s.mode === "sip" && (
                <div className="xir-grid">
                  <Amount label="Monthly instalment" info="sipAmt" value={s.sipAmt} onChange={(v) => set("sipAmt", v)} onBad={flag("sipAmt")} />
                  <div className="xir-sp" />
                  <DateField label="First instalment" info="sipFirst" value={s.sipFirst} onChange={(v) => set("sipFirst", v)} />
                  <DateField label="Last instalment" info="sipLast" value={s.sipLast} onChange={(v) => set("sipLast", v)} hint={count ? `${count} ${count === 1 ? "instalment" : "instalments"} on the same day each month (the month's last day when it is shorter).` : undefined} />
                </div>
              )}
              {s.mode === "lump" && (
                <div className="xir-grid">
                  <Amount label="Amount put in" info="lumpAmt" value={s.lumpAmt} onChange={(v) => set("lumpAmt", v)} onBad={flag("lumpAmt")} />
                  <DateField label="Date put in" info="lumpDate" value={s.lumpDate} onChange={(v) => set("lumpDate", v)} />
                </div>
              )}
              {s.mode === "flows" && <FlowTable rows={s.rows} set={(rows) => set("rows", rows)} onBad={(k, b) => flag(k)(b)} />}
            </div>
            <div className="xir-now">
              <div className="xir-grid">
                <Amount label="Value now" info="value" value={s.value} onChange={(v) => set("value", v)} onBad={flag("value")} allowZero hint="What the units are worth on the date beside it. 0 if everything was taken out." />
                <DateField label="Value as on" info="valueDate" value={s.valueDate} onChange={(v) => set("valueDate", v)} />
              </div>
              <div className="xir-f xir-name">
                <label htmlFor="xir-name">Name it (optional)</label>
                <input id="xir-name" className="ui-input xir-name-in" maxLength={60} placeholder="e.g. the fund's name" value={s.name} onChange={(e) => set("name", e.target.value)} />
              </div>
            </div>
            <div className="xir-acts">
              {s.mode !== "flows" && <Button size="sm" onClick={toFlows} disabled={!!problem || !flows.length}>Add a top-up or a withdrawal</Button>}
              <Button size="sm" onClick={copyLink}>Copy link</Button>
              <Button size="sm" onClick={csv} disabled={!flows.length}>Download CSV</Button>
            </div>
          </div>
          <ResultCard s={s} flows={flows} problem={problem} stale={stale} />
        </Card>

        <Card as="section" aria-label="More about this XIRR">
          <Tabs label="More about this XIRR" className="xir-tabs">
            {TABS.map(([k, l]) => <Tab key={k} selected={tab === k} onClick={() => setTab(k)}>{l}</Tab>)}
          </Tabs>
          <div role="tabpanel" className="xir-tpane">
            {tab === "check" && <CheckTable flows={flows} problem={problem} />}
            {tab === "about" && <About onExample={example} />}
          </div>
        </Card>

        <p className="xir-more">Funds' own SIP returns (XIRR over 3 and 5 years) are in the <Link to="/funds">mutual funds list</Link>; your own funds' XIRR is in <Link to="/mf-portfolio">MF portfolio</Link>. To see what a monthly amount could grow to, use the <Link to="/sip-calculator">SIP calculator</Link>.</p>
        <Disclaimer />
      </div>
    </div>
  );
}
export default XirrCalculator;
