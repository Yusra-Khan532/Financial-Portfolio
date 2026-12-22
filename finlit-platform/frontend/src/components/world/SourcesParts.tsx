// Task #572 (the owner, 7 Dec 2026: "more interactive way, more understanding way"): the pieces of the Global Desk sources page
// (pages/WorldSources.tsx). The page answers three questions in order: what does the desk read, is it working now, and where does each figure
// come from and what stands behind it. Styles: styles/world.css (wd- classes). Data and plain states: lib/world.ts.
import { useState, type ReactNode } from "react";
import { safeUrl } from "../../lib/safe";
import { BANDS, STATES, agoText, bandOf, regionName, stateOf, type BandId, type StateKey, type WorldArea, type WorldSource, type WorldTopic } from "../../lib/world";
import { capFirst } from "../../lib/dots";

const nf = (n: number) => n.toLocaleString("en-IN");

/** A state as a word with a dot; the dot's shape differs by tone too (filled, ring, half), so colour is never the only signal. */
export function StatePill({ k, small }: { k: StateKey; small?: boolean }) {
  const s = STATES[k];
  return <span className={`wd-pill wd-t-${s.tone}${small ? " wd-pill-s" : ""}`}><i aria-hidden="true" />{s.label}</span>;
}

// ------------------------------------------------------------------------------------------------ at a glance
export interface GlanceProps { live: number; coming: number; topics: number; liveTopics: number; regions: number; newest: WorldSource | null;
  state: "" | "live" | "coming"; onState: (v: "" | "live" | "coming") => void; onTopics: () => void; onRegions: () => void }
