// Global Desk sources (/world/sources; Part 0, docs/WORLD.md, rebuilt for task #572 on 7 Dec 2026: the owner asked for "a proper structure of the
// page" that is "more interactive" and "more good to understand and see"). The plan is in docs/tasks/572-checklist.md. In order: at a glance (four
// tiles that filter), how the desk reads the world (three steps), the coverage map (areas x regions; a square filters), and the explorer: by topic
// (each topic with its backup chain; a source opens in place) or as one sortable table. The filters live in the address, so a view can be shared
// and Back works. Side column: what the states mean, How FinLit uses AI, Report a problem. Data: lib/world.ts (backend finlit/world/api.py,
// topics finlit/world/topics.py). Pieces: components/world/SourcesParts.tsx; Part 5 (task #579) puts the coverage-and-tone strip
// (components/world/CoverageStrip.tsx) inside the topic "How widely a story is covered"; Part 4 (task #587) adds "Stories in the news"
// (components/world/StoriesLatest.tsx) under the wire. Styles: styles/world.css (every class starts with wd-).
import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { CoverageStrip } from "../components/world/CoverageStrip";
import { CoverageMap, Glance, HowItWorks, Legend, SourceTable, TopicCard } from "../components/world/SourcesParts";
import { StoriesLatest } from "../components/world/StoriesLatest";
import { WireLatest } from "../components/world/WireLatest";
import { COMPANY } from "../content/site";
import { useDocTitle } from "../lib/title";
import { BANDS, bandOf, coverage, isLive, sourceMatches, topicsOf, useWorldSources, type BandId, type SourceFilter, type WorldSource, type WorldTopic } from "../lib/world";
import { withFixed } from "../lib/pageDisclaimer";
import "../styles/world.css";

export const SOURCES_LINE = "Every source behind FinLit's Global Desk: what it is read for, whether it is working now, the backups behind it and the credit shown with its data.";
export const SOURCES_HEAD = "Every Global Desk source: its use, whether it is working, and its backups.";   // task #631: the header's line, two lines on a phone; the full sentence above stays the page's search description
const nf = (n: number) => n.toLocaleString("en-IN");
const STATE_WORD = { live: "Live now", coming: "Coming" } as const;

function jump(id: string) {
  const el = document.getElementById(id);
  if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
}

/** task #631 WS1: topics shown per area before "Show all" (an area with one more than this shows them all) */
export const AREA_FIRST = 2;

