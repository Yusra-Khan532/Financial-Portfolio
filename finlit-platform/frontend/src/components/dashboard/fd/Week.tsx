// Task #616 (pack 02): 02 Your week ahead. Three panels of equal height: Results (board meetings on results, your companies first, then the whole market),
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
import { calCount, calRows, codeLabel, dm, meetsLine, MEETS_SHOWN, pill, reschedLine, WEEK_PANELS, weekNote, whatWord, type CalRow, type WeekAnswer, type WeekPanel } from "../../../lib/fdWeek";
import { Waiting as WaitLine } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

export type CalState = "loading" | "failed" | "ok";
export type WeekData = { d?: WeekAnswer; loading: boolean; failed: boolean; mine: CalRow[]; mineN: number; market: CalRow[]; marketN: number; mineState: CalState; marketState: CalState; n: number };

/** Monday to Sunday of this week in India; on Saturday and Sunday, the week that starts next (the server's week_of, myinvest/week.py). */
export function weekOf(todayIso: string): [string, string] {
  const wd = (new Date(todayIso + "T00:00:00Z").getUTCDay() + 6) % 7;   // Monday 0 … Sunday 6
  const mon = addDays(todayIso, -wd + (wd >= 5 ? 7 : 0));
  return [mon, addDays(mon, 6)];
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

/** The header's chip and ⋯ menu. */
export function WeekTools({ d, menu }: { d: WeekData; menu: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  const to = d.d?.filedTo;
  return (
    <div className="fd-m-tools fd-w-tools">
      {to && <span className="fd-asof" title="The newest exchange filing held; the lists below read the filings up to this day">Filings to {dm(to)}</span>}
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Your week ahead" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

export const weekLine = (d: WeekData) => weekNote(d.d, d.n);

function Head({ icon, title, sub, link }: { icon: string; title: string; sub: string; link?: ReactNode }) {
  return (
    <header className="fd-wh">
      <span className="fd-wi" aria-hidden="true"><Icon name={icon} size={16} /></span>
      <span className="fd-wt"><b>{title}</b><small>{sub}</small></span>
      {link}
    </header>
  );
}
const Go = ({ to, children }: { to: string; children: ReactNode }) => <Link className="fd-wgo" to={to}>{children} <span aria-hidden="true">→</span></Link>;

function Pill({ iso, today }: { iso: string; today: string }) {
  const p = pill(iso, today);
  return <em className={"fd-pill" + (p.hot ? " fd-hot" : "") + (p.past ? " fd-past" : "")} title={p.past ? `Board meeting date passed (${dm(iso)})` : undefined}>{p.label}</em>;
}

function CalList({ rows, today }: { rows: CalRow[]; today: string }) {
  return (
    <ul className="fd-wl">
      {rows.map((r) => r.more ? <li key={r.key} className="fd-wmore"><Link to="/results"><span className="fd-wn"><small>and {r.more} more on {dm(r.date)}</small></span></Link></li>
        : <li key={r.key}><Link to="/results"><span className="fd-wn"><b>{r.name}</b><small>Board meets on results</small></span><Pill iso={r.date} today={today} /></Link></li>)}
    </ul>
  );
}

function Results({ w, today }: { w: WeekData; today: string }) {
  const [all, setAll] = useState(false);
  const market = all ? w.market : w.market.slice(0, MEETS_SHOWN);
  return (
    <section className="fd-wp" data-p="res" aria-label="Results">
      <Head icon="calendar" title="Results" sub="Board meetings on results" link={<Go to="/results">Results</Go>} />
      {w.n === 0 ? <p className="fd-wnone">Add shares or follow companies to see their results dates here.</p>
        : w.mineState === "loading" ? <WaitLine className="fd-wnone">Loading your companies' results dates…</WaitLine>
          : w.mineState === "failed" ? <p className="fd-wnone">Your companies' results dates could not be loaded just now. This tries again by itself every 30 seconds.</p>
            : w.mine.length ? <><p className="fd-wsh">Your companies</p><CalList rows={w.mine} today={today} /></>
              : <p className="fd-wnone">None of your companies has a results date this week.</p>}
      <p className="fd-wsh">The whole market</p>
      {w.marketState === "loading" ? <WaitLine className="fd-wnone">Loading the results calendar…</WaitLine>
        : w.marketState === "failed" ? <p className="fd-wnone">The results calendar could not be loaded just now. This tries again by itself every 30 seconds.</p>
          : w.market.length ? <><CalList rows={market} today={today} />
            {w.market.length > MEETS_SHOWN && <button type="button" className="fd-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${w.marketN} ▾`}</button>}</>
            : <p className="fd-wnone">No board meetings on results are in the calendar for this week.</p>}
    </section>
  );
}

function Meets({ d, watch }: { d: WeekAnswer; watch: ReadonlySet<string> }) {
  const [all, setAll] = useState(false);
  const rows = all ? d.meets : d.meets.slice(0, MEETS_SHOWN);
  return (
    <section className="fd-wp" data-p="meet" aria-label="Analyst and investor meets">
      <Head icon="users" title="Analyst and investor meets" sub={meetsLine(d)} link={<Go to="/news">Filings</Go>} />
      {d.meets.length ? <>
        <ul className="fd-wl">
          {rows.map((m) => (
            <li key={m.symbol}><Link to={`/stocks/${encodeURIComponent(m.symbol)}#filings`}>
              <span className="fd-wn"><b>{codeLabel(m.symbol, m.company)}</b><small>{m.company ?? m.symbol}{watch.has(m.symbol) ? " · watchlist" : ""}</small></span>
              <em className="fd-when">{m.on ? `Meets ${dm(m.on)}` : `Filed ${dm(m.filed)}`}</em></Link></li>))}
        </ul>
        {d.meets.length > MEETS_SHOWN && <button type="button" className="fd-more" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${d.meets.length} ▾`}</button>}
      </> : <p className="fd-wnone">None of your companies filed an analyst or investor meet schedule in the last {d.meetDays} days of filings.</p>}
      {d.resched.length > 0 && <p className="fd-wfine">{reschedLine(d.resched)}</p>}
    </section>
  );
}

function Records({ d }: { d: WeekAnswer }) {
  const row = (r: WeekAnswer["records"][number], k: number) => (
    <li key={r.symbol + k}><Link to={`/stocks/${encodeURIComponent(r.symbol)}#filings`}>
      <span className="fd-wn"><b>{codeLabel(r.symbol, r.company)}</b><small>{whatWord(r.what)}</small></span>
      <em className="fd-when" title={r.on ? `Filed ${dm(r.filed)}` : "The filing does not give the date in its subject; open it for the date"}>{r.on ? dm(r.on) : `Filed ${dm(r.filed)}`}</em></Link></li>);
  return (
    <section className="fd-wp" data-p="rec" aria-label="Record dates, AGMs, bonus and splits">
      <Head icon="book" title="Record dates, AGMs, bonus and splits" sub={`Announced for the next ${d.ahead === 14 ? "two weeks" : `${d.ahead} days`}`} />
      {d.records.length ? <ul className="fd-wl">{d.records.map(row)}</ul> : <>
        <p className="fd-wnone">None announced for your companies yet. You will see dividend, bonus and split record dates here as soon as they are filed.</p>
        {d.recent.length > 0 && <><p className="fd-wsh">Most recent record dates</p><ul className="fd-wl">{d.recent.map(row)}</ul></>}
      </>}
    </section>
  );
}

/** A filings panel (meets, record dates) while the week's filings are on their way or could not be loaded: its heading and the reason. */
function Waiting({ p, icon, title, w }: { p: string; icon: "users" | "book"; title: string; w: WeekData }) {
  return (
    <section className="fd-wp" data-p={p} aria-label={title}>
      <Head icon={icon} title={title} sub="From your companies' exchange filings" />
      <p className="fd-wnone">{w.loading ? "Loading your week…" : "Your week's filings could not be loaded just now. This tries again by itself every 30 seconds."}</p>
    </section>
  );
}

/** The three panels; on a phone the switch shows one at a time. Task #616 rework: the Results panel reads the results calendar on its own, so a slow or
 *  failed filings answer (POST /api/me/week-ahead) only holds the two filings panels, each saying so; it no longer hides the results. */
export function WeekBody({ w, watch }: { w: WeekData; watch: ReadonlySet<string> }) {
  const [ph, setPh] = useState<WeekPanel>("res");
  const d = w.loading || w.failed ? undefined : w.d;
  return (
    <>
      <div className="fd-m-tabs fd-wsw" role="tablist" aria-label="Which part of the week">
        {WEEK_PANELS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={ph === k} onClick={() => setPh(k)}>{l}</button>)}
      </div>
      <div className="fd-wk" data-ph={ph}>
        <Results w={w} today={d?.today ?? istToday()} />
        {d ? <Meets d={d} watch={watch} /> : <Waiting p="meet" icon="users" title="Analyst and investor meets" w={w} />}
        {d ? <Records d={d} /> : <Waiting p="rec" icon="book" title="Record dates, AGMs, bonus and splits" w={w} />}
      </div>
      {d && !d.filedTo && <p className="fd-wfine">No exchange filings are held for the last 30 days, so the meets and record dates may be missing; the filings job may not have run.</p>}
    </>
  );
}