export function Glance(p: GlanceProps) {
  const tile = (key: string, n: number, label: string, line: string, on: boolean, act: () => void, aria: string) => (
    <li key={key}><button type="button" className={`wd-tile wd-tile-${key}`} aria-pressed={on} onClick={act} aria-label={aria}>
      <span className="wd-tile-n">{nf(n)}</span><span className="wd-tile-l">{label}</span><span className="wd-tile-s">{line}</span>
    </button></li>);
  return (
    <section className="wd-glance" aria-labelledby="wd-glance-h">
      <h2 id="wd-glance-h" className="sr-only">At a glance</h2>
      <ul className="wd-tiles">
        {tile("live", p.live, "Live now", "sources FinLit reads today", p.state === "live", () => p.onState(p.state === "live" ? "" : "live"), `Live now: ${p.live} sources FinLit reads today. Show only these`)}
        {tile("coming", p.coming, "Coming", "arrive as the desk is built", p.state === "coming", () => p.onState(p.state === "coming" ? "" : "coming"), `Coming: ${p.coming} sources that arrive as the desk is built. Show only these`)}
        {tile("topics", p.topics, "Topics", `${nf(p.liveTopics)} read today`, false, p.onTopics, `${p.topics} topics, ${p.liveTopics} read today. Go to the list`)}
        {tile("regions", p.regions, "Regions", "India, US, Europe, Asia, Global", false, p.onRegions, `${p.regions} regions covered. Go to the coverage map`)}
      </ul>
      {p.newest?.lastSuccess && <p className="wd-fresh"><i aria-hidden="true" />Last read {agoText(p.newest.lastSuccess)}: {p.newest.name}</p>}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ how the desk reads the world
const STEPS: [string, string, string][] = [
  ["Read", "Official sites, market data and news feeds", "Central banks, regulators, exchanges, statistics offices and the business press, each at its own pace."],
  ["Check", "A backup takes over if a source stops answering", "Each topic has a first source and backups. Old data is flagged, and every line FinLit writes passes its no-advice word check."],
  ["Show", "On the Global Desk, with the source named", "Every figure and headline carries the credit line of the source it came from, and its delay."],
];
export function HowItWorks() {
  return (
    <section className="card wd-how" aria-labelledby="wd-how-h">
      <h2 id="wd-how-h">How the Global Desk reads the world</h2>
      <ol className="wd-steps">
        {STEPS.map(([t, h, l], i) => (
          <li key={t}><span className="wd-step-n" aria-hidden="true">{i + 1}</span>
            <div><b>{t}</b><span className="wd-step-h">{h}</span><span className="wd-step-l">{l}</span></div></li>))}
      </ol>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ coverage map: areas x regions
/** The area names a phone's narrow first column can hold (the full name stays for screen readers and in the tooltip). */
const AREA_SHORT: Record<string, string> = { official: "Official", news: "News", markets: "Markets", rates: "Rates", economy: "Economy", scenes: "Behind the scenes" };
export interface MapProps { areas: WorldArea[]; cells: Map<string, { all: number; live: number }>; area: string; band: "" | BandId;
  onPick: (area: string, band: BandId) => void }
export function CoverageMap({ areas, cells, area, band, onPick }: MapProps) {
  const max = Math.max(1, ...[...cells.values()].map((c) => c.all));
  const level = (n: number) => (n === 0 ? 0 : Math.min(4, Math.ceil((n / max) * 4)));
  return (
    <section className="card wd-map" id="wd-map" aria-labelledby="wd-map-h">
      <div className="wd-sec-head">
        <h2 id="wd-map-h">Coverage map</h2>
        <p>How many sources the desk has for each area and region; the second figure is how many FinLit reads today. Choose a square to see its sources.</p>
      </div>
      <div className="wd-map-scroll">
        <table className="wd-map-t">
          <caption className="sr-only">Sources by area and region</caption>
          <thead><tr><th scope="col"><span className="sr-only">Area</span></th>
            {BANDS.map((b) => <th key={b.id} scope="col"><abbr title={b.name}>{b.short}</abbr></th>)}</tr></thead>
          <tbody>
            {areas.map((a) => (
              <tr key={a.id}>
                <th scope="row" title={a.line}><span className="wd-an-long">{a.name}</span><span className="wd-an-short" aria-hidden="true">{AREA_SHORT[a.id] || a.name}</span></th>
                {BANDS.map((b) => {
                  const c = cells.get(`${a.id}|${b.id}`) || { all: 0, live: 0 };
                  const on = area === a.id && band === b.id;
                  if (!c.all) return <td key={b.id} data-l="0"><span className="wd-cell wd-cell-0" aria-label={`${a.name}, ${b.name}: no source`}>–</span></td>;
                  return (
                    <td key={b.id} data-l={level(c.all)}>
                      <button type="button" className="wd-cell" aria-pressed={on} onClick={() => onPick(a.id, b.id)}
                        aria-label={`${a.name}, ${b.name}: ${c.all} source${c.all === 1 ? "" : "s"}, ${c.live} read today`}
                        title={`${a.name} · ${capFirst(b.name)}: ${c.all} source${c.all === 1 ? "" : "s"}, ${c.live} read today`}>
                        <span className="wd-cell-n">{c.all}</span>
                        <span className={`wd-cell-live${c.live ? "" : " wd-cell-none"}`}>{c.live ? `${c.live} live` : "coming"}</span>
                      </button>
                    </td>);
                })}
              </tr>))}
          </tbody>
        </table>
      </div>
      <p className="wd-map-key"><span className="wd-map-key-bar" aria-hidden="true"><i data-l="1" /><i data-l="2" /><i data-l="3" /><i data-l="4" /></span>Fewer sources → more sources</p>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ one source's details, opened in place
export function SourceDetails({ s, topic }: { s: WorldSource; topic?: WorldTopic }) {
  const href = safeUrl(s.homepage);
  const k = stateOf(s);
  return (
    <div className="wd-det">
      <p className="wd-det-note">{s.note}</p>
      <dl className="wd-det-facts">
        <div><dt>State</dt><dd><StatePill k={k} small /> <span className="wd-det-why">{STATES[k].line}</span></dd></div>
        {topic && <div><dt>Topic</dt><dd>{topic.name}</dd></div>}
        <div><dt>Used for</dt><dd>{s.uses.join(", ")}</dd></div>
        <div><dt>Region</dt><dd>{regionName(s.region)}</dd></div>
        <div><dt>Read as</dt><dd>{s.method}</dd></div>
        <div><dt>How often</dt><dd>{s.refresh} · {capFirst(s.delay)}</dd></div>
        {s.lastSuccess && <div><dt>Last read</dt><dd>{agoText(s.lastSuccess)}</dd></div>}
        <div className="wd-det-wide"><dt>Limits</dt><dd>{s.limits}</dd></div>
        <div className="wd-det-wide"><dt>Credit shown with its data</dt><dd>{s.attribution}</dd></div>
      </dl>
      {href && <a className="wd-det-link" href={href} target="_blank" rel="noopener noreferrer">Visit {s.name} ↗</a>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ by topic: one card per topic with its backup chain
/** Task #660 part R (24-3, 24-d4): a topic box lists this many sources of its chain, then "Show all N sources", so the boxes beside each other hold
 *  the same amount and come out near the same height. A chain of one more than this is shown whole (no "Show 1 more"). */
const CHAIN_FIRST = 3;
/** A topic with its backup chain; `extra` is shown under the chain across the full width (Part 5: the coverage-and-tone strip). */
export function TopicCard({ t, srcs, area, match, extra }: { t: WorldTopic; srcs: WorldSource[]; area?: WorldArea; match: (s: WorldSource) => boolean; extra?: ReactNode }) {
  const [open, setOpen] = useState<string | null>(null);
  const [all, setAll] = useState(false);
  // a filter that matches only a source further down the chain opens the whole chain, so the match is never hidden
  const onlyLater = !srcs.slice(0, CHAIN_FIRST).some(match) && srcs.slice(CHAIN_FIRST).some(match);
  const long = srcs.length > CHAIN_FIRST + 1 && !onlyLater;
  const chain = long && !all ? srcs.slice(0, CHAIN_FIRST) : srcs;
  const serving = srcs.find((s) => s.id === t.serving) || srcs.find((s) => s.inUse);
  const live = srcs.some((s) => s.status === "active");
  const bands = [...new Set(srcs.map((s) => bandOf(s.region)))].map((b) => BANDS.find((x) => x.id === b)!.name);
  let status: ReactNode;
  if (serving) status = <>Read from <b>{serving.name}</b>{serving.lastSuccess ? ` · Last read ${agoText(serving.lastSuccess)}` : ""}{serving.health === "stale" ? " · Its newest figure is older than expected" : ""}</>;
  else if (live) status = <>FinLit reads {srcs.filter((s) => s.status === "active").length === 1 ? "this source" : "these sources"} today; the Global Desk will serve this topic from the first that answers.</>;
  else status = <>Arrives as the Global Desk is built, part by part.</>;
  return (
    <li className={`wd-topic${live ? " wd-topic-live" : ""}${extra ? " wd-topic-wide" : ""}`}>
      <div className="wd-topic-head">
        <h4 className="wd-topic-name">{t.name}</h4>
        <span className={`wd-pill ${live ? "wd-t-ok2" : "wd-t-idle"}`}><i aria-hidden="true" />{live ? "Live" : "Coming"}</span>
      </div>
      {t.line && <p className="wd-topic-line">{t.line}</p>}
      <p className="wd-topic-meta">{area ? `${area.name} · ` : ""}{bands.join(", ")} · {srcs.length} source{srcs.length === 1 ? "" : "s"}</p>
      <p className="wd-topic-status">{status}</p>
      <ol className={`wd-chain${srcs.length > 1 ? " wd-chain-many" : ""}`} aria-label={`Sources for ${t.name}, first choice first`}>
        {chain.map((s, i) => {
          const k = stateOf(s), on = open === s.id;
          return (
            <li key={s.id} className={`wd-link${match(s) ? "" : " wd-dim"}${on ? " wd-open" : ""}`}>
              <button type="button" className="wd-link-b" aria-expanded={on} aria-controls={`wd-d-${s.id}`} onClick={() => setOpen(on ? null : s.id)}>
                <span className={`wd-link-n wd-t-${STATES[k].tone}`} aria-hidden="true">{i + 1}</span>
                <span className="wd-link-main">
                  <span className="wd-link-role">{srcs.length === 1 ? "Source" : i === 0 ? "First choice" : `Backup ${i}`}</span>
                  <span className="wd-link-name">{s.name}</span>
                  <span className="wd-link-how">{s.method} · {capFirst(s.refresh.toLowerCase())}</span>
                </span>
                <StatePill k={k} small />
                <span className="wd-chev" aria-hidden="true" />
              </button>
              {on && <div id={`wd-d-${s.id}`}><SourceDetails s={s} /></div>}
            </li>);
        })}
      </ol>
      {long && <button type="button" className="wd-chain-more" aria-expanded={all} onClick={() => setAll(!all)}>
        {all ? `Show the first ${CHAIN_FIRST} only` : `Show all ${srcs.length} sources`}</button>}
      {extra}
    </li>
  );
}

// ------------------------------------------------------------------------------------------------ table: every source, sortable
type Col = "name" | "topic" | "region" | "refresh" | "state";
const STATE_ORDER: StateKey[] = ["serving", "standby", "today", "stale", "failing", "off", "coming"];
/** Task #660 part R (24-d4): the table shows this many rows, then "Show more" (25 at a time) and "Show all"; the search above still finds any source. */
const TABLE_FIRST = 25;
export function SourceTable({ rows, topicOf, areaName }: { rows: WorldSource[]; topicOf: Map<string, WorldTopic>; areaName: (id: string) => string }) {
  const [sort, setSort] = useState<{ col: Col; asc: boolean }>({ col: "state", asc: true });
  const [n, setN] = useState(TABLE_FIRST);
  const [open, setOpen] = useState<string | null>(null);
  const key = (s: WorldSource, c: Col): string | number => {
    const t = topicOf.get(s.id);
    switch (c) {
      case "name": return s.name.toLowerCase();
      case "topic": return (t?.name || "").toLowerCase();
      case "region": return regionName(s.region).toLowerCase();
      case "refresh": return s.refresh.toLowerCase();
      default: return STATE_ORDER.indexOf(stateOf(s));
    }
  };
  const sorted = [...rows].sort((a, b) => {
    const x = key(a, sort.col), y = key(b, sort.col);
    const r = x < y ? -1 : x > y ? 1 : a.name.localeCompare(b.name);
    return sort.asc ? r : -r;
  });
  const head = (c: Col, label: string, cls = "") => (
    <th scope="col" className={cls} aria-sort={sort.col === c ? (sort.asc ? "ascending" : "descending") : "none"}>
      <button type="button" className="wd-sort" onClick={() => setSort({ col: c, asc: sort.col === c ? !sort.asc : true })}>
        {label}<span className="wd-sort-i" aria-hidden="true">{sort.col === c ? (sort.asc ? "▲" : "▼") : "↕"}</span></button></th>);
  return (
    <div className="wd-table-wrap">
      <table data-pin-head className="wd-table">
        <caption className="sr-only">Every source, with its topic and area, region, how often and how it is read, and its state</caption>
        <thead><tr>{head("name", "Source")}{head("topic", "Topic", "wd-c-topic")}{head("region", "Region", "wd-c-region")}
          {head("refresh", "How often", "wd-c-refresh")}{head("state", "State")}</tr></thead>
        <tbody>
          {sorted.slice(0, n).map((s) => {
            const t = topicOf.get(s.id), on = open === s.id;
            return [
              <tr key={s.id} className={on ? "wd-open" : ""}>
                <td className="wd-c-name"><button type="button" className="wd-row-b" aria-expanded={on} aria-controls={`wd-r-${s.id}`} onClick={() => setOpen(on ? null : s.id)}>
                  <span className="wd-chev" aria-hidden="true" />{s.name}</button></td>
                <td className="wd-c-topic">{t?.name || ""}<span className="wd-c-sub">{areaName(t?.area || "")}</span></td>
                <td className="wd-c-region">{regionName(s.region)}</td>
                <td className="wd-c-refresh">{s.refresh}<span className="wd-c-sub">{s.method}</span></td>
                <td className="wd-c-state"><StatePill k={stateOf(s)} small /></td>
              </tr>,
              on && <tr key={`${s.id}-d`} className="wd-row-more" id={`wd-r-${s.id}`}><td colSpan={5}><SourceDetails s={s} topic={t} /></td></tr>,
            ];
          })}
        </tbody>
      </table>
      {sorted.length > TABLE_FIRST && <div className="wd-more-rows"><span aria-live="polite">{Math.min(n, sorted.length)} of {sorted.length} sources</span>
        {n < sorted.length ? <span className="wd-more-b"><button type="button" className="btn" onClick={() => setN((v) => v + TABLE_FIRST)}>Show {Math.min(TABLE_FIRST, sorted.length - n)} more</button>
          <button type="button" className="btn" onClick={() => setN(sorted.length)}>Show all {sorted.length}</button></span>
          : <button type="button" className="btn" onClick={() => setN(TABLE_FIRST)}>Show the first {TABLE_FIRST} only</button>}</div>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ legend
export function Legend() {
  return (
    <section className="card wd-box wd-legend" aria-labelledby="wd-lg-h">
      <h2 id="wd-lg-h">What the states mean</h2>
      <ul>{(Object.keys(STATES) as StateKey[]).map((k) => <li key={k}><StatePill k={k} small /><span>{STATES[k].line}</span></li>)}</ul>
    </section>
  );
}
