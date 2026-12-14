// Results: one page in place of the Results calendar and Latest results (task #330, developer file 28, 23 Nov 2026), reworked by task #710 (the Results page pack
// of 13 Dec 2026): a 74 px header card with the quarter and one "Add to calendar" menu, a summary strip of five cells with one i each (a swipe row of tiles on a
// phone), a full-width tab box that sticks under the site header (Calendar · Companies · Industries), then the view. The view is in the address
// (?view=calendar|industries|companies) and remembered; the quarter applies to all three; each view loads its own data the first time it opens and keeps its
// state when the member switches away and back. /results/quarter redirects here. Figures are the server's. Never advice.
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { useDocTitle } from "../lib/title";
import { resultsDelayedNote, useJobsStatus } from "../lib/jobsStatus";
import { staleResultsNote, useResultsStatus } from "../lib/feed";
import { addDays, isRealDay, todayIST, useQuarterResults, type QResp } from "../lib/qresults";
import { useWatchlist } from "../lib/watchlist";
import { usePortfolio } from "../lib/portfolio";
import { useAuth } from "../lib/auth";
import { aheadRange, dueThisWeek, pickerDays, useResultsCalendar, type CalDayOut } from "../lib/resultsCalendar";
import { DashCardsProvider } from "../components/dashboard/DashCards";
import { ComingUp, DayResults, MonthCalendar, type CalDay } from "../components/results/pack/ResultsPack";
import { IndustriesView } from "../components/results/pack/IndustriesView";
import { Companies710 } from "../components/results/v710/Companies";
import { ResultsHead, Summary, TabBox, useHeaderHeight, type MineInfo, type ResView } from "../components/results/v710/Top";
import { TipProvider } from "../components/results/v710/Tip";
import { PHONE_Q, useMedia } from "../components/header/shared";
import "../styles/sectors.css";
import "../styles/sectors-pack.css";
import "../styles/industry-pack.css";
import "../styles/rotation-pack.css";
import "../styles/results-pack.css";
import "../styles/results-calendar.css";
import "../styles/merged-page.css";
import "../styles/results710.css";

const ymd = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const monthOf = (iso: string) => new Date(+iso.slice(0, 4), +iso.slice(5, 7) - 1, 1);
const n0 = (v: number) => v.toLocaleString("en-IN");
const DISCLAIMER = "Reported figures from company filings to NSE; verdicts compare each company with its industry this quarter. Not a recommendation to buy, sell or hold any security.";

export type { ResView };
const COMPANIES_NOTE = "Reported figures from company filings to NSE and BSE; each result compares a company with its NSE industry this quarter. Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice.";
export const RESULTS_VIEWS: { key: ResView; title: string; desc: string }[] = [
  { key: "calendar", title: "Calendar", desc: "Who declares when, day by day" },
  { key: "industries", title: "Industries", desc: "How each industry did this quarter" },
  { key: "companies", title: "Companies", desc: "Every company's results, newest first" },
];
const VIEW_KEY = "finlit-results-view";
const isView = (v: string | null | undefined): v is ResView => v === "calendar" || v === "industries" || v === "companies";
/** The view that opens (decided 23 Nov): the one in the address; otherwise the member's last view; on a first visit, Calendar. */
export function openView(param: string | null, saved: string | null): ResView {
  return isView(param) ? param : isView(saved) ? saved : "calendar";
}
const readSaved = () => { try { return localStorage.getItem(VIEW_KEY); } catch { return null; } };
const save = (v: ResView) => { try { localStorage.setItem(VIEW_KEY, v); } catch { /* private mode: the address still holds it */ } };

