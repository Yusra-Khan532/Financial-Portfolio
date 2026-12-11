// The driver library (/world/drivers and /world/drivers/:code; Global Desk Part 9, docs/WORLD.md, task #580). Pick a driver, then read how it
// reaches Indian businesses as a simple flow: the driver's move -> each channel it works through -> the NSE sectors, industries and basic industries
// it touches, with the direction (tailwind, headwind or mixed, each with its own mark), what tends to happen and why. Company notes sit under their
// channel. A second view, "By sector", lists every driver that reaches one NSE sector. Behind the world_desk switch for members (the server answers
// 403 desk_closed until the owner turns it on); administrators always see it. Data: lib/worldDrivers.ts. Styles: styles/world-drivers.css (wdl-).
// Every line is the FinLit team's, checked against the no-advice word list on the server; it describes a tendency, never what to do.
import { useMemo } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { dateFormat } from "../lib/format";
import { useDocTitle } from "../lib/title";
import { useWorldStatus } from "../lib/world";
import {
  EFFECT_MARK, EFFECT_WORD, byFamily, filterChannels, pulseHref, readingChange, readingValue, useDriver, useDrivers, useWorldSectors,
  type CompanyNote, type Driver, type DriverSummary, type Effect, type Rule, type Source,
} from "../lib/worldDrivers";
import "../styles/world-drivers.css";
import { afterDot, capFirst } from "../lib/dots";
import { withFixed } from "../lib/pageDisclaimer";
import { AskWorldButton } from "../components/world/AskWorld";   // Global Desk Part 20 (task #649)

export const DRIVERS_LINE = "How world and India drivers reach Indian sectors: the channel each works through, the direction it tends to push and why.";
export const DRIVERS_HEAD = "How world and India drivers reach Indian sectors: channel, direction and why.";   // task #631: the header's line, two lines on a phone; the full sentence above stays the page's search description
const DEFAULT = "crude-oil";
const day = (iso: string) => dateFormat({ day: "numeric", month: "short", year: "numeric" }).format(new Date(iso.length === 10 ? iso + "T00:00:00" : iso));
const short = (iso: string) => dateFormat({ day: "numeric", month: "short" }).format(new Date(iso.length === 10 ? iso + "T00:00:00" : iso));
const EFFECTS: Effect[] = ["tailwind", "headwind", "mixed"];
const plural = (n: number, one: string, many = one + "s") => `${n.toLocaleString("en-IN")} ${n === 1 ? one : many}`;

function EffectTag({ e }: { e: Effect }) {
  return <span className={`wdl-eff wdl-eff-${e}`}><i aria-hidden="true">{EFFECT_MARK[e]}</i>{EFFECT_WORD[e]}</span>;
}

function Sources({ list, title = "Sources" }: { list: Source[]; title?: string }) {
  if (!list.length) return null;
  return (
    <div className="wdl-srcs">
      <h3>{title}</h3>
      <ul>{list.map((s) => (
        <li key={s.url + s.title}><a href={s.url} target="_blank" rel="noopener noreferrer nofollow">{s.title}</a>
          <span>{[s.publisher, s.date ? `read ${day(s.date)}` : ""].filter(Boolean).map(afterDot).join(" · ")}</span></li>))}</ul>
    </div>
  );
}

function TargetCard({ r }: { r: Rule }) {
  const href = pulseHref(r.pulse);
  const where = r.level === "sector" ? r.macroSector : r.level === "industry" || r.industry === r.sector ? r.sector : `${r.industry} · ${capFirst(r.sector)}`;   // one name when NSE uses it twice
  return (
    <li className={`wdl-t wdl-t-${r.effect}`}>
      <div className="wdl-t-head">
        <EffectTag e={r.effect} />
        <div className="wdl-t-name"><b>{r.name}</b><span>{r.levelLabel} in {where}</span></div>
      </div>
      <p className="wdl-t-tends">Tends to {r.tends}.</p>
      <p className="wdl-t-why"><span>Why</span> {r.why}</p>
      {r.caveat && <p className="wdl-t-cav">{r.caveat}</p>}
      <p className="wdl-t-meta">
        <span>{r.strengthLabel}</span>
        {r.companies != null && <span>{plural(r.companies, "listed company", "listed companies")}</span>}
        {href && <Link to={href}>{r.pulse!.name} on Sector Pulse</Link>}
      </p>
      {r.sources.length > 0 && <Sources list={r.sources} title="This rule's sources" />}
    </li>
  );
}

