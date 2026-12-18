// Task #748 P3 (the Dashboard developer pack of 16 Dec, 01 spec §03): 03 Your week ahead. A date chip "15 to 21 Dec" in the header; one line when
// results are due ("30 of your companies report results this week · busiest day Mon 15 Dec with 9 · 18 record dates · 22 meets"); three columns of
// equal height: Results due (your companies, soonest first, then biggest holding), Analyst and investor meets, Record dates, AGMs, bonus and splits
// (+ "Recently passed · n"). Each: icon, title, count, line, link, 3 rows and "See all N →" (the side panel); an empty column says so in its middle.
// The whole market's results dates are in 04 News, results and IPOs. Phone: tabs "Results · n | Meets · n | Record dates · n".
// Before: Task #616 (pack 02): 02 Your week ahead. Three panels of equal height: Results (board meetings on results, your companies first, then the whole market),
// Analyst and investor meets (4 rows, Show all, re-scheduled meets in a note), Record dates, AGMs, bonus and splits (the next two weeks; until one is
// announced, the most recent record dates). Header chip "Filings to <date>". Phone: a switch shows one panel at a time.
// Sources: POST /api/me/week-ahead (exchange filings of the member's companies) and GET /api/results/calendar. Dates only; never advice.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiSend } from "../../../lib/api";
import { WAIT_MS, againOnError, retryQuick, useResultsCalendar } from "../../../lib/resultsCalendar";
import { addDays } from "../../../lib/qresults";
import { istToday } from "../../../lib/dashboard";
import { Icon } from "../../../lib/icons";
import { calCount, calRows, dm, pill, reschedLine, weekNote, whatWord, type CalRow, type WeekAnswer, type WeekPanel } from "../../../lib/fdWeek";
import { DrawerList, SeeAll, useFdDrawer } from "./Kit";
import { calCo, useCo } from "../../../lib/fdNames";
import { CoName } from "./CoName";   // task #748 (18 Dec): the company name first, the code on the small line
import type { Held } from "./Alerts";
import { Waiting as WaitLine } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

export type CalState = "loading" | "failed" | "ok";
export type WeekData = { d?: WeekAnswer; loading: boolean; failed: boolean; mine: CalRow[]; mineN: number; market: CalRow[]; marketN: number; mineState: CalState; marketState: CalState; n: number };

/** The week ahead in India: today and the six days after it, as the server's week_of (myinvest/week.py) and the pack ("15 to 21 Dec" on Tue 15 Dec).
 *  Task #748 rework (17 Dec 2026): Monday to Sunday read "14 Dec to 20 Dec" on Thu 17 Dec, days already past. */
export function weekOf(todayIso: string): [string, string] {
  return [todayIso, addDays(todayIso, 6)];
}
/** A query's state for a panel: loading only while an answer is still on its way; a failed or never-sent request says so (task #616 rework). */
export function calState(q: { isError: boolean; isFetching: boolean; data?: unknown }, asked: boolean): CalState {
  if (q.isError) return "failed";
  if (q.data) return "ok";
  return asked && q.isFetching ? "loading" : asked ? "failed" : "ok";
}

/** The week's answers for the companies the member holds and follows (`symbols`). The results calendar no longer waits for the week's filings: it
 *  asks for the same week (weekOf) at once, so a slow or failed filings answer never leaves the results panels on "Loading…" (the live check of
 *  11 Dec found both stuck). Each request stops after 20 s and says so. */
export function useWeek(symbols: readonly string[]): WeekData {
  const key = [...symbols].sort();
  const q = useQuery({ queryKey: ["week-ahead", key.join(",")], staleTime: 10 * 60_000, retry: retryQuick, refetchInterval: againOnError,
    queryFn: () => apiSend<WeekAnswer>("POST", "/api/me/week-ahead", { symbols: key.slice(0, 600) }, { timeoutMs: WAIT_MS }) });
  const d = q.data, [wf, wt] = weekOf(istToday()), from = d?.from ?? wf, to = d?.to ?? wt;
  const mine = useResultsCalendar(from, to, key.slice(0, 500), key.length > 0);
  const market = useResultsCalendar(from, to, null, true);
  const md = mine.data?.days ?? [], kd = market.data?.days ?? [];
  return { d, loading: q.isLoading, failed: q.isError, mine: calRows(md), mineN: calCount(md), market: calRows(kd), marketN: calCount(kd),
    mineState: key.length ? calState(mine, true) : "ok", marketState: calState(market, true), n: key.length };
}

const DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const dayName = (iso: string) => `${DOW[new Date(iso + "T00:00:00Z").getUTCDay()]} ${dm(iso)}`;

