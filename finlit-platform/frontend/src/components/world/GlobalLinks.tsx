// Global links (Global Desk Part 18, docs/WORLD.md D113-D116, task #647): the world drivers and the Global Desk stories of the last 7 days that
// reach this company, Sector Pulse group or fund, and HOW each reaches it. Shown on the company report (inside section 15, after the macro
// outlook), on every Sector Pulse industry and sector page, on the fund report (Portfolio section) and on the ETF page (after its holdings).
// Loaded on its own (components/world/GlobalLinksSlot.tsx lazy-loads this file once the desk is open to the reader and the block is near the
// screen), from its own cached route (lib/worldLinks.ts). The server cuts each part to the reader's plan and says what it took out; this file
// prints what it gets and every blank with its reason. "Exposure, not a forecast". Describes; never advises. Styles: wgl-* in
// styles/world-links.css.
import { useEffect, useId, useRef, useState } from "react";
import { Link } from "react-router";
import { withFixed } from "../../lib/pageDisclaimer";
import { trueMinus } from "../../lib/format";
import { EFFECT_MARK } from "../../lib/worldDrivers";
import { pct, planLock, sourceLine, useWorldLinks, type LinkCard, type LinkDriver, type LinkFact, type LinkLock, type LinkStory, type LinksKind, type LinksView } from "../../lib/worldLinks";
import "../../styles/world-links.css";
import { AskWorldButton } from "./AskWorld";
import { TabGroup } from "../TabGroup";
import { NoteDot } from "../DotNote";
import { Tip } from "../sectors/pack/Common";
import { statsTable, type StatCell } from "../../lib/worldStats";
/** The page a links block sits on, sent with a FinLit AI question asked from it (Part 20). */
const LINK_PAGE: Record<LinksKind, (id: string) => string> = { stock: (i) => `/stocks/${encodeURIComponent(i)}`, sector: (i) => `/sectors/${encodeURIComponent(i)}`, fund: (i) => `/funds/${encodeURIComponent(i)}`, etf: (i) => `/etfs/${encodeURIComponent(i)}` };

const HOW_CLASS: Record<string, string> = { direct: "wgl-how-direct", filing: "wgl-how-filing", rule: "wgl-how-rule" };
const ACTIVE_LIMIT = 6;

function Source({ f }: { f: LinkFact }) {
  const t = sourceLine(f);
  return f.source.url ? <a href={f.source.url} target="_blank" rel="noopener noreferrer">{t}</a> : <span>{t}</span>;
}

function FactRow({ f, showCompany }: { f: LinkFact; showCompany?: boolean }) {
  return (
    <li className="wgl-fact">
      <p className="wgl-fact-l">{showCompany && f.company ? <>{f.href ? <Link to={f.href}>{f.company}</Link> : f.company}: </> : null}{f.label}: <b>{f.shown}</b></p>
      <p className="wgl-src"><Source f={f} />{f.source.quote ? <q className="wgl-q">{f.source.quote}</q> : null}</p>
    </li>
  );
}

function CardLines({ c }: { c: LinkCard }) {
  return (
    <div className="wgl-card">
      <p className="wgl-card-h"><Link to={c.href}>Impact card</Link><span className={c.reviewed ? "wgl-lab wgl-lab-rev" : "wgl-lab"}>{c.label}</span>{c.tierLabel && <span className="wgl-lab">{c.tierLabel}</span>}</p>
      <ul className="wgl-plain">
        {c.sectors.map((s, i) => <li key={`s${i}`}><span className="wgl-muted">{s.driverName}, {s.target}:</span> {trueMinus(s.text)}</li>)}
        {c.companies.map((s, i) => <li key={`c${i}`}>{trueMinus(s.text)}</li>)}
      </ul>
    </div>
  );
}

function StoryRow({ s }: { s: LinkStory }) {
  return (
    <li className="wgl-story">
      <div className="wgl-story-h">
        <span className={`wgl-how ${HOW_CLASS[s.how] || ""}`}>{s.links[0]?.kindLabel}</span>
        <Link className="wgl-story-t" to={s.href}>{s.title}</Link>
      </div>
      <p className="wgl-meta">{[s.outlet, s.outlets && s.outlets > 1 ? `${s.outlets} outlets` : null, s.lastSeenText].filter(Boolean).join(" · ")}</p>
      <ul className="wgl-via">{s.links.map((x, i) => <li key={i}>{trueMinus(x.line)}</li>)}</ul>
      {(s.cards || []).map((c, i) => <CardLines key={i} c={c} />)}
    </li>
  );
}

