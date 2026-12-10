// Global Desk Part 3 (task #578, docs/WORLD.md): "Latest from official sources", the newest items of the official wire on the sources page. Small on
// purpose: Part 6 builds the real desk. Shown only while the desk is open to the reader (the world_desk switch; administrators always, marked
// "Administrators only" while the switch is off); the route answers 403 desk_closed to anyone else (Part 6), so nothing is asked for them. Each item: the headline linked to
// the publisher's own page, the source's name, the time (or the date alone when the publisher gives no time), its kind, and FinLit's one-line summary
// with its label where the AI router gave one, otherwise the line of facts. Data: lib/world.ts (backend finlit/world/wire_view.py). Styles: wd-wire-*.
import { safeUrl } from "../../lib/safe";
import { agoText, useWorldStatus, useWorldWire, type WireItem } from "../../lib/world";

function WireRow({ it }: { it: WireItem }) {
  const href = safeUrl(it.url);
  return (
    <li className="wd-wire-item">
      <p className="wd-wire-meta">
        <span className="wd-wire-src">{it.source.name}</span>
        <span aria-hidden="true">·</span>
        <time dateTime={it.publishedAt}>{it.when}</time>
        <span className="wd-wire-kind">{it.kindLabel}</span>
      </p>
      <h3 className="wd-wire-h">
        {href ? <a href={href} target="_blank" rel="noopener noreferrer">{it.title}<span className="sr-only"> (opens the source's page)</span></a> : it.title}
      </h3>
      {it.summary
        ? <p className="wd-wire-sum">{it.summary.text} <span className="wd-wire-label">{it.summary.label}</span></p>
        : <p className="wd-wire-facts">{it.facts}</p>}
    </li>
  );
}

export function WireLatest() {
  const st = useWorldStatus();
  const open = !!st.data?.desk;
  const q = useWorldWire(open);
  if (!open) return null;
  const d = q.data;
  return (
    <section className="card wd-wire" aria-labelledby="wd-wire-h">
      <div className="wd-wire-head">
        <h2 id="wd-wire-h">Latest from official sources</h2>
        {st.data?.adminOnly && <span className="wd-wire-admin">Administrators only</span>}
      </div>
      <p className="wd-wire-line">
        Central banks, regulators, exchanges and governments, newest first, each linked to the publisher's own page.
        {d?.sources.lastRead ? ` Last read ${agoText(d.sources.lastRead)}; ${d.sources.answered24h} of ${d.sources.inUse} sources answered in the last day.` : ""}
      </p>
      {q.isLoading ? <div className="skeleton" style={{ height: 180 }} />
        : q.isError ? <p className="wd-none" role="alert">The latest items could not be loaded. Please try again shortly.</p>
        : !d?.items.length ? <p className="wd-none">No items yet: the wire is read every few minutes, and the first items appear after its next run.</p>
        : <ol className="wd-wire-list">{d.items.map((it) => <WireRow key={it.id} it={it} />)}</ol>}
      {d?.note && <p className="wd-disc">{d.note}</p>}
    </section>
  );
}
