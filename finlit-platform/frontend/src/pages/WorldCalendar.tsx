// The economic calendar (/world/calendar; Global Desk Part 8, docs/WORLD.md D49-D52, task #582). What is released or decided in India and the
// world, in IST, with what it came in at, what was expected (consensus, nowcast or survey median, each with its source and date), the prior figure,
// FinLit's importance for India, the India angle and a link to the driver it moves (Part 2 codes, /world/drivers/<code>). Above it: the policy
// meetings (RBI, Fed, ECB, BoJ) with the Fed path odds link, the business surveys (PMI headlines with their credit) and the world macro tiles (US
// 10-year, broad dollar, EFFR, Brent, gold, the rupee: source, delay, as of). Two views (list and week), filters in the address (country,
// importance, category), and a second tab with TradingView's calendar (Part 25's widget, its own fallback when blocked). Behind the world_desk
// switch for members (the server answers 403 desk_closed); administrators always see it. Data: lib/worldCalendar.ts. Styles: styles/world-calendar.css
// (every class starts with wdc-). No value is ever filled in: a blank cell shows a dash with its reason. Describes; never advises.
import { useMemo } from "react";
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { LiveWidget } from "../components/world/LiveWidget";
import { CalendarFallback } from "../components/world/LiveFallback";
import { dateFormat } from "../lib/format";
import { useDocTitle } from "../lib/title";
import { useWorldStatus } from "../lib/world";
import {
  IMPORTANCE_MARK, addDays, byDay, filterEvents, levelText, mondayOf, moveText, readFilter, spanOf, useCalendar, weekOf,
  type CalEvent, type CalFilter, type CalendarView, type MacroTile, type PmiItem, type PolicyItem,
} from "../lib/worldCalendar";
import "../styles/world-calendar.css";
import { afterDot, capFirst } from "../lib/dots";
import { withFixed } from "../lib/pageDisclaimer";