function CompanyCard({ c }: { c: CompanyNote }) {
  return (
    <li className={`wdl-t wdl-co wdl-t-${c.effect}`}>
      <div className="wdl-t-head">
        <EffectTag e={c.effect} />
        <div className="wdl-t-name"><b><Link to={`/stocks/${encodeURIComponent(c.symbol)}`}>{c.name}</Link></b><span>Company note · {capFirst(c.basisLabel)}{c.industry ? ` · ${capFirst(c.industry)}` : ""}</span></div>
      </div>
      <p className="wdl-t-tends">Tends to {c.tends}.</p>
      <p className="wdl-t-why"><span>Why</span> {c.why}</p>
      {c.caveat && <p className="wdl-t-cav">{c.caveat}</p>}
      <p className="wdl-t-meta"><span>{c.strengthLabel}</span></p>
      <Sources list={c.sources} title="Source" />
    </li>
  );
}

function Reading({ d }: { d: Driver }) {
  const r = d.reading;
  if (!r) return <p className="wdl-read wdl-read-none">No single market price shows this driver; it is read from official releases and news.</p>;
  if (r.value == null) return <p className="wdl-read wdl-read-none"><b>{r.label}:</b> — {r.why}</p>;
  const ch = readingChange(r, short);
  return (
    <p className="wdl-read"><span className="wdl-read-l">{r.label}</span><b className="wdl-read-v">{readingValue(r)}</b>
      {ch && <span className={`wdl-read-c ${r.change! > 0 ? "up" : r.change! < 0 ? "down" : ""}`}>{ch}</span>}
      <span className="wdl-read-s">{[r.source, r.delay, r.asOf ? `as of ${day(r.asOf)}` : ""].filter(Boolean).map(afterDot).join(" · ")}</span></p>
  );
}

function Picker({ list, code, onPick }: { list: DriverSummary[]; code: string; onPick: (c: string) => void }) {
  const groups = byFamily(list);
  return (
    <section className="card wdl-pick" aria-labelledby="wdl-pick-h">
      <h2 id="wdl-pick-h">Choose a driver</h2>
      <label className="wdl-sel"><span className="sr-only">Driver</span>
        <select value={code} onChange={(e) => onPick(e.target.value)}>
          {groups.map(([fam, ds]) => <optgroup key={fam} label={fam}>{ds.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}</optgroup>)}
        </select></label>
      <div className="wdl-fams">
        {groups.map(([fam, ds]) => (
          <div key={fam} className="wdl-fam" role="group" aria-label={`${fam} drivers`}>
            <span className="wdl-fam-l">{fam}</span>
            <div className="wdl-chips">{ds.map((d) => (
              <button key={d.code} type="button" className="wdl-chip" aria-pressed={d.code === code} onClick={() => onPick(d.code)}>
                {d.name}<span className="wdl-chip-n" aria-label={`${d.counts.targets} sectors and industries`}>{d.counts.targets}</span></button>))}</div>
          </div>))}
      </div>
    </section>
  );
}