export function WorldSourcesPage() {
  useDocTitle("Global Desk sources", SOURCES_LINE);
  const q = useWorldSources();
  const [params, setParams] = useSearchParams();
  const f: SourceFilter = {
    state: (["live", "coming"].includes(params.get("state") || "") ? params.get("state") : "") as SourceFilter["state"],
    band: (BANDS.some((b) => b.id === params.get("region")) ? params.get("region") : "") as SourceFilter["band"],
    area: params.get("area") || "",
    q: params.get("q") || "",
  };
  const view = params.get("view") === "table" ? "table" : "topics";
  const set = (patch: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) { if (v) next.set(k, v); else next.delete(k); }
    setParams(next, { replace: "q" in patch });   // typing does not fill the history; a click does, so Back undoes it
  };

  const all = useMemo(() => q.data?.sources || [], [q.data]);
  const topics = useMemo(() => topicsOf(q.data), [q.data]);
  const areas = useMemo(() => q.data?.areas || [], [q.data]);
  const byId = useMemo(() => new Map(all.map((s) => [s.id, s])), [all]);
  const topicOf = useMemo(() => { const m = new Map<string, WorldTopic>(); for (const t of topics) for (const id of t.sources) m.set(id, t); return m; }, [topics]);
  const cells = useMemo(() => coverage(all, topicOf), [all, topicOf]);
  const areaName = (id: string) => areas.find((a) => a.id === id)?.name || "";

  const match = (s: WorldSource) => sourceMatches(s, topicOf.get(s.id), f);
  const shownSources = all.filter(match);
  const shownTopics = topics.filter((t) => t.sources.some((id) => { const s = byId.get(id); return !!s && match(s); }));
  const live = all.filter(isLive).length;
  const liveTopics = topics.filter((t) => t.sources.some((id) => byId.get(id)?.status === "active")).length;
  const regions = new Set(all.map((s) => bandOf(s.region))).size;
  const newest = all.filter((s) => s.lastSuccess).sort((a, b) => (b.lastSuccess! > a.lastSuccess! ? 1 : -1))[0] || null;
  const anyFilter = !!(f.state || f.band || f.area || f.q);
  const chips: [string, string, Record<string, string>][] = [
    ...(f.state ? [[STATE_WORD[f.state], "state", { state: "" }] as [string, string, Record<string, string>]] : []),
    ...(f.area ? [[areaName(f.area) || f.area, "area", { area: "" }] as [string, string, Record<string, string>]] : []),
    ...(f.band ? [[BANDS.find((b) => b.id === f.band)!.name, "region", { region: "" }] as [string, string, Record<string, string>]] : []),
    ...(f.q ? [[`“${f.q}”`, "search", { q: "" }] as [string, string, Record<string, string>]] : []),
  ];

  // task #631 WS1: with every topic and its whole chain of sources open, the page ran to about 15,000px (26,000px on a phone). Each area now shows
  // its first AREA_FIRST topics (live ones first) and a button for the rest; a search or filter shows every match.
  const [allIn, setAllIn] = useState<ReadonlySet<string>>(new Set());
  const explore = (
    <section className="wd-explore" id="wd-explore" aria-labelledby="wd-ex-h">
      <div className="wd-sec-head">
        <h2 id="wd-ex-h">Explore the sources</h2>
        <p>Each topic is something the desk reads, with its first choice and the backups behind it. Choose a source to see its limits and credit line.</p>
      </div>
      <div className="wd-tools">
        <label className="wd-search"><span className="sr-only">Search the sources</span>
          <input type="search" value={f.q} onChange={(e) => set({ q: e.target.value })} placeholder="Search: RBI, crude, rupee, Japan…" /></label>
        <div className="wd-tool-row">
          <div className="seg wd-seg" role="group" aria-label="State">
            {([["", "All"], ["live", "Live now"], ["coming", "Coming"]] as const).map(([v, l]) => (
              <button key={l} type="button" aria-pressed={f.state === v} onClick={() => set({ state: v })}>{l}</button>))}
          </div>
          <label className="wd-sel"><span>Area</span>
            <select value={f.area} onChange={(e) => set({ area: e.target.value })}>
              <option value="">Every area</option>
              {areas.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select></label>
          <label className="wd-sel"><span>Region</span>
            <select value={f.band} onChange={(e) => set({ region: e.target.value })}>
              <option value="">Every region</option>
              {BANDS.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select></label>
          <div className="seg wd-seg wd-view" role="group" aria-label="View">
            <button type="button" aria-pressed={view === "topics"} onClick={() => set({ view: "" })}>By topic</button>
            <button type="button" aria-pressed={view === "table"} onClick={() => set({ view: "table" })}>Table</button>
          </div>
        </div>
      </div>
      <div className="wd-result" aria-live="polite">
        <p className="wd-count"><b>{nf(shownTopics.length)}</b> topic{shownTopics.length === 1 ? "" : "s"} · <b>{nf(shownSources.length)}</b> source{shownSources.length === 1 ? "" : "s"}{anyFilter ? ` of ${nf(all.length)}` : ""}</p>
        {chips.length > 0 && <ul className="wd-fchips" aria-label="Filters in use">
          {chips.map(([label, kind, patch]) => <li key={kind}><button type="button" className="wd-fchip" onClick={() => set(patch)} aria-label={`Remove the ${kind} filter: ${label}`}>{label}<span aria-hidden="true">×</span></button></li>)}
          <li><button type="button" className="wd-clear" onClick={() => setParams(view === "table" ? new URLSearchParams({ view: "table" }) : new URLSearchParams())}>Clear all</button></li>
        </ul>}
      </div>
      {!shownSources.length ? <p className="wd-none">No source matches these filters. Remove one above, or choose Clear all.</p>
        : view === "table" ? <SourceTable rows={shownSources} topicOf={topicOf} areaName={areaName} />
        : <div className="wd-areas">
            {(areas.length ? areas : [{ id: "", name: "", line: "" }]).map((a) => {
              const ts = shownTopics.filter((t) => (areas.length ? t.area === a.id : true))
                .sort((x, y) => Number(!x.sources.some((id) => byId.get(id)?.status === "active")) - Number(!y.sources.some((id) => byId.get(id)?.status === "active")) || x.name.localeCompare(y.name));
              if (!ts.length) return null;
              const full = anyFilter || ts.length <= AREA_FIRST + 1 || allIn.has(a.id), shown = full ? ts : ts.slice(0, AREA_FIRST);
              return (
                <section key={a.id || "all"} className="wd-area" aria-labelledby={a.id ? `wd-a-${a.id}` : undefined}>
                  {a.id && <div className="wd-area-head"><h3 id={`wd-a-${a.id}`}>{a.name}</h3><span className="wd-area-n">{ts.length} topic{ts.length === 1 ? "" : "s"}</span><p>{a.line}</p></div>}
                  <ul className="wd-topics">
                    {shown.map((t) => <TopicCard key={t.id} t={t} area={undefined} srcs={t.sources.map((id) => byId.get(id)).filter((s): s is WorldSource => !!s)} match={match}
                      extra={t.id === "coverage-gdelt" ? <CoverageStrip /> : undefined} />)}
                  </ul>
                  {!anyFilter && ts.length > AREA_FIRST + 1 && <button type="button" className="wd-area-more" aria-expanded={full}
                    onClick={() => setAllIn((s) => { const n = new Set(s); if (n.has(a.id)) n.delete(a.id); else n.add(a.id); return n; })}>
                    {full ? `Show the first ${AREA_FIRST} only` : `Show all ${ts.length} topics${a.name ? ` in ${a.name}` : ""}`}</button>}
                </section>);
            })}
          </div>}
    </section>
  );

  return (
    <div className="wrap wd">
      <PageHeader plan="free" title="Global Desk sources" art="news" description={SOURCES_HEAD} links={["/markets", "/news", "/news/journal"]} learn={false} />
      {q.isLoading ? <div className="skeleton" style={{ height: 320 }} />
        : q.isError ? <div className="formerr" role="alert">The list of sources could not be loaded. Please try again shortly.</div>
        : !all.length ? <div className="card wd-empty"><h2>No sources listed yet</h2><p>The register is filled when the server starts; please try again in a minute.</p></div>
        : (<>
          <Glance live={live} coming={all.length - live} topics={topics.length} liveTopics={liveTopics} regions={regions} newest={newest}
            state={f.state} onState={(v) => { set({ state: v }); jump("wd-explore"); }} onTopics={() => jump("wd-explore")} onRegions={() => jump("wd-map")} />
          <div className="wd-grid">
            <div className="wd-main">
              <HowItWorks />
              <WireLatest />{/* Part 3 (task #578): shown only while the desk is open to the reader */}
              <StoriesLatest />{/* Part 4 (task #587): the same */}
              {areas.length > 0 && <CoverageMap areas={areas} cells={cells} area={f.area} band={f.band}
                onPick={(area: string, band: BandId) => { const same = f.area === area && f.band === band; set({ area: same ? "" : area, region: same ? "" : band }); if (!same) jump("wd-explore"); }} />}
              {explore}
            </div>
            <aside className="wd-side">
              <Legend />
              <section className="card wd-box" aria-labelledby="wd-gg-h">{/* Part 26 (task #581) */}
                <h2 id="wd-gg-h">FinLit gauges</h2>
                <p>Gauges FinLit works out itself from these sources: overnight India, the dollar, import prices, shipping lanes and Nifty volatility, each with its inputs.</p>
                <Link className="wd-mail" to="/world/gauges">See the gauges</Link>
              </section>
              <section className="card wd-box" aria-labelledby="wd-mc-h">{/* Part 12 (task #637) */}
                <h2 id="wd-mc-h">Methodology and corrections</h2>
                <p>How stories are formed, labelled and linked to India, how fresh each lane is, how often the desk's labels match a gold set of labelled headlines, and every correction made.</p>
                <Link className="wd-mail" to="/world/methodology">Read the methodology</Link>
              </section>
              <section className="card wd-box" aria-labelledby="wd-ai-h">
                <h2 id="wd-ai-h">How FinLit uses AI</h2>
                <p>{q.data?.aiNote || "Rules and FinLit's own data come first. Any AI-written line is labelled, its numbers come from FinLit's database, and it is checked against FinLit's no-advice word list before it is shown."}</p>
              </section>
              <section className="card wd-box" aria-labelledby="wd-rp-h">
                <h2 id="wd-rp-h">Report a problem</h2>
                <p>If a source, a credit line or a story on the Global Desk is wrong, or a publisher wants its items shown differently or removed, write to us. A person reads every message; we usually reply within one working day.</p>
                <a className="wd-mail" href={`mailto:${COMPANY.email}?subject=${encodeURIComponent("Global Desk: report a problem")}`}>{COMPANY.email}</a>
              </section>
              <p className="wd-disc">{withFixed(q.data?.disclaimer)}</p>
            </aside>
          </div>
        </>)}
    </div>
  );
}
