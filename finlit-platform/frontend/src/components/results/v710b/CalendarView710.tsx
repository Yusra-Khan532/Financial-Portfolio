// Task #710 part B (Results page rework, pack of 13 Dec 2026, 01 §12, §13; 04 §6): the Calendar view. The month title with its i; Only my watchlist,
// ← Today →; a Monday-first month grid of 74 px days (date, count line, up to two names, "+N more") coloured by state: green results out, amber meeting held
// but figures not out, blue meeting ahead, today outlined blue, the selected day outlined black; the key; and ONLY the selected day's companies under it
// (B8: no list of every day since 1 Oct). On a phone: a compact grid with count badges in the same colours, the key and the day's cards.
// "Only my watchlist" never puts the member's companies in an address (C8): a signed-in member's watchlist is read on the server (scope=watchlist); a
// visitor's own list goes in a POST body. Moved here from pages/Results.tsx with the same props. Figures are the server's. Describes; never advice.
import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useAuth } from "../../../lib/auth";
import { addDays, isRealDay, useQuarterResults, type QResp, type QRow } from "../../../lib/qresults";
import { useResultsCalendar, useResultsCalendarMine, type CalDayOut } from "../../../lib/resultsCalendar";
import { I7, TipScope, useNarrow } from "./Tip710";
import { TIPS } from "./texts710b";
import { coFull, coSub, coTitle, dShort, dayCounts, dayLine, dayListTitle, dayState, dayTitle, dueNextLine, initials, monthCells, monthTitle, money, pct, tone } from "./logic710b";
import { dayName, metLine } from "../v710/format";
import { RetryButton, Waiting } from "../../LoadState";
import "../../../styles/results710b.css";

