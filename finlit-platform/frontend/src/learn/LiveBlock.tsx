// Task #640: the live blocks of a doc (backend learn/live.py): the parts that read FinLit's own data when the page is asked for. Each value shows its
// date and source (spec 4). A block whose data has not loaded says so; nothing is filled in its place.
import { Link } from "react-router";
import { nf } from "../lib/format";
import { type ChangeRow, type PulseState, day, cleanHtml } from "./learnApi";
import "../styles/learn640e.css";   // the state dot (StateDot) is drawn on other pages too
import "../styles/learn660ab.css";   // task #660 AB: even rows of economy tiles; the hub's search input fills its bar

type Rec = Record<string, unknown>;
const num = (v: unknown, d = 2) => (typeof v === "number" ? nf(v, Math.abs(v) >= 1000 ? 0 : d) : "–");
const unitOf = (v: unknown, unit?: string) => (unit === "%" ? `${num(v)}%` : unit === "pp" ? `${num(v)} points` : `${num(v)}${unit ? " " + unit : ""}`);

export function StateDot({ s, label = true }: { s: PulseState | { code: string; word: string } | null | undefined; label?: boolean }) {
  if (!s) return null;
  return <span className={"lk-st lk-st-" + s.code} title={`Sector Pulse: ${s.word}`}><i aria-hidden="true" />{label ? s.word : <span className="lk-sr">{s.word}</span>}</span>;
}

function Src({ name, date, url }: { name?: unknown; date?: unknown; url?: unknown }) {
  const n = typeof name === "string" ? name : "", d = typeof date === "string" ? day(date) : "";
  const u = typeof url === "string" ? url : "";
  const label = [n, d].filter(Boolean).join(" · ");
  if (!label) return null;
  return <p className="lk-src">{u.startsWith("/") ? <Link to={u}>{label}</Link> : u.startsWith("https://") ? <a href={u} target="_blank" rel="noopener noreferrer">{label}</a> : label}</p>;
}

export function Changes({ data }: { data: { rows: ChangeRow[]; new: number; last_visit: string | null } }) {
  if (!data.rows.length) return <p className="lk-note">No dated change is recorded for this doc yet.</p>;
  return (
    <>
      {data.new > 0 && data.last_visit && <p className="lk-newline"><span className="lk-new">{data.new} new</span> since your last visit on {day(data.last_visit)}</p>}
      <ul className="lk-chg">{data.rows.map((r, i) => (
        <li key={i}><time dateTime={r.date}>{day(r.date)}{r.new && <span className="lk-new">New</span>}</time><span dangerouslySetInnerHTML={{ __html: cleanHtml(r.html) }} /></li>))}</ul>
    </>
  );
}

