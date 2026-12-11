// The exposure digest (/world/digest; Global Desk Part 19, docs/WORLD.md D119, task #648): the world stories of a day or a week that FinLit counts as
// market-moving and that reached a member's holdings, watchlist stocks, funds and saved feeds, grouped by holding and by driver, each with how it
// reaches it and the driver's line "How this reaches India". Stored editions (daily from 21:00 IST after the evening wrap, weekly on Sunday) and a
// live view of the last 24 hours or 7 days. Members only; behind the world_desk and world_alerts switches (administrators preview it).
// Data: lib/worldAlerts.ts. Styles: styles/world-alerts.css (wfa-). Describes; never advises: exposure, not a forecast.
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { useAuthMaybe } from "../lib/auth";
import { withFixed } from "../lib/pageDisclaimer";
import { useDocTitle } from "../lib/title";
import { useWorldStatus } from "../lib/world";
import { useDigest, useDigests, type Digest, type DigestGroup, type DigestStory } from "../lib/worldAlerts";
import "../styles/world-alerts.css";

export const DIGEST_HEAD = "The world stories that reached your holdings, watchlists, funds and saved feeds, and how.";

function Story({ s }: { s: DigestStory }) {
  return (
    <li className="wfa-ds">
      <Link to={s.href} className="wfa-ds-t">{s.title}</Link>
      <small>{[s.outlet, `${s.outlets} ${s.outlets === 1 ? "outlet" : "outlets"}`, s.when, s.importance ? `${s.importance} importance` : null].filter(Boolean).join(" · ")}
        {s.headlineHeld && " · FinLit's line of facts is shown in place of the headline"}</small>
      {s.line && <p><span className="wfa-pill">{s.kindLabel}</span> {s.line}</p>}
    </li>
  );
}

function Groups({ id, title, groups }: { id: string; title: string; groups: DigestGroup[] }) {
  if (!groups.length) return null;
  return (
    <section className="card wfa-sec" aria-labelledby={`wfa-g-${id}`}>
      <h2 id={`wfa-g-${id}`}>{title}</h2>
      {groups.map((g) => (
        <div key={g.key} className="wfa-grp">
          <h3><Link to={g.href}>{g.name}</Link>{g.symbol && g.symbol !== g.name && <small> {g.symbol}</small>}</h3>
          <ul className="wfa-dss">{g.stories.map((s) => <Story key={s.id} s={s} />)}</ul>
          {g.more > 0 && <small>And {g.more} more {g.more === 1 ? "story" : "stories"} in this period.</small>}
        </div>))}
    </section>
  );
}

function Body({ d }: { d: Digest }) {
  return (<>
    <section className="card wfa-top" aria-labelledby="wfa-dg-h">
      <p className="wfa-label">{d.label2}{d.preview ? " · live view" : ""}</p>
      <h2 id="wfa-dg-h">{d.label}</h2>
      <p className="wfa-meta">{d.periodText} · {d.stories} {d.stories === 1 ? "story" : "stories"}</p>
      <p className="wfa-why">{d.line}</p>
      {d.empty && <p className="wfa-empty">{d.empty}</p>}
      {Object.values(d.locked).length > 0 && <ul className="wfa-locks">{Object.values(d.locked).map((l) => <li key={l}>{l} <Link to="/plans">See the plans</Link></li>)}</ul>}
    </section>
    <Groups id="hold" title="By holding" groups={d.holdings} />
    <Groups id="watch" title="Watchlist stocks" groups={d.watchlist} />
    <Groups id="funds" title="Your funds" groups={d.funds} />
    {d.drivers.length > 0 && (
      <section className="card wfa-sec" aria-labelledby="wfa-g-drv">
        <h2 id="wfa-g-drv">By driver</h2>
        {d.drivers.map((g) => (
          <div key={g.code} className="wfa-grp">
            <h3><Link to={g.href}>{g.name}</Link></h3>
            <p className="wfa-chan">{g.channel}</p>
            {g.reaches.length > 0 && <small>Reaches: {g.reaches.join(", ")}</small>}
            <ul className="wfa-dss">{g.stories.map((s) => <Story key={s.id} s={s} />)}</ul>
          </div>))}
      </section>)}
    <Groups id="feeds" title="Saved feeds" groups={d.feeds} />
    <footer className="card wfa-foot">
      <h2>How the digest is made</h2>
      <ul>{d.method.map((m) => <li key={m}>{m}</li>)}</ul>
      <p className="wfa-disc">{withFixed(d.disclaimer)}</p>
    </footer>
  </>);
}