function DriverFlow({ d, effect, setEffect }: { d: Driver; effect: Effect | ""; setEffect: (e: Effect | "") => void }) {
  const chs = useMemo(() => filterChannels(d.channels, effect), [d.channels, effect]);
  return (
    <>
      <section className="card wdl-head" aria-labelledby="wdl-d-h">
        <div className="wdl-eyebrow">{d.familyLabel} · {capFirst(d.cadence)}</div>
        <h2 id="wdl-d-h">{d.name}</h2>
        <p className="wdl-what">{d.what}</p>
        <p className="wak-at"><AskWorldButton kind="driver" id={d.code} label={d.name} page={`/world/drivers/${encodeURIComponent(d.code)}`} text="Ask FinLit AI about this driver" /></p>{/* Part 20 */}
        <Reading d={d} />
        <ul className="wdl-counts" aria-label="This driver at a glance">
          <li><b>{d.counts.channels}</b> {d.counts.channels === 1 ? "channel" : "channels"}</li>
          <li><b>{d.counts.targets}</b> sectors and industries</li>
          {EFFECTS.map((e) => <li key={e} className={`wdl-c-${e}`}><i aria-hidden="true">{EFFECT_MARK[e]}</i><b>{d.counts[e]}</b> {EFFECT_WORD[e].toLowerCase()}{d.counts[e] === 1 || e === "mixed" ? "" : "s"}</li>)}
          {d.counts.companies > 0 && <li><b>{d.counts.companies}</b> company {d.counts.companies === 1 ? "note" : "notes"}</li>}
        </ul>
      </section>

      <section className="wdl-flowsec" aria-labelledby="wdl-flow-h">
        <div className="wdl-flow-top">
          <h2 id="wdl-flow-h">How it reaches Indian businesses</h2>
          <div className="seg wdl-seg" role="group" aria-label="Direction">
            <button type="button" aria-pressed={!effect} onClick={() => setEffect("")}>All</button>
            {EFFECTS.map((e) => <button key={e} type="button" aria-pressed={effect === e} disabled={!d.counts[e] && !d.channels.some((c) => c.companies.some((x) => x.effect === e))}
              onClick={() => setEffect(effect === e ? "" : e)}><i aria-hidden="true">{EFFECT_MARK[e]}</i> {EFFECT_WORD[e]}</button>)}
          </div>
        </div>
        <ol className="wdl-flow">
          <li className="wdl-node wdl-move"><span className="wdl-step">Driver</span><b>{d.moveLine}</b></li>
          {chs.map((c) => (
            <li key={c.code} className="wdl-node wdl-ch">
              <div className="wdl-ch-head">
                <span className="wdl-step">Channel</span>
                <h3>{c.name}</h3>
                {c.mechanismLabel.toLowerCase() !== c.name.toLowerCase() && <span className="wdl-mech">{c.mechanismLabel}</span>}
                <p>{c.line}</p>
              </div>
              <ul className="wdl-targets" aria-label={`Reached through ${c.name.toLowerCase()}`}>
                {c.rules.map((r) => <TargetCard key={r.id} r={r} />)}
                {c.companies.map((x) => <CompanyCard key={`c${x.id}`} c={x} />)}
              </ul>
            </li>))}
          {!chs.length && <li className="wdl-none">No rule of this driver has that direction. Choose All to see every channel.</li>}
        </ol>
        {d.note && <p className="wdl-note"><b>Keep in mind:</b> {d.note}</p>}
      </section>
    </>
  );
}

function BySector() {
  const [params, setParams] = useSearchParams();
  const q = useWorldSectors(true);
  const list = q.data?.sectors || [];
  const pick = params.get("sector") || list[0]?.sector || "";
  const s = list.find((x) => x.sector === pick);
  return (
    <section className="card wdl-sec" aria-labelledby="wdl-sec-h">
      <h2 id="wdl-sec-h">Which drivers reach a sector</h2>
      {q.isLoading ? <div className="skeleton" style={{ height: 160 }} /> : q.isError ? <p className="formerr" role="alert">The sector list could not be loaded. Please try again shortly.</p> : (<>
        <label className="wdl-sel wdl-sel-show"><span>NSE sector</span>
          <select value={pick} onChange={(e) => { const n = new URLSearchParams(params); n.set("sector", e.target.value); setParams(n, { replace: true }); }}>
            {list.map((x) => <option key={x.sector} value={x.sector}>{x.sector} ({x.counts.drivers})</option>)}
          </select></label>
        {s && <>
          <p className="wdl-sec-sum">{plural(s.counts.drivers, "driver")} reach {s.sector} through {plural(s.rules.length, "rule")}:{" "}
            {EFFECTS.filter((e) => s.counts[e]).map((e) => `${s.counts[e]} ${EFFECT_WORD[e].toLowerCase()}`).join(", ")}.</p>
          <ul className="wdl-sec-list">
            {s.rules.map((r, i) => (
              <li key={`${r.driver}-${r.channel}-${r.name}-${i}`}>
                <EffectTag e={r.effect} />
                <div><Link to={`/world/drivers/${r.driver}`}><b>{r.driverName}</b></Link><span> · {capFirst(r.channelName)} · {capFirst(r.name)}</span><p>{r.line}</p></div>
              </li>))}
          </ul>
        </>}
      </>)}
    </section>
  );
}

function HowToRead({ reverse, disclaimer }: { reverse: string; disclaimer: string }) {
  return (
    <section className="card wdl-box" aria-labelledby="wdl-how-h">
      <h2 id="wdl-how-h">How to read this</h2>
      <ul className="wdl-legend">
        <li><EffectTag e="tailwind" /> tends to help the business through that channel</li>
        <li><EffectTag e="headwind" /> tends to weigh on it</li>
        <li><EffectTag e="mixed" /> pulls both ways; the net depends on the company</li>
      </ul>
      <p><b>Direct link</b>: a main cost or revenue line moves at once. <b>Clear link</b>: it moves, with a lag or in part. <b>Indirect link</b>: through demand, flows or prices further along.</p>
      <p>{reverse}</p>
      <p className="wdl-disc">{withFixed(disclaimer)}</p>
    </section>
  );
}

