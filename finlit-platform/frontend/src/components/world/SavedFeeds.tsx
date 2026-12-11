// Saved feeds (Global Desk Part 19, docs/WORLD.md D117, task #648): "Save this feed" and the saved-feed picker on the desk, and the list of saved
// feeds on /world/alerts (open on the desk, rename, alerts on or off, delete). A feed is the desk's own address; the server checks it and keeps the
// plan's number. Data: lib/worldAlerts.ts. Styles: styles/world-alerts.css (wfa-). Describes; never advises.
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { FEED_NAME_MAX, FEEDS_LINE, feedParams, hasFeed, sameFeed, useFeedActions, useFeeds, type SavedFeed } from "../../lib/worldAlerts";
import "../../styles/world-alerts.css";

/** The desk's control: pick a saved feed to open it, or save the filters in use under a name. Members only. */
export function SaveFeedControl({ params }: { params: URLSearchParams }) {
  const feeds = useFeeds(true);
  const { add } = useFeedActions();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [saved, setSaved] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => { if (open) input.current?.focus(); }, [open]);
  useEffect(() => { if (!saved) return; const t = setTimeout(() => setSaved(null), 4000); return () => clearTimeout(t); }, [saved]);
  if (feeds.error) return null;                                   // the desk is closed to this reader, or a visitor: nothing to show
  const list = feeds.data?.feeds || [];
  const cur = Number(params.get("feed")) || 0;
  const can = hasFeed(params);
  const full = !!feeds.data?.full;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const n = name.trim();
    if (!n) return;
    add.mutate({ name: n, params: feedParams(params) }, {
      onSuccess: (r) => { setOpen(false); setName(""); setSaved(r.feed.name); nav(r.feed.href, { replace: true }); },
    });
  };
  return (
    <div className="wfa-ctl">
      {list.length > 0 && (
        <label className="wfa-pick"><span className="sr-only">Open a saved feed</span>
          <select value={cur && list.some((f) => f.id === cur && sameFeed(f, params)) ? String(cur) : ""} onChange={(e) => { const f = list.find((x) => String(x.id) === e.target.value); if (f) nav(f.href); }}>
            <option value="">Saved feeds ({list.length})</option>
            {list.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
          </select></label>)}
      <button type="button" className="btn sm" aria-expanded={open} aria-controls="wfa-save" disabled={!can && !open}
        title={can ? undefined : "Choose a filter first: a saved feed keeps the filters in use"} onClick={() => { setOpen((v) => !v); add.reset(); }}>
        Save this feed</button>
      {saved && <span className="wfa-ok" role="status">Saved as “{saved}”</span>}
      {open && (
        <form id="wfa-save" className="card wfa-save" onSubmit={submit} aria-label="Save this feed">
          {full ? (<>
            <p className="wfa-why">{feeds.data?.fullText}</p>
            <p className="wfa-why"><Link to="/world/alerts?tab=feeds">Your saved feeds</Link> · <Link to="/plans">See the plans</Link></p>
          </>) : (<>
            <label className="wfa-f"><span>Name</span>
              <input ref={input} value={name} onChange={(e) => setName(e.target.value)} maxLength={FEED_NAME_MAX} placeholder="e.g. Crude oil and my holdings" required /></label>
            <p className="wfa-why">{FEEDS_LINE} {feeds.data ? `Your plan keeps ${feeds.data.limit}; you have ${list.length}.` : ""}</p>
            {add.error && <p className="formerr" role="alert">{add.error.body.detail || "The feed could not be saved. Please try again."}{add.error.body.status === "feeds_full" && <> <Link to="/plans">See the plans</Link></>}</p>}
            <div className="wfa-row">
              <button type="submit" className="btn sm primary" disabled={add.isPending || !name.trim()}>{add.isPending ? "Saving…" : "Save"}</button>
              <button type="button" className="btn sm" onClick={() => setOpen(false)}>Cancel</button>
            </div>
          </>)}
        </form>)}
    </div>
  );
}

function FeedRow({ f, alerts }: { f: SavedFeed; alerts: boolean }) {
  const { edit, remove } = useFeedActions();
  const [renaming, setRenaming] = useState(false);
  const [name, setName] = useState(f.name);
  const [sure, setSure] = useState(false);
  const err = edit.error || remove.error;
  return (
    <li className="wfa-feed">
      <div className="wfa-feed-h">
        {renaming ? (
          <form className="wfa-row" onSubmit={(e) => { e.preventDefault(); edit.mutate({ id: f.id, name: name.trim() }, { onSuccess: () => setRenaming(false) }); }}>
            <label className="sr-only" htmlFor={`wfa-n-${f.id}`}>New name</label>
            <input id={`wfa-n-${f.id}`} className="wfa-in" value={name} onChange={(e) => setName(e.target.value)} maxLength={FEED_NAME_MAX} required />
            <button type="submit" className="btn sm primary" disabled={!name.trim() || edit.isPending}>Save</button>
            <button type="button" className="btn sm" onClick={() => { setRenaming(false); setName(f.name); }}>Cancel</button>
          </form>
        ) : <h3><Link to={f.href}>{f.name}</Link></h3>}
        {alerts && (
          <label className="sw wfa-sw"><input type="checkbox" checked={f.alert} disabled={edit.isPending} onChange={(e) => edit.mutate({ id: f.id, alert: e.target.checked })} />
            <span aria-hidden="true" /><b>Alerts</b></label>)}
      </div>
      <ul className="wfa-parts" aria-label="Filters">{f.parts.map((p) => <li key={p}>{p}</li>)}</ul>
      <div className="wfa-row">
        <Link className="btn sm" to={f.href}>Open on the desk</Link>
        {!renaming && <button type="button" className="btn sm" onClick={() => setRenaming(true)}>Rename</button>}
        {sure ? (<>
          <button type="button" className="btn sm danger" onClick={() => remove.mutate(f.id)} disabled={remove.isPending}>Delete “{f.name}”</button>
          <button type="button" className="btn sm" onClick={() => setSure(false)}>Keep it</button>
        </>) : <button type="button" className="btn sm" onClick={() => setSure(true)}>Delete</button>}
      </div>
      {err && <p className="formerr" role="alert">{err.body.detail || "That did not work. Please try again."}</p>}
    </li>
  );
}

/** The member's saved feeds on /world/alerts. */
export function FeedList() {
  const feeds = useFeeds(true);
  if (feeds.isLoading) return <div className="skeleton" style={{ height: 160 }} />;
  if (feeds.error || !feeds.data) return <p className="formerr" role="alert">{feeds.error?.body.detail || "Your saved feeds could not be loaded. Please try again shortly."}</p>;
  const d = feeds.data;
  return (
    <section className="card wfa-sec" aria-labelledby="wfa-feeds-h">
      <div className="wfa-sec-h"><h2 id="wfa-feeds-h">Saved feeds</h2><span className="wfa-count">{d.feeds.length} of {d.limit}</span></div>
      <p className="wfa-why">{FEEDS_LINE}</p>
      {d.full && <p className="wfa-why">{d.fullText} <Link to="/plans">See the plans</Link></p>}
      {d.feeds.length ? <ul className="wfa-feeds">{d.feeds.map((f) => <FeedRow key={f.id} f={f} alerts={d.alerts} />)}</ul>
        : <p className="wfa-empty">No saved feed yet. On the <Link to="/world">Global Desk</Link>, choose filters (drivers, regions, sectors, your holdings or watchlists), then press “Save this feed”.</p>}
    </section>
  );
}