/** The day an edition closes ("10 Dec, 21:00 to 11 Dec 2026, 21:00 IST" -> "11 Dec 2026"), short enough for a phone's picker; the digest's
 *  heading shows the whole period. */
const editionDay = (periodText: string) => (periodText.split(" to ")[1] || periodText).split(",")[0];

export function WorldDigestPage() {
  useDocTitle("Exposure digest", DIGEST_HEAD);
  const [params, setParams] = useSearchParams();
  const id = Number(params.get("id")) || null;
  const period = params.get("period") === "weekly" ? "weekly" : "daily";
  const status = useWorldStatus();
  const auth = useAuthMaybe();
  const signedIn = !!auth?.user;
  const open = !!status.data?.desk && !!status.data?.flags?.alerts && signedIn;
  const list = useDigests(open);
  const q = useDigest(open, id, period);
  const closed = !!status.data && (!status.data.desk || !status.data.flags?.alerts);
  const rows = list.data?.digests || [];
  return (
    <div className="wrap wfa">
      <PageHeader plan="free" title="Exposure digest" eyebrow="Global Desk" description={DIGEST_HEAD} links={["/world/alerts", "/world/markets", "/world/sources"]} learn={false} />
      {status.data?.adminOnly && <p className="wfa-admin" role="note">Administrators only: members see this page once the Global Desk and its alerts are switched on (Console › Data health › Feature switches).</p>}
      {status.isLoading ? <div className="skeleton" style={{ height: 320 }} />
        : closed ? (
          <section className="card wfa-closed"><h2>The exposure digest is not open yet</h2>
            <p>The digest opens with Global Desk alerts. Saved feeds work on the desk now.</p>
            <Link className="btn" to={status.data?.desk ? "/world/alerts?tab=feeds" : "/world/sources"}>{status.data?.desk ? "Your saved feeds" : "See the Global Desk sources"}</Link></section>)
        : !signedIn ? (
          <section className="card wfa-closed"><h2>Sign in to read your digest</h2><p>The exposure digest is for FinLit members.</p>
            <Link className="btn" to="/login?next=%2Fworld%2Fdigest">Sign in</Link></section>)
        : (<>
          <div className="wfa-bar">
            <div className="seg" role="group" aria-label="Live view">
              {(["daily", "weekly"] as const).map((p) => (
                <button key={p} type="button" aria-pressed={!id && period === p} onClick={() => setParams(p === "daily" ? {} : { period: p }, { replace: true })}>
                  {p === "daily" ? "Last 24 hours" : "Last 7 days"}</button>))}
            </div>
            {rows.length > 0 && (
              <label className="wfa-pick"><span>Stored digests</span>
                <select value={id ? String(id) : ""} onChange={(e) => setParams(e.target.value ? { id: e.target.value } : {}, { replace: true })}>
                  <option value="">Live view</option>
                  {rows.map((r) => <option key={r.id} value={r.id}>{r.label.replace(" exposure digest", "")} · {editionDay(r.periodText)} · {r.stories} {r.stories === 1 ? "story" : "stories"}</option>)}
                </select></label>)}
            <Link className="btn sm" to="/world/alerts?tab=prefs">Digest preferences</Link>
          </div>
          {q.isLoading ? <div className="skeleton" style={{ height: 320 }} />
            : q.error?.status === 404 ? <section className="card wfa-closed"><h2>No such digest</h2><Link className="btn" to="/world/digest">Open the live view</Link></section>
            : q.error || !q.data ? <p className="formerr" role="alert">The digest could not be loaded. Please try again shortly.</p>
            : <Body d={q.data.digest} />}
        </>)}
    </div>
  );
}