/** The calendar's own data (the summary strip needs part of it, the Calendar view the rest): your companies, the week ahead, the days of the quarter. */
function useCalendarData(kpi: QResp | undefined) {
  const { user } = useAuth();
  const wl = useWatchlist(), pf = usePortfolio();
  const watched = useMemo(() => [...new Set(wl.lists.flatMap((l) => l.symbols))], [wl]);
  const held = useMemo(() => [...new Set(pf.holdings.map((h) => h.symbol.toUpperCase()))], [pf.holdings]);
  const mine = useMemo(() => new Set([...watched, ...held]), [watched, held]);
  const today = todayIST();
  const q = kpi?.quarter;
  const pickFrom = q ? (q.from > addDays(today, -91) ? q.from : addDays(today, -91)) : addDays(today, -91);
  const quarterCal = useResultsCalendar(pickFrom, today);
  const picker = useMemo(() => pickerDays(quarterCal.data?.days ?? [], today), [quarterCal.data, today]);
  const tomorrow = addDays(today, 1), weekEnd = addDays(today, 7);
  const ahead = useResultsCalendar(...aheadRange(today));
  const weekQ = useQuarterResults({ from: tomorrow, to: weekEnd, status: "upcoming", sort: "marketCap", dir: "desc", limit: 100 });
  const mineList = useMemo(() => [...mine], [mine]);
  // task #710 (live bug C8): a signed-in member's companies are read on the server from the session (scope "mine"); a visitor's own watchlist goes in a POST body
  const mineCal = useResultsCalendar(q?.from ?? "", q?.to ?? "", user ? null : mineList, !!q && mineList.length > 0, user ? "mine" : "all");
  const sumOf = (lo: string, hi: string) => (mineCal.data?.days ?? []).filter((d) => d.date >= lo && d.date <= hi).reduce((a, d) => a + d.n, 0);
  const mineInQuarter = sumOf("0000-01-01", "9999-12-31"), mineReported = sumOf("0000-01-01", today), dueMine = sumOf(tomorrow, weekEnd);
  const followed = watched.filter((s) => !held.includes(s)).length;
  const mineState = mineCal.isError ? "error" as const : mineList.length > 0 && !mineCal.data ? "loading" as const : "ready" as const;
  const mineInfo: MineInfo = useMemo(() => ({ held: held.length, followed, reported: mineReported, inQuarter: mineInQuarter, dueWeek: dueMine, signedIn: !!user, state: mineState }),
    [held.length, followed, mineReported, mineInQuarter, dueMine, user, mineState]);
  const dueWeek = dueThisWeek(ahead.data?.days ?? [], today).week;   // task #542 (M21): the same count as Market events & index
  return { mineInfo, ahead: ahead.data?.days as CalDayOut[] | undefined, watched, held, mine, today, picker, weekQ, dueMine, followed, dueWeek };
}
type CalData = ReturnType<typeof useCalendarData>;

/** The Calendar view: the month, the day's list and Coming up this week (the Results calendar's own blocks, unchanged). On a past quarter it opens on that
 *  quarter's busiest month. */
function CalendarView({ c, kpi }: { c: CalData; kpi: QResp | undefined }) {
  const { today, watched, held, mine, picker, weekQ, dueMine, followed } = c;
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
  useEffect(() => { if (!picked && pastQuarter && busiest) setMonth(monthOf(busiest + "-01")); }, [q?.key, busiest]); // eslint-disable-line react-hooks/exhaustive-deps
  const winFrom = ymd(new Date(month.getFullYear(), month.getMonth(), 1)), winTo = ymd(new Date(month.getFullYear(), month.getMonth() + 1, 0));
  const monthQ = useResultsCalendar(winFrom, winTo, onlyMine ? watched : null);
  const days = useMemo(() => new Map<string, CalDay>((monthQ.data?.days ?? []).map((d) => [d.date, { date: d.date, n: d.n, names: d.names }])), [monthQ.data]);
  const lastDeclared = picker[0]?.date ?? null;
  const day = picked ?? lastDeclared;
  const setDay = (d: string) => {
    const next = new URLSearchParams(params); next.set("day", d); setParams(next, { replace: true });
    setMonth(monthOf(d));
  };
  useEffect(() => { if (picked) setMonth((m) => (ymd(m).slice(0, 7) === picked.slice(0, 7) ? m : monthOf(picked))); }, [picked]);
  const dayQ = useQuarterResults({ date: day ?? undefined, sort: "marketCap", dir: "desc", limit: 100 });
  const weekDays = useMemo(() => (weekQ.data?.days ?? []).map((d) => ({ date: d.date, n: d.n })), [weekQ.data]);
  return <>
    {monthQ.isError && <p className="formerr">The calendar could not be loaded. Please try again shortly.</p>}
    <MonthCalendar month={month} setMonth={setMonth} days={days} today={today} pick={day} onPick={setDay} onlyMine={onlyMine} setOnlyMine={setOnlyMine} mineCount={watched.length} />
    {day && <DayResults day={day} resp={dayQ.data} week={weekDays} locked={!!dayQ.data?.locked} mine={mine} picker={picker} today={today} onDay={setDay} />}
    <ComingUp resp={weekQ.data} inds={kpi?.industries ?? []} dueMine={dueMine} followed={{ held: held.length, watched: followed }} mine={mine} locked={!!kpi?.locked} />
    <p className="sp-disclaimer">{DISCLAIMER}</p>
  </>;
}