export function WorldDriversPage() {
  useDocTitle("Driver library", DRIVERS_LINE);
  const { code: routeCode } = useParams();
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const view = params.get("view") === "sectors" ? "sectors" : "drivers";
  const effect = (EFFECTS.includes(params.get("effect") as Effect) ? params.get("effect") : "") as Effect | "";
  const status = useWorldStatus();
  const open = status.isError || !!status.data?.desk;             // if the status cannot be read, the list's own answer decides
  const list = useDrivers(open);
  const all = useMemo(() => list.data?.drivers || [], [list.data]);
  const code = routeCode || (all.some((d) => d.code === DEFAULT) ? DEFAULT : all[0]?.code || "");
  const one = useDriver(list.isSuccess ? code : "");
  const closed = (!!status.data && !status.data.desk) || list.error?.status === 403;
  const setQ = (patch: Record<string, string>) => {
    const n = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) { if (v) n.set(k, v); else n.delete(k); }
    setParams(n, { replace: true });
  };
  const pick = (c: string) => nav(`/world/drivers/${c}${view === "sectors" ? "?view=sectors" : ""}`);

  return (
    <div className="wrap wdl">
      <PageHeader plan="free" title="Driver library" eyebrow="Global Desk" description={DRIVERS_HEAD} links={["/world/sources", "/sectors", "/markets"]} learn={false} />
      {status.data?.adminOnly && <p className="wdl-admin" role="note">Administrators only: members see this page once the Global Desk switch is on (Console › Data health › Feature switches).</p>}
      {status.isLoading || (open && list.isLoading) ? <div className="skeleton" style={{ height: 360 }} />
        : closed ? (
          <section className="card wdl-closed"><h2>The Global Desk is not open yet</h2>
            <p>The driver library shows how world events reach Indian sectors. It opens with the rest of the Global Desk; the sources it will read are listed now.</p>
            <Link className="btn" to="/world/sources">See the Global Desk sources</Link></section>)
        : list.isError ? <div className="formerr" role="alert">The driver library could not be loaded. Please try again shortly.</div>
        : !all.length ? <section className="card wdl-closed"><h2>No drivers yet</h2><p>The library is written when the server starts; please try again in a minute.</p></section>
        : (<>
          <ul className="wdl-glance" aria-label="The library at a glance">
            <li><b>{list.data!.counts.drivers}</b><span>drivers</span></li>
            <li><b>{list.data!.channels.length}</b><span>channels</span></li>
            <li><b>{list.data!.counts.sectors}</b><span>NSE sectors reached</span></li>
            <li><b>{list.data!.counts.rules}</b><span>rules</span></li>
          </ul>
          <div className="seg wdl-view" role="tablist" aria-label="View">
            <button type="button" role="tab" aria-selected={view === "drivers"} onClick={() => setQ({ view: "", sector: "" })}>By driver</button>
            <button type="button" role="tab" aria-selected={view === "sectors"} onClick={() => setQ({ view: "sectors" })}>By sector</button>
          </div>
          <div className="wdl-grid">
            <div className="wdl-main">
              {view === "sectors" ? <BySector /> : (<>
                <Picker list={all} code={code} onPick={pick} />
                {one.isLoading ? <div className="skeleton" style={{ height: 420 }} />
                  : one.error?.status === 404 ? <section className="card wdl-closed"><h2>No such driver</h2><p>Choose one of the drivers above.</p></section>
                  : one.isError ? <div className="formerr" role="alert">This driver could not be loaded. Please try again shortly.</div>
                  : one.data ? <DriverFlow d={one.data.driver} effect={effect} setEffect={(e) => setQ({ effect: e })} /> : null}
              </>)}
            </div>
            <aside className="wdl-side">
              {view === "drivers" && one.data && <section className="card wdl-box" aria-labelledby="wdl-src-h">
                <h2 id="wdl-src-h">About this card</h2>
                <Sources list={one.data.driver.sources} title="Sources for this driver" />
                {one.data.driver.events.length > 0 && <div className="wdl-ev"><h3>Events that move it</h3>
                  <ul>{one.data.driver.events.map((e) => <li key={e.code}>{e.name}</li>)}</ul></div>}
                <p className="wdl-rev">Written and checked by the {one.data.driver.reviewedBy}{one.data.driver.reviewedAt ? `; last reviewed ${day(one.data.driver.reviewedAt)}` : ""}. Never written by AI.</p>
              </section>}
              <HowToRead reverse={list.data!.reverseNote} disclaimer={list.data!.disclaimer} />
            </aside>
          </div>
        </>)}
    </div>
  );
}