/** The header: the week's dates as a chip (the newest filing held in its tip) and the ⋯ menu. */
export function WeekTools({ d, menu }: { d: WeekData; menu: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  const [wf, wt] = weekOf(istToday()), from = d.d?.from ?? wf, to = d.d?.to ?? wt, filed = d.d?.filedTo;
  return (
    <div className="fd-m-tools fd-w-tools">
      <span className="fd-asof" title={filed ? `Today and the six days after it · exchange filings read up to ${dm(filed)}` : "Today and the six days after it"}>{dm(from)} to {dm(to)}</span>
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Your week ahead" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

export const weekLine = (d: WeekData) => weekNote(d.d, d.n);

/** "30 of your companies report results this week · busiest day Mon 15 Dec with 9 · 18 record dates · 22 meets" (only when results are due). */
export function weekSummary(w: Pick<WeekData, "mine" | "mineN">, d: WeekAnswer | undefined): string | null {
  if (!w.mineN) return null;
  const per = new Map<string, number>();
  for (const r of w.mine) per.set(r.date, (per.get(r.date) ?? 0) + (r.more || 1));
  const busy = [...per].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0];
  const parts = [`${w.mineN} of your companies ${w.mineN === 1 ? "reports" : "report"} results this week`];
  if (busy && per.size > 1) parts.push(`busiest day ${dayName(busy[0])} with ${busy[1]}`);
  if (d) parts.push(`${d.records.length} record ${d.records.length === 1 ? "date" : "dates"}`, `${d.meets.length} ${d.meets.length === 1 ? "meet" : "meets"}`);
  return parts.join(" · ");
}

/** A row; `co` rows name a company (task #748, 18 Dec: the name first without Ltd, the code on the small line before `what`, the full name on hover). */
type ColRow = { key: string; sym?: string; co?: { sym: string | null; name: string | null }; title: string; what: string; date: string | null; sub?: string; to: string; group: string; hot?: boolean; past?: boolean };
const CAP = 3;
function Row({ r }: { r: ColRow }) {
  return (
    <li><Link to={r.to}>
      <span className="fd-wn">{r.co ? <CoName sym={r.co.sym} name={r.co.name} line={r.what} /> : <><b>{r.title}</b><small>{r.what}</small></>}</span>
      <span className="fd-nr"><em className={"fd-dbox" + (r.hot ? " fd-hot" : "") + (r.past ? " fd-past" : "")}>{r.date ?? "—"}</em>{r.sub && <small>{r.sub}</small>}</span></Link></li>
  );
}
/** One column: icon, title, count, line, link; 3 rows and "See all N →" (the side panel, grouped by day); empty: its icon, title and a line in the middle. */
function Col({ p, icon, title, n, sub, link, rows, empty, foot, state }: { p: WeekPanel; icon: string; title: string; n: number | null; sub: string; link: ReactNode;
  rows: ColRow[]; empty: [string, string]; foot?: ReactNode; state?: ReactNode }) {
  const drw = useFdDrawer(), co = useCo();
  return (
    <section className="fd-wp" data-p={p} aria-label={title}>
      <header className="fd-wh">
        <span className="fd-wi" aria-hidden="true"><Icon name={icon} size={16} /></span>
        <span className="fd-wt"><b>{title}{n != null && <span className="fd-nn">{n}</span>}</b><small>{sub}</small></span>
        {link}
      </header>
      {state ?? (rows.length ? <>
        <ul className="fd-wl">{rows.slice(0, CAP).map((r) => <Row key={r.key} r={r} />)}</ul>
        {rows.length > CAP && <SeeAll label={`See all ${n ?? rows.length}`} onClick={() => drw.open({ title, body: <DrawerList rows={rows.map((r) => ({ key: r.key, group: r.group, search: `${r.co ? co(r.co.sym, r.co.name).full : ""} ${r.title} ${r.sym ?? ""} ${r.what}`, node: <ul className="fd-wl"><Row r={r} /></ul> }))} placeholder={`Search ${title.toLowerCase()}`} noun="rows" /> })} />}
      </> : <div className="fd-wempty"><span className="fd-wi" aria-hidden="true"><Icon name={icon} size={18} /></span><b>{empty[0]}</b><span>{empty[1]}</span></div>)}
      {foot}
    </section>
  );
}
const Go = ({ to, children }: { to: string; children: ReactNode }) => <Link className="fd-wgo" to={to}>{children} <span aria-hidden="true">→</span></Link>;

/** The three columns; on a phone the tabs show one at a time. The results column reads the results calendar on its own, so a slow or failed filings
 *  answer (POST /api/me/week-ahead) only holds the two filings columns, each saying so (task #616 rework). */
export function WeekBody({ w, h }: { w: WeekData; watch?: ReadonlySet<string>; h?: Held }) {
  const [ph, setPh] = useState<WeekPanel>("res");
  const drw = useFdDrawer(), co = useCo();
  const d = w.loading || w.failed ? undefined : w.d, today = d?.today ?? istToday();
  // Results due: soonest first, then the biggest holding (the calendar names companies; their value comes from Your money by name)
  const byName = new Map<string, number>();
  if (h) for (const [sym, v] of h.value) { byName.set(sym.toLowerCase(), v); const nm = h.names.get(sym)?.name; if (nm) byName.set(nm.toLowerCase(), v); }   // the calendar names by symbol (or a BSE-only name)
  const res: ColRow[] = w.mine.filter((r) => !r.more).sort((a, b) => a.date.localeCompare(b.date) || (byName.get(b.name.toLowerCase()) ?? 0) - (byName.get(a.name.toLowerCase()) ?? 0))
    .map((r) => { const pl = pill(r.date, today); return { key: r.key, title: r.name, co: calCo(r.name), what: pl.past ? "Board met on results" : "Board meets on results", date: pl.label, to: "/results", group: dayName(r.date), hot: pl.hot, past: pl.past }; });
  const meets: ColRow[] = (d?.meets ?? []).map((m) => ({ key: "m" + m.symbol + m.filed, sym: m.symbol, co: { sym: m.symbol, name: m.company ?? null }, title: m.company ?? m.symbol, what: "Analyst or investor meet",
    date: dm(m.on ?? m.filed), sub: m.on ? undefined : "filed", to: `/stocks/${encodeURIComponent(m.symbol)}#filings`, group: m.on ? dayName(m.on) : `Filed ${dayName(m.filed)}` }));
  const rec = (r: WeekAnswer["records"][number], k: number, pre = "r"): ColRow => ({ key: pre + r.symbol + k, sym: r.symbol, co: { sym: r.symbol, name: r.company ?? null }, title: r.company ?? r.symbol, what: whatWord(r.what),
    date: dm(r.on ?? r.filed), sub: r.on ? undefined : "filed", to: `/stocks/${encodeURIComponent(r.symbol)}#filings`, group: r.on ? dayName(r.on) : `Filed ${dayName(r.filed)}` });
  const records = (d?.records ?? []).map((r, k) => rec(r, k)), recent = (d?.recent ?? []).map((r, k) => rec(r, k, "p"));
  const wait = () => w.loading ? <WaitLine className="fd-wnone">Loading your week…</WaitLine> : <p className="fd-wnone">Your week's filings could not be loaded just now. This tries again by itself every 30 seconds.</p>;
  const resState = w.n === 0 ? <p className="fd-wnone">Add shares or follow companies to see their results dates here.</p>
    : w.mineState === "loading" ? <WaitLine className="fd-wnone">Loading your companies' results dates…</WaitLine>
      : w.mineState === "failed" ? <p className="fd-wnone">Your companies' results dates could not be loaded just now. This tries again by itself every 30 seconds.</p> : undefined;
  const line = weekSummary(w, d);
  const tabs: [WeekPanel, string, number | null][] = [["res", "Results", w.mineState === "ok" ? w.mineN : null], ["meet", "Meets", d ? meets.length : null], ["rec", "Record dates", d ? records.length : null]];
  return (
    <>
      {line && <p className="fd-wsum">{line}</p>}
      <div className="fd-m-tabs fd-wsw" role="tablist" aria-label="Which part of the week">
        {tabs.map(([k, l, n]) => <button key={k} type="button" role="tab" aria-selected={ph === k} onClick={() => setPh(k)}>{l}{n != null ? ` · ${n}` : ""}</button>)}
      </div>
      <div className="fd-wk" data-ph={ph}>
        <Col p="res" icon="calendar" title="Results due" n={w.mineState === "ok" ? w.mineN : null} sub={`Board meetings on results for your ${w.n.toLocaleString("en-IN")} ${w.n === 1 ? "company" : "companies"}`}
          link={<Go to="/results">Results</Go>} rows={res} state={resState} empty={["No results dates this week", `None of your companies has a board meeting on results from ${dm(d?.from ?? weekOf(today)[0])} to ${dm(d?.to ?? weekOf(today)[1])}.`]} />
        <Col p="meet" icon="users" title="Analyst and investor meets" n={d ? meets.length : null} sub={d ? `Meet schedules your companies filed in the last ${d.meetDays} days` : "From your companies' exchange filings"}
          link={<Go to="/news">Filings</Go>} rows={meets} state={d ? undefined : wait()} empty={["No meets filed", "None of your companies filed an analyst or investor meet schedule lately."]}
          foot={d && d.resched.length > 0 ? <p className="fd-wfine">{reschedLine(d.resched)}</p> : undefined} />
        <Col p="rec" icon="book" title="Record dates, AGMs, bonus and splits" n={d ? records.length : null} sub={d ? `Announced for the next ${d.ahead === 14 ? "two weeks" : `${d.ahead} days`}` : "From your companies' exchange filings"}
          link={<Go to="/news">Corporate actions</Go>} rows={records} state={d ? undefined : wait()} empty={["Nothing announced yet", "Record dates show here with the amount per share."]}
          foot={recent.length ? <button type="button" className="fd-wrecent" aria-haspopup="dialog" onClick={() => drw.open({ title: `Recently passed · ${recent.length}`, body: <DrawerList noun="dates" placeholder="Search name or what" rows={recent.map((r) => ({ key: r.key, search: `${r.co ? co(r.co.sym, r.co.name).full : ""} ${r.sym ?? ""} ${r.title} ${r.what}`, node: <ul className="fd-wl"><Row r={r} /></ul> }))} /> })}>Recently passed · {recent.length} <span aria-hidden="true">→</span></button> : undefined} />
      </div>
      {d && !d.filedTo && <p className="fd-wfine">No exchange filings are held for the last 30 days, so the meets and record dates may be missing; the filings job may not have run.</p>}
    </>
  );
}
