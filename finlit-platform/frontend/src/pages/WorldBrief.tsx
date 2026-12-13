// The India pre-open brief and the evening wrap (/world/brief; Global Desk Part 11, docs/WORLD.md D89-D92, task #641). Built automatically by the
// world-brief job from FinLit's own stored figures and stories (from 07:50 IST, before NSE's 09:00 pre-open, and from 20:30 IST): GIFT Nifty as a
// market-implied level when NSE IX's last trade is fresh, else FinLit's overnight India signal said plainly in its place; the US close and India's
// funds and ADRs in New York; Asia; Brent, the FBIL rupee and the US 10-year; the prior session's FPI and DII flows; the night's top stories with
// how each reaches India; today's calendar with its India angles; shipping-lane stress and the Fed path odds where stored. The evening wrap: the
// Nifty 50 close, breadth and each sector's median move from FinLit's own stores, what the world did, and the calendar to the next trading day.
// Every member reads the headline lines and the past editions; Gold and Platinum read the full edition (D92). Every figure has its source and time;
// a dash gives its reason. Labelled "Automated brief". Behind the world_desk switch for members; administrators always. Data: lib/worldBrief.ts.
// Styles: styles/world-brief.css (every class starts with wbr-). Describes; never advises.
import type { ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { dateFormat } from "../lib/format";
import { useDocTitle } from "../lib/title";
import { useWorldStatus } from "../lib/world";
import {
  DAY_KIND, useWorldBrief,
  type BriefBody, type BriefEvent, type BriefFigure, type BriefHeadline, type BriefPast, type BriefStory, type BriefView,
} from "../lib/worldBrief";
import "../styles/world-desk.css";   // task #646: the reached sectors and shares (wdk-reach)
import "../styles/world-brief.css";
import { withFixed } from "../lib/pageDisclaimer";

/** The header's one line: short enough never to be cut by the header's two-line clamp on a 390 px phone (the founder's rule for the Global Desk pages). */
export const BRIEF_HEAD = "Before the open and after the close: what touches India, from FinLit's own figures.";
/** The longer line: the page's description for search and sharing, and the first line of its footer. */
export const BRIEF_LINE = "Before NSE's pre-open and after the evening flows: what happened overnight and today that touches India, from FinLit's own figures, each with its source and time.";
const dayLong = (iso: string) => dateFormat({ weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(iso + "T00:00:00Z")).replace(",", "");
const dayShort = (iso: string) => dateFormat({ weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(iso + "T00:00:00Z")).replace(",", "");
const stamp = (iso: string) => dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" }).format(new Date(iso)) + " IST";
const tone = (c: number | null | undefined) => (c == null || c === 0 ? "" : c > 0 ? "up" : "down");

/** One figure: label, value with its change, and its source line; or a dash with the reason (never a figure FinLit does not hold). */
export function Fig({ f }: { f: BriefFigure }) {
  const has = f.value != null;
  return (
    <li className={`wbr-fig${has ? "" : " wbr-fig-none"}`}>
      <span className="wbr-fig-l">{f.href ? <Link to={f.href}>{f.label}</Link> : f.label}</span>
      {has ? (
        <span className="wbr-fig-v"><b>{f.valueText}</b>{f.changeText && <span className={`wbr-ch ${tone(f.change)}`}>{f.changeText}</span>}
          {f.state === "open" && <span className="wbr-live">Trading</span>}</span>
      ) : <span className="wbr-fig-v"><b aria-hidden="true">—</b></span>}
      <small className="wbr-fig-s">{has ? [f.source, f.delay, f.when ? `as of ${f.when}` : null].filter(Boolean).join(" · ") : f.why}
        {!has && f.link && <> <a href={f.link} target="_blank" rel="noopener noreferrer nofollow">{f.linkLabel || "Open the source"}</a></>}</small>
      {has && f.note && <small className="wbr-fig-n">{f.note}</small>}
    </li>
  );
}

function Figs({ items, label }: { items: BriefFigure[]; label: string }) {
  return <ul className="wbr-figs" aria-label={label}>{items.map((f) => <Fig key={f.key + (f.label || "")} f={f} />)}</ul>;
}

function Section({ id, title, href, more, children }: { id: string; title: string; href?: string; more?: string; children: ReactNode }) {
  return (
    <section className="card wbr-sec" aria-labelledby={`wbr-${id}`}>
      <div className="wbr-sec-h"><h2 id={`wbr-${id}`}>{title}</h2>{href && <Link className="wbr-more" to={href}>{more || "Open the page"} <span aria-hidden="true">→</span></Link>}</div>
      {children}
    </section>
  );
}

export function Headlines({ items }: { items: BriefHeadline[] }) {
  return (
    <ol className="wbr-heads">
      {items.map((h) => (
        <li key={h.id} className="wbr-head">
          <span className="wbr-head-t">{h.title}</span>
          <p>{h.text}{h.href && <> <Link to={h.href} className="wbr-head-a" aria-label={`Open: ${h.title}`}>→</Link></>}</p>
          {h.source && <small>{h.source}</small>}
        </li>))}
    </ol>
  );
}

function Stories({ s }: { s: BriefBody["stories"] }) {
  return (
    <Section id="stories" title={s.title} href={s.href} more="Open the Global Desk">
      {s.why && <p className="wbr-why">{s.why}</p>}
      {s.items.length > 0 && <ol className="wbr-stories">{s.items.map((x) => <Story key={x.id} x={x} />)}</ol>}
      {s.note && <small className="wbr-note">{s.note}</small>}
    </Section>
  );
}

function Story({ x }: { x: BriefStory }) {
  return (
    <li className="wbr-story">
      <div className="wbr-story-h"><Link to={x.href}>{x.headline}</Link>
        <small>{[x.outlet, x.official && x.officialSource ? `Official: ${x.officialSource}` : null, `${x.outlets} ${x.outlets === 1 ? "outlet" : "outlets"}`, x.when,
          `importance ${Math.round(x.importance.score)} of 100`].filter(Boolean).join(" · ")}</small></div>
      {x.summary && <p className="wbr-story-sum">{x.summary}{x.summaryLabel && <small> {x.summaryLabel}</small>}</p>}
      {x.reaches && (x.reaches.sectors.length > 0 || x.reaches.shares.length > 0) && (       // task #646: the sectors and shares it reaches
        <ul className="wdk-reach wbr-reach" aria-label="Indian sectors and shares this story reaches">
          {x.reaches.sectors.map((r) => <li key={r.code} className="wdk-reach-sec"><Link to={r.href}>{r.name}</Link></li>)}
          {x.reaches.shares.map((r) => <li key={r.symbol} className="wdk-reach-shr"><Link to={r.href} title={r.name}>{r.symbol}</Link></li>)}
        </ul>)}
      <div className="wbr-how">
        <span className="wbr-k">How it reaches India</span>
        {x.how.drivers.length ? x.how.drivers.map((d) => (
          <div key={d.code} className="wbr-how-d">
            <p><b>{d.href ? <Link to={d.href}>{d.name}</Link> : d.name}</b>{d.match && <small> {d.match}</small>}{d.move && <small> · {d.move}</small>}</p>
            {d.lines.length > 0 && <ul>{d.lines.map((l, i) => <li key={i}><span className="wbr-how-s">{l.name}{l.sector && l.sector !== l.name ? ` (${l.sector})` : ""}{l.effect ? ` · ${l.effect}` : ""}</span> {l.line}</li>)}</ul>}
          </div>)) : <p className="wbr-why">{x.how.why || "No world driver is linked to this story."}</p>}
      </div>
    </li>
  );
}

function Calendar({ c }: { c: BriefBody["calendar"] }) {
  return (
    <Section id="cal" title={c.title} href={c.href} more="Open the calendar">
      {c.why && <p className="wbr-why">{c.why}</p>}
      {c.items.length > 0 && <ul className="wbr-cal">{c.items.map((e) => <CalRow key={e.id} e={e} />)}</ul>}
      {c.note && <small className="wbr-note">{c.note}</small>}
    </Section>
  );
}

function CalRow({ e }: { e: BriefEvent }) {
  return (
    <li className={`wbr-ev wbr-ev-${e.importance}`}>
      <span className="wbr-ev-t"><b>{e.allDay ? "Day" : e.time}</b><abbr title={e.countryName}>{e.country}</abbr></span>
      <div className="wbr-ev-b">
        <p className="wbr-ev-n">{e.title}<span className="wbr-imp">{e.importanceLabel}</span></p>
        <p className="wbr-ev-a"><span>India angle</span> {e.angle || e.angleWhy}</p>
        <small>{[e.actual ? `Actual ${e.actual}` : null, e.expected ? `${e.expected.label} ${e.expected.value} (${e.expected.source})` : null,
          e.prior ? `Prior ${e.prior}` : e.priorWhy, e.source].filter(Boolean).join(" · ")}{e.driverHref && <> · <Link to={e.driverHref}>{e.driverName || "Driver"}</Link></>}</small>
      </div>
    </li>
  );
}

/** The full edition (Gold and Platinum; administrators). */
export function FullBrief({ b }: { b: BriefBody }) {
  const io = b.india_open, ov = b.overnight, it = b.india_today, w = b.world_today;
  return (
    <div className="wbr-full">
      {io && (
        <Section id="open" title={io.kind === "gift" ? "GIFT Nifty before the open" : "Before the open: the overnight India signal"} href={io.href} more="World markets">
          <p className="wbr-line">{io.line}</p>
          <Figs items={io.kind === "gift" ? [io.gift] : [io.signal!, io.gift]} label="Before the open" />
          {io.gap ? <p className="wbr-line">{io.gap.line}</p> : io.gapWhy ? <p className="wbr-why">{io.gapWhy}</p> : null}
        </Section>)}
      {ov && (
        <Section id="ny" title={ov.title} href={ov.href} more="India in New York">
          {ov.usNote && <p className="wbr-why">{ov.usNote}</p>}
          <h3 className="wbr-h3">US close</h3><Figs items={ov.us} label="US close" />
          <h3 className="wbr-h3">India's funds and ADRs</h3><Figs items={[ov.signal, ...ov.india]} label="India in New York" />
          <h3 className="wbr-h3">US index futures</h3><Figs items={ov.futures} label="US index futures" />
        </Section>)}
      {b.asia && <Section id="asia" title={b.asia.title} href={b.asia.href} more="World markets"><Figs items={b.asia.items} label="Asia" /><small className="wbr-note">{b.asia.note}</small></Section>}
      {it && (
        <Section id="india" title="What India's market did today" href={it.href || "/markets"} more="Markets today">
          {it.closed && <p className="wbr-why">{it.closed}</p>}
          {it.why && <p className="wbr-why">{it.why}</p>}
          <Figs items={[it.nifty]} label="Nifty 50" />
          {it.breadth && <p className="wbr-line">{it.breadth.line} <small>{it.breadth.source}</small></p>}
          {it.sectors.length > 0 && (
            <div className="wbr-t-wrap"><table data-pin-head className="wbr-t">
              <caption>Each NSE sector's median move, {it.breadth?.when}</caption>
              <thead><tr><th scope="col">Sector</th><th scope="col">Median</th><th scope="col">Rose</th><th scope="col">Of</th></tr></thead>
              <tbody>{it.sectors.map((s) => <tr key={s.sector}><th scope="row">{s.sector}</th><td className={tone(s.median)}>{s.changeText}</td><td>{s.up}</td><td>{s.n}</td></tr>)}</tbody>
            </table></div>)}
          {it.sectorNote && <small className="wbr-note">{it.sectorNote}</small>}
        </Section>)}
      {w && (
        <Section id="world" title={w.title} href={w.href} more="World markets">
          <h3 className="wbr-h3">Europe</h3><Figs items={w.europe} label="Europe" />
          <h3 className="wbr-h3">Asia</h3><Figs items={w.asia} label="Asia" />
          <h3 className="wbr-h3">United States</h3><Figs items={[...w.us, ...w.futures]} label="United States" />
          <small className="wbr-note">{w.note}</small>
        </Section>)}
      <Section id="mk" title={b.markets.title} href={b.markets.href} more="World markets"><Figs items={b.markets.items} label={b.markets.title} /></Section>
      <Section id="flows" title="FPI and DII flows" href={b.flows.href} more="FII and DII flows">
        {b.flows.line ? <p className="wbr-line">{b.flows.line}</p> : null}
        <Figs items={[b.flows.fpi, b.flows.dii]} label="Flows" />
      </Section>
      <Stories s={b.stories} />
      <Calendar c={b.calendar} />
      {b.gauges && <Section id="gauges" title={b.gauges.title} href={b.gauges.href} more="FinLit gauges"><Figs items={b.gauges.items} label={b.gauges.title} /></Section>}
    </div>
  );
}

function Editions({ past, cur, go }: { past: BriefPast[]; cur: BriefView; go: (p: BriefPast) => void }) {
  if (past.length < 2) return null;
  return (
    <label className="wbr-pick"><span>Edition</span>
      <select value={`${cur.day}|${cur.edition}`} onChange={(e) => { const p = past.find((x) => `${x.day}|${x.edition}` === e.target.value); if (p) go(p); }}>
        {past.map((p) => <option key={`${p.day}|${p.edition}`} value={`${p.day}|${p.edition}`}>{dayShort(p.day)} · {p.editionName}{DAY_KIND[p.dayKind] ? ` (${DAY_KIND[p.dayKind].replace(" edition", "")})` : ""}</option>)}
      </select></label>
  );
}

export function WorldBriefPage() {
  useDocTitle("India pre-open brief", BRIEF_LINE);
  const [params, setParams] = useSearchParams();
  const day = params.get("date"), edition = params.get("edition");
  const status = useWorldStatus();
  const open = status.isError || !!status.data?.desk;
  const q = useWorldBrief(open, day, edition);
  const v = q.data;
  const closed = (!!status.data && !status.data.desk) || q.error?.status === 403;
  const go = (p: BriefPast) => setParams(new URLSearchParams({ date: p.day, edition: p.edition }));

  return (
    <div className="wrap wbr">
      <PageHeader plan="free" title="India pre-open brief" eyebrow="Global Desk" description={BRIEF_HEAD} links={["/world/markets", "/fii-dii", "/world/gauges"]} learn={false} />
      {status.data?.adminOnly && <p className="wbr-admin" role="note">Administrators only: members see this page once the Global Desk switch is on (Console › Data health › Feature switches).</p>}
      {status.isLoading || (open && q.isLoading) ? <div className="skeleton wbr-skel" />
        : closed ? (
          <section className="card wbr-closed"><h2>The Global Desk is not open yet</h2>
            <p>The India pre-open brief is built every morning before NSE's pre-open and every evening after the flows, from FinLit's own figures. It opens with the rest of the Global Desk; the sources it reads are listed now.</p>
            <Link className="btn" to="/world/sources">See the Global Desk sources</Link></section>)
        : q.error?.status === 401 ? (
          <section className="card wbr-closed"><h2>Sign in to read the brief</h2><p>The India pre-open brief is for FinLit members.</p>
            <Link className="btn" to="/login?next=%2Fworld%2Fbrief">Sign in</Link></section>)
        : q.error?.status === 404 ? (
          <section className="card wbr-closed"><h2>No brief for that day</h2><p>No edition is stored for {day ? dayLong(day) : "that day"}.</p>
            <Link className="btn" to="/world/brief">Open the latest brief</Link></section>)
        : q.isError || !v ? <div className="formerr" role="alert">The brief could not be loaded. Please try again shortly.</div>
        : v.empty ? (
          <section className="card wbr-closed"><h2>No brief yet</h2><p>{v.why}</p><p className="wbr-disc">{withFixed(v.disclaimer)}</p></section>)
        : (<>
          <section className="card wbr-top" aria-labelledby="wbr-ed">
            <div className="wbr-top-h">
              <div>
                <p className="wbr-k">{v.label}{v.late ? " · built after 09:00 IST" : ""}</p>
                <h2 id="wbr-ed">{v.editionName} · {dayLong(v.day)}</h2>
                <p className="wbr-meta">
                  {DAY_KIND[v.dayKind] && <span className="wbr-chip">{DAY_KIND[v.dayKind]}</span>}
                  <span>Built {stamp(v.builtAt)}</span>
                  {v.dayKind !== "trading" && v.dayLine && <span>{v.dayLine}</span>}
                </p>
              </div>
              <Editions past={v.past} cur={v} go={go} />
            </div>
            {v.full && v.ai && (
              <div className="wbr-ai"><p>{v.ai.text}</p><small>{v.ai.label} · {v.aiNote}</small></div>)}
            <Headlines items={v.headlines} />
            <small className="wbr-note" title={v.labelNote}>{v.what} {v.labelNote}</small>
          </section>
          {v.full && v.body ? <FullBrief b={v.body} /> : v.locked ? (
            <section className="card wbr-lock" aria-labelledby="wbr-lock-h">
              <h2 id="wbr-lock-h">The full brief</h2>
              <p>{v.locked.line}</p>
              <Link className="btn" to={v.locked.href}>See the Gold and Platinum plans</Link>
            </section>) : null}
          <footer className="card wbr-foot">
            <p>{BRIEF_LINE}</p>
            {v.sources.length > 0 && <p><b>Sources in this edition:</b> {v.sources.join(", ")}.</p>}
            {v.full && v.aiNote && !v.ai && <p>{v.aiNote}</p>}
            <p className="wbr-disc">{withFixed(v.disclaimer)}</p>
          </footer>
        </>)}
    </div>
  );
}