const DISCLAIMER = "Reported figures from company filings to NSE; verdicts compare each company with its industry this quarter. Not a recommendation. Information only, not investment advice.";
/** The parts of the page's calendar data this view reads (pages/Results.tsx useCalendarData). */
export type CalViewData = {
  today: string; watched: string[]; mine: Set<string>; picker: { date: string; label: string }[];
  tiles: { ahead?: CalDayOut[] | undefined };
};
const ymd = (y: number, m0: number, d: number) => `${y}-${String(m0 + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
const monthOf = (iso: string) => iso.slice(0, 7);
const shiftMonth = (ym: string, k: number) => { const d = new Date(Date.UTC(+ym.slice(0, 4), +ym.slice(5, 7) - 1 + k, 1)); return ymd(d.getUTCFullYear(), d.getUTCMonth(), 1).slice(0, 7); };
const VCLS: Record<string, string> = { Strong: "v-strong", Good: "v-good", "In line": "v-inline", Weak: "v-weak", Poor: "v-poor", Loss: "v-loss" };
const TINTS = ["#E7EFE9", "#EFE8D7", "#E6EDF2", "#F2E7E1", "#ECE8F1", "#E9EEE3"];
const tint = (s: string) => TINTS[[...s].reduce((a, c) => a + c.charCodeAt(0), 0) % TINTS.length];
type DRow = QRow & { verdict?: string | null; notJudgedWhy?: string | null };
const NJ_WHY: Record<string, string> = { no_year_ago: "No year-ago figures", no_year_ago_profit: "No year-ago profit" };

function Result({ r }: { r: DRow }) {
  if (r.verdict) return <span className={"b7-pill " + (VCLS[r.verdict] ?? "v-none")}>{r.verdict}</span>;
  const why = r.notJudgedWhy ? NJ_WHY[r.notJudgedWhy] ?? r.notJudgedWhy : null;
  return <span className="b7-nj"><span className="b7-pill v-none">Not judged</span>{why && <small>{why}</small>}</span>;
}

/** One company of the selected day (01 §12): figures in → Revenue, Net profit, the result and "Open the report →"; not out yet → the board meeting line. */
function DayRow({ r, locked, phone }: { r: DRow; locked: boolean; phone: boolean }) {
  const name = coTitle(r), out = r.status === "declared" && r.hasNumbers;
  const met = metLine(r);   // send-back point 7: "Board met 14 Dec · figures not filed yet" once the meeting date has passed
  const meet = r.status === "due" ? `Board meeting ${dShort(r.date)} · results due` : met ?? `Board meeting ${dShort(r.date)} · figures not out yet`;
  const logo = <span className="b7-lg" style={{ background: tint(name) }} aria-hidden="true">{initials(name)}</span>;
  const text = <div className="b7-co-t"><div className="b7-l1"><span className="b7-nm" title={coFull(r)}>{name}</span>{r.cap && <span className="b7-sz">{r.cap}</span>}</div><div className="b7-l2" title={coSub(r)}>{coSub(r)}</div></div>;
  const co = <div className="b7-co">{logo}{text}</div>;
  if (phone) return <article className="b7-card"><div className="b7-pc-top st">{logo}{text}
    <span className="b7-pc-r">{!out ? <span className="b7-nofig">{r.status === "due" ? "Results due" : met ? "Not filed yet" : "Figures not out yet"}</span> : locked || r.locked ? <span className="b7-paid">Paid plans</span> : <Result r={r} />}</span></div>
    {out && !(locked || r.locked) && <div className="b7-pc-kv two"><div className="k-rev"><span>Revenue ₹ Cr</span><b>{money(r.revenue)}</b><i className={tone(r.revenueYoY)}>{pct(r.revenueYoY)}</i></div>
      <div className="k-np"><span>Net profit ₹ Cr</span><b>{money(r.netProfit)}</b><i className={r.loss ? "dn" : tone(r.profitYoY)}>{r.loss && r.profitYoY == null ? "Loss" : pct(r.profitYoY)}</i></div></div>}
    {!out && <p className="b7-kmeet">{meet}</p>}
    <Link className="b7-go" to={`/stocks/${encodeURIComponent(r.symbol)}${out ? "#quarter" : ""}`}>{out ? "Open the report →" : "Open the company →"}</Link>
  </article>;
  return <div className="b7-kr">{co}
    {!out ? <span className="b7-kmeet">{meet}</span> : locked || r.locked ? <span className="b7-kmeet b7-lock">Each company's figures and verdict are part of every paid plan.</span> : <>
      <div className="b7-kv"><span>Revenue</span><b>{money(r.revenue)}</b><b className={tone(r.revenueYoY)}>{pct(r.revenueYoY)}</b></div>
      <div className="b7-kv"><span>Net profit</span><b>{money(r.netProfit)}</b><b className={r.loss ? "dn" : tone(r.profitYoY)}>{r.loss && r.profitYoY == null ? "Loss" : pct(r.profitYoY)}</b></div>
      <Result r={r} /></>}
    <Link className="b7-go" to={`/stocks/${encodeURIComponent(r.symbol)}${out ? "#quarter" : ""}`}>{out ? "Open the report →" : "Open the company →"}</Link>
  </div>;
}

function Body({ c, kpi }: { c: CalViewData; kpi: QResp | undefined }) {
  const { today, watched, picker } = c;
  const { user } = useAuth();
  const phone = useNarrow();
  const [params, setParams] = useSearchParams();
  const linked = params.get("day");
  const picked = linked && isRealDay(linked) ? linked : null;
  const [onlyMine, setOnlyMine] = useState(false);
  const q = kpi?.quarter;
  const pastQuarter = !!q && q.to < today;
  const busiest = useMemo(() => {
    const m = new Map<string, number>();
    for (const d of kpi?.days ?? []) m.set(d.date.slice(0, 7), (m.get(d.date.slice(0, 7)) ?? 0) + d.n);
    return [...m.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
  }, [kpi?.days]);
  const [month, setMonth] = useState(() => monthOf(picked ?? today));
  useEffect(() => { if (!picked && pastQuarter && busiest) setMonth(busiest); }, [q?.key, busiest]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (picked) setMonth(monthOf(picked)); }, [picked]);
  const y = +month.slice(0, 4), m0 = +month.slice(5, 7) - 1;
  const from = ymd(y, m0, 1), to = ymd(y, m0, new Date(Date.UTC(y, m0 + 1, 0)).getUTCDate());
  // C8: never the member's companies in an address
  const all = useResultsCalendar(from, to, null, !onlyMine);
  const mineQ = useResultsCalendarMine(from, to, user ? { scope: "watchlist" } : { symbols: watched }, onlyMine);
  const monthQ = onlyMine ? mineQ : all;
  const days = useMemo(() => new Map((monthQ.data?.days ?? []).map((d) => [d.date, d])), [monthQ.data]);
  const day = picked ?? picker[0]?.date ?? today;
  const setDay = (d: string) => { const n = new URLSearchParams(params); n.set("day", d); setParams(n, { replace: true }); setMonth(monthOf(d)); };
  const goToday = () => setDay(today);
  // Task #660 (W3): a day to come has no results to look up, so the server refused it ("future_date") and the page showed an error that Retry could not
  // mend. For such a day the board meetings are asked for: "upcoming", the same companies the calendar counts as due.
  const dayQ = useQuarterResults({ date: day, ...(day > today ? { status: "upcoming" } : {}), sort: "marketCap", dir: "desc", limit: 100 });
  const watchedSet = useMemo(() => new Set(watched.map((s) => s.toUpperCase())), [watched]);
  const rows = ((dayQ.data?.rows ?? []) as DRow[]).filter((r) => !onlyMine || watchedSet.has(r.symbol.toUpperCase()));
  const total = onlyMine ? rows.length : dayQ.data?.total ?? rows.length;
  // the day's counts: from its rows when the list is whole, else from the calendar's day
  const fromRows = { n: rows.length, declared: rows.filter((r) => r.status === "declared").length, awaiting: rows.filter((r) => r.status === "awaiting").length, due: rows.filter((r) => r.status === "due").length };
  const counts = dayQ.data && rows.length >= total ? fromRows : dayCounts(days.get(day));
  const locked = !!dayQ.data?.locked;
  const dueLine = dueNextLine(c.tiles.ahead, today, addDays);
  const cells = monthCells(y, m0);
  const sw = <button type="button" className={"b7-sw" + (onlyMine ? " on" : "")} role="switch" aria-checked={onlyMine} onClick={() => setOnlyMine(!onlyMine)} disabled={!watched.length && !user}
    title={!watched.length && !user ? "Add companies to a watchlist first" : undefined}><span className="b7-knob" aria-hidden="true" />Only my watchlist</button>;
  const nav = <div className="b7-kc-n"><button type="button" className="b7-pg" aria-label="Previous month" onClick={() => setMonth(shiftMonth(month, -1))}>←</button>
    <button type="button" className="b7-pg" onClick={goToday}>Today</button><button type="button" className="b7-pg" aria-label="Next month" onClick={() => setMonth(shiftMonth(month, 1))}>→</button></div>;
  const title = monthTitle(from);
  const list = <section className={phone ? "b7-pdl" : "b7-kd"} aria-label="Selected day">
    <div className="b7-kd-h"><h3>{!dayQ.data && !monthQ.data ? `${dayTitle(day)} · –` : dayListTitle(day, counts)}</h3>{dueLine && <span className="b7-mut">{dueLine}</span>}</div>
    {dayQ.isError ? <p className="b7-mut" role="alert">The day's companies could not be loaded. <RetryButton retry={() => dayQ.refetch()} /></p>
      : !dayQ.data ? <Waiting className="b7-mut" retry={() => dayQ.refetch()}>Loading…</Waiting>
      : !rows.length ? <p className="b7-mut b7-empty">{onlyMine ? "None of your watchlist companies on this day." : day > today ? "No board meeting on results is announced for this day yet." : "No results on this day. Pick a day with a coloured mark."}</p>
      : <>{rows.map((r) => <DayRow key={r.symbol} r={r} locked={locked} phone={phone} />)}
        {total > rows.length && <p className="b7-mut b7-more">The {rows.length} largest by market value are listed; {total.toLocaleString("en-IN")} companies are on this day.</p>}</>}
  </section>;
  return <>
    {monthQ.isError && <p className="formerr" role="alert">The calendar could not be loaded. <RetryButton retry={() => monthQ.refetch()} /></p>}
    {phone ? <section className="b7-pk" aria-label="Results calendar">
      <div className="b7-pk-h"><h2 className="b7-serif">{title} <I7 id="cal" tip={TIPS.cal} label="About the results calendar" /></h2>{nav}</div>
      <div className="b7-pk-o">{sw}</div>
      <div className="b7-pkg">{["M", "T", "W", "T", "F", "S", "S"].map((w, k) => <div key={k} className="b7-wd">{w}</div>)}
        {cells.map((d, k) => { if (!d) return <div key={"o" + k} className="b7-pcal off" />; const cn = dayCounts(days.get(d)), st = dayState(cn), line = dayLine(cn);
          return <button key={d} type="button" className={"b7-pcal" + (st ? " " + st : "") + (d === today ? " today" : "") + (d === day ? " sel" : "")} aria-pressed={d === day}
            aria-label={`${+d.slice(8)} ${title.split(" ")[0]}${line ? ", " + line : ""}`} onClick={() => setDay(d)}><span>{+d.slice(8)}</span>{cn.n > 0 && <i>{cn.n.toLocaleString("en-IN")}</i>}</button>; })}
      </div>
      <p className="b7-key"><span><i className="b7-sw2 k-done" aria-hidden="true" />Declared</span><span><i className="b7-sw2 k-await" aria-hidden="true" />Awaited</span><span><i className="b7-sw2 k-due" aria-hidden="true" />Due</span><span><i className="b7-sw2 k-today" aria-hidden="true" />Today</span></p>
    </section> : <section className="b7-kc" aria-label="Results calendar">
      <div className="b7-kc-h"><h2 className="b7-serif">{title} <I7 id="cal" tip={TIPS.cal} label="About the results calendar" /></h2><div className="b7-kc-r">{sw}{nav}</div></div>
      <div className="b7-kg" role="group" aria-label={title}>{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((w) => <div key={w} className="b7-wd">{w}</div>)}
        {cells.map((d, k) => { if (!d) return <div key={"o" + k} className="b7-cal off" />; const dd = days.get(d), cn = dayCounts(dd), st = dayState(cn), line = dayLine(cn), names = dd?.names ?? [];
          return <button key={d} type="button" className={"b7-cal" + (st ? " " + st : "") + (d === today ? " today" : "") + (d === day ? " sel" : "")} aria-pressed={d === day}
            aria-label={`${+d.slice(8)} ${title.split(" ")[0]}${line ? ", " + line : ""}`} onClick={() => setDay(d)}>
            <span className="b7-cn">{+d.slice(8)}</span>{line && <span className="b7-cc">{line}</span>}
            {names.slice(0, 2).map((x) => <span key={x} className="b7-cnm" title={x}>{dayName(x)}</span>)}{cn.n > 2 && <span className="b7-cm">+{(cn.n - 2).toLocaleString("en-IN")} more</span>}</button>; })}
      </div>
      <p className="b7-key"><span><i className="b7-sw2 k-done" aria-hidden="true" />Declared: results out</span><span><i className="b7-sw2 k-await" aria-hidden="true" />Meeting held, figures awaited</span>
        <span><i className="b7-sw2 k-due" aria-hidden="true" />Due: board meeting ahead</span><span><i className="b7-sw2 k-today" aria-hidden="true" />Today</span><span><i className="b7-sw2 k-sel" aria-hidden="true" />Selected day</span></p>
    </section>}
    {list}
    <p className="sp-disclaimer">{DISCLAIMER}</p>
  </>;
}

/** The Calendar view (same props as the one it replaces in pages/Results.tsx). */
export function CalendarView({ c, kpi }: { c: CalViewData; kpi: QResp | undefined }) {
  return <div className="r7b r7b-cal"><TipScope><Body c={c} kpi={kpi} /></TipScope></div>;
}