export function ResultsPage() {
  useDocTitle("Results calendar and latest quarterly results", "Who has reported, how good the results were against similar companies, who reports next, and every company's results for the quarter.");
  const { user } = useAuth();
  const [sp, setSp] = useSearchParams();
  const phone = useMedia(PHONE_Q);
  useHeaderHeight();
  const view = openView(sp.get("view"), readSaved());
  const [seen, setSeen] = useState<Set<ResView>>(() => new Set([view]));
  useEffect(() => { save(view); setSeen((s) => (s.has(view) ? s : new Set([...s, view]))); }, [view]);
  const setView = (v: ResView) => { if (v === view) return; const n = new URLSearchParams(sp); n.set("view", v); setSp(n); };   // a new history entry: the back button returns to the last view
  const quarter = sp.get("quarter") || undefined;
  const kpiQ = useQuarterResults({ quarter, limit: 1 });
  const kpi = kpiQ.data;
  const c = useCalendarData(kpi);
  const pickQuarter = (key: string) => { const n = new URLSearchParams(sp); n.set("quarter", key); for (const k of ["date", "from", "to", "day", "off", "open"]) n.delete(k); setSp(n); };
  const onMine = () => { const n = new URLSearchParams(sp); n.set("view", "companies"); n.set("scope", "watchlist"); n.delete("index"); setSp(n); };
  const st = useResultsStatus(), staleNote = staleResultsNote(st.data), delayedNote = resultsDelayedNote(useJobsStatus().data);
  const counts: Record<ResView, string | null> = {
    calendar: `${n0(c.dueWeek)} due this week`,
    industries: kpi?.industries ? n0(kpi.industries.length) : null,
    companies: kpi?.totals ? n0(kpi.totals.companies) : null,
  };
  return (
    <DashCardsProvider userId={user?.id ?? null}>
    <TipProvider>
    <div className={"wrap sx sp rs rsc rs-one r7 r7-page" + (phone ? " is-phone" : "")} data-testid="results-calendar">
      <ResultsHead kpi={kpi} onQuarter={pickQuarter} phone={phone} />
      {staleNote && <div className="rc-stale" role="status">{staleNote}</div>}
      {delayedNote && !staleNote && <div className="rc-stale" role="status" data-testid="results-delayed">{delayedNote}</div>}
      {kpiQ.isError && <p className="formerr">The quarter's figures could not be loaded. Please try again shortly.</p>}
      {!kpi?.quarter ? <div className="r7-skel sm" role="status" aria-label="Loading the quarter's figures" />
        : <Summary kpi={kpi} today={c.today} ahead={c.ahead} dueWeek={c.dueWeek} mine={c.mineInfo} phone={phone} onMine={onMine} />}
      <TabBox view={view} counts={counts} onView={setView} />
      {RESULTS_VIEWS.map((v) => seen.has(v.key) && (
        <div key={v.key} id={`r7-pane-${v.key}`} role="tabpanel" aria-labelledby={`r7-tab-${v.key}`} className="r7-pane mg-pane" hidden={view !== v.key}>
          {v.key === "calendar" && <CalendarView c={c} kpi={kpi} />}
          {v.key === "industries" && <><IndustriesView inds={kpi?.industries ?? []} /><p className="sp-disclaimer">{DISCLAIMER}</p></>}
          {v.key === "companies" && <><Companies710 phone={phone} /><p className="sp-disclaimer">{COMPANIES_NOTE}</p></>}
        </div>))}
    </div>
    </TipProvider>
    </DashCardsProvider>
  );
}
