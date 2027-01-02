// Task #710 (pack 01 §1-§3): the top of the Results page. The header card (title, three links, the line with the quarter's end, the update time and the unit, the
// Quarter drop-down and one gold "Add to calendar" menu), the summary strip (five cells in one box, one i each; a swipe row of tiles on a phone) and the tab box
// (Calendar · Companies · Industries, sticky under the site header). Every figure is the server's (GET /api/results/quarter, /api/results/calendar,
// /api/me/calendar). Describes; never advice.
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../../../lib/api";
import { useAuthMaybe } from "../../../lib/auth";
import { useUI } from "../../../lib/ui";
import { addDays, useQuarterResults, type QResp } from "../../../lib/qresults";
import { months } from "../../../lib/quarterTiles";
import { mondayOf, yoursTile, type CalDayOut, type DatesState } from "../../../lib/resultsCalendar";
import type { CalFeed } from "../../CalendarSync";
import { RetryButton, Waiting } from "../../LoadState";
import { dayName, count, dShort, inGroup, pct, updatedText, weekLabel } from "./format";
import { I, Menu, useTips } from "./Tip";
import { beatTip, decTip, dueTip, mineTip, proTip, quarterMonth, revTip, type NextDue, type PrevFig, type SizeFigs, type Tip } from "./tips";

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "30 Sep 2026" */
export const endText = (iso: string) => `${Number(iso.slice(8, 10))} ${MON[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
/** "Q2 FY27 (Jul–Sep 2026)" */
export const quarterOption = (q: { fiscal: string; label: string }) => `${q.fiscal} (${months(q.label)})`;
/** The header card's line: "Who reports when, … for the quarter ended 30 Sep 2026 · Updated 13 Dec, 10:40 am · ₹ crore". */
export function headLine(q: { periodEnd: string } | null | undefined, updatedAt?: string | null): string {
  const up = updatedText(updatedAt);
  return `Who reports when, how each industry did, and every company’s results for the quarter${q ? ` ended ${endText(q.periodEnd)}` : ""}${up ? ` · Updated ${up}` : ""} · ₹ crore`;
}
/** The phone's shorter line. */
export const phoneLine = (q: { label: string } | null | undefined) => `Who reports when, how each industry did and every company’s ${q ? months(q.label) + " " : ""}results.`;

const CalIcon = () => <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /></svg>;

/** One gold "Add to calendar ▾" (pack d11): Google Calendar · Apple or Outlook (.ics file) · Copy the calendar link, from the member's own calendar feed
 *  (GET /api/me/calendar, components/CalendarSync.tsx). A visitor is asked to sign in first. */
export function AddToCalendar({ compact }: { compact?: boolean }) {
  const auth = useAuthMaybe();
  const signedIn = !!auth?.user;
  const loc = useLocation();
  const { toast } = useUI();
  const q = useQuery<CalFeed>({ queryKey: ["me", "calendar"], queryFn: () => apiGet("/api/me/calendar"), staleTime: 10 * 60_000, retry: 1, enabled: signedIn });
  const d = q.data;
  const login = `/login?next=${encodeURIComponent(loc.pathname + loc.search)}`;
  const copy = async (close: () => void) => {
    close();
    if (!d) return;
    try { await navigator.clipboard.writeText(d.url); toast("Calendar link copied. Paste it into any calendar app that adds a calendar by URL."); }
    catch { toast(`Copy did not work here. Your calendar link: ${d.url}`); }
  };
  return <Menu id="cal-menu" button={({ open, toggle }) => (
    <button className={"r7-gold" + (compact ? " compact" : "")} type="button" aria-haspopup="menu" aria-expanded={open} onClick={toggle} aria-label={compact ? "Add to calendar" : undefined}>
      <CalIcon />{compact ? <span aria-hidden="true">▾</span> : "Add to calendar ▾"}</button>)}>
    {(close) => !signedIn ? <>
      <Link role="menuitem" to={login} onClick={close}>Google Calendar</Link>
      <Link role="menuitem" to={login} onClick={close}>Apple or Outlook (.ics file)</Link>
      <Link role="menuitem" to={login} onClick={close}>Copy the calendar link</Link>
      <p className="r7-menu-n">Sign in to add results and IPO dates to your calendar.</p>
    </> : !d ? <p className="r7-menu-n">{q.isError ? <>Your calendar link is not available just now. <RetryButton retry={() => q.refetch()} /></> : <Waiting as="span" retry={() => q.refetch()}>Preparing your calendar link…</Waiting>}</p> : <>
      <a role="menuitem" href={d.google} target="_blank" rel="noopener noreferrer" onClick={close} title={d.email ? `Opens Google Calendar as ${d.email}` : undefined}>Google Calendar</a>
      <a role="menuitem" href={d.webcal} onClick={close}>Apple or Outlook (.ics file)</a>
      <button role="menuitem" type="button" onClick={() => copy(close)}>Copy the calendar link</button>
    </>}
  </Menu>;
}

/** Pack 01 §1: the header card (74 px). On a phone: title and short quarter, the shorter line, the update on its own line, the links on one row. */
export function ResultsHead({ kpi, onQuarter, phone, failed = false }: { kpi: QResp | undefined; onQuarter: (key: string) => void; phone: boolean; /** the quarter could not be read: "–", not "Loading…" */ failed?: boolean }) {
  const q = kpi?.quarter, qs = kpi?.quarters ?? [];
  const title = `Results${q ? ` · ${q.fiscal}` : ""}`;
  const sel = <select className="r7-qs" aria-label="Quarter" value={q?.key ?? ""} onChange={(e) => onQuarter(e.target.value)} disabled={!qs.length}>
    {!qs.length && <option value="">{failed ? "–" : "Loading…"}</option>}
    {qs.map((x) => <option key={x.key} value={x.key}>{phone ? x.fiscal : quarterOption(x)}</option>)}</select>;
  if (phone) return (
    <section className="r7-hd is-phone" aria-label="Results">
      <div className="r7-hd-t"><h1 className="ui-title r7-h1">{title}</h1><div className="r7-hd-r">{sel}</div></div>
      <p className="r7-hd-d">{phoneLine(q)}</p>
    </section>);
  return (
    <section className="r7-hd" aria-label="Results">
      <div className="r7-hd-l">
        <div className="r7-hd-t"><h1 className="ui-title r7-h1">{title}</h1>
          <nav className="r7-links" aria-label="Related pages"><Link to="/news">News &amp; filings →</Link><Link to="/documents">Annual reports &amp; presentations →</Link><Link to="/ipo">IPO →</Link></nav></div>
        <p className="r7-hd-d">{headLine(q, kpi?.updatedAt)}</p>
      </div>
      <div className="r7-hd-r"><label className="r7-qsel"><span>Quarter</span>{sel}</label><AddToCalendar /></div>
    </section>);
}

/** Task #660 (F1): what stood in the phone's header card above the first result now closes the page: when the figures were read, the pages beside it, the calendar. */
export function ResultsFoot({ kpi }: { kpi: QResp | undefined }) {
  const up = updatedText(kpi?.updatedAt);
  return (
    <section className="r7-hd is-phone" aria-label="About these results">
      <p className="r7-hd-u">{up ? `Updated ${up} · ` : ""}₹ crore</p>
      <div className="r7-hd-lr"><nav className="r7-links" aria-label="Related pages"><Link to="/news">News &amp; filings →</Link><Link to="/documents">Reports →</Link><Link to="/ipo">IPO →</Link></nav>
        <AddToCalendar compact /></div>
    </section>);
}

/** The member's companies this quarter (from the calendar; the page reads it with scope "mine", so no list goes into an address). */
export type MineInfo = { held: number; followed: number; reported: number; inQuarter: number; dueWeek: number; state: DatesState; signedIn: boolean };

/** The weeks of the Declared i: this week (Monday to Sunday), the two before it and everything earlier, counting the days up to today. */
export function declaredWeeks(days: { date: string; n: number }[], today: string): { label: string; n: number }[] {
  const past = days.filter((d) => d.date <= today);
  const w0 = mondayOf(today), starts = [w0, addDays(w0, -7), addDays(w0, -14)];
  const sum = (lo: string, hi: string) => past.filter((d) => d.date >= lo && d.date <= hi).reduce((a, d) => a + d.n, 0);
  return [...starts.map((s) => ({ label: weekLabel(s, addDays(s, 6)), n: sum(s, addDays(s, 6)) })), { label: `Before ${dShort(starts[2])}`, n: past.filter((d) => d.date < starts[2]).reduce((a, d) => a + d.n, 0) }];
}
/** The next day with a board meeting ahead, and its biggest company. */
export function nextDue(ahead: CalDayOut[] | undefined, today: string): NextDue {
  const d = (ahead ?? []).filter((x) => x.due && x.date > today && x.n > 0).sort((a, b) => a.date.localeCompare(b.date))[0];
  return d ? { date: d.date, name: d.names[0] ? dayName(d.names[0]) : `${count(d.n)} ${d.n === 1 ? "company" : "companies"}` } : null;
}

const SIZES = ["Large", "Mid", "Small", "Micro"] as const;
/** Each size's figure and the quarter before, read only while that i is open (four small calls and one for the quarter before). */
function useSizeFigs(kpi: QResp, pick: (s: QResp["totals"]) => number | null | undefined): { sizes: SizeFigs | null; prev: PrevFig } {
  const key = kpi.quarter?.key;
  const a = useQuarterResults({ quarter: key, cap: "Large", limit: 1 }), b = useQuarterResults({ quarter: key, cap: "Mid", limit: 1 });
  const c = useQuarterResults({ quarter: key, cap: "Small", limit: 1 }), d = useQuarterResults({ quarter: key, cap: "Micro", limit: 1 });
  const qs = kpi.quarters ?? [], at = qs.findIndex((x) => x.key === key), pq = at >= 0 ? qs[at + 1] : undefined;
  const p = useQuarterResults({ quarter: pq?.key, limit: 1 }, !!pq);
  const all = [a, b, c, d];
  const sizes = all.every((x) => x.data) ? SIZES.map((name, i) => ({ name, v: pick(all[i].data!.summary) ?? null })) : null;
  const prev: PrevFig = pq && p.data ? { fiscal: pq.fiscal, v: pick(p.data.totals) ?? null, loaded: p.data.totals.withNumbers, now: kpi.totals.withNumbers } : null;
  return { sizes, prev };
}
const TipView = ({ tip, onClose }: { tip: Tip; onClose: () => void }) => <>
  <div className="r7-tip-h"><b>{tip.t}</b><button className="r7-x" type="button" aria-label="Close" onClick={onClose}>×</button></div>
  <p>{tip.b}</p>
  {tip.rows && tip.rows.length > 0 && <div className="r7-tip-g">{tip.rows.map(([x, y], i) => <div key={i} className="r7-tip-r"><span>{x}</span><b>{y}</b></div>)}</div>}
  {tip.foot && <p className="r7-tip-f">{tip.foot}</p>}
</>;

type StripProps = { kpi: QResp; today: string; ahead: CalDayOut[] | undefined; dueWeek: number | null; mine: MineInfo; phone: boolean; onMine: () => void };

/** Pack 01 §2: one box, five equal cells (a swipe row of tiles on a phone; a tile opens its i as a bottom sheet). */
export function Summary({ kpi, today, ahead, dueWeek, mine, phone, onMine }: StripProps) {
  const { upgrade } = useUI();
  const t = kpi.totals, locked = !!kpi.locked;
  const share = t.companies ? Math.round((t.declared / t.companies) * 100) : 0;
  const next = nextDue(ahead, today);
  const weekDays = useMemo(() => (ahead ?? []).filter((d) => d.due && d.date > today && d.date <= addDays(today, 7)).sort((a, b) => a.date.localeCompare(b.date)), [ahead, today]);
  const month = kpi.quarter ? quarterMonth(kpi.quarter.periodEnd) : "";
  const yt = yoursTile(mine.held, mine.followed, mine.reported, mine.inQuarter, mine.dueWeek, mine.state);
  const who = [mine.held ? `${inGroup(mine.held)}${phone ? " hold" : " you hold"}` : "", mine.followed ? `${inGroup(mine.followed)}${phone ? " follow" : " you follow"}` : ""].filter(Boolean).join(" · ");
  const beat = (t as { beatShare?: number | null }).beatShare ?? null;
  const verdicts = (t as { verdicts?: Record<string, number> | null }).verdicts;
  const bodies = useMemo(() => {
    const DecBody = ({ onClose }: { onClose: () => void }) => <TipView onClose={onClose} tip={decTip({ awaiting: t.awaiting, dueWeek, firstWeekDay: weekDays[0]?.date ?? null, next,
    caps: (kpi.facets.caps ?? []).filter((c) => c.name !== "Not classified" || c.n > 0), weeks: declaredWeeks(kpi.days ?? [], today) })} />;
    const MineBody = ({ onClose }: { onClose: () => void }) => <TipView onClose={onClose} tip={mineTip({ ...mine, month })} />;
    const RevBody = ({ onClose }: { onClose: () => void }) => { const f = useSizeFigs(kpi, (s) => s.medianRevenueYoY); return <TipView onClose={onClose} tip={revTip(t.nRevenue, f.sizes, f.prev)} />; };
    const ProBody = ({ onClose }: { onClose: () => void }) => { const f = useSizeFigs(kpi, (s) => s.medianProfitYoY); return <TipView onClose={onClose} tip={proTip(t.nProfit, f.sizes, f.prev)} />; };
    const BeatBody = ({ onClose }: { onClose: () => void }) => { const f = useSizeFigs(kpi, (s) => (s as { beatShare?: number | null }).beatShare); return <TipView onClose={onClose} tip={beatTip(f.sizes, f.prev, verdicts)} />; };
    return { DecBody, MineBody, RevBody, ProBody, BeatBody };
  }, [kpi, mine, dueWeek, ahead, today]);   // eslint-disable-line react-hooks/exhaustive-deps
  const { DecBody, MineBody, RevBody, ProBody, BeatBody } = bodies;
  const lockSub = <button type="button" className="r7-lnk sm" onClick={() => upgrade("silver", "The quarter's typical growth and the industry comparison are part of every paid plan.")}>Part of every paid plan →</button>;
  const tone = (v: number | null | undefined) => (v == null ? "mut" : v > 0 ? "up" : v < 0 ? "dn" : "");
  const cells: { id: string; k: string; v: ReactNode; vc: string; unit: string; sub: ReactNode; Body: (p: { onClose: () => void }) => ReactNode; bar?: number }[] = [
    { id: "dec", k: "Declared so far", v: count(t.declared), vc: "up", unit: `of ${count(t.companies)}`, bar: share,
      sub: `${share}% · ${dueWeek == null ? `– due ${phone ? "soon" : "in 7 days"}` : dueWeek ? `${count(dueWeek)} due ${phone ? "soon" : "in 7 days"}` : `none due ${phone ? "soon" : "in 7 days"}`}`, Body: DecBody },
    { id: "mine", k: "Your companies", v: yt.value, vc: yt.tone === "good" ? "up" : "", unit: yt.unit,
      sub: who ? (phone ? who : <button type="button" className="r7-lnk sm" onClick={onMine}>{who} →</button>) : phone ? "None added yet" : <Link className="r7-lnk sm" to="/watchlist">Add a watchlist →</Link>, Body: MineBody },
    { id: "rev", k: "Typical revenue growth", v: locked ? "–" : pct(t.medianRevenueYoY), vc: tone(t.medianRevenueYoY), unit: "vs a year ago", sub: locked ? lockSub : `Middle of ${count(t.nRevenue)} companies`, Body: RevBody },
    { id: "pro", k: "Typical profit growth", v: locked ? "–" : pct(t.medianProfitYoY), vc: tone(t.medianProfitYoY), unit: "vs a year ago", sub: locked ? lockSub : `Middle of ${count(t.nProfit)} companies`, Body: ProBody },
    { id: "beat", k: "Beat their industry", v: locked || beat == null ? "–" : `${Math.round(beat)}%`, vc: "gd", unit: "of judged", sub: locked ? lockSub : "Strong or Good result", Body: BeatBody },
  ];
  if (phone) return (
    <section className="r7-ptiles" aria-label="Quarter summary">
      {cells.map((c) => <I key={c.id} id={"s-" + c.id} label={`More about ${c.k}`} Body={c.Body} cls="r7-ptile">
        <span className="r7-tk">{c.k}<span className="r7-ib" aria-hidden="true">i</span></span>
        <span className="r7-tv"><b className={c.vc}>{c.v}</b><span>{c.unit}</span></span>
        <span className="r7-ts">{typeof c.sub === "string" ? c.sub : c.id === "mine" ? who : "Part of every paid plan"}</span>
      </I>)}
    </section>);
  return (
    <section className="r7-stats" aria-label="Quarter summary">
      {cells.map((c) => <div key={c.id} className="r7-st">
        <div className="r7-stk">{c.k}<I id={"s-" + c.id} label={`More about ${c.k}`} Body={c.Body} sm /></div>
        <div className="r7-stv"><b className={c.vc}>{c.v}</b><span>{c.unit}</span></div>
        <div className="r7-sts">{c.bar != null && <span className="r7-bar" aria-hidden="true"><i style={{ width: `${c.bar}%` }} /></span>}{c.sub}</div>
      </div>)}
    </section>);
}

/** The phone's "due in the next 7 days" i (pack 02 §2), used by the calendar's due line. */
export const dueTipOf = (today: string, ahead: CalDayOut[] | undefined, dueWeek: number) =>
  dueTip({ today, dueWeek, days: (ahead ?? []).filter((d) => d.due && d.date > today && d.date <= addDays(today, 7)), next: nextDue(ahead, today) });

export type ResView = "calendar" | "industries" | "companies";
const Crown = () => <svg className="r7-crown" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinejoin="round" aria-hidden="true"><path d="M3 8l4.5 4L12 5l4.5 7L21 8l-2 11H5z" /></svg>;
/** Pack 01 §3: one full-width box, Calendar · Companies · Industries in three equal parts, a small count on each, the selected one black (Industries gold). Sticky
 *  under the site's own sticky header; its height (60 px with its padding) is where the table heading sticks. */
export function TabBox({ view, onView, counts }: { view: ResView; onView: (v: ResView) => void; counts: Record<ResView, string | null> }) {
  const tabs: [ResView, string][] = [["calendar", "Calendar"], ["companies", "Companies"], ["industries", "Industries"]];
  return (
    <div className="r7-tabs"><div className="r7-tabbox" role="tablist" aria-label="Results views">
      {tabs.map(([k, l]) => <button key={k} type="button" role="tab" id={`r7-tab-${k}`} aria-controls={`r7-pane-${k}`} aria-selected={view === k}
        className={"r7-tb" + (view === k ? " on" : "") + (k === "industries" ? " feat" : "")} onClick={() => onView(k)}>
        {k === "industries" && <Crown />}{l}{counts[k] && <span className="n">{counts[k]}</span>}</button>)}
    </div></div>);
}

/** The site header's height (64 + 1 px on a desktop, 56 + 1 on a phone; more when a notice sits in it) as --r7-hdr, so the tab box sticks right under it and the
 *  table heading right under the tab box. */
export function useHeaderHeight(): void {
  const [h, setH] = useState(65);
  useEffect(() => {
    const el = document.querySelector<HTMLElement>("header.flh, .flh");
    if (!el) return;
    const f = () => setH(Math.round(el.getBoundingClientRect().height));
    f();
    const ro = typeof ResizeObserver === "function" ? new ResizeObserver(f) : null;
    ro?.observe(el);
    return () => ro?.disconnect();
  }, []);
  useEffect(() => { document.documentElement.style.setProperty("--r7-hdr", `${h}px`); }, [h]);
}

/** Opens a summary i from outside (the tab box's due line on a phone). */
export function useOpenTip() { return useTips().setOpen; }
