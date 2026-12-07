// Global Desk Part 0 (docs/WORLD.md, 6 Dec 2026): /world/sources, the public list of every source the Global Desk reads or will read, with what it
// is used for, how and how often it is read, its practical limits, the credit line printed under its data, and its state. Also the two notes every
// desk page links to: "How FinLit uses AI" and "Report a problem". Data: lib/world.ts (backend finlit/world/api.py, register finlit/world/register_data.py).
// Styles: styles/world.css (every class starts with wd-).
import { useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { COMPANY } from "../content/site";
import { safeUrl } from "../lib/safe";
import { useDocTitle } from "../lib/title";
import { filterSources, healthText, regionName, useCounts, useWorldSources, type WorldSource } from "../lib/world";
import "../styles/world.css";

export const SOURCES_LINE = "Every source behind FinLit's Global Desk: what it is used for, how often it is read, its limits and the credit shown with its data.";
const nf = (n: number) => n.toLocaleString("en-IN");

function SourceRow({ s }: { s: WorldSource }) {
  const h = healthText(s);
  const href = safeUrl(s.homepage);
  return (
    <li className="wd-src">
      <div className="wd-src-top">
        <h3 className="wd-src-name">{href ? <a href={href} target="_blank" rel="noopener noreferrer">{s.name}</a> : s.name}</h3>
        {s.inUse && <span className="wd-inuse">In use now</span>}
        <span className={`wd-state wd-${h.tone}`}>{h.label}</span>
      </div>
      <p className="wd-src-note">{s.note}</p>
      <dl className="wd-facts">
        <div><dt>Used for</dt><dd>{s.uses.join(", ")}</dd></div>
        <div><dt>Region</dt><dd>{regionName(s.region)}</dd></div>
        <div><dt>Read as</dt><dd>{s.method}</dd></div>
        <div><dt>How often</dt><dd>{s.refresh} · {s.delay}</dd></div>
        {s.shown && <div><dt>Shown</dt><dd>{s.shown}</dd></div>}{/* Part 1: where its figures appear (public pages, Trading Lab only, or inside FinLit) */}
      </dl>
      <p className="wd-limits"><b>Limits:</b> {s.limits}</p>
      <p className="wd-credit"><b>Credit shown with its data:</b> {s.attribution}</p>
    </li>
  );
}

export function WorldSourcesPage() {
  useDocTitle("Global Desk sources", SOURCES_LINE);
  const q = useWorldSources();
  const [use, setUse] = useState("");
  const [search, setSearch] = useState("");
  const all = q.data?.sources || [];
  const counts = useCounts(all);
  const shown = filterSources(all, use, search);
  return (
    <div className="wrap wd">
      <PageHeader plan="free" title="Global Desk sources" art="news" description={SOURCES_LINE} links={["/markets", "/news", "/news/journal"]} learn={false} />
      <div className="wd-grid">
        <div className="wd-main">
          {q.isLoading ? <div className="skeleton" style={{ height: 320 }} />
            : q.isError ? <div className="formerr" role="alert">The list of sources could not be loaded. Please try again shortly.</div>
            : !all.length ? <div className="card wd-empty"><h2>No sources listed yet</h2><p>The register is filled when the server starts; please try again in a minute.</p></div>
            : (<>
              <p className="wd-count"><b>{nf(q.data!.count)}</b> sources · <b>{nf(q.data!.active)}</b> in use on FinLit today · the rest arrive as the Global Desk is built, part by part.</p>
              <div className="wd-tools">
                <label className="wd-search"><span className="sr-only">Search the sources</span>
                  <input type="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search: RBI, crude, shipping, Japan…" /></label>
                <div className="wd-chips" role="group" aria-label="Used for">
                  <button type="button" className="chip-b" aria-pressed={!use} onClick={() => setUse("")}>All <span>{nf(all.length)}</span></button>
                  {counts.map(([u, n]) => <button key={u} type="button" className="chip-b" aria-pressed={use === u} onClick={() => setUse(use === u ? "" : u)}>{u} <span>{nf(n)}</span></button>)}
                </div>
              </div>
              {shown.length ? <ul className="wd-list">{shown.map((s) => <SourceRow key={s.id} s={s} />)}</ul>
                : <p className="wd-none">No source matches “{search}”{use ? ` in ${use}` : ""}. Clear the search or choose All.</p>}
            </>)}
        </div>
        <aside className="wd-side">
          <section className="card wd-box" aria-labelledby="wd-ai-h">
            <h2 id="wd-ai-h">How FinLit uses AI</h2>
            <p>{q.data?.aiNote || "Rules and FinLit's own data come first. Any AI-written line is labelled, its numbers come from FinLit's database, and it is checked against FinLit's no-advice word list before it is shown."}</p>
          </section>
          <section className="card wd-box" aria-labelledby="wd-rp-h">
            <h2 id="wd-rp-h">Report a problem</h2>
            <p>If a source, a credit line or a story on the Global Desk is wrong, or a publisher wants its items shown differently or removed, write to us. We reply within two working days.</p>
            <a className="wd-mail" href={`mailto:${COMPANY.email}?subject=${encodeURIComponent("Global Desk: report a problem")}`}>{COMPANY.email}</a>
          </section>
          <p className="wd-disc">{q.data?.disclaimer || "Information only, not investment advice."}</p>
        </aside>
      </div>
    </div>
  );
}