export const CALENDAR_LINE = "What is released or decided in India and the world this fortnight, in IST, with the figure, what was expected, and how it can reach India.";
export const CALENDAR_HEAD = "This fortnight's releases and decisions, India and world, in IST, with figures.";   // task #631: the header's line, two lines on a phone; the full sentence above stays the page's search description
const dayLong = (iso: string) => dateFormat({ weekday: "long", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(iso + "T00:00:00Z")).replace(",", "");
const dayShort = (iso: string) => dateFormat({ weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(iso + "T00:00:00Z")).replace(",", "");
const dayOnly = (iso: string) => dateFormat({ day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(iso.slice(0, 10) + "T00:00:00Z"));
const stamp = (iso: string) => dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(iso)) + " IST";
const STATE_WORD = { ok: "Working", waiting: "Not read yet", failing: "Not answering", off: "Paused" } as const;
const MIN_WORD: [CalFilter["min"], string][] = [[3, "High for India"], [2, "Medium and high"], [1, "All"]];

/** A value, or a dash with the reason beside it (never an invented figure). */
function Val({ v, why, strong }: { v: string | null; why: string | null; strong?: boolean }) {
  if (v) return strong ? <b className="wdc-v">{v}</b> : <span className="wdc-v">{v}</span>;
  return <span className="wdc-none"><span aria-hidden="true">—</span><small>{why || "Not given by the source"}</small></span>;
}

function Spark({ pts, label }: { pts: [string, number][]; label: string }) {
  if (pts.length < 2) return null;
  const vs = pts.map((p) => p[1]), lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1;
  const d = vs.map((v, i) => `${((i / (vs.length - 1)) * 100).toFixed(1)},${(28 - ((v - lo) / span) * 26 - 1).toFixed(1)}`).join(" ");
  return <svg className="wdc-spark" viewBox="0 0 100 28" preserveAspectRatio="none" role="img" aria-label={label}><polyline points={d} vectorEffect="non-scaling-stroke" /></svg>;
}

function Imp({ e }: { e: Pick<CalEvent, "importance" | "importanceLabel"> }) {
  return <span className={`wdc-imp wdc-imp-${e.importance}`} title={e.importanceLabel}><i aria-hidden="true">{IMPORTANCE_MARK[e.importance]}</i><span className="sr-only">{e.importanceLabel}</span></span>;
}

function Forecast({ e }: { e: CalEvent }) {
  const f = e.forecast;
  if (!f) return <Val v={null} why={e.forecastWhy} />;
  return (
    <span className="wdc-fc">
      <span className="wdc-v">{f.value}</span>
      <small>{f.label} · {f.url ? <a href={f.url} target="_blank" rel="noopener noreferrer nofollow">{f.source}</a> : f.source}{f.asOf ? `, ${dayOnly(f.asOf)}` : ""}</small>
    </span>
  );
}

function EventCells({ e }: { e: CalEvent }) {
  return (
    <>
      <td className="wdc-c-time" data-l="Time (IST)">{e.allDay ? <span className="wdc-allday">Date only</span> : <b>{e.time}</b>}</td>
      <td className="wdc-c-cty" data-l="Country"><abbr title={e.countryName}>{e.country === "OT" ? "Other" : e.country}</abbr></td>
      <td className="wdc-c-ev" data-l="Event">
        <div className="wdc-ev-h"><Imp e={e} /><span className="wdc-ev-t">{e.title}</span><span className="wdc-cat">{e.categoryLabel}</span>
          {e.status === "cancelled" && <span className="wdc-cancel">Cancelled</span>}</div>
        <p className={e.angle ? "wdc-angle" : "wdc-angle wdc-angle-none"}><span>India angle</span> {e.angle || e.angleWhy}</p>
        {(e.driverHref || e.timeNote || e.note) && (
          <p className="wdc-ev-meta">
            {e.driverHref && <Link to={e.driverHref}>Driver: {e.driverName || e.driver}</Link>}
            {e.timeNote && <span>{e.timeNote}</span>}
            {e.note && <span>{e.note}</span>}
          </p>)}
      </td>
      <td className="wdc-c-num" data-l="Actual"><Val v={e.actual} why={e.actualWhy} strong />{e.surprise && <small className={`wdc-sup ${e.surprise.diff > 0 ? "up" : e.surprise.diff < 0 ? "down" : ""}`}>{e.surprise.text}</small>}</td>
      <td className="wdc-c-num" data-l="Forecast"><Forecast e={e} /></td>
      <td className="wdc-c-num" data-l="Prior"><Val v={e.prior} why={e.priorWhy} />{e.prior && e.priorSource && <small>from {e.priorSource}</small>}</td>
      <td className="wdc-c-src" data-l="Source">
        {e.source.url ? <a href={e.source.url} target="_blank" rel="noopener noreferrer nofollow">{e.source.name}</a> : e.source.name}
        {e.valuesAt && <small>Figures {e.valuesSource && e.valuesSource !== e.source.name ? `from ${e.valuesSource}, ` : ""}read {stamp(e.valuesAt)}</small>}
      </td>
    </>
  );
}

function ListView({ days, today }: { days: [string, CalEvent[]][]; today: string }) {
  return (
    <div className="wdc-list">
      {days.map(([d, evs]) => (
        <section key={d} className="card wdc-day" aria-labelledby={`wdc-d-${d}`}>
          <h3 id={`wdc-d-${d}`}>{dayLong(d)}{d === today && <span className="wdc-today">Today</span>}<span className="wdc-day-n">{evs.length} {evs.length === 1 ? "event" : "events"}</span></h3>
          <div className="wdc-t-wrap">
            <table className="wdc-t">
              <thead><tr><th scope="col">Time (IST)</th><th scope="col">Country</th><th scope="col">Event and India angle</th><th scope="col">Actual</th><th scope="col">Forecast</th><th scope="col">Prior</th><th scope="col">Source</th></tr></thead>
              <tbody>{evs.map((e) => <tr key={e.id} className={`wdc-r wdc-r-${e.importance}${e.status === "cancelled" ? " wdc-r-off" : ""}`}><EventCells e={e} /></tr>)}</tbody>
            </table>
          </div>
        </section>))}
    </div>
  );
}

function WeekView({ monday, list, today }: { monday: string; list: CalEvent[]; today: string }) {
  const by = new Map(byDay(list));
  return (
    <ol className="wdc-week" aria-label={`Week from ${dayLong(monday)}`}>
      {weekOf(monday).map((d) => {
        const evs = by.get(d) || [];
        return (
          <li key={d} className={`card wdc-wd${d === today ? " wdc-wd-today" : ""}`}>
            <h3>{dayShort(d)}{d === today && <span className="wdc-today">Today</span>}</h3>
            {evs.length ? (
              <ul>{evs.map((e) => (
                <li key={e.id} className={`wdc-chip wdc-chip-${e.importance}`}>
                  <span className="wdc-chip-h"><Imp e={e} /><b>{e.allDay ? "Day" : e.time}</b><abbr title={e.countryName}>{e.country === "OT" ? "Other" : e.country}</abbr></span>
                  <span className="wdc-chip-t">{e.title}</span>
                  {e.actual ? <span className="wdc-chip-v">Actual {e.actual}{e.forecast ? ` · ${capFirst(e.forecast.kind === "consensus" ? "Consensus" : e.forecast.label.toLowerCase())} ${e.forecast.value}` : ""}</span>
                    : e.forecast ? <span className="wdc-chip-v">{e.forecast.kind === "consensus" ? "Consensus" : e.forecast.label} {e.forecast.value}</span> : null}
                  {e.driverHref && <Link to={e.driverHref} className="wdc-chip-d">{e.driverName || e.driver}</Link>}
                </li>))}</ul>
            ) : <p className="wdc-wd-none">No event in this filter</p>}
          </li>);
      })}
    </ol>
  );
}

function PolicyTile({ items, odds }: { items: PolicyItem[]; odds: CalendarView["tiles"]["policy"]["fedOdds"] }) {
  return (
    <section className="card wdc-tile wdc-pol" aria-labelledby="wdc-pol-h">
      <h2 id="wdc-pol-h">Policy meetings</h2>
      <ul>{items.map((p) => (
        <li key={p.code}>
          <div className="wdc-pol-n"><b>{p.title}</b><span>{p.country} · Dates from the {p.source}</span></div>
          <div className="wdc-pol-r"><span className="wdc-k">Next</span>{p.next ? <span>{p.next.ist}{p.next.note && <small>{p.next.note}</small>}</span> : <Val v={null} why={p.nextWhy} />}</div>
          <div className="wdc-pol-r"><span className="wdc-k">Last</span>{p.last ? <span><b>{p.last.value}</b>{p.last.prior ? ` (before: ${p.last.prior})` : ""} · {capFirst(p.last.ist)}<small>Figure from {p.last.source}</small></span> : <Val v={null} why={p.lastWhy} />}</div>
        </li>))}</ul>
      <p className="wdc-odds"><a href={odds.url} target="_blank" rel="noopener noreferrer nofollow">{odds.label}: {odds.source}</a><small>{odds.note}</small></p>
    </section>
  );
}

function PmiTile({ items, note }: { items: PmiItem[]; note: string }) {
  return (
    <section className="card wdc-tile wdc-pmi" aria-labelledby="wdc-pmi-h">
      <h2 id="wdc-pmi-h">Business surveys (PMI)</h2>
      <ul>{items.map((i) => (
        <li key={i.code}>
          <div className="wdc-pmi-n"><b>{i.label}</b>{i.title && <span>{i.title}</span>}</div>
          {i.value != null ? (
            <div className="wdc-pmi-v">
              <b>{i.value}</b>
              {i.change != null && <span className={i.change > 0 ? "up" : i.change < 0 ? "down" : ""}>{i.change > 0 ? "+" : i.change < 0 ? "−" : ""}{Math.abs(i.change).toFixed(1)} on the month</span>}
              {i.side && <span className="wdc-side">{i.side}</span>}
              <Spark pts={i.points || []} label={`${i.label}: the readings FinLit has stored`} />
              <small>{i.released ? `Released ${dayOnly(i.released)} · ` : ""}{i.source}. {i.credit}</small>
            </div>
          ) : <Val v={null} why={i.why} />}
        </li>))}</ul>
      <p className="wdc-tile-note">{note}</p>
    </section>
  );
}

function MacroTiles({ tiles }: { tiles: MacroTile[] }) {
  return (
    <section className="wdc-macro" aria-labelledby="wdc-mac-h">
      <h2 id="wdc-mac-h">World macro, read for India</h2>
      <ul>{tiles.map((t) => (
        <li key={t.key} className="card wdc-m">
          <div className="wdc-m-h"><b>{t.label}</b><Link to={t.driverHref}>Driver: {t.driverName || t.driver}</Link></div>
          {t.value != null ? (
            <>
              <div className="wdc-m-v"><span>{levelText(t.value, t.unit)}</span>
                {t.d1 != null && <small className={t.d1 > 0 ? "up" : t.d1 < 0 ? "down" : ""}>{moveText(t.d1, t.unit)} on the day</small>}</div>
              <Spark pts={t.line} label={`${t.label}, the last month`} />
              <small className="wdc-m-s">{[t.source, t.delay, t.asOf ? `as of ${dayOnly(t.asOf)}` : ""].filter(Boolean).map(afterDot).join(" · ")}</small>
            </>
          ) : <Val v={null} why={t.why} />}
          <p className="wdc-m-a">{t.angle}</p>
        </li>))}</ul>
    </section>
  );
}

function Filters({ v, f, set }: { v: CalendarView; f: CalFilter; set: (p: Record<string, string>) => void }) {
  const pick = new Set(f.countries);
  const focus = v.focus.map((c) => v.countries.find((x) => x.code === c) || { code: c, name: c, n: 0 });
  const others = v.countries.filter((c) => !v.focus.includes(c.code)).reduce((n, c) => n + c.n, 0);
  const toggle = (c: string) => { const n = new Set(pick); if (n.has(c)) n.delete(c); else n.add(c); set({ c: [...n].join(",") }); };
  return (
    <div className="wdc-filters">
      <div className="wdc-f-row" role="group" aria-label="Countries">
        <span className="wdc-f-l">Country</span>
        <button type="button" className="wdc-fchip" aria-pressed={!pick.size} onClick={() => set({ c: "" })}>All</button>
        {focus.map((c) => <button key={c.code} type="button" className="wdc-fchip" aria-pressed={pick.has(c.code)} onClick={() => toggle(c.code)}>{c.name}<span>{c.n}</span></button>)}
        <button type="button" className="wdc-fchip" aria-pressed={pick.has("OT")} onClick={() => toggle("OT")}>Other countries<span>{others}</span></button>
      </div>
      <div className="wdc-f-row">
        <div className="seg wdc-seg" role="group" aria-label="Importance for India">
          {MIN_WORD.map(([m, l]) => <button key={m} type="button" aria-pressed={f.min === m} onClick={() => set({ min: String(m) })}>{l}</button>)}
        </div>
        <label className="wdc-sel"><span>Category</span>
          <select value={f.category} onChange={(e) => set({ cat: e.target.value })}>
            <option value="">All categories</option>
            {v.categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select></label>
      </div>
    </div>
  );
}

export function WorldCalendarPage() {
  useDocTitle("Economic calendar", CALENDAR_LINE);
  const [params, setParams] = useSearchParams();
  const f = readFilter(params);
  const tab = params.get("tab") === "tv" ? "tv" : "finlit";
  const status = useWorldStatus();
  const open = status.isError || !!status.data?.desk;
  const today = status.data ? new Date(Date.now() + 5.5 * 3600_000).toISOString().slice(0, 10) : "";
  const span = spanOf(f, today);
  const q = useCalendar(span.from, span.to, open && (f.view === "list" || !!today));
  const v = q.data;
  const closed = (!!status.data && !status.data.desk) || q.error?.status === 403;
  const set = (patch: Record<string, string>) => {
    const n = new URLSearchParams(params);
    for (const [k, val] of Object.entries(patch)) { if (val) n.set(k, val); else n.delete(k); }
    setParams(n, { replace: false });
  };
  const shown = useMemo(() => (v ? filterEvents(v.events, f, v.focus) : []), [v, f.countries.join(), f.min, f.category]);   // eslint-disable-line react-hooks/exhaustive-deps
  const days = useMemo(() => byDay(shown), [shown]);
  const monday = mondayOf(f.from || v?.today || today || new Date().toISOString().slice(0, 10));
  const shift = (n: number) => set({ from: f.view === "week" ? addDays(monday, n) : addDays(v?.from || today, n) });

  return (
    <div className="wrap wdc">
      <PageHeader plan="free" title="Economic calendar" eyebrow="Global Desk" description={CALENDAR_HEAD} links={["/world/sources", "/markets", "/macro"]} learn={false} />
      {status.data?.adminOnly && <p className="wdc-admin" role="note">Administrators only: members see this page once the Global Desk switch is on (Console › Data health › Feature switches).</p>}
      {status.isLoading || (open && q.isLoading) ? <div className="skeleton wdc-skel" />
        : closed ? (
          <section className="card wdc-closed"><h2>The Global Desk is not open yet</h2>
            <p>The economic calendar shows what is released or decided in India and the world, in IST, and how each can reach India. It opens with the rest of the Global Desk; the sources it will read are listed now.</p>
            <Link className="btn" to="/world/sources">See the Global Desk sources</Link></section>)
        : q.isError || !v ? <div className="formerr" role="alert">The calendar could not be loaded. Please try again shortly.</div>
        : (<>
          <div className="wdc-tiles">
            <PolicyTile items={v.tiles.policy.items} odds={v.tiles.policy.fedOdds} />
            <PmiTile items={v.tiles.pmi.items} note={v.tiles.pmi.note} />
          </div>
          <MacroTiles tiles={v.tiles.macro} />

          <section className="wdc-cal" aria-labelledby="wdc-cal-h">
            <div className="wdc-cal-head">
              <h2 id="wdc-cal-h">Calendar</h2>
              <div className="seg wdc-seg" role="tablist" aria-label="Calendar source">
                <button type="button" role="tab" aria-selected={tab === "finlit"} aria-pressed={tab === "finlit"} onClick={() => set({ tab: "" })}>FinLit calendar</button>
                <button type="button" role="tab" aria-selected={tab === "tv"} aria-pressed={tab === "tv"} onClick={() => set({ tab: "tv" })}>TradingView calendar</button>
              </div>
            </div>
            {tab === "tv" ? (
              <div className="wdc-tv"><LiveWidget slot="calendar" height={560} fallback={(why) => <CalendarFallback why={why} />} /></div>
            ) : (<>
              <div className="wdc-bar">
                <div className="seg wdc-seg" role="group" aria-label="View">
                  <button type="button" aria-pressed={f.view === "list"} onClick={() => set({ view: "", from: "" })}>List</button>
                  <button type="button" aria-pressed={f.view === "week"} onClick={() => set({ view: "week", from: "" })}>Week</button>
                </div>
                <div className="wdc-nav" role="group" aria-label="Dates">
                  <button type="button" className="btn sm" onClick={() => shift(-7)}>← Earlier</button>
                  <span className="wdc-range">{f.view === "week" ? `${dayShort(monday)} – ${dayShort(addDays(monday, 6))}` : `${dayShort(v.from)} – ${dayShort(v.to)}`}</span>
                  <button type="button" className="btn sm" onClick={() => shift(7)}>Later →</button>
                  {f.from && <button type="button" className="btn sm" onClick={() => set({ from: "" })}>This week</button>}
                </div>
              </div>
              <Filters v={v} f={f} set={set} />
              <p className="wdc-count" aria-live="polite">{shown.length} of {v.events.length} events · {capFirst(v.timeNote)}</p>
              {f.view === "week" ? <WeekView monday={monday} list={shown} today={v.today} />
                : days.length ? <ListView days={days} today={v.today} />
                : <section className="card wdc-closed"><h2>No event in this filter</h2><p>{v.events.length ? "Widen the country, importance or category filter to see more." : "No release is stored for these dates yet; the calendar is read twice a day."}</p></section>}
            </>)}
          </section>

          <section className="card wdc-src" aria-labelledby="wdc-src-h">
            <h2 id="wdc-src-h">Where the calendar comes from</h2>
            <ul>{v.sources.map((s) => (
              <li key={s.id}><span className={`wdc-st wdc-st-${s.state}`}><i aria-hidden="true" />{STATE_WORD[s.state]}</span>
                <a href={s.url} target="_blank" rel="noopener noreferrer nofollow">{s.name}</a><small>{s.credit}{s.lastSuccess ? ` · Last read ${stamp(s.lastSuccess)}` : ""}</small></li>))}</ul>
            <p className="wdc-tile-note">Importance for India, the category, the driver and the India angle are FinLit's own. RBI, MoSPI and BLS dates and global companies' results dates are entered by FinLit's editors from each official page. {v.fullAt ? `Last full read ${stamp(v.fullAt)}${v.fullBy ? `, from ${v.fullBy}` : ""}.` : "The calendar has not been read in full yet."}</p>
            <p className="wdc-disc">{withFixed(v.disclaimer)}</p>
          </section>
        </>)}
    </div>
  );
}