export function LiveBlock({ kind, data, level }: { kind: string; data: unknown; level?: string }) {
  if (!data) return <p className="lk-note">FinLit does not hold these figures yet. This part fills in from FinLit's own data once it does.</p>;
  const d = data as Rec;
  switch (kind) {
    case "changes": return <Changes data={d as never} />;
    case "t1_glance": {
      const st = d.state as PulseState | null, rot = d.rotation as Rec | null;
      // a sector (rework point 4): its own Sector Pulse row, and the rotation position of each of its industries
      const inds = Array.isArray(d.rotations) ? (d.rotations as Rec[]) : null;
      return (
        <div className="lk-tiles">
          <div className="lk-tile"><small>Companies</small><b>{num(d.companies, 0)}</b><span className="lk-src">FinLit's company records</span></div>
          <div className="lk-tile"><small>Sector Pulse</small><b>{st ? <StateDot s={st} /> : "Not read"}</b>{st && <span className="lk-src">{st.source} · {day(st.date)}</span>}</div>
          {inds ? (
            <div className="lk-tile"><small>Sector Rotation, its industries</small>
              {inds.length ? <ul className="lk-rotl">{inds.map((x) => (
                <li key={String(x.name)}>{x.to ? <Link to={String(x.to)}>{String(x.name)}</Link> : <span>{String(x.name)}</span>}
                  <b>{x.corner ? String(x.corner) : "Not read"}</b>{x.rank != null && <span className="lk-src">Rank {String(x.rank)} of {String(x.ranked)}</span>}</li>))}</ul>
                : <b>Not read</b>}
              {inds.length > 0 && typeof d.rotation_date === "string" && <span className="lk-src">FinLit Sector Rotation · {day(d.rotation_date)}</span>}</div>
          ) : (
            <div className="lk-tile"><small>Sector Rotation</small><b>{rot?.corner ? String(rot.corner) : "Not read"}</b>{rot && <span className="lk-src">Rank {String(rot.rank)} of {String(rot.ranked)} · {day(String(rot.date))}</span>}</div>
          )}
        </div>
      );
    }
    case "companies": {
      const rows = (d.rows as Rec[]) || [], shown = Number(d.shown) || rows.length;
      const table = (list: Rec[]) => (
        <div className="kd-tw"><table className="kd-t"><thead><tr><th>Company</th><th>Sub-industry</th><th className="kd-r">Market value (₹ Cr)</th></tr></thead>
          <tbody>{list.map((r) => <tr key={String(r.symbol)}><td><Link to={String(r.to)}>{String(r.name)}</Link></td><td>{String(r.sub ?? "")}</td>
            <td className="kd-r">{r.mcap_cr == null ? "–" : num(r.mcap_cr, 0)}</td></tr>)}</tbody></table></div>);
      return (
        <>
          {table(rows.slice(0, shown))}
          {rows.length > shown && <details className="lk-more"><summary>All {rows.length} companies</summary>{table(rows.slice(shown))}</details>}
          <p className="lk-src">Market value from FinLit's latest data for each company · {level === "sub" ? "every company in this sub-industry" : "largest first"}</p>
        </>
      );
    }
    case "now": {
      const br = (d.breadth as Rec) || {}, st = d.state as PulseState | null, pl = d.platinum as Rec | undefined;
      return (
        <>
          <div className="lk-tiles">
            <div className="lk-tile"><small>State</small><b><StateDot s={st} /></b></div>
            {(["above_20", "above_50"] as const).map((k) => <div key={k} className="lk-tile"><small>Above their {k === "above_20" ? "20" : "50"}-day average</small><b>{br[k] == null ? "–" : `${num(br[k], 1)}%`}</b></div>)}
            <div className="lk-tile"><small>Index against its 52-week high</small><b>{d.index_vs_52w_high == null ? "–" : `${num(d.index_vs_52w_high, 1)}%`}</b></div>
          </div>
          <Src name={`FinLit Sector Pulse, ${String(d.stocks_counted ?? "")} stocks counted`} date={d.date} url="/sectors" />
          {pl && (pl.locked ? (
            <div className="lk-blk is-locked"><div className="lk-bh"><b>{String(pl.title)}</b><span className="lk-acc lk-acc-plat">Platinum</span></div><p>{String(pl.line)}</p><p className="lk-opens">Opens on Platinum</p></div>
          ) : (
            <div className="lk-blk"><div className="lk-bh"><b>{String(pl.title)}</b><span className="lk-acc lk-acc-plat">Platinum</span></div>
              {Array.isArray(pl.trail) && pl.trail.length > 0 ? <div className="kd-tw"><table className="kd-t"><thead><tr><th>Week</th><th className="kd-r">Strength</th><th className="kd-r">Change</th><th>Corner</th></tr></thead>
                <tbody>{(pl.trail as Rec[]).map((t, i) => <tr key={i}><td>{day(String(t.date))}</td><td className="kd-r">{num(t.strength, 1)}</td><td className="kd-r">{num(t.change, 1)}</td><td>{String(t.corner ?? "")}</td></tr>)}</tbody></table></div>
                : <p className="lk-note">No rotation trail is stored for this industry yet.</p>}
            </div>))}
        </>
      );
    }
    case "for_you": {
      if (!d.signed_in) return <p><Link className="lk-btn" to="/login">Sign in</Link></p>;
      const h = (d.holdings as Rec[]) || [], w = (d.watchlist as Rec[]) || [], f = (d.funds as Rec[]) || [];
      const list = (xs: Rec[]) => xs.map((x, i) => <span key={String(x.symbol)}>{i > 0 && ", "}<Link to={String(x.to)}>{String(x.name)}</Link></span>);
      return (
        <ul className="lk-mine">
          <li><b>Your holdings here:</b> {h.length ? list(h) : "none"}</li>
          <li><b>On your watchlists:</b> {w.length ? list(w) : "none"}</li>
          {f.length > 0 && <li><b>Your funds that hold these companies:</b> {f.map((x) => String(x.name)).join(", ")}</li>}
        </ul>
      );
    }
    case "sources": {
      const rows = (d.rows as Rec[]) || [];
      return <ul className="lk-srcs">{rows.map((r, i) => <li key={i}><Src name={r.name} date={r.date} url={r.url} /></li>)}</ul>;
    }
    case "macro_glance":
    case "children": {
      const rows = (d.rows as Rec[]) || [];
      return (
        <>
          {kind === "macro_glance" && <div className="lk-tiles">{(["sectors", "industries", "subs", "companies"] as const).map((k) => (
            <div key={k} className="lk-tile"><small>{k === "subs" ? "Sub-industries" : k[0].toUpperCase() + k.slice(1)}</small><b>{num(d[k], 0)}</b></div>))}</div>}
          <ul className="lk-kids">{rows.map((r) => (
            <li key={String(r.doc_id)}>{r.to ? <Link to={String(r.to)}>{String(r.name)}</Link> : <span>{String(r.name)} <small className="lk-soon">Doc being written</small></span>}
              <StateDot s={r.state as PulseState | null} />{r.companies != null && <small>{num(r.companies, 0)} companies</small>}</li>))}</ul>
        </>
      );
    }
    case "series_glance": {
      const cards = (d.cards as Rec[]) || [];
      return (
        <div className="lk-tiles">{cards.map((c) => (
          <div key={String(c.key)} className="lk-tile"><small>{String(c.label)}</small><b>{unitOf(c.value, String(c.unit))}</b>
            <span className="lk-src">{String(c.period)}{c.prev != null && c.prevPeriod ? ` · ${unitOf(c.prev, String(c.unit))} in ${String(c.prevPeriod)}` : ""}</span>
            <Src name={c.source} date={c.date} url={c.sourceUrl} /></div>))}</div>
      );
    }
    case "series_hist": {
      const series = (d.series as Rec[]) || [];
      return <>{series.map((s) => (
        <div key={String(s.key)}><p className="kd-h3">{String(s.label)}</p>
          <div className="kd-tw"><table className="kd-t"><thead><tr><th>Period ending</th><th className="kd-r">{String(s.label)} ({String(s.unit)})</th></tr></thead>
            <tbody>{((s.rows as Rec[]) || []).map((r) => <tr key={String(r.date)}><td>{day(String(r.date))}</td><td className="kd-r">{num(r.value)}</td></tr>)}</tbody></table></div>
          <Src name={s.source} url={s.sourceUrl} /></div>))}</>;
    }
    case "policy_glance": {
      const rates = (d.rates as Rec[]) || [];
      return <><div className="lk-tiles">{rates.map((r) => <div key={String(r.key)} className="lk-tile"><small>{String(r.label)}</small><b>{unitOf(r.value, "%")}</b></div>)}</div>
        <Src name="RBI" date={d.as_of} url={d.sourceUrl} /></>;
    }
    case "policy_hist": {
      const rows = (d.rows as Rec[]) || [];
      return <div className="kd-tw"><table className="kd-t"><thead><tr><th>Decision</th><th className="kd-r">Repo rate</th><th className="kd-r">Change (basis points)</th></tr></thead>
        <tbody>{rows.map((r) => <tr key={String(r.date)}><td>{day(String(r.date))}</td><td className="kd-r">{unitOf(r.rate, "%")}</td><td className="kd-r">{r.bp == null ? "–" : (Number(r.bp) > 0 ? "+" : "") + String(r.bp)}</td></tr>)}</tbody></table></div>;
    }
    case "econ_tiles": return <EconTiles tiles={(d.tiles as never[]) || []} />;
    case "hub_feed": return <Changes data={{ rows: (d.rows as ChangeRow[]) || [], new: 0, last_visit: null }} />;
    case "calendar": {
      const rows = (d.rows as Rec[]) || [];
      return <><ul className="lk-cal">{rows.map((r, i) => <li key={i}><CalendarItem r={r as never} /></li>)}</ul>
        <p className="lk-note">{String(d.note ?? "")}</p></>;
    }
    case "market_glance":
    case "flows_detail": {
      const p = kind === "market_glance" ? (d.pulse as Rec | undefined) : undefined, f = (kind === "market_glance" ? d.flows : d) as Rec | undefined;
      return (
        <>
          {p && <><p className="kd-h3">Industries by Sector Pulse state, {day(String(p.date))}</p>
            <ul className="lk-kids">{((p.by_state as Rec[]) || []).map((x) => <li key={String(x.code)}><StateDot s={{ code: String(x.code), word: String(x.word) }} /><small>{String(x.n)} of {String(p.industries)}</small></li>)}</ul></>}
          {f && <><p className="kd-h3">Institutional flows, {day(String(f.date))} (₹ crore, cash market)</p>
            <div className="lk-tiles">{(["fii", "dii"] as const).map((k) => { const side = f[k] as Rec | null; return (
              <div key={k} className="lk-tile"><small>{k.toUpperCase()} net</small><b className={Number(side?.net) >= 0 ? "kd-up" : "kd-dn"}>{side?.net == null ? "–" : num(side.net, 0)}</b></div>); })}</div>
            <Src name={f.source} date={f.date} url={f.more} /></>}
        </>
      );
    }
    default: return null;
  }
}

/** One Coming up row (rework point 6): its day, its title (a link when its doc is published) and "usual day" when the date is the publisher's usual one. */
export function CalendarItem({ r }: { r: { date: string; title: string; doc: string | null; basis?: string } }) {
  return <><time dateTime={r.date}>{day(r.date)}</time>{r.doc ? <Link to={r.doc}>{r.title}</Link> : <span>{r.title}</span>}
    {r.basis === "usual" && <small className="lk-usual" title="The publisher's usual release day; the publisher confirms the exact date">usual day</small>}</>;
}

export function EconTiles({ tiles }: { tiles: { key: string; label: string; value: number; unit: string; period: string; date: string; source: string; to: string | null }[] }) {
  return (
    <div className="lk-etiles">{tiles.map((t) => {
      const body = <><small>{t.label}</small><b>{unitOf(t.value, t.unit)}</b><span className="lk-src">{t.period} · {t.source}</span></>;
      return t.to ? <Link key={t.key} className="lk-etile" to={t.to}>{body}</Link> : <div key={t.key} className="lk-etile">{body}</div>;
    })}</div>
  );
}