function DriverRow({ d, view }: { d: LinkDriver; view: LinksView }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const fund = view.kind === "fund" || view.kind === "etf";
  return (
    <li className="wgl-d" id={id}>
      <div className="wgl-d-h">
        <Link className="wgl-d-name" to={d.href}>{d.name}</Link>
        {d.family && <span className="wgl-muted">{d.family}</span>}
        <span className={d.active ? "wgl-state wgl-state-on" : "wgl-state"}>{d.activeText}</span>
        {d.deskHref && <Link className="wgl-small" to={d.deskHref}>Open on the desk</Link>}
      </div>
      {fund && d.shareLine && <p className="wgl-share"><b>{pct(d.share || 0)}</b> {d.shareLine.replace(/^(under )?[\d.]+% /, "")}</p>}
      {d.heat.map((h) => (
        <p key={h.sectorCode} className="wgl-heat" title={view.labels?.heat}>
          <span className={`wgl-heat-b wgl-step-${h.step}`} aria-hidden="true" />
          <span>Sector heat for {h.sector}, last 7 days: <b>{h.intensity}</b> of 100 ({h.label})</span>
        </p>
      ))}
      {d.routes.length > 0 && (
        <ul className="wgl-routes">
          {d.routes.slice(0, open ? undefined : 2).map((r, i) => (
            <li key={`${r.code}${i}`} className={`wgl-r wgl-r-${r.effect || "mixed"}`}>
              <p className="wgl-r-h">
                {r.effect && <span className={`wgl-eff wgl-eff-${r.effect}`}><i aria-hidden="true">{EFFECT_MARK[r.effect]}</i>{r.effectLabel}</span>}
                <span><b>{r.target}</b> <span className="wgl-muted">{r.level}{r.level !== "Sector" && r.sector ? ` in ${r.sector}` : ""} · {r.channel} · {r.strengthLabel}</span></span>
              </p>
              <p className="wgl-r-line">{r.line}</p>
              {open && r.why && <p className="wgl-r-why"><span>Why</span> {r.why}</p>}
              {open && r.caveat && <p className="wgl-r-cav">{r.caveat}</p>}
            </li>
          ))}
        </ul>
      )}
      {fund && d.holdings && d.holdings.length > 0 && (
        <ul className="wgl-hold" aria-label={`Holdings ${d.name} reaches`}>
          {d.holdings.slice(0, open ? undefined : 3).map((h) => (
            <li key={h.name}><span>{h.href ? <Link to={h.href}>{h.name}</Link> : h.name}</span><span className="wgl-muted">{h.via}</span><b>{pct(h.share)}</b></li>
          ))}
        </ul>
      )}
      {fund && d.disclosedLine && <p className="wgl-small wgl-muted">{d.disclosedLine}</p>}
      {d.facts.length > 0 && (
        <ul className="wgl-plain wgl-dfacts">{d.facts.map((f, i) => <li key={i}>{f.via}{f.source.url && <> · <Source f={f} /></>}</li>)}</ul>
      )}
      {d.notes.map((n, i) => <p key={i} className="wgl-note"><span className="wgl-lab">{n.basisLabel}</span> {trueMinus(n.line)}</p>)}
      {(d.routes.length > 2 || d.moreRoutes > 0 || (d.holdings?.length || 0) > 3 || d.routes.some((r) => r.why || r.caveat)) && (
        <button type="button" className="wgl-more" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
          {open ? "Show less" : "Show every route, why and caveat"}
        </button>
      )}
      {open && d.moreRoutes > 0 && <p className="wgl-small wgl-muted">{d.moreRoutes} more on <Link to={d.href}>the driver's card</Link>.</p>}
      {open && (d.moreHoldings || 0) > 0 && <p className="wgl-small wgl-muted">{d.moreHoldings} more holdings reached.</p>}
    </li>
  );
}

function Lock({ l }: { l: LinkLock }) {
  return <p className="wgl-lock"><span className="wgl-lab">Plan</span> {l.detail} <Link to="/plans">See the plans</Link></p>;
}

function Body({ v }: { v: LinksView }) {
  const active = v.drivers.filter((d) => d.active);
  const quiet = v.drivers.filter((d) => !d.active);
  const [allActive, setAllActive] = useState(false);
  const fund = v.kind === "fund" || v.kind === "etf";
  const place = v.place;
  return (
    <>
      <p className="wgl-line">{v.line}</p>
      {place && (place.sector || place.nodes) && (
        <p className="wgl-place">{place.nodes ? place.nodes.map((n) => `${n.name} (${n.level.toLowerCase()})`).join(" · ")
          : [place.sector, place.industry, place.basicIndustry].filter(Boolean).join(" › ")}</p>
      )}
      {v.placeWhy && <p className="wgl-why">{v.placeWhy}</p>}
      {fund && v.coverage && (
        <div className="wgl-cover">
          <div className="wgl-bar" role="img" aria-label={v.coverage.line}>
            <span className="wgl-bar-placed" style={{ width: `${Math.max(0, Math.min(100, v.coverage.placed))}%` }} />
            <span className="wgl-bar-abroad" style={{ width: `${Math.max(0, Math.min(100, v.coverage.abroad))}%` }} />
            <span className="wgl-bar-unplaced" style={{ width: `${Math.max(0, Math.min(100, v.coverage.unplaced))}%` }} />
          </div>
          <p className="wgl-small">{v.coverage.line}</p>
          {v.portfolio?.asOf && <p className="wgl-small wgl-muted">Portfolio of {v.portfolio.asOf}{v.portfolio.source ? `, ${v.portfolio.source}` : ""}.</p>}
        </div>
      )}

      <section className="wgl-sec" aria-label="Stories in the last 7 days">
        <h3 className="wgl-h">Stories in the last 7 days</h3>
        {v.stories.length ? <ul className="wgl-stories">{v.stories.map((s) => <StoryRow key={s.id} s={s} />)}</ul>
          : <p className="wgl-empty">{v.storiesEmpty}</p>}
        {v.moreStories > 0 && <p className="wgl-small">{v.moreStories} more linked stories{v.deskHref ? <> on <Link to={v.deskHref}>the Global Desk</Link></> : null}.</p>}
        {v.locked.company && (v.locked.company.stories || 0) > 0 && (
          <p className="wgl-small wgl-muted">{v.locked.company.stories} more {v.locked.company.stories === 1 ? "story names" : "stories name"} the company or {v.locked.company.stories === 1 ? "links" : "link"} through its own reports.</p>
        )}
      </section>

      <section className="wgl-sec" aria-label="Drivers that reach it">
        <h3 className="wgl-h">Drivers that reach {fund ? "this fund's shares" : v.name}</h3>
        {v.driversWhy && <p className="wgl-why">{v.driversWhy}</p>}
        {active.length > 0 && <>
          <p className="wgl-sub">Active in the last 7 days</p>
          <ul className="wgl-ds">{active.slice(0, allActive ? undefined : ACTIVE_LIMIT).map((d) => <DriverRow key={d.code} d={d} view={v} />)}</ul>
          {active.length > ACTIVE_LIMIT && <button type="button" className="wgl-more" onClick={() => setAllActive(!allActive)}>{allActive ? "Show fewer" : `Show all ${active.length}`}</button>}
        </>}
        {quiet.length > 0 && (
          <details className="wgl-quiet">
            <summary>Quiet in the last 7 days ({quiet.length})</summary>
            <ul className="wgl-ds">{quiet.map((d) => <DriverRow key={d.code} d={d} view={v} />)}</ul>
          </details>
        )}
      </section>

      {!fund && (
        <section className="wgl-sec" aria-label="Disclosed exposure">
          <h3 className="wgl-h">{v.kind === "sector" ? "Figures its companies disclose" : "Disclosed exposure"}</h3>
          {v.facts && v.facts.length > 0 ? <>
            <ul className="wgl-facts">{v.facts.map((f, i) => <FactRow key={i} f={f} showCompany={v.kind === "sector"} />)}</ul>
            {v.labels?.fact && <p className="wgl-small wgl-muted">{v.labels.fact}</p>}
          </> : v.factsWhy ? <p className="wgl-why">{v.factsWhy}</p> : null}
          {v.defaults && v.defaults.length > 0 && (
            <details className="wgl-quiet">
              <summary>Industry defaults ({v.defaults.length})</summary>
              <ul className="wgl-plain">{v.defaults.map((d, i) => <li key={i}><span className="wgl-lab">{d.basisLabel}</span> {d.line}</li>)}</ul>
              {v.labels?.default && <p className="wgl-small wgl-muted">{v.labels.default}</p>}
            </details>
          )}
          {v.exposureHref && v.facts && v.facts.length > 0 && <p className="wgl-small"><Link to={v.exposureHref}>Every year's figures with their quotes</Link></p>}
        </section>
      )}

      {v.stats && (v.stats.sector || v.stats.company) && (
        <section className="wgl-sec" aria-label="Statistics">
          <h3 className="wgl-h">Statistics <span className="wgl-lab">{v.stats.caption}</span></h3>
          {v.stats.sector && <>
            <p className="wgl-sub">{v.stats.sector.name ? `FinLit sector: ${v.stats.sector.name}` : "FinLit sector"}</p>
            {v.stats.sector.why ? <p className="wgl-why">{trueMinus(v.stats.sector.why)}</p>
              : <ul className="wgl-plain wgl-stats">{[...v.stats.sector.rows, ...v.stats.sector.analogs].map((r, i) => <li key={i}>{trueMinus(r.line)}</li>)}</ul>}
          </>}
          {v.stats.company && <>
            <p className="wgl-sub">This company</p>
            {v.stats.company.rows.length || v.stats.company.events.length
              ? <ul className="wgl-plain wgl-stats">{[...v.stats.company.rows, ...v.stats.company.events].map((r, i) => <li key={i}>{trueMinus(r.line)}</li>)}</ul>
              : <p className="wgl-why">{v.stats.company.why}</p>}
          </>}
        </section>
      )}

      {(v.locked.company || v.locked.gold || v.locked.platinum) && (
        <div className="wgl-locks">{[v.locked.company, v.locked.gold, v.locked.platinum].filter(Boolean).map((l, i) => <Lock key={i} l={l!} />)}</div>
      )}

      <details className="wgl-method">
        <summary>How links are found</summary>
        <ul className="wgl-plain">{v.method.map((m, i) => <li key={i}>{m}</li>)}</ul>
        {v.reverseNote && <p className="wgl-small wgl-muted">{v.reverseNote}</p>}
      </details>
      <p className="wgl-asof">As of {v.asOfIst} IST · {v.windowLabel}</p>
      <p className="wgl-disc">{withFixed(v.disclaimer)}</p>
    </>
  );
}

/* ---- The company report's layout (task #725, report pack of 14 Dec 2026, changes 33, 35, 36, 37, 56, 58). Only on the company report (kind "stock");
   sector, fund and ETF pages keep Body above. The parts sit in tabs (33), four tiles say how many of each there are and open that tab (37), the intro
   is one line with the full text behind a grey dot (56), stories are calm one-line rows, the first 5 shown (35, 58), and the statistics are one table
   (36, lib/worldStats.ts). "How links are found" is a grey dot by the title (33). */
const STORY_FIRST = 5;

function StoryLine({ s, same }: { s: LinkStory; same: boolean }) {
  const via = s.links.filter((x) => !(x.kind === "direct" && /^The story's reports name /.test(x.line)));
  const hidden = s.links.filter((x) => !via.includes(x)).map((x) => trueMinus(x.line)).join(" ");
  return (
    <li className="wgl-story">
      <div className="wgl-story-h" title={hidden || undefined}>
        {!same && <span className={`wgl-how ${HOW_CLASS[s.how] || ""}`}>{s.links[0]?.kindLabel}</span>}
        <Link className="wgl-story-t" to={s.href}>{s.title}</Link>
        <span className="fx-so">{s.outlets && s.outlets > 1 ? `${s.outlets} outlets` : s.outlet || "1 outlet"}</span>
        <span className="fx-stm">{s.lastSeenText}</span>
      </div>
      {via.length > 0 && <ul className="wgl-via">{via.map((x, i) => <li key={i}>{trueMinus(x.line)}</li>)}</ul>}
      {(s.cards || []).map((c, i) => <CardLines key={i} c={c} />)}
    </li>
  );
}

function StatCellView({ c }: { c: StatCell | null }) {
  if (!c) return <div className="fx-sc"><div className="fx-sc-t"><span className="fx-sc-na">—</span></div><small>Not worked out for this</small></div>;
  return (
    <div className={"fx-sc" + (c.small ? " fx-sc-small" : "")}>
      <div className="fx-sc-t">
        <b>{c.big}</b>
        {c.verdict && <span className={`fx-v fx-v-${c.verdict[1]}`}>{c.verdict[0]}</span>}
        <span className="fx-sc-i"><Tip text={c.line} label="The full sentence" /></span>
      </div>
      <small>{c.sub}</small>
    </div>
  );
}

function ReportBody({ v }: { v: LinksView }) {
  const [tab, setTab] = useState("stories");
  const [allStories, setAllStories] = useState(false);
  const [allActive, setAllActive] = useState(false);
  const active = v.drivers.filter((d) => d.active), quiet = v.drivers.filter((d) => !d.active);
  const place = v.place;
  const table = statsTable(v.stats, v.name);
  const hasStats = !!(v.stats && (v.stats.sector || v.stats.company));
  const labels = Array.from(new Set(v.stories.map((s) => s.links[0]?.kindLabel || "")));
  const same = v.stories.length > 1 && labels.length === 1 && !!labels[0];
  const shown = allStories ? v.stories : v.stories.slice(0, STORY_FIRST);
  const facts = v.facts?.length || 0, defaults = v.defaults?.length || 0;
  const tiles: { key: string; n: number; text: string }[] = [
    { key: "stories", n: v.stories.length + (v.moreStories || 0), text: `${v.stories.length + (v.moreStories || 0) === 1 ? "story" : "stories"} in the last 7 days` },
    { key: "drivers", n: v.drivers.length, text: `${v.drivers.length === 1 ? "driver" : "drivers"}, ${!active.length ? (v.drivers.length === 1 ? "quiet this week" : "all quiet this week") : `${active.length} active${quiet.length ? `, ${quiet.length} quiet` : ""} this week`}` },
    { key: "exposure", n: facts, text: facts ? `disclosed ${facts === 1 ? "figure" : "figures"}` : `disclosed figures checked yet${defaults ? ` (${defaults} industry ${defaults === 1 ? "default" : "defaults"} used)` : ""}` },
  ];
  if (hasStats) tiles.push({ key: "stats", n: table?.readable ?? 0, text: `readable ${(table?.readable ?? 0) === 1 ? "statistic" : "statistics"}${table?.tooFew ? `, ${table.tooFew} with too few cases` : ""}` });
  // the tabs scroll into view on the next frame; that frame is cancelled when the report goes (or another tile is tapped first), and a browser without
  // scrollIntoView (jsdom in the tests) is skipped: an uncancelled frame threw there after a test and failed the run (22 Dec 2026)
  const frame = useRef<number | null>(null);
  useEffect(() => () => { if (frame.current !== null) cancelAnimationFrame(frame.current); }, []);
  const pick = (k: string) => {
    setTab(k);
    if (frame.current !== null) cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => { frame.current = null; document.getElementById("wgl-parts")?.scrollIntoView?.({ block: "nearest" }); });
  };

  const stories = (
    <section className="wgl-sec fx-gcard" aria-label="Stories in the last 7 days">
      <h3 className="wgl-h">Stories in the last 7 days{same && <span className="fx-st-all">{labels[0].replace(/^Names /, "All name ").replace(/^Linked /, "All linked ")}</span>}</h3>
      {v.stories.length ? <ul className={"wgl-stories fx-st2" + (same ? " fx-st-same" : "")}>{shown.map((s) => <StoryLine key={s.id} s={s} same={same} />)}</ul>
        : <p className="wgl-empty">{v.storiesEmpty}</p>}
      {v.stories.length > STORY_FIRST && (
        <button type="button" className="wgl-more fx-st-btn" aria-expanded={allStories} onClick={() => setAllStories(!allStories)}>
          {allStories ? "Show fewer stories" : `Show ${v.stories.length - STORY_FIRST} more ${v.stories.length - STORY_FIRST === 1 ? "story" : "stories"}`}
        </button>
      )}
      {v.moreStories > 0 && <p className="wgl-small">{v.moreStories} more linked stories{v.deskHref ? <> on <Link to={v.deskHref}>the Global Desk</Link></> : null}.</p>}
      {v.locked.company && (v.locked.company.stories || 0) > 0 && (
        <p className="wgl-small wgl-muted">{v.locked.company.stories} more {v.locked.company.stories === 1 ? "story names" : "stories name"} the company or {v.locked.company.stories === 1 ? "links" : "link"} through its own reports.</p>
      )}
    </section>
  );
  const drivers = (
    <section className="wgl-sec fx-gcard" aria-label="Drivers that reach it">
      <h3 className="wgl-h">Drivers that reach {v.name}</h3>
      {v.driversWhy && <p className="wgl-why">{v.driversWhy}</p>}
      {active.length > 0 && <>
        <p className="wgl-sub">Active in the last 7 days</p>
        <ul className="wgl-ds">{active.slice(0, allActive ? undefined : ACTIVE_LIMIT).map((d) => <DriverRow key={d.code} d={d} view={v} />)}</ul>
        {active.length > ACTIVE_LIMIT && <button type="button" className="wgl-more" onClick={() => setAllActive(!allActive)}>{allActive ? "Show fewer" : `Show all ${active.length}`}</button>}
      </>}
      {quiet.length > 0 && (
        <details className="wgl-quiet" open={!active.length || undefined}>
          <summary>Quiet in the last 7 days ({quiet.length})</summary>
          <ul className="wgl-ds">{quiet.map((d) => <DriverRow key={d.code} d={d} view={v} />)}</ul>
        </details>
      )}
    </section>
  );
  const exposure = (
    <section className="wgl-sec fx-gcard" aria-label="Disclosed exposure">
      <h3 className="wgl-h">Disclosed exposure</h3>
      {facts > 0 ? <>
        <ul className="wgl-facts">{v.facts!.map((f, i) => <FactRow key={i} f={f} />)}</ul>
        {v.labels?.fact && <p className="wgl-small wgl-muted">{v.labels.fact}</p>}
      </> : v.factsWhy ? <p className="wgl-why">{v.factsWhy}</p> : null}
      {defaults > 0 && (
        <details className="wgl-quiet">
          <summary>Industry defaults ({defaults})</summary>
          <ul className="wgl-plain">{v.defaults!.map((d, i) => <li key={i}><span className="wgl-lab">{d.basisLabel}</span> {d.line}</li>)}</ul>
          {v.labels?.default && <p className="wgl-small wgl-muted">{v.labels.default}</p>}
        </details>
      )}
      {v.exposureHref && facts > 0 && <p className="wgl-small"><Link to={v.exposureHref}>Every year's figures with their quotes</Link></p>}
    </section>
  );
  const stats = hasStats ? (
    <section className="wgl-sec fx-gcard" aria-label="Statistics">
      <h3 className="wgl-h">Statistics <span className="wgl-lab">{v.stats!.caption}</span></h3>
      {table ? <>
        {table.summary && <p className="fx-st-sum">{table.summary}</p>}
        <div className="fx-st-t" role="table" aria-label="Statistics, one check per row" style={{ ["--fx-cols" as string]: table.cols.length }}>
          <div className="fx-st-r fx-st-hd" role="row"><span role="columnheader">Check</span>{table.cols.map((c) => <span key={c.name} role="columnheader">{c.name}</span>)}</div>
          {table.rows.map((r) => (
            <div key={r.key} className="fx-st-r" role="row">
              <span className="fx-st-l" role="rowheader">{r.label}</span>
              {r.cells.map((c, i) => <div key={i} role="cell" data-h={table.cols[i].name}><span className="fx-st-ph">{table.cols[i].name}</span><StatCellView c={c} /></div>)}
            </div>
          ))}
        </div>
        {table.other.length > 0 && <ul className="wgl-plain wgl-stats fx-st-other">{table.other.map((l, i) => <li key={i}>{l}</li>)}</ul>}
      </> : null}
      {v.stats!.sector?.why && <p className="wgl-why">{v.stats!.sector.name ? `FinLit sector: ${v.stats!.sector.name}. ` : ""}{trueMinus(v.stats!.sector.why)}</p>}
      {v.stats!.company && !v.stats!.company.rows.length && !v.stats!.company.events.length && v.stats!.company.why && <p className="wgl-why">This company: {v.stats!.company.why}</p>}
    </section>
  ) : null;
  const views = [
    { key: "stories", label: "Stories", content: stories },
    { key: "drivers", label: "Drivers", content: drivers },
    { key: "exposure", label: "Disclosed exposure", content: exposure },
    ...(stats ? [{ key: "stats", label: "Statistics", content: stats }] : []),
  ];
  const short = `World drivers that reach ${v.name}, and the last 7 days of linked stories.`;
  return (
    <>
      <p className="wgl-line">{short}<NoteDot title="About Global links" label="About Global links"><p>{v.line}</p></NoteDot></p>
      {place && (place.sector || place.nodes) && (
        <p className="wgl-place">{place.nodes ? place.nodes.map((n) => `${n.name} (${n.level.toLowerCase()})`).join(" · ")
          : [place.sector, place.industry, place.basicIndustry].filter(Boolean).join(" › ")}</p>
      )}
      {v.placeWhy && <p className="wgl-why">{v.placeWhy}</p>}
      <div className="fx-gsum" role="group" aria-label="Global links at a glance">
        {tiles.map((t) => <button key={t.key} type="button" className="fx-gt" aria-controls="wgl-parts" onClick={() => pick(t.key)}><b>{t.n}</b><span>{t.text}</span></button>)}
      </div>
      <div id="wgl-parts" className="fx-gtabs fx-ggrid fx-gpanels">
        <TabGroup views={views} label="Global links parts" value={tab} onChange={setTab} next={false} noun="parts" hint="Tap a part to open it" numbered={false} />
      </div>
      {(v.locked.company || v.locked.gold || v.locked.platinum) && (
        <div className="wgl-locks">{[v.locked.company, v.locked.gold, v.locked.platinum].filter(Boolean).map((l, i) => <Lock key={i} l={l!} />)}</div>
      )}
      <p className="wgl-asof">As of {v.asOfIst} IST · {v.windowLabel}</p>
      <p className="wgl-disc">{withFixed(v.disclaimer)}</p>
    </>
  );
}

export default function GlobalLinks({ kind, id, show, adminOnly }: { kind: LinksKind; id: string; show?: string | null; adminOnly?: boolean }) {
  const q = useWorldLinks(kind, id, true, show);
  const lock = planLock(q.error);
  const v = q.data;
  const report = kind === "stock";
  return (
    <section className={"card wgl" + (report ? " fx-gtop" : "")} id="global" aria-labelledby={`wgl-h-${kind}`}>
      <div className="wgl-top">
        <h2 id={`wgl-h-${kind}`} className="wgl-title">Global links{report && v && (
          <NoteDot title="How links are found" label="How links are found">
            <ul className="wgl-plain">{v.method.map((m, i) => <li key={i}>{m}</li>)}</ul>
            {v.reverseNote && <p>{v.reverseNote}</p>}
          </NoteDot>
        )}</h2>
        <span className="wgl-label">Exposure, not a forecast</span>
        {adminOnly && <span className="wgl-admin">Administrators only</span>}
        {/* Global Desk Part 20 (task #649): FinLit AI about these links, the question sent with this page */}
        <AskWorldButton kind="links" id={`${kind}:${id}`} label={v?.name || id} page={LINK_PAGE[kind](id)} text="Ask FinLit AI about these links" />
      </div>
      {q.isLoading ? <div className="wgl-skel skel" aria-busy="true" aria-label="Loading global links" />
        : lock ? <div className="wgl-lockcard"><p>{lock.detail}</p><Link className="btn" to="/plans">See the plans</Link></div>
        : q.isError || !v ? <p className="wgl-why">{q.error?.status === 404 ? (q.error.message || "FinLit holds no global links for this page.") : "Global links could not be loaded right now."}</p>
        : report ? <ReportBody v={v} /> : <Body v={v} />}
    </section>
  );
}
